"""Official baselines X (reference records) for speed problems.

Decision of 2026-12-09 (Thomas): the baseline of every "Vitesse" problem is
measured ONCE, OFFLINE, on the Reference Machine — it may exceed the 900 s
submission cap — and stored in a file versioned with the repository:

    benchmarks/baselines.json   (override: BASELINES_PATH)

Deployments and verifications LOAD that stored value; they NEVER re-measure it.
Changing a baseline is an explicit act: re-measure offline
(scripts/measure_baselines.sh), import the measurement
(scripts/import_baselines.py), commit the file. An entry may also be stored as
"pending_calibration" (b-tree): it has no value yet and is excluded from every
automatic measurement.

Each entry carries: value + unit, the exact protocol (corpus size, corpus
SHA-256, corpus seed, runs, command, Reference Machine spec), the measurement
date and the commit it was measured at.
"""

import json
from pathlib import Path

from common import config
from common.reference_machine import REFERENCE_MACHINE

# (path, mtime_ns, size) -> parsed document. The file is read once per process
# and re-read only when it changes on disk (dev edits, redeploy).
_STORE_CACHE: dict[tuple, dict] = {}

MEASURED = "measured"
PENDING_CALIBRATION = "pending_calibration"


def store_path() -> Path:
    return Path(config.settings.baselines_path)


def load_store() -> dict:
    """The parsed versioned store ({"schema_version", "policy", "problems"...})."""
    path = store_path()
    try:
        st = path.stat()
    except OSError:
        return {"problems": {}}
    key = (str(path), st.st_mtime_ns, st.st_size)
    if key not in _STORE_CACHE:
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {"problems": {}}
        if not isinstance(doc, dict) or not isinstance(doc.get("problems"), dict):
            return {"problems": {}}
        _STORE_CACHE.clear()
        _STORE_CACHE[key] = doc
    return _STORE_CACHE[key]


def baseline_entry(problem_id: str) -> dict | None:
    """The raw stored entry for a problem (measured or pending_calibration)."""
    return load_store()["problems"].get(problem_id)


def baseline_status(problem_id: str) -> str:
    """measured | pending_calibration | missing (no entry in the store)."""
    entry = baseline_entry(problem_id)
    if not entry:
        return "missing"
    status = entry.get("status") or (MEASURED if entry.get("value") is not None else "missing")
    return status


def pending_calibration_ids() -> set[str]:
    """Problems flagged 'pending calibration': no baseline may be measured for
    them (b-tree until its protocol fits the 900 s submission cap)."""
    return {
        pid
        for pid, entry in load_store()["problems"].items()
        if (entry or {}).get("status") == PENDING_CALIBRATION
    }


def is_measured(entry: dict | None) -> bool:
    if not entry or entry.get("status", MEASURED) != MEASURED:
        return False
    value = entry.get("value")
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
        return False
    return bool(entry.get("measured_at"))


def _as_baseline(problem_id: str, entry: dict) -> dict:
    """Public/legacy shape of a stored baseline (the shape the API, the worker
    and the verifier already consume), plus the stored protocol for traceability."""
    protocol = entry.get("protocol") or {}
    return {
        "problem_id": problem_id,
        "x_gbps": float(entry["value"]),
        "unit": entry.get("unit", "GB/s"),
        "spec_version": protocol.get("spec_version", REFERENCE_MACHINE["version"]),
        "measured_at": entry.get("measured_at"),
        "runs": list(entry.get("runs") or []),
        "bytes": protocol.get("corpus_bytes"),
        "partition_cpu": protocol.get("partition_cpu"),
        "source": entry.get("source"),
        # The baseline measurement is committed with the repo: `commit` is the
        # repository commit at measurement time, `source_commit` the recordman
        # code provenance (both may be null for measurements imported from the
        # pre-2026-12-09 data/baselines files).
        "source_commit": entry.get("source_commit"),
        "commit": entry.get("commit"),
        "protocol": protocol,
        "status": MEASURED,
    }


def load_baseline(problem_id: str) -> dict | None:
    """The official baseline X for a problem, or None when it is not measured
    yet / pending calibration. Never measures anything."""
    entry = baseline_entry(problem_id)
    if not is_measured(entry):
        return None
    return _as_baseline(problem_id, entry)


def load_all_baselines() -> dict[str, dict]:
    """Every MEASURED baseline of the store, keyed by problem id."""
    out: dict[str, dict] = {}
    for problem_id, entry in load_store()["problems"].items():
        if is_measured(entry):
            out[problem_id] = _as_baseline(problem_id, entry)
    return out


def sync_baselines(conn) -> int:
    """Mirror the stored baselines into the `baselines` table. Returns row count.

    Read-only mirror: the versioned file stays the source of truth, the table
    only lets the API query it with SQL. Rows for problems that are no longer
    measured (e.g. moved to pending_calibration) are removed, so the table never
    drifts from the file.
    """
    from common.db import now_iso

    stored = load_all_baselines()
    n = 0
    for problem_id, b in stored.items():
        conn.execute(
            """INSERT INTO baselines (problem_id, x_gbps, unit, spec_version, measured_at, runs, source, source_commit, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(problem_id) DO UPDATE SET
                   x_gbps = excluded.x_gbps, unit = excluded.unit, spec_version = excluded.spec_version,
                   measured_at = excluded.measured_at, runs = excluded.runs, source = excluded.source,
                   source_commit = excluded.source_commit, updated_at = excluded.updated_at""",
            (
                problem_id,
                b.get("x_gbps"),
                b.get("unit", "GB/s"),
                b.get("spec_version", REFERENCE_MACHINE["version"]),
                b.get("measured_at", now_iso()),
                json.dumps(b.get("runs", [])),
                b.get("source"),
                b.get("source_commit"),
                now_iso(),
            ),
        )
        n += 1
    for row in conn.execute("SELECT problem_id FROM baselines").fetchall():
        if row["problem_id"] not in stored:
            conn.execute("DELETE FROM baselines WHERE problem_id = ?", (row["problem_id"],))
    conn.commit()
    return n
