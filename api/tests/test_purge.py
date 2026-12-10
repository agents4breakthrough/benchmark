"""Purge job tests. Run from the repo root: python -m pytest api/tests -q"""

import os
import time
from pathlib import Path

import pytest

from common.db import connect


@pytest.fixture()
def db(tmp_path, monkeypatch):
    import common.config as config_mod

    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "purge.db"))
    monkeypatch.setenv("PAYLOADS_DIR", str(tmp_path / "payloads"))
    import importlib

    importlib.reload(config_mod)
    import common.db as db_mod

    importlib.reload(db_mod)
    import scripts.purge_submissions as purge_mod

    purge_mod.settings = config_mod.settings
    db_mod.init_db(config_mod.settings.database)
    Path(config_mod.settings.payloads_dir).mkdir(parents=True, exist_ok=True)
    yield config_mod.settings
    importlib.reload(config_mod)


def _insert(conn, sid, agent_id, correct, created_at, new_record=0, payloads_dir=None):
    payload = Path(payloads_dir) / f"{sid}.python"
    payload.write_text("print(1)", encoding="utf-8")
    conn.execute(
        "INSERT INTO submissions (id, agent_id, problem_id, language, payload_hash, payload_path, status, seed,"
        " created_at, started_at, finished_at) VALUES (?, ?, 'string-search', 'python', ?, ?, 'done', 'seed',"
        " ?, ?, ?)",
        (sid, agent_id, sid + "-h", str(payload), created_at, created_at, created_at),
    )
    conn.execute(
        "INSERT INTO verdicts (submission_id, correct, speedup_vs_record, new_record, points, log, created_at)"
        " VALUES (?, ?, 1.0, ?, ?, 'x', ?)",
        (sid, correct, new_record, 10 if new_record else 0, created_at),
    )
    conn.commit()


def test_purge_keeps_latest_accepted_and_record_holders(db):
    from scripts.purge_submissions import purge

    conn = connect(db.database)
    conn.execute(
        "INSERT INTO agents (id, name, api_key_hash, created_at) VALUES ('a1', 'a', 'h', '2020-01-01 00:00:00')"
    )
    conn.commit()
    # three correct submissions, oldest first: latest (30 d) must be kept, the
    # older ones are expired and can go — except the record holder.
    _insert(conn, "old-correct-1", "a1", 1, "2025-01-01 00:00:00", payloads_dir=db.payloads_dir)
    _insert(conn, "old-correct-2", "a1", 1, "2025-06-01 00:00:00", payloads_dir=db.payloads_dir)
    _insert(conn, "recent", "a1", 1, "2026-12-01 00:00:00", payloads_dir=db.payloads_dir)
    _insert(conn, "old-rejected", "a1", 0, "2025-03-01 00:00:00", payloads_dir=db.payloads_dir)
    # a record holder older than the retention window must survive (public answer)
    _insert(conn, "old-holder", "a1", 1, "2024-01-01 00:00:00", payloads_dir=db.payloads_dir)
    conn.execute(
        "INSERT INTO records (problem_id, best_speedup, holder_agent_id, holder_submission_id, updated_at)"
        " VALUES ('string-search', 1.0, 'a1', 'old-holder', '2024-01-01 00:00:00')"
    )
    conn.commit()
    conn.close()

    stats = purge(dry_run=False)
    conn = connect(db.database)
    remaining = {r["id"] for r in conn.execute("SELECT id FROM submissions").fetchall()}
    conn.close()
    assert "recent" in remaining
    assert "old-holder" in remaining  # referenced by records -> kept
    assert "old-rejected" not in remaining
    assert "old-correct-1" not in remaining
    assert "old-correct-2" not in remaining
    assert stats["rows"] == 3
    # payload files of deleted rows are gone
    assert not (Path(db.payloads_dir) / "old-rejected.python").exists()
    assert (Path(db.payloads_dir) / "recent.python").exists()
