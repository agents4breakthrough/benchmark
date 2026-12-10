#!/usr/bin/env python3
"""Shared verifier library for SPEED problems — Reference Machine v1 protocol.

This file is copied into each wired speed problem's Docker image as
`speedlib.py` by scripts/apply_speed_protocol.py (the image build context is
the problem directory, so the image cannot import common/).

Protocol (inside the pinned sandbox, see common/reference_machine.py):
  1. CORRECTNESS FIRST: hidden tests generated from the per-submission seed
     (env A4B_SEED, server-side only, never exposed), checked against the
     EXTERNAL reference oracle (best known world code, compiled in the image
     from the recordman source) — never a hand-written/stdlib fallback.
  2. PORTABILITY: compiled (C) submissions must contain a scalar fallback
     alongside any SIMD path (internal dispatch rule).
  3. COMPILE the submission with the fixed flags (A4B_CXXFLAGS, default
     "-O3 -lm"; no -march=native, so submissions stay portable).
  4. TIMING: RUNS runs of the submission on the OFFICIAL corpus
     (env A4B_CORPUS, fixed per problem, mounted read-only), geometric mean
     -> gbps. The reference oracle is timed the same way on the same corpus.
  5. VERDICT: "record battu" only if gbps > X * (1 + margin), where X is the
     official baseline LOADED from the versioned store
     benchmarks/baselines.json (env A4B_BASELINE_GBPS, filled by the worker).
     The baseline is measured once, OFFLINE, by scripts/measure_baselines.sh;
     nothing here ever measures a baseline at deploy or during verification.

SUBMISSION CAP (decision of 2026-12-09): any submission measurement is capped
at 900 s. The worker passes A4B_DEADLINE_SECONDS (= cap minus a small grace) and
A4B_SUBMISSION_CAP_SECONDS; when the budget runs out the verifier STOPS itself,
writes a clean {"not_measurable": true, ...} verdict.json and exits normally, so
the worker frees the container and the queue immediately. No partial
measurement is ever turned into a number.

CLI modes used by scripts/measure_baselines.sh OFFLINE on the Reference Machine
(never at deploy):
    python speedlib.py gen-corpus <path> <nbytes> <seed>
    python speedlib.py bench            # times the oracle on A4B_CORPUS,
                                        # prints JSON and, if A4B_BASELINE_OUT is
                                        # set, writes the measurement file that
                                        # scripts/import_baselines.py merges into
                                        # benchmarks/baselines.json (committed)
"""

import hashlib
import json
import math
import os
import random
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SUB = Path("/submission")
WORK = Path("/work")
OUT = Path("/out")
META = json.loads((HERE / "meta.json").read_text(encoding="utf-8"))
SP = META.get("speed_protocol", {})
RUNS = int(os.environ.get("A4B_SPEED_RUNS", str(SP.get("runs", 5))))
MARGIN = float(os.environ.get("A4B_SPEED_MARGIN", str(SP.get("margin", 0.05))))
# Submission cap (seconds): 900 by decision, 0/empty on an offline bench run.
SUBMISSION_CAP = float(os.environ.get("A4B_SUBMISSION_CAP_SECONDS", "0") or 0)
DEADLINE = float(os.environ.get("A4B_DEADLINE_SECONDS", "0") or 0)
STARTED = time.monotonic()


def geo_mean(xs):
    xs = [x for x in xs if x > 0]
    return math.exp(sum(math.log(x) for x in xs) / len(xs)) if xs else 0.0


