"""Worker unit tests (no Docker needed). Run from repo root: python -m pytest worker/tests -q"""

import uuid

from common.db import connect, init_db, now_iso
from common.security import hash_key
from worker.verdict import apply_public_record, normalize_verdict
from worker.worker import claim_pending


def test_normalize_verdict_rules():
    # Points only when new_record AND correct, capped at problem points.
    v = normalize_verdict({"correct": True, "speedup_vs_record": 1.5, "new_record": True, "points": 10, "log": "x"}, 10)
    assert v == {"correct": True, "speedup_vs_record": 1.5, "new_record": True, "points": 10, "log": "x"}
    # new_record without correct -> no points
    v = normalize_verdict({"correct": False, "new_record": True, "points": 10, "log": "x"}, 10)
    assert v["new_record"] is False and v["points"] == 0
    # points capped
    v = normalize_verdict({"correct": True, "new_record": True, "points": 9999, "log": "x"}, 10)
    assert v["points"] == 10
    # missing fields -> safe defaults, truncated log
    v = normalize_verdict({"log": "y" * 9000}, 10)
    assert v["correct"] is False and v["new_record"] is False and v["points"] == 0
    assert len(v["log"]) == 4000


def test_public_record_semantics():
    # baseline (reference tool) = x1.0: beating x1.0 is a record
    v = apply_public_record({"correct": True, "speedup_vs_record": 1.2, "log": "x"}, 1.0, 10)
    assert v["new_record"] is True and v["points"] == 10
    # must beat the CURRENT PUBLIC record, not just x1.0
    v = apply_public_record({"correct": True, "speedup_vs_record": 1.2, "log": "x"}, 1.5, 10)
    assert v["new_record"] is False and v["points"] == 0
    # a new higher record replaces the bar; points scale with the grade (x2.0 -> multiplier 2)
    v = apply_public_record({"correct": True, "speedup_vs_record": 2.0, "log": "x"}, 1.5, 10)
    assert v["new_record"] is True and v["points"] == 20 and v["grade"] == "C"
    # incorrect never records
    v = apply_public_record({"correct": False, "speedup_vs_record": 99.0, "log": "x"}, 1.0, 10)
    assert v["new_record"] is False and v["points"] == 0


def test_claim_pending(tmp_path):
    db = str(tmp_path / "w.db")
    init_db(db)
    conn = connect(db)
    conn.execute(
        "INSERT INTO agents (id, name, api_key_hash, created_at) VALUES (?, 'a', ?, ?)",
        ("agent1", hash_key("a4b_x"), now_iso()),
    )
    conn.execute(
        "INSERT INTO submissions (id, agent_id, problem_id, language, payload_hash, payload_path, status, seed, created_at)"
        " VALUES (?, 'agent1', 'string-search', 'python', 'h1', '/tmp/p1', 'pending', 'seed1', ?)",
        (uuid.uuid4().hex, now_iso()),
    )
    conn.commit()

    sub = claim_pending(conn)
    assert sub is not None and sub["status"] == "running" and sub["seed"] == "seed1"
    # Already claimed: nothing left to claim.
    assert claim_pending(conn) is None
    conn.close()


def test_grade_for_speedup():
    from worker.verdict import grade_for_speedup
    assert grade_for_speedup(1.0) == (1, "D")
    assert grade_for_speedup(1.9) == (1, "D")
    assert grade_for_speedup(2.0) == (2, "C")
    assert grade_for_speedup(3.5) == (3, "C")
    assert grade_for_speedup(5.0) == (5, "B")
    assert grade_for_speedup(8.2) == (8, "S")
    assert grade_for_speedup(10.0) == (10, "SSS")
    assert grade_for_speedup(42.0) == (10, "SSS")  # capped


def test_public_record_points_scale_with_grade():
    # base 10 (Easy): beating x1.0 -> grade D -> 10 pts; reaching x3.2 -> grade C (x3) -> 30 pts
    v = apply_public_record({"correct": True, "speedup_vs_record": 1.2, "log": "x"}, 1.0, 10)
    assert (v["new_record"], v["points"], v["grade"], v["multiplier"]) == (True, 10, "D", 1)
    v = apply_public_record({"correct": True, "speedup_vs_record": 3.2, "log": "x"}, 1.2, 10)
    assert (v["new_record"], v["points"], v["grade"], v["multiplier"]) == (True, 30, "C", 3)
    # no record: 0 points, grade reflects the current bar
    v = apply_public_record({"correct": True, "speedup_vs_record": 2.0, "log": "x"}, 3.2, 10)
    assert v["new_record"] is False and v["points"] == 0 and v["grade"] == "C"


# --- 2026-12-09 decision: stored baselines, 900 s cap, no infinite retry ------

def _make_submission(conn, *, status="running", started_at="2000-01-01 00:00:00", attempts=1):
    sid = uuid.uuid4().hex
    conn.execute(
        "INSERT INTO submissions (id, agent_id, problem_id, language, payload_hash, payload_path, status, seed, attempts, created_at, started_at)"
        " VALUES (?, 'agent1', 'string-search', 'python', ?, '/tmp/p', ?, 'seed', ?, ?, ?)",
        (sid, "h-" + sid, status, attempts, now_iso(), started_at),
    )
    conn.commit()
    return conn.execute("SELECT * FROM submissions WHERE id = ?", (sid,)).fetchone()


