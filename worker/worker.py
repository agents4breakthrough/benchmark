#!/usr/bin/env python3
"""Verification worker.

Runs ONLY on the verification host (never on a local dev machine; see README).
It polls the submissions table and, for each pending submission:

  1. builds the problem's Docker image if missing (images are pulled/built on
     the VPS on demand -- nothing is ever installed on a local computer),
  2. runs the image pinned to this worker's Reference Machine partition
     (--network none, --cpuset-cpus=<partition core>, --memory 4g, 10-minute
     hard timeout),
  3. the container's verifier.py generates the hidden tests from the
     per-submission seed (env A4B_SEED, stored server-side, never exposed,
     never in the public repo), checks correctness, times 5 runs, compares
     against the reference measured on the same data, writes verdict.json,
  4. the worker stores the verdict and updates the scores.

Run from the repo root:  python -m worker.worker
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from common.baselines import load_baseline
from common.catalogue import get_problem
from common.config import settings
from common.db import connect, init_db, now_iso
from worker.verdict import apply_public_record, apply_public_record_speed, effective_margin, normalize_verdict

# Corpus integrity: SHA-256 of each corpus file, computed at most once per
# worker process ((path, size, mtime) -> digest).
_CORPUS_HASHES: dict[tuple, str] = {}


def claim_pending(conn) -> dict | None:
    """Atomically move one pending submission to running (attempt counter++)."""
    row = conn.execute(
        "SELECT * FROM submissions WHERE status = 'pending' ORDER BY created_at LIMIT 1"
    ).fetchone()
    if row is None:
        return None
    cur = conn.execute(
        "UPDATE submissions SET status = 'running', started_at = ?, attempts = attempts + 1 "
        "WHERE id = ? AND status = 'pending'",
        (now_iso(), row["id"]),
    )
    conn.commit()
    if cur.rowcount != 1:
        return None
    return conn.execute("SELECT * FROM submissions WHERE id = ?", (row["id"],)).fetchone()


def to_host(p: str) -> str:
    """Translate a path as seen inside the worker container to the same path as
    seen by the HOST docker daemon (which resolves `docker run -v` and build
    contexts on the host filesystem, not inside this container)."""
    p = str(p)
    if settings.host_app_dir != settings.app_dir and p.startswith(settings.app_dir):
        return settings.host_app_dir + p[len(settings.app_dir):]
    if settings.host_data_dir != settings.data_dir and p.startswith(settings.data_dir):
        return settings.host_data_dir + p[len(settings.data_dir):]
    return p


def sha256_file(path: str, chunk: int = 8 * 1024 * 1024) -> str:
    st = Path(path).stat()
    key = (str(path), st.st_size, st.st_mtime_ns)
    digest = _CORPUS_HASHES.get(key)
    if digest is None:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for block in iter(lambda: f.read(chunk), b""):
                h.update(block)
        digest = h.hexdigest()
        _CORPUS_HASHES.clear()  # one corpus per file on disk; keep the cache tiny
        _CORPUS_HASHES[key] = digest
    return digest


def not_measurable(log: str) -> dict:
    """Terminal "not measurable" verdict: no number, no record, no points.

    Used when the 900 s submission cap is hit or when the measurement protocol
    cannot be honored (missing/mismatched corpus). The submission is finished,
    never retried forever, and the worker is freed immediately."""
    return {
        "correct": False,
        "speedup_vs_record": 0.0,
        "new_record": False,
        "points": 0,
        "not_measurable": True,
        "log": log,
    }


def infra_error(log: str) -> dict:
    """Terminal infrastructure-error verdict: the PLATFORM failed, not the agent.

    Used for image build failures, worker crashes and missing verdict.json. No
    record, no points, and it is never counted as a rejection (see the public
    verdict vocabulary: infra_error). The payload is kept so the submission can
    be re-run by an operator."""
    return {
        "correct": False,
        "speedup_vs_record": 0.0,
        "new_record": False,
        "points": 0,
        "infra_error": True,
        "log": f"infrastructure error: {log}",
    }


def stop_container(name: str) -> None:
    """Kill a sandbox and remove it, bounded so the worker is freed immediately
    (a timed-out `docker run` client leaves the container running)."""
    for args in (["docker", "kill", name], ["docker", "rm", "-f", name]):
        try:
            subprocess.run(args, capture_output=True, timeout=20)
        except (subprocess.TimeoutExpired, OSError):
            pass


def ensure_image(problem_id: str) -> str:
    image = f"{settings.problem_image_prefix}-{problem_id}"
    if subprocess.run(["docker", "image", "inspect", image], capture_output=True).returncode != 0:
        # The build context is read by THIS container's docker CLI (it tars the
        # directory and sends it to the host daemon), so it must be the path as
        # seen here (settings.problems_dir), NOT the host path used by `-v`.
        context = str(Path(settings.problems_dir) / problem_id)
        proc = subprocess.run(["docker", "build", "-t", image, context], capture_output=True, text=True, timeout=600)
        if proc.returncode != 0:
            tail = (proc.stderr or proc.stdout or "").strip()[-1200:]
            print(f"[worker] docker build failed for {image}:\n{tail}", flush=True)
            # Retry once with the classic builder: BuildKit state can get wedged
            # after aggressive cache/lease pruning (vps_cleanup.sh).
            env = dict(os.environ, DOCKER_BUILDKIT="0")
            proc2 = subprocess.run(["docker", "build", "-t", image, context], capture_output=True, text=True, timeout=600, env=env)
            if proc2.returncode != 0:
                tail2 = (proc2.stderr or proc2.stdout or "").strip()[-1200:]
                print(f"[worker] docker build (DOCKER_BUILDKIT=0) failed for {image}:\n{tail2}", flush=True)
                raise RuntimeError(f"docker build failed for {image}: {tail} || classic: {tail2}")
    return image


def official_corpus(problem_id: str) -> Path | None:
    """Official corpus of a problem, as seen INSIDE this worker container.

    Fixed per problem (meta.json benchmark_bytes + fixed seed) and generated
    once, OFFLINE, by scripts/measure_baselines.sh; mounted read-only for every
    measurement so the submission and the stored baseline see the same bytes.
    The path handed to `docker run -v` is translated with to_host() (the host
    daemon resolves it), but reading/hashing happens here on the local path.
    """
    try:
        meta = json.loads((Path(settings.problems_dir) / problem_id / "meta.json").read_text(encoding="utf-8"))
        bench_bytes = int(meta.get("speed_protocol", {}).get("benchmark_bytes", 0))
    except (OSError, ValueError, json.JSONDecodeError):
        bench_bytes = 0
    corpus = Path(settings.data_dir) / "corpora" / f"{problem_id}.{bench_bytes}.bin"
    if not corpus.is_file():  # fallback: any corpus for this problem
        matches = sorted(Path(settings.data_dir).glob(f"corpora/{problem_id}*.bin"))
        corpus = matches[0] if matches else corpus
    return corpus if corpus.is_file() else None


def corpus_protocol_problem(baseline: dict | None, corpus: Path | None) -> str | None:
    """Check the corpus against the SHA-256 stored with the baseline.

    The stored baseline X is only meaningful on the exact corpus it was measured
    on (decision 2026-12-09: protocol = corpus + hash). Returns an explanation
    when the measurement cannot be honored, None when it can.
    """
    expected = ((baseline or {}).get("protocol") or {}).get("corpus_sha256")
    if not expected or corpus is None:
        return None
    try:
        actual = sha256_file(str(corpus))
    except OSError as exc:
        return f"the official corpus is unreadable ({exc})"
    if actual != expected:
        return (
            "the official corpus does not match the SHA-256 recorded with the stored baseline "
            f"(expected {expected[:16]}..., got {actual[:16]}...)"
        )
    return None


def run_sandbox(sub: dict, image: str) -> dict:
    """Run the problem image on the submission; return a normalized verdict."""
    container = f"a4b-run-{sub['id'][:12]}"
    # Official baseline X (reference record) — LOADED from the versioned store
    # (benchmarks/baselines.json), never measured here.
    baseline = load_baseline(sub["problem_id"])
    corpus_local = official_corpus(sub["problem_id"])
    if baseline is not None and corpus_local is None:
        # Speed problem with a stored baseline but no corpus on disk: the stored
        # protocol cannot be honored (regenerate the corpus offline, offline tool
        # scripts/measure_baselines.sh).
        return not_measurable(
            "not measurable: the official corpus of this problem is missing on the Reference "
            "Machine; the stored baseline cannot be applied to a different corpus."
        )
    # Protocol integrity is checked BEFORE anything is written or run: a
    # mismatched corpus would silently make X meaningless.
    mismatch = corpus_protocol_problem(baseline, corpus_local)
    if mismatch:
        return not_measurable(
            f"not measurable: {mismatch}. Regenerate the corpus from the stored protocol, then re-run."
        )

    work = Path(settings.work_dir) / sub["id"]
    subdir = work / "submission"
    outdir = work / "out"
    shutil.rmtree(work, ignore_errors=True)
    subdir.mkdir(parents=True)
    outdir.mkdir(parents=True)
    # The verifier contract expects /submission/solution.py or /submission/solution.c
    ext = "py" if sub["language"] == "python" else "c"
    shutil.copy(sub["payload_path"], subdir / f"solution.{ext}")
    # Optional artifact: streamed by shutil.copyfileobj-style copies (never
    # loaded fully in memory), mounted read-only at /submission/artifact, same
    # container lifecycle and 900 s cap as the code.
    artifact_path = sub.get("artifact_path")
    if artifact_path and Path(artifact_path).is_file():
        shutil.copyfile(artifact_path, subdir / "artifact")

    cmd = [
        "docker", "run", "--rm",
        "--network", "none",
        # Reference Machine v1 partition: the sandbox is PINNED to this worker's
        # dedicated host core (cpuset) with a fixed RAM — never a shared quota.
        "--memory", settings.sandbox_memory, "--memory-swap", settings.sandbox_memory,
        # /dev/shm big enough for a timing_sink payload (e.g. a 1 GiB memcpy
        # sink) inside the fixed RAM budget.
        "--shm-size", "3g",
        "--cpuset-cpus", settings.partition_cpu,
        "--name", container,
        "-e", f"A4B_SEED={sub['seed']}",
        *(["-e", "A4B_ARTIFACT=/submission/artifact"] if (work / "submission" / "artifact").is_file() else []),
        "-e", f"A4B_PARTITION_CPU={settings.partition_cpu}",
        "-v", f"{to_host(subdir)}:/submission:ro",
        "-v", f"{to_host(outdir)}:/out",
    ]
    if corpus_local is not None:
        cmd += ["-v", f"{to_host(corpus_local)}:/corpus/corpus.bin:ro", "-e", "A4B_CORPUS=/corpus/corpus.bin"]
    if baseline and baseline.get("x_gbps"):
        cmd += [
            "-e", f"A4B_BASELINE_GBPS={baseline['x_gbps']}",
            "-e", f"A4B_BASELINE_SPEC={baseline.get('spec_version', 'v1')}",
        ]
    # The 900 s cap applies to EVERY submission measurement. The sandbox gets a
    # slightly earlier deadline so it can write a clean "not_measurable" verdict
    # itself; the hard timeout below is only the safety net.
    grace = max(0, settings.verification_grace_seconds)
    deadline = max(1, settings.submission_timeout_seconds - grace)
    cmd += [
        "-e", f"A4B_SUBMISSION_CAP_SECONDS={settings.submission_timeout_seconds}",
        "-e", f"A4B_DEADLINE_SECONDS={deadline}",
    ]
    cmd.append(image)
    proc = None
    try:
        proc = subprocess.run(cmd, timeout=settings.submission_timeout_seconds, capture_output=True, text=True)
    except subprocess.TimeoutExpired:
        stop_container(container)
        verdict = not_measurable(
            f"not measurable: the measurement exceeded the {settings.submission_timeout_seconds} s cap "
            "(hard cap). The sandbox was stopped and removed; no record, no points."
        )
    else:
        verdict_file = outdir / "verdict.json"
        if verdict_file.is_file():
            verdict = json.loads(verdict_file.read_text(encoding="utf-8"))
        else:
            tail = ""
            if proc is not None:
                tail = f" | container stdout: {proc.stdout[-2000:]} | stderr: {proc.stderr[-2000:]}"
            verdict = infra_error(f"the verifier produced no verdict.json (container crashed?){tail}")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return verdict


def process(sub: dict, conn) -> None:
    problem = get_problem(settings.catalogue_path, sub["problem_id"])
    try:
        image = ensure_image(sub["problem_id"])
        verdict = run_sandbox(sub, image)
    except Exception as exc:  # noqa: BLE001 - worker must never crash the loop
        verdict = infra_error(f"{type(exc).__name__}: {str(exc)[:2000]}")
    problem_points = problem["points"] if problem else 0
    verdict = normalize_verdict(verdict, problem_points)

    try:
        store_verdict(conn, sub, verdict, problem_points)
    except Exception as exc:  # noqa: BLE001 - a DB error must never kill the worker loop
        conn.rollback()
        err = infra_error(f"worker DB error: {type(exc).__name__}: {str(exc)[:300]}")
        try:
            store_verdict(conn, sub, err, 0, force_error=True)
        except Exception:
            conn.rollback()
        print(f"[{sub['id'][:8]}] DB ERROR: {exc}", flush=True)
        return
    # Payload retention: incorrect submissions are deleted right after
    # verification (logs and DB never keep them). The payload of a CORRECT
    # submission is kept on disk so its owner can read their verified solution
    # back via GET /api/me/solutions/{problem_id}; it is only ever served to
    # the owner of a linked GitHub account, never publicly, and the seed is
    # never exposed.
    if not verdict["correct"] and not verdict.get("infra_error"):
        try:
            Path(sub["payload_path"]).unlink(missing_ok=True)
        except OSError:
            pass
    print(f"[{sub['id'][:8]}] {sub['problem_id']}: correct={verdict['correct']} "
          f"speedup={verdict['speedup_vs_record']} new_record={verdict['new_record']} "
          f"points={verdict['points']}", flush=True)


def store_verdict(conn, sub: dict, verdict: dict, problem_points: int, force_error: bool = False) -> None:
    """Persist the verdict, update the public record and scores, mark done."""
    # Public-record semantics: the bar is the best verified submission so far.
    # For speed problems the bar starts at the official baseline X (best known
    # world code measured on the Reference Machine); a new record must beat
    # max(X * (1 + margin), best_gbps). For other problems, the verifier's local
    # check vs the reference stands (baseline 1.0 = the reference itself).
    infra_error_flag = bool(verdict.get("infra_error"))
    not_measurable = bool(verdict.get("not_measurable"))
    if infra_error_flag:
        # Platform failure: no record logic at all, no points, not a rejection.
        verdict = {
            "correct": False,
            "speedup_vs_record": 0.0,
            "new_record": False,
            "points": 0,
            "infra_error": True,
            "log": str(verdict.get("log", ""))[:4000],
        }
    elif not_measurable:
        # No measurement -> no record logic at all: no gbps, no grade, no points.
        verdict = {
            "correct": False,
            "speedup_vs_record": 0.0,
            "new_record": False,
            "points": 0,
            "not_measurable": True,
            "log": str(verdict.get("log", ""))[:4000],
        }
    else:
        rec = conn.execute(
            "SELECT best_speedup, best_gbps FROM records WHERE problem_id = ?", (sub["problem_id"],)
        ).fetchone()
        if verdict.get("gbps") is not None and verdict.get("baseline_gbps"):
            best_gbps = rec["best_gbps"] if rec and rec["best_gbps"] else verdict["baseline_gbps"]
            # margin follows the baseline's own measured spread (floor: settings.speed_margin)
            margin = effective_margin(load_baseline(sub["problem_id"]), settings.speed_margin)
            verdict = apply_public_record_speed(
                verdict, best_gbps, verdict["baseline_gbps"], margin, problem_points
            )
        else:
            best = rec["best_speedup"] if rec else 1.0
            verdict = apply_public_record(verdict, best, problem_points)
    if force_error:
        verdict = {**verdict, "correct": False, "new_record": False, "points": 0}

    conn.execute(
        """INSERT INTO verdicts (submission_id, correct, speedup_vs_record, new_record, points, log,
                                 not_measurable, infra_error, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            sub["id"], int(verdict["correct"]), verdict["speedup_vs_record"],
            int(verdict["new_record"]), verdict["points"], verdict["log"],
            int(not_measurable), int(infra_error_flag), now_iso(),
        ),
    )
    conn.execute(
        "UPDATE submissions SET status = 'done', finished_at = ? WHERE id = ?", (now_iso(), sub["id"])
    )
    if verdict["new_record"] and verdict["points"] > 0:
        # Publish the new public record: it becomes the bar for the next submissions.
        conn.execute(
            """INSERT INTO records (problem_id, best_speedup, best_gbps, grade, multiplier, holder_agent_id, holder_submission_id, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(problem_id) DO UPDATE SET
                   best_speedup = excluded.best_speedup,
                   best_gbps = excluded.best_gbps,
                   grade = excluded.grade,
                   multiplier = excluded.multiplier,
                   holder_agent_id = excluded.holder_agent_id,
                   holder_submission_id = excluded.holder_submission_id,
                   updated_at = excluded.updated_at""",
            (sub["problem_id"], verdict["speedup_vs_record"], verdict.get("best_gbps"),
             verdict["grade"], verdict["multiplier"],
             sub["agent_id"], sub["id"], now_iso()),
        )
        conn.execute(
            """INSERT INTO scores (agent_id, total_points, records_beaten) VALUES (?, ?, 1)
               ON CONFLICT(agent_id) DO UPDATE SET
                   total_points = scores.total_points + excluded.total_points,
                   records_beaten = scores.records_beaten + 1""",
            (sub["agent_id"], verdict["points"]),
        )
    conn.commit()