def sha256_file(path: str, chunk: int = 8 * 1024 * 1024) -> str:
    """SHA-256 of a file, streamed (corpora are GB-sized)."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            block = f.read(chunk)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


def remaining_seconds() -> float | None:
    """Seconds left before the submission cap, or None when there is no cap
    (offline baseline run)."""
    if DEADLINE <= 0:
        return None
    return DEADLINE - (time.monotonic() - STARTED)


def out_of_time() -> bool:
    left = remaining_seconds()
    return left is not None and left <= 0.0


def not_measurable_verdict(phase: str) -> dict:
    """Verdict when the measurement did not fit the submission cap: no number,
    no record, no points — and the container stops cleanly (no kill needed)."""
    cap = int(SUBMISSION_CAP) if SUBMISSION_CAP else None
    left = remaining_seconds()
    cap_txt = f"{cap} s cap" if cap else "time budget"
    return {
        "correct": False,
        "speedup_vs_record": 0.0,
        "new_record": False,
        "points": 0,
        "not_measurable": True,
        "log": (
            f"not measurable: the measurement exceeded the {cap_txt} during the {phase} phase "
            f"({time.monotonic() - STARTED:.0f} s elapsed"
            + (f", {left:.0f} s left" if left is not None else "")
            + "). No record and no points: a truncated timing is never published. "
            "The sandbox stopped itself before the hard cap."
        ),
    }


def timed(cmd, capture=True):
    """Time a command. capture=True (correctness runs) buffers stdout for
    comparison; capture=False (timing runs) sends stdout to /dev/null so a
    multi-GB output never fills the sandbox RAM — UNLESS the problem sets
    "timing_sink" (e.g. /dev/shm/sink.bin): then stdout goes to that tmpfs
    file, so a payload-producing problem (memcpy-to-stdout) is timed as a
    REAL copy into memory instead of a free write to /dev/null."""
    t0 = time.perf_counter()
    if capture:
        r = subprocess.run(cmd, capture_output=True)
    else:
        sink = SP.get("timing_sink")
        if sink:
            with open(sink, "wb") as f:
                r = subprocess.run(cmd, stdout=f, stderr=subprocess.PIPE)
        else:
            r = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    return time.perf_counter() - t0, r


SIMD_RE = re.compile(
    r"__AVX512__|__AVX2__|__SSE4_2__|__builtin_cpu_supports|__attribute__\s*\(\s*\(\s*target|cpuid|_mm(512|256)?_|vpxor|vpadd"
)


def check_portability_c(source: str):
    """Portability rule: SIMD path must come with a scalar fallback."""
    if not SIMD_RE.search(source):
        return True, "pure scalar code: portable by construction"
    if re.search(r"#else|fallback|scalar", source, re.I):
        return True, "SIMD path + scalar fallback detected"
    return False, "SIMD instructions without a scalar fallback: the portability rule requires an internal dispatch + scalar repli"


def compile_solution():
    """Compile /submission/solution.c with the fixed Reference Machine flags."""
    flags = os.environ.get("A4B_CXXFLAGS", "-O3 -lm").split()
    src = SUB / "solution.c"
    out = WORK / "solution"
    cmd = ["gcc"] + [f for f in flags if f != "-lm"] + ["-o", str(out), str(src)]
    if "-lm" in flags:
        cmd.append("-lm")
    comp = subprocess.run(cmd, capture_output=True, text=True)
    return comp.returncode == 0, comp.stderr[-800:] if comp.returncode != 0 else ""


def solution_base():
    if (SUB / "solution.c").is_file():
        return [str(WORK / "solution")]
    return [sys.executable, str(SUB / "solution.py")]


def expand(argv, sol_base, file=None, pattern=None):
    out = []
    for a in argv:
        if a == "{sol}":
            out.extend(sol_base)
        elif a == "{file}":
            out.append(str(file))
        elif a == "{pattern}":
            out.append(str(pattern))
        else:
            out.append(a)
    return out


def test_cases(info):
    """Correctness cases from gen_tests info: (solution_argv, oracle_argv, file, pattern)."""
    oracle = SP["oracle"]
    sol_argv = SP.get("solution_argv", ["{sol}", "{file}"])
    file = None
    for k in ("input", "input_file", "json", "json_file", "file"):
        if k in info:
            file = info[k]
            break
    if file is not None:
        return [(sol_argv, oracle, file, None)]
    if "corpus" in info:
        return [(sol_argv, oracle, info["corpus"], info.get("pattern"))]
    raise RuntimeError(f"gen_tests returned no usable test file: {list(info)}")


def write_verdict(v: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "verdict.json").write_text(json.dumps(v, indent=2), encoding="utf-8")
    print(v.get("log", ""), flush=True)


def fail(log: str) -> dict:
    return {"correct": False, "speedup_vs_record": 0.0, "new_record": False, "points": 0, "log": log}


def main() -> None:
    import gen_tests

    seed = os.environ["A4B_SEED"]
    tests = WORK / "tests"
    info = gen_tests.generate(seed, tests)
    cases = test_cases(info)

    sol_base = solution_base()
    portability_ok, portability_note = True, "python submission: portability rule applies to compiled (C) submissions"
    if (SUB / "solution.c").is_file():
        ok, err = compile_solution()
        if not ok:
            write_verdict(fail(f"solution.c failed to compile (fixed flags {os.environ.get('A4B_CXXFLAGS', '-O3 -lm')}): {err}"))
            return
        portability_ok, portability_note = check_portability_c((SUB / "solution.c").read_text(encoding="utf-8", errors="replace"))
        sol_base = solution_base()
        if not portability_ok:
            write_verdict(fail(f"portability check failed: {portability_note}"))
            return

    # 1. correctness vs the EXTERNAL reference oracle (hidden seeded tests)
    for sol_argv, oracle_argv, file, pattern in cases:
        if out_of_time():
            write_verdict(not_measurable_verdict("correctness"))
            return
        _, rr = timed(expand(oracle_argv, None, file, pattern))
        if rr.returncode not in (0, 1):  # rc=1 = "no match" for rg-like oracles
            write_verdict(fail(f"reference oracle failed: {rr.stderr[-300:]!r}"))
            return
        expected = rr.stdout if rr.returncode == 0 else b""
        _, sr = timed(expand(sol_argv, sol_base, file, pattern))
        if sr.returncode != 0:
            write_verdict(fail(f"solution exited with code {sr.returncode}: {sr.stderr[-300:]!r}"))
            return
        if sr.stdout != expected:
            write_verdict(fail(f"wrong output: got {sr.stdout[:120]!r}..., expected {expected[:120]!r}..."))
            return

    # 2. timing on the official corpus, same partition, same protocol
    corpus = os.environ.get("A4B_CORPUS")
    if not corpus or not Path(corpus).is_file():
        write_verdict(fail("official corpus not mounted (A4B_CORPUS missing) — the stored baseline cannot apply"))
        return
    size = Path(corpus).stat().st_size
    pattern = SP.get("pattern") or (cases[0][3] if cases else None)

    sol_argv_t = SP.get("solution_argv", ["{sol}", "{file}"])
    oracle_argv_t = SP["oracle"]
    # timing_capture: problems whose output IS the payload (e.g. memcpy to
    # stdout) must be timed with stdout captured (a pipe drained by the
    # verifier), otherwise writes to /dev/null are free and the timing is void.
    capture = bool(SP.get("timing_capture", False))
    # The 900 s cap applies to the WHOLE measurement: stop before each run and
    # never publish a partial timing (it would be a different, truncated
    # protocol). Out of budget -> clean "not_measurable" verdict. The run order
    # is unchanged (all submission runs, then all reference runs): 5 runs,
    # geometric mean — the protocol itself is untouched.
    sol_times: list[float] = []
    ref_times: list[float] = []
    for i in range(RUNS):
        if out_of_time():
            write_verdict(not_measurable_verdict(f"timing (submission run {i + 1}/{RUNS})"))
            return
        sol_times.append(timed(expand(sol_argv_t, sol_base, corpus, pattern), capture=capture)[0])
        if out_of_time():
            write_verdict(not_measurable_verdict(f"timing (submission run {i + 1}/{RUNS})"))
            return
    for i in range(RUNS):
        if out_of_time():
            write_verdict(not_measurable_verdict(f"timing (reference run {i + 1}/{RUNS})"))
            return
        ref_times.append(timed(expand(oracle_argv_t, None, corpus, pattern), capture=capture)[0])
        if out_of_time():
            write_verdict(not_measurable_verdict(f"timing (reference run {i + 1}/{RUNS})"))
            return
    sol_gbps = size / geo_mean(sol_times) / 1e9
    ref_gbps = size / geo_mean(ref_times) / 1e9

    X = os.environ.get("A4B_BASELINE_GBPS")
    X = float(X) if X else None
    new_record = bool(X) and sol_gbps > X * (1.0 + MARGIN)
    verdict = {
        "correct": True,
        "gbps": round(sol_gbps, 4),
        "ref_gbps": round(ref_gbps, 4),
        "baseline_gbps": X,
        "speedup_vs_record": round(sol_gbps / X, 4) if X else None,
        "new_record": new_record,
        "points": META["points"] if new_record else 0,
        "runs": [round(t, 4) for t in sol_times],
        "portability_ok": portability_ok,
        "portability_note": portability_note,
        "log": (
            f"correct. solution {sol_gbps:.2f} GB/s vs reference {ref_gbps:.2f} GB/s "
            f"(geo mean of {RUNS} runs, {size / 1e9:.2f} GB official corpus, partition core {os.environ.get('A4B_PARTITION_CPU', '?')}). "
            + (
                f"Official baseline X = {X:.2f} GB/s (Reference Machine {os.environ.get('A4B_BASELINE_SPEC', 'v1')}), margin {MARGIN:.0%} -> "
                + ("RECORD BATTU" if new_record else "record non battu")
                if X
                else "no official baseline X yet -> no record possible"
            )
            + f" Portability: {portability_note}."
        ),
    }
    write_verdict(verdict)


def gen_corpus(path: str, nbytes: int, seed: str) -> None:
    """Official benchmark corpus. Uses the problem's own gen_corpus.py when it
    provides one (e.g. valid UTF-8 text), else streams seeded random bytes."""
    try:
        import gen_corpus as gc

        if hasattr(gc, "generate"):
            gc.generate(path, nbytes, seed)
            return
    except ImportError:
        pass
    rng = random.Random(seed)
    with open(path, "wb") as f:
        remaining = nbytes
        while remaining > 0:
            chunk = rng.randbytes(min(8 * 1024 * 1024, remaining))
            f.write(chunk)
            remaining -= len(chunk)


def bench() -> None:
    """Measure the reference oracle on the official corpus (Reference Machine).

    OFFLINE ONLY (decision of 2026-12-09): run by scripts/measure_baselines.sh
    on the Reference Machine, once per protocol change, with a generous budget
    (the baseline may exceed the 900 s submission cap). Prints JSON
    {x_gbps, runs, bytes, corpus_sha256, protocol...}; if A4B_BASELINE_OUT is
    set, writes the measurement file there. That file is imported into the
    versioned store benchmarks/baselines.json by scripts/import_baselines.py and
    committed — never written at deploy, never read as a live baseline.

    Refuses to write a baseline unless every oracle run succeeded and the
    throughput is physically sane.
    """
    corpus = os.environ["A4B_CORPUS"]
    size = Path(corpus).stat().st_size
    pattern = SP.get("pattern")
    capture = bool(SP.get("timing_capture", False))
    results = [timed(expand(SP["oracle"], None, corpus, pattern), capture=capture) for _ in range(RUNS)]
    bad = [r.returncode for _, r in results if r.returncode not in (0, 1)]
    if bad:
        print(json.dumps({"error": f"reference oracle failed (returncode {bad[0]}) — no baseline written"}))
        sys.exit(1)
    times = [t for t, _ in results]
    x = size / geo_mean(times) / 1e9
    if not (0.01 < x < 50.0):  # GB/s sanity bound on the Reference Machine (1 pinned core)
        print(json.dumps({"error": f"implausible throughput {x:.2f} GB/s — no baseline written",
                          "bytes": size, "times": [round(t, 4) for t in times]}))
        sys.exit(1)
    commit = None
    commit_file = Path("/opt/reference_commit.txt")
    if commit_file.is_file():
        commit = commit_file.read_text().strip()
    result = {
        "problem_id": META["id"],
        "x_gbps": round(x, 4),
        "unit": "GB/s",
        "spec_version": os.environ.get("A4B_BASELINE_SPEC", "v1"),
        "measured_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
        "runs": [round(size / t / 1e9, 4) for t in times],
        "bytes": size,
        "corpus_sha256": sha256_file(corpus),
        "corpus_seed": SP.get("corpus_seed", "a4b-official-corpus-v1"),
        "partition_cpu": os.environ.get("A4B_PARTITION_CPU", "0"),
        "cxxflags": os.environ.get("A4B_CXXFLAGS", "-O3 -lm"),
        "command": "python3 /opt/verifier/speedlib.py bench",
        "source": f"{META.get('record_holder', '')} — {META.get('record_source_url', '')}",
        "source_commit": commit,
        "reference": "best known world code, compiled in the verifier image with fixed flags (-O3)",
        "bench_ok": True,
    }
    print(json.dumps(result))
    out = os.environ.get("A4B_BASELINE_OUT")
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(json.dumps(result, indent=2), encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "gen-corpus":
        gen_corpus(sys.argv[2], int(sys.argv[3]), sys.argv[4])
    elif len(sys.argv) >= 2 and sys.argv[1] == "bench":
        bench()
    else:
        main()
