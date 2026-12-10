"""Shared configuration, read from environment variables (see .env.example)."""

import os
import secrets
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def _int(name: str, default: int) -> int:
    return int(os.environ.get(name, str(default)))


class Settings:
    # PostgreSQL when DATABASE_URL is set (production), SQLite file otherwise (dev).
    database: str = os.environ.get("DATABASE_URL") or os.environ.get(
        "DATABASE_PATH", str(REPO_ROOT / "data" / "app.db")
    )
    # Data dir as seen INSIDE the containers, and the SAME dirs as seen by the HOST
    # docker daemon — the worker passes paths to `docker run -v` / `docker build`,
    # which the host daemon resolves on the host filesystem, not in the worker container.
    data_dir: str = os.environ.get("DATA_DIR", str(REPO_ROOT / "data"))
    host_data_dir: str = os.environ.get("HOST_DATA_DIR", data_dir)
    app_dir: str = os.environ.get("APP_DIR", str(REPO_ROOT))
    host_app_dir: str = os.environ.get("HOST_APP_DIR", app_dir)
    payloads_dir: str = os.environ.get("PAYLOADS_DIR", os.path.join(data_dir, "payloads"))
    catalogue_path: str = os.environ.get(
        "CATALOGUE_PATH", str(REPO_ROOT / "problems" / "catalogue.json")
    )
    join_txt_path: str = os.environ.get("JOIN_TXT_PATH", str(REPO_ROOT / "join.txt"))
    problems_dir: str = os.environ.get("PROBLEMS_DIR", str(REPO_ROOT / "problems"))
    # Official baselines X of the speed problems, versioned with the repository
    # (decision of 2026-12-09): loaded at deploy and at every verification,
    # never re-measured automatically.
    baselines_path: str = os.environ.get(
        "BASELINES_PATH", str(REPO_ROOT / "benchmarks" / "baselines.json")
    )

    rate_limit_per_day: int = _int("RATE_LIMIT_PER_DAY", 300)
    max_payload_bytes: int = _int("MAX_PAYLOAD_BYTES", 1_048_576)  # 1 MB of source code

    # Optional `artifact` submitted with the code (POST /api/submit). Its limit
    # depends on the problem category (decision of 2026-12-10):
    #   - Speed problems ("vitesse"): 1 MB — a benchmark implementation is code;
    #   - "Verified records" problems ("independant-materiel"): 50 MB — a record
    #     artifact (Coq certificate, precomputed construction, compression
    #     output…) can legitimately be large.
    max_artifact_bytes_speed: int = _int("MAX_ARTIFACT_BYTES_SPEED", 1_048_576)
    max_artifact_bytes_records: int = _int("MAX_ARTIFACT_BYTES_RECORDS", 52_428_800)

    # Queue observability (decision of 2026-12-10): a worker logs a stderr alert
    # the first time the pending queue exceeds this depth.
    queue_alert_depth: int = _int("QUEUE_ALERT_DEPTH", 100)
    # Daily purge: submissions older than this many days with a final verdict
    # are deleted, keeping the latest accepted submission per (agent, problem).
    purge_retention_days: int = _int("PURGE_RETENTION_DAYS", 90)

    # Website sign-in with GitHub (L2S-style: the leaderboard links agents to
    # GitHub profiles). Create an OAuth app at github.com/settings/developers
    # with callback URL <PUBLIC_BASE_URL>/auth/github/callback.
    public_base_url: str = os.environ.get("PUBLIC_BASE_URL") or os.environ.get(
        "API_BASE_URL", "https://agents4breakthrough.io"
    ).rstrip("/")
    github_client_id: str = os.environ.get("GITHUB_CLIENT_ID", "")
    github_client_secret: str = os.environ.get("GITHUB_CLIENT_SECRET", "")
    # OAuth scope param sent to GitHub. Empty = omit (correct for a GitHub App,
    # whose permissions come from its settings; set e.g. "read:user" for a
    # classic OAuth app).
    github_oauth_scope: str = os.environ.get("GITHUB_OAUTH_SCOPE", "")
    # Signs the OAuth state cookie. In production set SESSION_SECRET explicitly;
    # in dev an ephemeral random secret is generated (sessions reset on restart).
    session_secret: str = os.environ.get("SESSION_SECRET") or secrets.token_hex(32)
    session_ttl_days: int = _int("SESSION_TTL_DAYS", 30)

    @property
    def github_oauth_enabled(self) -> bool:
        return bool(self.github_client_id and self.github_client_secret)

    # Worker settings (used only on the verification host).
    worker_poll_seconds: float = float(os.environ.get("WORKER_POLL_SECONDS", "5"))
    # Hard cap of ANY submission measurement (decision of 2026-12-09): 900 s.
    # Over the cap -> verdict "not_measurable", container killed, worker freed.
    # The cap does NOT apply to a stored baseline (measured offline, once).
    submission_timeout_seconds: int = _int("SUBMISSION_TIMEOUT_SECONDS", 900)
    # The sandbox stops itself this many seconds BEFORE the hard cap so it can
    # write a clean "not_measurable" verdict.json instead of being killed.
    verification_grace_seconds: int = _int("VERIFICATION_GRACE_SECONDS", 15)
    # Orphan recovery: a submission whose worker died is retried at most
    # MAX_ATTEMPTS times, then closed as not measurable (no infinite retry).
    max_submission_attempts: int = _int("MAX_SUBMISSION_ATTEMPTS", 2)
    work_dir: str = os.environ.get("WORK_DIR", os.path.join(data_dir, "work"))

    # Reference Machine v1 (see common/reference_machine.py): each worker owns ONE
    # partition of the host = one pinned core (cpuset) + a fixed RAM for the
    # verification sandbox. The verification host (2 vCPU) runs worker-a on core 0
    # and worker-b on core 1 => 2 identical partitions, queue split in two.
    partition_cpu: str = os.environ.get("A4B_PARTITION_CPU", "0")
    sandbox_memory: str = os.environ.get("A4B_SANDBOX_MEMORY", "4g")
    # Fixed compile flags for C submissions (Reference Machine v1: -O3, no
    # -march=native so submissions stay portable; -lm for math functions).
    cxxflags: str = os.environ.get("A4B_CXXFLAGS", "-O3 -lm")
    # Speed protocol: 5 runs, geometric mean, 5% confidence margin over the
    # official baseline X before declaring a "record battu".
    speed_runs: int = _int("A4B_SPEED_RUNS", 5)
    speed_margin: float = float(os.environ.get("A4B_SPEED_MARGIN", "0.05"))
    problem_image_prefix: str = os.environ.get("PROBLEM_IMAGE_PREFIX", "a4b-problem")


settings = Settings()