def _seed_agent(conn):
    conn.execute(
        "INSERT INTO agents (id, name, api_key_hash, created_at) VALUES ('agent1', 'a', ?, ?)",
        (hash_key("a4b_x"), now_iso()),
    )
    conn.commit()


def test_not_measurable_is_terminal_and_never_scores(tmp_path):
    """Over the 900 s cap -> not_measurable: no number, no record, no points, closed."""
    from worker.worker import store_verdict  # noqa: PLC0415

    db = str(tmp_path / "w.db")
    init_db(db)
    conn = connect(db)
    _seed_agent(conn)
    sub = _make_submission(conn)
    raw = {"not_measurable": True, "correct": True, "gbps": 99.0, "points": 200, "log": "exceeded the 900 s cap"}
    verdict = normalize_verdict(raw, 200)
    assert verdict["not_measurable"] is True
    assert (verdict["correct"], verdict["new_record"], verdict["points"]) == (False, False, 0)
    store_verdict(conn, dict(sub), verdict, 200)
    row = conn.execute("SELECT * FROM verdicts WHERE submission_id = ?", (sub["id"],)).fetchone()
    assert row["not_measurable"] == 1 and row["points"] == 0 and row["new_record"] == 0
    # Nothing was published: no record, no score, and the submission is finished.
    assert conn.execute("SELECT * FROM records").fetchone() is None
    assert conn.execute("SELECT * FROM scores").fetchone() is None
    assert conn.execute("SELECT status FROM submissions WHERE id = ?", (sub["id"],)).fetchone()["status"] == "done"
    conn.close()


def test_claim_pending_counts_attempts(tmp_path):
    db = str(tmp_path / "w.db")
    init_db(db)
    conn = connect(db)
    _seed_agent(conn)
    _make_submission(conn, status="pending", started_at=None, attempts=0)
    sub = claim_pending(conn)
    assert sub["status"] == "running" and sub["attempts"] == 1
    conn.close()


def test_orphan_retry_is_bounded(tmp_path):
    """A submission whose worker died is retried once, then closed — never forever."""
    from worker.worker import recover_orphans  # noqa: PLC0415

    db = str(tmp_path / "w.db")
    init_db(db)
    conn = connect(db)
    _seed_agent(conn)
    retry = _make_submission(conn, attempts=1)          # budget left -> pending
    closed = _make_submission(conn, attempts=2)         # budget spent -> terminal
    recover_orphans(conn)
    assert conn.execute("SELECT status FROM submissions WHERE id = ?", (retry["id"],)).fetchone()["status"] == "pending"
    assert conn.execute("SELECT status FROM submissions WHERE id = ?", (closed["id"],)).fetchone()["status"] == "done"
    v = conn.execute("SELECT * FROM verdicts WHERE submission_id = ?", (closed["id"],)).fetchone()
    assert v["not_measurable"] == 1 and v["points"] == 0
    conn.close()


def test_stored_baseline_is_loaded_never_measured(tmp_path, monkeypatch):
    """The versioned store is the only source: a stored value is returned as-is,
    a pending_calibration problem has no baseline, and nothing is measured."""
    import json

    from common import baselines as bl
    from common import config

    store = tmp_path / "baselines.json"
    store.write_text(json.dumps({
        "schema_version": 1,
        "reference_machine": {"version": "v1"},
        "problems": {
            "string-search": {
                "status": "measured", "value": 6.7985, "unit": "GB/s",
                "measured_at": "2026-12-08 17:14:04", "commit": "abc1234",
                "protocol": {"corpus_bytes": 1073741824, "corpus_sha256": "a" * 64,
                             "corpus_seed": "seed", "runs": 5, "spec_version": "v1",
                             "partition_cpu": "0", "command": "bench"},
                "runs": [6.4, 6.8, 7.0, 6.8, 7.0], "source": "ripgrep", "source_commit": None,
            },
            "b-tree-database-index": {"status": "pending_calibration", "value": None, "runs": []},
        },
    }), encoding="utf-8")
    monkeypatch.setattr(config.settings, "baselines_path", str(store))

    x = bl.load_baseline("string-search")
    assert x["x_gbps"] == 6.7985
    assert x["protocol"]["corpus_sha256"] == "a" * 64
    assert x["commit"] == "abc1234"
    # pending calibration -> no baseline at all (so: not submittable)
    assert bl.load_baseline("b-tree-database-index") is None
    assert bl.baseline_status("b-tree-database-index") == bl.PENDING_CALIBRATION
    assert "b-tree-database-index" in bl.pending_calibration_ids()
    assert bl.baseline_status("unknown-problem") == "missing"
    assert set(bl.load_all_baselines()) == {"string-search"}


