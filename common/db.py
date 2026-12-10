"""Database layer with two interchangeable backends (dialect pattern):

- PostgreSQL when DATABASE_URL starts with postgres:// (production, VPS)
- SQLite otherwise (dev mode; DATABASE_PATH or a plain file path)

Both backends store timestamps as TEXT in 'YYYY-MM-DD HH:MM:SS' UTC so that
string comparisons (rate-limit window) work identically. All queries use
`?` / `:name` placeholders; the wrapper rewrites them to `%s` / `%(name)s`
for psycopg. Never concatenate user input into SQL.
"""

import re
import sqlite3
from datetime import datetime, timedelta, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS agents (
    id            TEXT PRIMARY KEY,
    name          TEXT NOT NULL,
    api_key_hash  TEXT NOT NULL UNIQUE,
    created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS submissions (
    id            TEXT PRIMARY KEY,
    agent_id      TEXT NOT NULL REFERENCES agents(id),
    problem_id    TEXT NOT NULL,
    language      TEXT NOT NULL DEFAULT 'python',
    payload_hash  TEXT NOT NULL,
    payload_path  TEXT NOT NULL,                     -- payload file on disk (deleted after verification)
    artifact_path TEXT,                               -- optional artifact file (POST /api/submit)
    artifact_bytes INTEGER,                           -- size of the artifact on disk
    status        TEXT NOT NULL DEFAULT 'pending',  -- pending | running | done | error
    seed          TEXT NOT NULL,                     -- server-side only, never exposed
    attempts      INTEGER NOT NULL DEFAULT 0,        -- claim count, capped by MAX_SUBMISSION_ATTEMPTS
    created_at    TEXT NOT NULL,
    started_at    TEXT,
    finished_at   TEXT,
    notes         TEXT                               -- optional free-text note (POST /api/submit)
);
CREATE INDEX IF NOT EXISTS idx_submissions_agent  ON submissions(agent_id);
CREATE INDEX IF NOT EXISTS idx_submissions_status ON submissions(status);
-- Dedupe by payload hash: the same agent cannot submit the same payload twice.
CREATE UNIQUE INDEX IF NOT EXISTS idx_submissions_dedupe
    ON submissions(agent_id, problem_id, payload_hash);

CREATE TABLE IF NOT EXISTS verdicts (
    submission_id       TEXT PRIMARY KEY REFERENCES submissions(id),
    correct             INTEGER NOT NULL,
    speedup_vs_record   REAL,
    new_record          INTEGER NOT NULL,
    points              INTEGER NOT NULL,
    log                 TEXT NOT NULL,
    -- 1 = "not measurable": the measurement did not fit the 900 s submission
    -- cap (or the protocol could not be honored). No number, no record.
    not_measurable      INTEGER NOT NULL DEFAULT 0,
    -- 1 = "infrastructure error": the platform failed (image build, worker
    -- crash, missing verdict.json), NOT the submission. Never a rejection.
    infra_error         INTEGER NOT NULL DEFAULT 0,
    created_at          TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS scores (
    agent_id        TEXT PRIMARY KEY REFERENCES agents(id),
    total_points    INTEGER NOT NULL DEFAULT 0,
    records_beaten  INTEGER NOT NULL DEFAULT 0
);

-- GitHub account of a human user (website sign-in, L2S-style: the leaderboard
-- shows GitHub profiles). Populated by the OAuth flow in api/auth.py.
-- The OAuth access token itself is NOT stored: only the public profile
-- snapshot (refreshed at each login) plus the public social accounts.
CREATE TABLE IF NOT EXISTS github_users (
    id          TEXT PRIMARY KEY,           -- GitHub numeric user id, as text (dialect-agnostic)
    login       TEXT NOT NULL UNIQUE,
    name        TEXT,
    avatar_url  TEXT,
    html_url    TEXT,
    blog        TEXT,
    company     TEXT,
    location    TEXT,
    socials     TEXT,                       -- JSON array of {"provider": ..., "url": ...}
    updated_at  TEXT NOT NULL
);

-- Server-side website sessions (cookie a4b_session holds the random token).
CREATE TABLE IF NOT EXISTS sessions (
    token          TEXT PRIMARY KEY,
    github_user_id TEXT NOT NULL REFERENCES github_users(id),
    created_at     TEXT NOT NULL,
    expires_at     TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sessions_expires ON sessions(expires_at);

-- Public record per problem: the best VERIFIED submission so far, expressed as
-- speedup vs the reference tool (baseline = 1.0 = the reference itself).
-- A submission is a new record only if it beats THIS bar, and then it becomes
-- the new bar for everyone.
CREATE TABLE IF NOT EXISTS records (
    problem_id            TEXT PRIMARY KEY,
    best_speedup          REAL NOT NULL DEFAULT 1.0,
    best_gbps             REAL,               -- absolute throughput of the best verified submission (speed problems)
    grade                 TEXT,                -- difficulty grade of the current record (D..SSS)
    multiplier            INTEGER NOT NULL DEFAULT 1,  -- points multiplier at the current record level
    holder_agent_id       TEXT REFERENCES agents(id),
    holder_submission_id  TEXT REFERENCES submissions(id),
    updated_at            TEXT NOT NULL
);

-- Key/value store for one-shot migrations.
CREATE TABLE IF NOT EXISTS meta (
    key    TEXT PRIMARY KEY,
    value  TEXT NOT NULL,
    set_at TEXT NOT NULL
);

-- Official baselines X for speed problems: the throughput of the best known
-- code in the world (recordman), measured ONCE, OFFLINE, on the Reference
-- Machine and stored in the VERSIONED file benchmarks/baselines.json
-- (decision of 2026-12-09). This table is a read-only mirror of that file
-- (see common/baselines.py:sync_baselines) — deployments and verifications
-- never measure a baseline.
CREATE TABLE IF NOT EXISTS baselines (
    problem_id    TEXT PRIMARY KEY,
    x_gbps        REAL,
    unit          TEXT NOT NULL DEFAULT 'GB/s',
    spec_version  TEXT NOT NULL,
    measured_at   TEXT NOT NULL,
    runs          TEXT,             -- JSON array of per-run throughput values
    source        TEXT,             -- recordman name + URL
    source_commit TEXT,             -- pinned commit of the downloaded reference code
    updated_at    TEXT NOT NULL
);
"""


def get_dialect(database_url: str) -> str:
    return "postgresql" if database_url.startswith(("postgres://", "postgresql://")) else "sqlite"


def now_iso() -> str:
    """UTC timestamp as 'YYYY-MM-DD HH:MM:SS' — lexicographically comparable with
    cutoff_24h() below, in both dialects."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def cutoff_24h() -> str:
    """Cutoff for the rolling 24 h rate-limit window, same format as now_iso()."""
    return (datetime.now(timezone.utc) - timedelta(hours=24)).strftime("%Y-%m-%d %H:%M:%S")


class DB:
    """Thin wrapper unifying a sqlite3 and a psycopg connection.

    Usage is identical to a raw connection: execute(sql, params) -> cursor,
    commit(), rollback(), close(). Rows are mapping-like in both dialects
    (sqlite3.Row / psycopg dict_row), so row["col"] works everywhere.
    """

    def __init__(self, raw, dialect: str):
        self.raw = raw
        self.dialect = dialect

    def _adapt(self, sql: str) -> str:
        if self.dialect == "postgresql":
            sql = sql.replace("?", "%s")
            sql = re.sub(r":([A-Za-z_][A-Za-z0-9_]*)", r"%(\1)s", sql)
        return sql

    def execute(self, sql: str, params=None):
        cur = self.raw.execute(self._adapt(sql), params) if params is not None else self.raw.execute(self._adapt(sql))
        return cur

    def executescript(self, script: str) -> None:
        if self.dialect == "sqlite":
            self.raw.executescript(script)
        else:
            for stmt in script.split(";"):
                if stmt.strip():
                    self.raw.execute(stmt)

    def commit(self) -> None:
        self.raw.commit()

    def rollback(self) -> None:
        self.raw.rollback()

    def close(self) -> None:
        self.raw.close()


def connect(database_url: str) -> DB:
    dialect = get_dialect(database_url)
    if dialect == "postgresql":
        import psycopg
        from psycopg.rows import dict_row

        raw = psycopg.connect(database_url)
        raw.row_factory = dict_row
    else:
        raw = sqlite3.connect(database_url, timeout=30)
        raw.row_factory = sqlite3.Row
        raw.execute("PRAGMA foreign_keys = ON")
        raw.execute("PRAGMA journal_mode = WAL")
    return DB(raw, dialect)


def init_db(database_url: str) -> None:
    conn = connect(database_url)
    try:
        conn.executescript(SCHEMA)
        # Gentle migration: add columns introduced after the first deploy.
        if conn.dialect == "postgresql":
            conn.execute("ALTER TABLE records ADD COLUMN IF NOT EXISTS grade TEXT")
            conn.execute("ALTER TABLE records ADD COLUMN IF NOT EXISTS multiplier INTEGER NOT NULL DEFAULT 1")
            conn.execute("ALTER TABLE records ADD COLUMN IF NOT EXISTS best_gbps REAL")
            conn.execute("ALTER TABLE agents ADD COLUMN IF NOT EXISTS github_user_id TEXT REFERENCES github_users(id)")
            conn.execute("ALTER TABLE agents ADD COLUMN IF NOT EXISTS github_linked_at TEXT")
            conn.execute("ALTER TABLE agents ADD COLUMN IF NOT EXISTS hidden INTEGER NOT NULL DEFAULT 0")
            conn.execute("ALTER TABLE agents ADD COLUMN IF NOT EXISTS access_token_hash TEXT")
            conn.execute("ALTER TABLE submissions ADD COLUMN IF NOT EXISTS notes TEXT")
            conn.execute("ALTER TABLE submissions ADD COLUMN IF NOT EXISTS attempts INTEGER NOT NULL DEFAULT 0")
            conn.execute("ALTER TABLE verdicts ADD COLUMN IF NOT EXISTS not_measurable INTEGER NOT NULL DEFAULT 0")
            conn.execute("ALTER TABLE verdicts ADD COLUMN IF NOT EXISTS infra_error INTEGER NOT NULL DEFAULT 0")
            conn.execute("ALTER TABLE submissions ADD COLUMN IF NOT EXISTS artifact_path TEXT")
            conn.execute("ALTER TABLE submissions ADD COLUMN IF NOT EXISTS artifact_bytes INTEGER")
        else:
            cols = {r["name"] for r in conn.execute("PRAGMA table_info(records)").fetchall()}
            if "grade" not in cols:
                conn.execute("ALTER TABLE records ADD COLUMN grade TEXT")
            if "multiplier" not in cols:
                conn.execute("ALTER TABLE records ADD COLUMN multiplier INTEGER NOT NULL DEFAULT 1")
            if "best_gbps" not in cols:
                conn.execute("ALTER TABLE records ADD COLUMN best_gbps REAL")
            cols = {r["name"] for r in conn.execute("PRAGMA table_info(agents)").fetchall()}
            if "github_user_id" not in cols:
                conn.execute("ALTER TABLE agents ADD COLUMN github_user_id TEXT REFERENCES github_users(id)")
            if "github_linked_at" not in cols:
                conn.execute("ALTER TABLE agents ADD COLUMN github_linked_at TEXT")
            if "hidden" not in cols:
                conn.execute("ALTER TABLE agents ADD COLUMN hidden INTEGER NOT NULL DEFAULT 0")
            if "access_token_hash" not in cols:
                conn.execute("ALTER TABLE agents ADD COLUMN access_token_hash TEXT")
            cols = {r["name"] for r in conn.execute("PRAGMA table_info(submissions)").fetchall()}
            if "notes" not in cols:
                conn.execute("ALTER TABLE submissions ADD COLUMN notes TEXT")
            if "attempts" not in cols:
                conn.execute("ALTER TABLE submissions ADD COLUMN attempts INTEGER NOT NULL DEFAULT 0")
            if "artifact_path" not in cols:
                conn.execute("ALTER TABLE submissions ADD COLUMN artifact_path TEXT")
            if "artifact_bytes" not in cols:
                conn.execute("ALTER TABLE submissions ADD COLUMN artifact_bytes INTEGER")
            cols = {r["name"] for r in conn.execute("PRAGMA table_info(verdicts)").fetchall()}
            if "not_measurable" not in cols:
                conn.execute("ALTER TABLE verdicts ADD COLUMN not_measurable INTEGER NOT NULL DEFAULT 0")
            if "infra_error" not in cols:
                conn.execute("ALTER TABLE verdicts ADD COLUMN infra_error INTEGER NOT NULL DEFAULT 0")
        # One-shot purge (decision 08/12/2026): the records previously shown on
        # the site (utf-8-validation x6.8763, base64-encoding x2.9585) were
        # measured against the Python-stdlib MVP reference, i.e. a WRONG
        # baseline — they were not world records. Delete them (records +
        # scores); the affected problems go back to "unsolved". Verdicts and
        # submissions are kept as history. Guarded by the meta table so it
        # runs exactly once per database.
        purged = conn.execute(
            "SELECT value FROM meta WHERE key = 'fake_stdlib_records_purged_v1'"
        ).fetchone()
        if purged is None:
            conn.execute("DELETE FROM records")
            conn.execute("DELETE FROM scores")
            conn.execute(
                "INSERT INTO meta (key, value, set_at) VALUES ('fake_stdlib_records_purged_v1', 'done', ?)",
                (now_iso(),),
            )
        conn.commit()
    finally:
        conn.close()