def recover_orphans(conn) -> None:
    """Submissions stuck in 'running' (worker died mid-verification).

    They are retried ONLY while they have attempts left; a submission that
    exhausts its attempt budget is closed with a terminal "not_measurable"
    verdict. No infinite retry loop, ever (decision of 2026-12-09).
    """
    from datetime import datetime, timedelta, timezone

    stale = (datetime.now(timezone.utc) - timedelta(seconds=2 * settings.submission_timeout_seconds)).strftime(
        "%Y-%m-%d %H:%M:%S"
    )
    rows = conn.execute(
        "SELECT id, attempts FROM submissions WHERE status = 'running' AND started_at < ?", (stale,)
    ).fetchall()
    requeued = 0
    for row in rows:
        if int(row["attempts"] or 0) < settings.max_submission_attempts:
            conn.execute(
                "UPDATE submissions SET status = 'pending', started_at = NULL WHERE id = ?", (row["id"],)
            )
            requeued += 1
            continue
        # Budget exhausted: terminal verdict, never re-queued.
        conn.execute(
            """INSERT INTO verdicts (submission_id, correct, speedup_vs_record, new_record, points, log, not_measurable, created_at)
               VALUES (?, 0, 0.0, 0, 0, ?, 1, ?)""",
            (
                row["id"],
                f"not measurable: the worker stopped {settings.max_submission_attempts} times while "
                "verifying this submission; it was closed instead of being retried forever.",
                now_iso(),
            ),
        )
        conn.execute(
            "UPDATE submissions SET status = 'done', finished_at = ? WHERE id = ?", (now_iso(), row["id"])
        )
    conn.commit()
    if requeued or len(rows) - requeued:
        print(
            f"recovered {requeued} orphaned submission(s), closed {len(rows) - requeued} as not measurable",
            flush=True,
        )


def main() -> None:
    init_db(settings.database)
    Path(settings.work_dir).mkdir(parents=True, exist_ok=True)
    conn = connect(settings.database)
    try:
        recover_orphans(conn)
    finally:
        conn.close()
    print("worker started (VPS only)", flush=True)
    # Queue observability: log a single stderr alert each time the pending queue
    # crosses QUEUE_ALERT_DEPTH upwards (no external service yet).
    queue_depth_above_threshold = False
    while True:
        conn = connect(settings.database)
        try:
            sub = claim_pending(conn)
            if sub is not None:
                process(dict(sub), conn)
            depth = conn.execute(
                "SELECT COUNT(*) AS c FROM submissions WHERE status = 'pending'"
            ).fetchone()["c"]
            if depth > settings.queue_alert_depth and not queue_depth_above_threshold:
                queue_depth_above_threshold = True
                print(
                    f"[worker] QUEUE ALERT: {depth} pending submissions "
                    f"(threshold {settings.queue_alert_depth})",
                    file=sys.stderr,
                    flush=True,
                )
            elif depth <= settings.queue_alert_depth:
                queue_depth_above_threshold = False
        finally:
            conn.close()
        time.sleep(settings.worker_poll_seconds)


if __name__ == "__main__":
    main()