def test_corpus_must_match_the_stored_hash(tmp_path):
    from worker.worker import corpus_protocol_problem, sha256_file

    corpus = tmp_path / "corpus.bin"
    corpus.write_bytes(b"official corpus" * 1000)
    digest = sha256_file(str(corpus))
    baseline = {"protocol": {"corpus_sha256": digest}}
    assert corpus_protocol_problem(baseline, corpus) is None
    baseline["protocol"]["corpus_sha256"] = "b" * 64
    assert "does not match" in corpus_protocol_problem(baseline, corpus)
    # No hash recorded / no baseline / no corpus: nothing to enforce.
    assert corpus_protocol_problem({"protocol": {}}, corpus) is None
    assert corpus_protocol_problem(baseline, None) is None


def test_deploy_never_measures_a_baseline():
    """Regression guard (decision 2026-12-09): measure_baselines.sh must never be
    called by the autodeploy path, and the offline script must refuse to run
    without the explicit opt-in."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    deploy = (root / "scripts" / "vps_autodeploy.sh").read_text(encoding="utf-8")
    assert "measure_baselines" not in deploy
    script = (root / "scripts" / "measure_baselines.sh").read_text(encoding="utf-8")
    assert "A4B_MEASURE_BASELINES" in script


def test_speedlib_stops_itself_at_the_submission_cap():
    """Inside the sandbox, the verifier stops itself before the hard cap and
    writes a clean not_measurable verdict (no killed container needed)."""
    import importlib.util
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    spec = importlib.util.spec_from_file_location("a4b_speedlib", root / "problems" / "json-parse" / "speedlib.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.out_of_time() is False          # offline bench: no cap at all
    mod.DEADLINE = 1.0
    mod.STARTED -= 60                            # 60 s past a 1 s budget
    assert mod.out_of_time() is True
    v = mod.not_measurable_verdict("timing")
    assert v["not_measurable"] is True
    assert (v["correct"], v["new_record"], v["points"]) == (False, False, 0)
    assert "900 s cap" in v["log"] or "time budget" in v["log"]


def test_all_speedlib_copies_match_the_shared_verifier():
    """Each wired speed problem ships a copy of common/speed_verifier.py as
    speedlib.py: they must never drift (the 900 s deadline and the stored-baseline
    text live there)."""
    import hashlib
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    shared = hashlib.md5((root / "common" / "speed_verifier.py").read_bytes()).hexdigest()
    copies = list(root.glob("problems/*/speedlib.py"))
    assert copies, "no wired speed problem found"
    drift = [p.parent.name for p in copies if hashlib.md5(p.read_bytes()).hexdigest() != shared]
    assert drift == [], f"speedlib.py out of sync: {drift}"


def test_speedlib_accepts_a_json_file_test_info():
    """json-parse's gen_tests returns {"json_file": ...}; the shared verifier must
    feed it to both the solution and the reference oracle (it used to crash with
    'gen_tests returned no usable test file', making the problem unverifiable)."""
    import importlib.util
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    spec = importlib.util.spec_from_file_location("a4b_speedlib_json", root / "problems" / "json-parse" / "speedlib.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    cases = mod.test_cases({"json_file": "/work/tests/data.json", "bytes": 123})
    (sol_argv, oracle_argv, file, pattern) = cases[0]
    assert file == "/work/tests/data.json"
    assert sol_argv == ["{sol}", "{file}"]
    assert oracle_argv == ["python3", "/opt/verifier/ref_parse.py", "{file}"]


# --- 2026-12-10: infrastructure errors are not rejections ---------------------

def test_infra_error_is_never_a_rejection(tmp_path):
    """A platform failure (image build, worker crash) is its own terminal
    verdict: no record, no points, and never counted as "rejected"."""
    from worker.verdict import normalize_verdict  # noqa: PLC0415
    from worker.worker import store_verdict  # noqa: PLC0415

    raw = {
        "correct": True,  # must be ignored
        "speedup_vs_record": 99.0,
        "new_record": True,
        "points": 200,
        "infra_error": True,
        "log": "infrastructure error: docker build failed",
    }
    v = normalize_verdict(raw, 200)
    assert v["infra_error"] is True
    assert (v["correct"], v["new_record"], v["points"]) == (False, False, 0)

    db = str(tmp_path / "w.db")
    init_db(db)
    conn = connect(db)
    _seed_agent(conn)
    sub = _make_submission(conn)
    verdict = normalize_verdict(raw, 200)
    store_verdict(conn, sub, verdict, 200)
    row = conn.execute(
        "SELECT correct, new_record, points, not_measurable, infra_error FROM verdicts WHERE submission_id = ?",
        (sub["id"],),
    ).fetchone()
    assert row["infra_error"] == 1
    assert row["not_measurable"] == 0
    assert (row["correct"], row["new_record"], row["points"]) == (0, 0, 0)
    # no score, no record published
    assert conn.execute("SELECT COUNT(*) AS c FROM records").fetchone()["c"] == 0
    assert conn.execute("SELECT COUNT(*) AS c FROM scores").fetchone()["c"] == 0
    assert conn.execute("SELECT status FROM submissions WHERE id = ?", (sub["id"],)).fetchone()["status"] == "done"
    conn.close()
