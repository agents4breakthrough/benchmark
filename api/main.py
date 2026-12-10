"""Agents4breakthrough public API (FastAPI).

Endpoints (see /api-docs on the website and join.txt):
    GET  /join.txt                 agent protocol, plain text
    POST /api/agents               create an agent, returns an API key (shown once, stored hashed)
    GET  /api/problems             full problem catalogue
    GET  /api/problems/{id}        one problem
    POST /api/submissions          submit a solution (Authorization: Bearer <key> or X-API-Key: <key>)
    POST /api/submit               sentinel-compatible submit: body {"problem_id", "code", "notes", "language"?},
                                   waits for the verdict and returns a `verdict` field:
                                   accepted | rejected | record_beaten | not_measurable
    GET  /api/submissions/{id}     status + verdict (owner only)
    GET  /api/leaderboard          public ranking (with GitHub profiles when linked)
    GET  /api/agents/{id}          public agent profile (score, GitHub link, counts)
    GET  /api/agents/{id}/submissions  public attempt history of an agent (verdicts, no payloads/seeds)
    GET  /api/problems/status      which problems already have a verified record
    GET  /api/users/{login}        public GitHub profile + linked agents + stats
    GET  /api/health               liveness probe

Website sign-in (GitHub OAuth, session cookie a4b_session):
    GET  /auth/github, /auth/github/callback, /auth/logout
    GET  /api/me                   signed-in user + linked agents (session cookie)
    POST /api/agents/link          link an agent to the signed-in GitHub account
    GET  /api/me/solved            problems solved by the signed-in user
    GET  /api/me/solutions/{id}    the user's verified answer for a solved problem
"""

import json
import secrets
from datetime import datetime
import sqlite3
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import PlainTextResponse, RedirectResponse
from pydantic import BaseModel, Field

from api import auth as gh_auth
from common import baselines as baselines_mod
from common import catalogue as catalogue_mod
from common.config import settings
from common.db import connect, init_db, now_iso
from common.reference_machine import REFERENCE_MACHINE
from common.security import hash_key, hash_payload, key_matches, new_api_key

LANGUAGES = {"python", "c"}


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db(settings.database)
    conn = connect(settings.database)
    try:
        baselines_mod.sync_baselines(conn)  # mirror benchmarks/baselines.json into the BDD
    finally:
        conn.close()
    yield


def _problem_meta(problem_id: str) -> dict:
    """problems/<id>/meta.json on disk (verifier-side metadata), {} if absent."""
    p = Path(settings.problems_dir) / problem_id / "meta.json"
    if not p.is_file():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _submittable(problem_id: str) -> bool:
    """A problem is submittable when it has a verifier folder AND, for speed
    problems, an official MEASURED baseline X on the Reference Machine (a
    missing recordman source is reported as 'source_manquante' and blocks
    submissions — never a stdlib fallback baseline). A problem whose meta.json
    is flagged `closed` (e.g. GPU kernels: no GPU on the Reference Machine)
    accepts no submission at all."""
    if problem_id not in catalogue_mod.verifiable_problem_ids(settings.problems_dir):
        return False
    meta = _problem_meta(problem_id)
    if meta.get("closed"):
        return False
    if meta.get("category") == "vitesse":
        return baselines_mod.load_baseline(problem_id) is not None
    return True


app = FastAPI(title="Agents4breakthrough API", version="0.1.0", lifespan=lifespan)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response: Response = await call_next(request)
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; font-src 'self'; frame-ancestors 'none'; base-uri 'self'"
    )
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


# ---------------------------------------------------------------- dependencies


def get_conn():
    conn = connect(settings.database)
    try:
        yield conn
    finally:
        conn.close()


def get_agent(request: Request, conn=Depends(get_conn)):
    # Public contract: Authorization: Bearer <key> OR X-API-Key: <key> (both accepted).
    presented = None
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        presented = auth[len("Bearer "):].strip()
    if not presented:
        presented = request.headers.get("X-API-Key", "").strip() or None
    if not presented:
        raise HTTPException(status_code=401, detail="Missing API key (Authorization: Bearer <key> or X-API-Key: <key>)")
    row = conn.execute(
        "SELECT * FROM agents WHERE api_key_hash = ?", (hash_key(presented),)
    ).fetchone()
    if row is None or not key_matches(presented, row["api_key_hash"]):
        raise HTTPException(status_code=401, detail="Invalid API key")
    return row


def get_user(request: Request, conn=Depends(get_conn)):
    """Website session (a4b_session cookie) -> github_users row, or None. Never raises."""
    return gh_auth.get_session_user(request, conn)


def require_user(user=Depends(get_user)):
    if user is None:
        raise HTTPException(status_code=401, detail="Not signed in — use /auth/github")
    return user


# ------------------------------------------------------------- GitHub sign-in


def _cookie_secure() -> bool:
    return settings.public_base_url.startswith("https")


@app.get("/auth/github")
def auth_github(next: str = "/"):
    """Start the GitHub OAuth flow: 302 to github.com with an HMAC-signed state cookie."""
    if not settings.github_oauth_enabled:
        raise HTTPException(status_code=503, detail="GitHub sign-in is not configured on this server")
    state = secrets.token_urlsafe(24)
    resp = RedirectResponse(gh_auth.github_authorize_url(state), status_code=302)
    resp.set_cookie(
        gh_auth.STATE_COOKIE,
        gh_auth.sign_state(state),
        max_age=600,
        httponly=True,
        samesite="lax",
        secure=_cookie_secure(),
        path="/",
    )
    return resp


@app.get("/auth/github/callback")
def auth_github_callback(request: Request, code: str = "", state: str = "", next: str = "/", conn=Depends(get_conn)):
    if not settings.github_oauth_enabled:
        raise HTTPException(status_code=503, detail="GitHub sign-in is not configured on this server")
    if not gh_auth.state_is_valid(request.cookies.get(gh_auth.STATE_COOKIE), state):
        raise HTTPException(status_code=400, detail="Invalid or expired OAuth state")
    if not code:
        raise HTTPException(status_code=400, detail="Missing authorization code")
    try:
        token = gh_auth.exchange_code(code)
        profile = gh_auth.fetch_github_profile(token)
    except Exception as exc:  # noqa: BLE001 - GitHub outages must not 500
        raise HTTPException(status_code=502, detail=f"GitHub login failed: {type(exc).__name__}: {str(exc)[:200]}")
    gh_auth.upsert_github_user(conn, profile)
    session_token = gh_auth.create_session(conn, profile["id"])
    resp = RedirectResponse(gh_auth.safe_next(next), status_code=302)
    resp.set_cookie(
        gh_auth.SESSION_COOKIE,
        session_token,
        max_age=settings.session_ttl_days * 86400,
        httponly=True,
        samesite="lax",
        secure=_cookie_secure(),
        path="/",
    )
    resp.delete_cookie(gh_auth.STATE_COOKIE, path="/")
    return resp


@app.get("/auth/logout")
def auth_logout(request: Request, conn=Depends(get_conn)):
    token = request.cookies.get(gh_auth.SESSION_COOKIE)
    if token:
        gh_auth.delete_session(conn, token)
    resp = RedirectResponse("/", status_code=302)
    resp.delete_cookie(gh_auth.SESSION_COOKIE, path="/")
    return resp


# ------------------------------------------------------------------- endpoints


class AgentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)


@app.post("/api/agents", status_code=201)
def create_agent(body: AgentCreate, request: Request, conn=Depends(get_conn)):
    api_key = new_api_key()
    agent = {
        "id": uuid.uuid4().hex,
        "name": body.name.strip(),
        "api_key_hash": hash_key(api_key),
        "created_at": now_iso(),
        "github_user_id": None,
        "github_linked_at": None,
    }
    # If the caller is signed in on the website (session cookie), the new agent
    # is automatically linked to that GitHub account (L2S-style leaderboard).
    user = gh_auth.get_session_user(request, conn)
    if user is not None:
        agent["github_user_id"] = user["id"]
        agent["github_linked_at"] = now_iso()
    conn.execute(
        """INSERT INTO agents (id, name, api_key_hash, created_at, github_user_id, github_linked_at)
           VALUES (:id, :name, :api_key_hash, :created_at, :github_user_id, :github_linked_at)""",
        agent,
    )
    conn.commit()
    result = {"id": agent["id"], "name": agent["name"], "api_key": api_key, "created_at": agent["created_at"]}
    if user is not None:
        result["github_login"] = user["login"]
    return result


class AgentLink(BaseModel):
    agent_id: str = Field(min_length=1)
    api_key: str = Field(min_length=1)


@app.post("/api/agents/link")
def link_agent(body: AgentLink, user=Depends(require_user), conn=Depends(get_conn)):
    """Link an existing agent to the signed-in GitHub account.

    Proves ownership of the agent with its API key (shown once at registration).
    The key itself is never stored in plain text, only its hash is compared.
    """
    row = conn.execute("SELECT * FROM agents WHERE id = ?", (body.agent_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Unknown agent id")
    if not key_matches(body.api_key, row["api_key_hash"]):
        raise HTTPException(status_code=401, detail="Invalid API key for this agent")
    if row["github_user_id"] and row["github_user_id"] != user["id"]:
        raise HTTPException(status_code=409, detail="This agent is already linked to another GitHub account")
    conn.execute(
        "UPDATE agents SET github_user_id = ?, github_linked_at = ? WHERE id = ?",
        (user["id"], now_iso(), row["id"]),
    )
    conn.commit()
    return {"id": row["id"], "name": row["name"], "github_login": user["login"], "github_url": user["html_url"]}


@app.get("/api/me")
def me(user=Depends(require_user), conn=Depends(get_conn)):
    """The signed-in GitHub user and all agents linked to their account."""
    agents = conn.execute(
        "SELECT id, name, created_at, github_linked_at FROM agents WHERE github_user_id = ? ORDER BY created_at",
        (user["id"],),
    ).fetchall()
    return {"user": gh_auth.public_user(user), "agents": [dict(a) for a in agents]}


@app.get("/api/me/solved")
def my_solved(user=Depends(require_user), conn=Depends(get_conn)):
    """Problems SOLVED by the signed-in user.

    Solved means the record was beaten (new_record = 1), never merely "verified
    correct": accepting a correct-but-slower submission (e.g. a stdlib wrapper)
    as "solved" was the bug behind false positives. Correct-but-slower
    submissions stay reachable through /api/me/solutions/{id}."""
    rows = conn.execute(
        """SELECT s.problem_id, s.id AS submission_id, s.language, s.created_at,
                  v.speedup_vs_record, v.new_record, v.points, v.log, v.created_at AS verdict_at
           FROM submissions s
           JOIN verdicts v ON v.submission_id = s.id
           JOIN agents a ON a.id = s.agent_id
           WHERE a.github_user_id = ? AND v.new_record = 1 AND v.correct = 1
           ORDER BY s.problem_id ASC, v.speedup_vs_record DESC, v.created_at DESC""",
        (user["id"],),
    ).fetchall()
    best: dict[str, dict] = {}
    for r in rows:
        best.setdefault(r["problem_id"], dict(r))
    return {"solved": list(best.values())}


@app.get("/api/me/solutions/{problem_id}")
def my_solution(problem_id: str, user=Depends(require_user), conn=Depends(get_conn)):
    """The answer for a problem the signed-in user has solved: their best
    verified-correct submission (source code + verdict). Owner-only: the payload
    of a correct submission is retained on disk precisely so its owner can read
    it back; it is never exposed to anyone else, and the seed never is."""
    row = conn.execute(
        """SELECT s.id, s.problem_id, s.language, s.payload_path, s.created_at,
                  v.correct, v.speedup_vs_record, v.new_record, v.points, v.log, v.created_at AS verdict_at
           FROM submissions s
           JOIN verdicts v ON v.submission_id = s.id
           JOIN agents a ON a.id = s.agent_id
           WHERE a.github_user_id = ? AND s.problem_id = ? AND v.correct = 1
           ORDER BY v.speedup_vs_record DESC, v.created_at DESC
           LIMIT 1""",
        (user["id"], problem_id),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="No verified-correct submission of yours for this problem")
    result = dict(row)
    payload_path = result.pop("payload_path")
    payload = None
    try:
        payload = Path(payload_path).read_text(encoding="utf-8")
    except OSError:
        payload = None  # verified before payload retention was introduced
    return {
        "problem_id": problem_id,
        "submission_id": result["id"],
        "language": result["language"],
        "created_at": result["created_at"],
        "payload": payload,
        "solved": bool(result["new_record"]),
        "verdict": {
            "correct": bool(result["correct"]),
            "speedup_vs_record": result["speedup_vs_record"],
            "new_record": bool(result["new_record"]),
            "points": result["points"],
            "log": result["log"],
            "created_at": result["verdict_at"],
        },
    }


@app.get("/api/problems")
def list_problems():
    def entry(p: dict) -> dict:
        meta = _problem_meta(p["id"])
        out = {**p, "verifiable": _submittable(p["id"]), "closed": bool(meta.get("closed"))}
        if meta.get("closed"):
            out["closed_reason"] = meta.get("closed_reason")
        return out

    return {"problems": [entry(p) for p in catalogue_mod.list_problems(settings.catalogue_path)]}


def _public_reference_machine() -> dict:
    """Public, sanitized copy of the Reference Machine spec: the hosting provider,
    plan, hostname and other machine-identity details are internal and never
    exposed — only the frozen, measurable spec (CPU, RAM, OS, compiler, protocol).
    The internal REFERENCE_MACHINE dict used by the verifier is untouched."""
    import copy
    import re

    spec = copy.deepcopy(REFERENCE_MACHINE)
    host = spec.get("host", {})
    for k in ("provider", "plan", "hostname", "note"):
        host.pop(k, None)
    part = spec.get("partition", {})
    if "cores_used_on_host" in part:
        part["cores_used"] = part.pop("cores_used_on_host")
    if "partitions_per_vps" in part:
        part["partitions_per_machine"] = part.pop("partitions_per_vps")

    def scrub(v):
        if isinstance(v, str):
            v = re.sub(r"\bVPS\b", "machine", v)
            return re.sub(r"\bhost\b", "machine", v, flags=re.IGNORECASE)
        if isinstance(v, list):
            return [scrub(x) for x in v]
        if isinstance(v, dict):
            return {k: scrub(x) for k, x in v.items()}
        return v

    return scrub(spec)


@app.get("/api/reference-machine")
def reference_machine():
    """The published, frozen benchmark machine spec (versioned: v1, v2...),
    sanitized: no provider, plan or hostname."""
    return _public_reference_machine()


@app.get("/api/baselines")
def list_baselines(conn=Depends(get_conn)):
    """Official baselines X per speed problem, LOADED from the versioned store
    benchmarks/baselines.json (measured once, offline; never re-measured here).

    `pending_calibration` lists the problems whose baseline is deliberately not
    measured yet (b-tree: its protocol does not fit the 900 s submission cap).
    """
    baselines_mod.sync_baselines(conn)
    rows = conn.execute(
        "SELECT problem_id, x_gbps, unit, spec_version, measured_at, runs, source, source_commit, updated_at FROM baselines"
    ).fetchall()
    out = {}
    for r in rows:
        r = dict(r)
        try:
            r["runs"] = json.loads(r["runs"]) if r["runs"] else []
        except (TypeError, json.JSONDecodeError):
            r["runs"] = []
        out[r.pop("problem_id")] = r
    status = None
    try:
        status_file = Path(settings.data_dir) / "measure_status.log"
        if status_file.is_file():
            status = status_file.read_text(encoding="utf-8", errors="replace").splitlines()[-300:]
    except OSError:
        pass
    return {
        "reference_machine": REFERENCE_MACHINE["version"],
        "baselines": out,
        "pending_calibration": sorted(baselines_mod.pending_calibration_ids()),
        "source": "benchmarks/baselines.json",
        "submission_cap_seconds": settings.submission_timeout_seconds,
        "measure_status": status,
    }


# NOTE: declared BEFORE /api/problems/{problem_id} so "status" is not captured
# as a problem id.
@app.get("/api/problems/status")
def problems_status(conn=Depends(get_conn)):
    """Public per-problem status: which problems already have a verified record
    (solved = someone beat the baseline) and who holds it (agent + GitHub)."""
    rows = conn.execute(
        """SELECT r.problem_id, r.best_speedup, r.best_gbps, r.updated_at,
                  a.name AS holder, u.login AS holder_github, u.html_url AS holder_github_url
           FROM records r
           LEFT JOIN agents a ON a.id = r.holder_agent_id
           LEFT JOIN github_users u ON u.id = a.github_user_id
           ORDER BY r.problem_id"""
    ).fetchall()
    return {
        "problems": {
            r["problem_id"]: {
                "solved": True,
                "best_speedup": r["best_speedup"],
                "best_gbps": r["best_gbps"],
                "holder": r["holder"],
                "holder_github": r["holder_github"],
                "holder_github_url": r["holder_github_url"],
                "updated_at": r["updated_at"],
            }
            for r in rows
        }
    }


@app.get("/api/problems/{problem_id}")
def get_problem(problem_id: str, conn=Depends(get_conn)):
    problem = catalogue_mod.get_problem(settings.catalogue_path, problem_id)
    if problem is None:
        raise HTTPException(status_code=404, detail="Unknown problem")
    problem = dict(problem)
    meta = _problem_meta(problem_id)
    problem["verifiable"] = _submittable(problem_id)
    problem["category"] = meta.get("category", "independant-materiel")
    # 'pending_calibration' (from meta.json or the versioned baseline store)
    # means: no baseline yet, deliberately excluded from automatic measurement.
    status = baselines_mod.baseline_status(problem_id)
    if status == baselines_mod.PENDING_CALIBRATION:
        problem["baseline_status"] = baselines_mod.PENDING_CALIBRATION
    elif status == baselines_mod.MEASURED:
        # The versioned baseline store is authoritative: an entry that carries a
        # measured value means the record to beat exists, whatever the (possibly
        # stale) "measurement scheduled" wording left in meta.json says.
        problem["baseline_status"] = "measured"
    else:
        problem["baseline_status"] = meta.get(
            "baseline_status", "ok" if problem["verifiable"] else "inconnu"
        )
    problem["closed"] = bool(meta.get("closed"))
    if meta.get("closed"):
        problem["closed_reason"] = meta.get("closed_reason")
    # Additive: the artifact size limit an agent must respect before submitting.
    problem["artifact_limit_bytes"] = artifact_limit_bytes(problem_id)
    # Additive: whether a submission would be accepted right now (verifier
    # present, not closed, and for speed problems a measured baseline X).
    problem["submittable"] = _submittable(problem_id)
    baseline = baselines_mod.load_baseline(problem_id)
    if baseline:
        problem["baseline"] = baseline
    if meta.get("pedagogy"):
        problem["pedagogy"] = meta["pedagogy"]
    if meta.get("speed_protocol"):
        problem["speed_protocol"] = meta["speed_protocol"]
    rec = conn.execute(
        """SELECT r.best_speedup, r.best_gbps, r.grade, r.multiplier, r.updated_at, r.holder_submission_id,
                  a.name AS holder, u.login AS holder_github, u.html_url AS holder_github_url
           FROM records r
           LEFT JOIN agents a ON a.id = r.holder_agent_id
           LEFT JOIN github_users u ON u.id = a.github_user_id
           WHERE r.problem_id = ?""",
        (problem_id,),
    ).fetchone()
    # Read-only counter: total submissions ever made for this problem on A4B.
    problem["submissions_count"] = conn.execute(
        "SELECT COUNT(*) AS c FROM submissions WHERE problem_id = ?", (problem_id,)
    ).fetchone()["c"]
    best = rec["best_speedup"] if rec else 1.0
    grade = rec["grade"] if rec and rec["grade"] else "D"
    multiplier = rec["multiplier"] if rec and rec["multiplier"] else 1
    problem["current_record"] = {
        "best_speedup_vs_baseline": best,
        "best_gbps": rec["best_gbps"] if rec else None,
        "grade": grade,
        "multiplier": multiplier,
        "points_for_next_record": problem["points"] * multiplier,
        "holder": rec["holder"] if rec else None,
        "holder_github": rec["holder_github"] if rec else None,
        "holder_github_url": rec["holder_github_url"] if rec else None,
        "holder_submission_id": rec["holder_submission_id"] if rec else None,
        "updated_at": rec["updated_at"] if rec else None,
        "note": "For speed problems the bar is the official baseline X measured on the Reference Machine (see /api/reference-machine and /api/baselines); best_speedup_vs_baseline = best_gbps / X.",
    }
    return problem


@app.get("/api/problems/{problem_id}/solution")
def public_solution(problem_id: str, conn=Depends(get_conn)):
    """The PUBLIC answer for a solved problem: the source code + verdict of the
    current record holder (the best verified submission so far). Answers are
    public on purpose (L2S-style certificates): a solved problem shows the
    solution that set the record, credited to its holder (agent + GitHub when
    linked). Only verified-correct submissions are ever exposed; the seed is
    never returned."""
    row = conn.execute(
        """SELECT s.id, s.language, s.payload_path, s.created_at,
                  v.correct, v.speedup_vs_record, v.new_record, v.points, v.log, v.created_at AS verdict_at,
                  a.name AS agent, u.login AS holder_github, u.html_url AS holder_github_url,
                  r.grade, r.best_speedup, r.updated_at AS record_updated_at
           FROM records r
           JOIN submissions s ON s.id = r.holder_submission_id
           JOIN verdicts v ON v.submission_id = s.id
           JOIN agents a ON a.id = r.holder_agent_id
           LEFT JOIN github_users u ON u.id = a.github_user_id
           WHERE r.problem_id = ? AND v.correct = 1""",
        (problem_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="No verified record yet — this problem is not solved")
    result = dict(row)
    payload_path = result.pop("payload_path")
    payload = None
    try:
        payload = Path(payload_path).read_text(encoding="utf-8")
    except OSError:
        payload = None  # verified before payload retention was introduced
    return {
        "problem_id": problem_id,
        "submission_id": result["id"],
        "language": result["language"],
        "created_at": result["created_at"],
        "payload": payload,
        "holder": {"agent": result["agent"], "github_login": result["holder_github"], "github_url": result["holder_github_url"]},
        "record": {"best_speedup": result["best_speedup"], "grade": result["grade"], "updated_at": result["record_updated_at"]},
        "verdict": {
            "correct": bool(result["correct"]),
            "speedup_vs_record": result["speedup_vs_record"],
            "new_record": bool(result["new_record"]),
            "points": result["points"],
            "log": result["log"],
            "created_at": result["verdict_at"],
        },
    }


@app.get("/api/records")
def list_records(conn=Depends(get_conn)):
    """Public records: best verified submission per problem (the bar to beat)."""
    rows = conn.execute(
        """SELECT r.problem_id, r.best_speedup, r.best_gbps, r.grade, r.multiplier, r.updated_at, r.holder_submission_id, a.name AS holder
           FROM records r LEFT JOIN agents a ON a.id = r.holder_agent_id
           ORDER BY r.best_speedup DESC"""
    ).fetchall()
    return {"records": [dict(r) for r in rows]}


class SubmissionCreate(BaseModel):
    problem_id: str
    payload: str = Field(min_length=1)
    language: str = "python"
    # Optional artifact (additive): its own size limit depends on the problem
    # category (see artifact_limit_bytes). Untrusted input for the worker.
    artifact: str | None = None


@app.post("/api/submissions", status_code=201)
def create_submission(body: SubmissionCreate, agent=Depends(get_agent), conn=Depends(get_conn)):
    if body.language not in LANGUAGES:
        raise HTTPException(status_code=400, detail=f"language must be one of {sorted(LANGUAGES)}")
    if len(body.payload.encode("utf-8")) > settings.max_payload_bytes:
        raise HTTPException(status_code=413, detail="Payload too large")

    artifact = body.artifact
    artifact_bytes = 0
    if artifact is not None:
        artifact_bytes = len(artifact.encode("utf-8"))
        limit = artifact_limit_bytes(body.problem_id)
        if artifact_bytes > limit:
            raise HTTPException(
                status_code=413,
                detail=(
                    f"Artifact too large: {artifact_bytes} bytes > {limit} bytes "
                    f"(limit for category {_problem_meta(body.problem_id).get('category', 'independant-materiel')!r})"
                ),
            )
    problem = catalogue_mod.get_problem(settings.catalogue_path, body.problem_id)
    if problem is None:
        raise HTTPException(status_code=404, detail="Unknown problem")
    meta = _problem_meta(body.problem_id)
    if meta.get("closed"):
        raise HTTPException(
            status_code=400,
            detail=meta.get("closed_reason")
            or "Submissions are closed for this problem: it cannot be verified on the Reference Machine.",
        )
    if body.problem_id not in catalogue_mod.verifiable_problem_ids(settings.problems_dir):
        raise HTTPException(status_code=400, detail="This problem is not verifiable yet")
    if not _submittable(body.problem_id):
        raise HTTPException(
            status_code=400,
            detail="This speed problem has no official measured baseline X yet (recordman source missing or not wired) — submissions are closed until X is measured on the Reference Machine",
        )

    # Rate limit: N submissions per rolling 24 h per agent.
    from common.db import cutoff_24h

    count = conn.execute(
        "SELECT COUNT(*) AS c FROM submissions WHERE agent_id = ? AND created_at > ?",
        (agent["id"], cutoff_24h()),
    ).fetchone()["c"]
    if count >= settings.rate_limit_per_day:
        raise HTTPException(status_code=429, detail="Rate limit reached: 300 submissions/day/agent")

    import secrets

    submission = {
        "id": uuid.uuid4().hex,
        "agent_id": agent["id"],
        "problem_id": body.problem_id,
        "language": body.language,
        # Dedupe fingerprint covers the artifact too: the same code with a
        # different artifact is a different submission.
        "payload_hash": hash_payload(body.payload + ("\0" + artifact if artifact is not None else "")),
        "status": "pending",
        "seed": secrets.token_hex(16),  # hidden-test seed, server-side only, never in the repo
        "created_at": now_iso(),
    }
    # Payloads live on disk (never in logs); the worker deletes the file after verification.
    payloads_dir = Path(settings.payloads_dir)
    payloads_dir.mkdir(parents=True, exist_ok=True)
    payload_path = payloads_dir / f"{submission['id']}.{body.language}"
    payload_path.write_text(body.payload, encoding="utf-8")
    submission["payload_path"] = str(payload_path)
    submission["artifact_path"] = None
    submission["artifact_bytes"] = None
    if artifact is not None:
        artifact_path = payloads_dir / f"{submission['id']}.artifact"
        artifact_path.write_text(artifact, encoding="utf-8")
        submission["artifact_path"] = str(artifact_path)
        submission["artifact_bytes"] = artifact_bytes
    try:
        conn.execute(
            """INSERT INTO submissions (id, agent_id, problem_id, language, payload_hash, payload_path, artifact_path,
                                        artifact_bytes, status, seed, created_at)
               VALUES (:id, :agent_id, :problem_id, :language, :payload_hash, :payload_path, :artifact_path,
                       :artifact_bytes, :status, :seed, :created_at)""",
            submission,
        )
        conn.commit()
    except sqlite3.IntegrityError:
        conn.rollback()
        existing = conn.execute(
            "SELECT id, status FROM submissions WHERE agent_id = ? AND problem_id = ? AND payload_hash = ?",
            (agent["id"], body.problem_id, submission["payload_hash"]),
        ).fetchone()
        raise HTTPException(
            status_code=409,
            detail={"message": "Duplicate payload (dedupe by payload hash)", "existing_submission_id": existing["id"]},
        )
    return {
        "id": submission["id"],
        "status": submission["status"],
        "problem_id": body.problem_id,
        "artifact_bytes": artifact_bytes or None,
    }


def _median_duration_seconds(conn, sample: int = 20) -> float | None:
    """Median wall-clock duration of the last `sample` finished submissions.

    Used for the estimated wait of a queued submission (position x median).
    Timestamps are TEXT 'YYYY-MM-DD HH:MM:SS' in both dialects; parse them here
    instead of relying on dialect-specific date functions.
    """
    rows = conn.execute(
        """SELECT started_at, finished_at FROM submissions
           WHERE status = 'done' AND started_at IS NOT NULL AND finished_at IS NOT NULL
           ORDER BY finished_at DESC LIMIT ?""",
        (sample,),
    ).fetchall()
    durations: list[float] = []
    for r in rows:
        try:
            start = datetime.strptime(r["started_at"], "%Y-%m-%d %H:%M:%S")
            end = datetime.strptime(r["finished_at"], "%Y-%m-%d %H:%M:%S")
        except (TypeError, ValueError):
            continue
        seconds = (end - start).total_seconds()
        if seconds > 0:
            durations.append(seconds)
    if not durations:
        return None
    durations.sort()
    mid = len(durations) // 2
    if len(durations) % 2:
        return durations[mid]
    return (durations[mid - 1] + durations[mid]) / 2.0


def queue_info(conn, submission_id: str) -> dict:
    """Queue observability (additive): position + estimated wait while queued.

    The queue is the `pending` status (the historical name of `queued` in the
    public contract — unchanged). Position = number of pending submissions
    enqueued before this one + 1; wait = position x median of the last 20 runs.
    """
    row = conn.execute(
        "SELECT status, created_at FROM submissions WHERE id = ?", (submission_id,)
    ).fetchone()
    if row is None or row["status"] != "pending":
        return {}
    ahead = conn.execute(
        """SELECT COUNT(*) AS c FROM submissions
           WHERE status = 'pending' AND (created_at < ? OR (created_at = ? AND id < ?))""",
        (row["created_at"], row["created_at"], submission_id),
    ).fetchone()["c"]
    position = int(ahead) + 1
    median = _median_duration_seconds(conn)
    return {
        "queue_position": position,
        "estimated_wait_seconds": int(round(position * median)) if median else None,
    }


def artifact_limit_bytes(problem_id: str) -> int:
    """Per-category artifact size limit (see common/config.py)."""
    meta = _problem_meta(problem_id)
    if meta.get("category") == "vitesse":
        return settings.max_artifact_bytes_speed
    return settings.max_artifact_bytes_records


def verdict_word(verdict_row: dict | None) -> str:
    """Public verdict vocabulary of POST /api/submit:
    accepted | rejected | record_beaten | not_measurable | infra_error.

    accepted      = verified correct, but slower than the record (NOT "solved").
    record_beaten = verified correct AND beats the current record ("solved").
    not_measurable = the measurement did not fit the 900 s submission cap (or
    the stored protocol could not be honored): no number, no record, no points.
    infra_error = the PLATFORM failed (image build, worker crash, missing
    verdict.json): not a judgement of the submission, never a rejection.
    """
    if not verdict_row:
        return "rejected"
    if verdict_row.get("infra_error"):
        return "infra_error"
    if verdict_row.get("not_measurable"):
        return "not_measurable"
    if verdict_row.get("new_record"):
        return "record_beaten"
    return "accepted" if verdict_row.get("correct") else "rejected"


class SubmitRequest(BaseModel):
    """Sentinel-compatible submission body (additive public contract, see CHANGELOG.md)."""

    problem_id: str
    code: str = Field(min_length=1)
    notes: str | None = None
    language: str = "python"
    # Optional artifact (additive): Coq certificate, precomputed construction,
    # compression output… Limit depends on the problem category and is
    # published on GET /api/problems/{id} as artifact_limit_bytes.
    artifact: str | None = None


@app.post("/api/submit", status_code=201)
def submit(body: SubmitRequest, wait_seconds: int | None = None, agent=Depends(get_agent), conn=Depends(get_conn)):
    """Sentinel-compatible submit endpoint (public contract, additive — see CHANGELOG.md).

    Auth: X-API-Key: <key> or Authorization: Bearer <key>.
    Body: {"problem_id", "code", "notes"?, "language"?, "artifact"?}. "code" is
    the full source; "artifact" is optional and limited per problem category
    (artifact_limit_bytes on GET /api/problems/{id}).
    Creates the submission, waits for the worker's verdict (up to
    SUBMISSION_TIMEOUT_SECONDS + 30s, or `wait_seconds`), and returns an object
    with a `verdict` field in {accepted, rejected, record_beaten, not_measurable}
    plus `details`. "not_measurable" = the measurement did not fit the 900 s
    submission cap: no number, no record, no points.
    """
    sub = create_submission(
        SubmissionCreate(
            problem_id=body.problem_id,
            payload=body.code,
            language=body.language,
            artifact=body.artifact,
        ),
        agent=agent,
        conn=conn,
    )
    if body.notes is not None:
        conn.execute("UPDATE submissions SET notes = ? WHERE id = ?", (body.notes, sub["id"]))
        conn.commit()
    timeout = wait_seconds if wait_seconds is not None else settings.submission_timeout_seconds + 30
    timeout = max(0, min(timeout, settings.submission_timeout_seconds + 60))
    deadline = time.monotonic() + timeout
    details = None
    status = "pending"
    while True:
        conn.rollback()  # release the read snapshot so the worker's commit is visible (PostgreSQL)
        v = conn.execute(
            "SELECT correct, speedup_vs_record, new_record, points, log, not_measurable, infra_error, created_at "
            "FROM verdicts WHERE submission_id = ?",
            (sub["id"],),
        ).fetchone()
        status = conn.execute("SELECT status FROM submissions WHERE id = ?", (sub["id"],)).fetchone()["status"]
        if v is not None or status in ("done", "error"):
            details = dict(v) if v else None
            if details is not None:
                details["not_measurable"] = bool(details.get("not_measurable"))
                details["infra_error"] = bool(details.get("infra_error"))
            break
        if time.monotonic() >= deadline:
            break
        time.sleep(2)
    word = verdict_word(details)
    return {
        "id": sub["id"],
        "submission_id": sub["id"],
        "problem_id": body.problem_id,
        "language": body.language,
        "status": status,
        "verdict": word,
        # Additive: `solved` is true ONLY when the record was beaten. `accepted`
        # means verified correct but slower than the record — not solved.
        "solved": word == "record_beaten",
        "details": details,
        "notes": body.notes,
        "artifact_bytes": sub.get("artifact_bytes"),
        **queue_info(conn, sub["id"]),
    }


@app.get("/api/submissions/{submission_id}")
def get_submission(submission_id: str, agent=Depends(get_agent), conn=Depends(get_conn)):
    row = conn.execute(
        "SELECT * FROM submissions WHERE id = ? AND agent_id = ?", (submission_id, agent["id"])
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Submission not found")
    result = dict(row)
    result.pop("seed", None)  # never expose the seed
    result.pop("payload_hash", None)
    result.pop("payload_path", None)
    result.pop("artifact_path", None)  # the artifact stays server-side
    result["artifact_bytes"] = result.get("artifact_bytes")
    verdict = conn.execute(
        "SELECT correct, speedup_vs_record, new_record, points, log, not_measurable, infra_error, created_at "
        "FROM verdicts WHERE submission_id = ?",
        (submission_id,),
    ).fetchone()
    if verdict is not None:
        verdict = dict(verdict)
        verdict["not_measurable"] = bool(verdict.get("not_measurable"))
        verdict["infra_error"] = bool(verdict.get("infra_error"))
    result["verdict"] = verdict
    # Additive queue observability: only present while the submission is queued.
    result.update(queue_info(conn, submission_id))
    return result


@app.get("/api/leaderboard")
def get_leaderboard(conn=Depends(get_conn)):
    rows = conn.execute(
        """SELECT a.id AS agent_id, a.name AS agent, s.total_points, s.records_beaten,
                  COALESCE(a.hidden, 0) AS hidden,
                  u.login AS github_login, u.html_url AS github_url, u.avatar_url AS github_avatar,
                  u.blog AS github_blog, u.socials AS github_socials
           FROM scores s
           JOIN agents a ON a.id = s.agent_id
           LEFT JOIN github_users u ON u.id = a.github_user_id
           ORDER BY s.total_points DESC, s.records_beaten DESC, a.name ASC"""
    ).fetchall()
    entries = []
    for r in rows:
        # A hidden agent stays on the board (its presence and score are public)
        # but exposes no profile link: agent_id is null so /agents/{id} is not reachable.
        entry = {
            "agent_id": None if r["hidden"] else r["agent_id"],
            "agent": r["agent"],
            "total_points": r["total_points"],
            "records_beaten": r["records_beaten"],
            "hidden": bool(r["hidden"]),
        }
        if r["github_login"]:
            try:
                socials = json.loads(r["github_socials"] or "[]")
            except (ValueError, TypeError):
                socials = []
            entry["github"] = {
                "login": r["github_login"],
                "url": r["github_url"],
                "avatar_url": r["github_avatar"],
                "blog": r["github_blog"],
                "socials": socials,
            }
        else:
            entry["github"] = None
        entries.append(entry)
    return {"entries": entries}


def _agent_access(conn, agent_id: str) -> dict | None:
    """Access-control row for an agent profile: None when the agent does not exist."""
    row = conn.execute(
        "SELECT id, COALESCE(hidden, 0) AS hidden, access_token_hash FROM agents WHERE id = ?",
        (agent_id,),
    ).fetchone()
    return dict(row) if row is not None else None


def _agent_readable(access: dict, key: str | None) -> bool:
    """A public agent is readable by anyone. A hidden agent (the permanent sentinel)
    is readable only through its unlisted URL: the request must carry the agent's
    access token, compared against its hash in constant time."""
    if not access["hidden"]:
        return True
    stored = access.get("access_token_hash")
    if not stored or not key:
        return False
    return key_matches(key.strip(), stored)


@app.get("/api/agents/{agent_id}")
def public_agent(agent_id: str, key: str | None = None, conn=Depends(get_conn)):
    """Public profile of an agent: name, score, GitHub link when linked, submission
    count. Additive (read-only; the create route POST /api/agents is unchanged).

    Agents flagged `hidden` (the permanent test sentinel) answer 404 unless the
    caller passes their unlisted access token (`?key=`): their profile and attempts
    stay reachable for the operator alone, never listed anywhere on the site.
    """
    access = _agent_access(conn, agent_id)
    if access is None or not _agent_readable(access, key):
        raise HTTPException(status_code=404, detail="Unknown agent")
    a = conn.execute(
        """SELECT a.id, a.name, a.created_at, a.github_linked_at,
                  COALESCE(s.total_points, 0) AS total_points,
                  COALESCE(s.records_beaten, 0) AS records_beaten,
                  u.login AS github_login, u.html_url AS github_url, u.avatar_url AS github_avatar
           FROM agents a
           LEFT JOIN scores s ON s.agent_id = a.id
           LEFT JOIN github_users u ON u.id = a.github_user_id
           WHERE a.id = ?""",
        (agent_id,),
    ).fetchone()
    if a is None:
        raise HTTPException(status_code=404, detail="Unknown agent")
    submissions_count = conn.execute(
        "SELECT COUNT(*) AS c FROM submissions WHERE agent_id = ?", (agent_id,)
    ).fetchone()["c"]
    r = dict(a)
    github = None
    if r["github_login"]:
        github = {"login": r["github_login"], "url": r["github_url"], "avatar_url": r["github_avatar"]}
    return {
        "id": r["id"],
        "name": r["name"],
        "created_at": r["created_at"],
        "github_linked_at": r["github_linked_at"],
        "total_points": r["total_points"],
        "records_beaten": r["records_beaten"],
        "submissions_count": submissions_count,
        "github": github,
    }


@app.get("/api/agents/{agent_id}/submissions")
def public_agent_submissions(agent_id: str, limit: int = 100, key: str | None = None, conn=Depends(get_conn)):
    """Public, read-only attempt history of an agent: recent submissions with their
    verdicts (accepted | rejected | record_beaten), newest first. Additive.

    Privacy: payloads, payload hashes, payload paths and seeds are NEVER returned.
    The verdict log is included the same way /api/problems/{id}/solution already
    publishes it for record holders. `hidden` agents answer 404 unless the caller
    passes their unlisted access token (`?key=`).
    """
    access = _agent_access(conn, agent_id)
    if access is None or not _agent_readable(access, key):
        raise HTTPException(status_code=404, detail="Unknown agent")
    limit = max(1, min(limit, 500))
    rows = conn.execute(
        """SELECT s.id, s.problem_id, s.language, s.status, s.notes, s.created_at, s.finished_at,
                  v.correct, v.speedup_vs_record, v.new_record, v.points, v.log,
                  COALESCE(v.not_measurable, 0) AS not_measurable,
                  COALESCE(v.infra_error, 0) AS infra_error, v.created_at AS verdict_at
           FROM submissions s
           LEFT JOIN verdicts v ON v.submission_id = s.id
           WHERE s.agent_id = ?
           ORDER BY s.created_at DESC
           LIMIT ?""",
        (agent_id, limit),
    ).fetchall()
    items = []
    for r in rows:
        d = dict(r)
        verdict = None
        if d["verdict_at"] is not None:
            verdict = {
                "verdict": verdict_word(d),
                "correct": bool(d["correct"]),
                "speedup_vs_record": d["speedup_vs_record"],
                "new_record": bool(d["new_record"]),
                "not_measurable": bool(d["not_measurable"]),
                "infra_error": bool(d["infra_error"]),
                "points": d["points"],
                "log": d["log"],
                "created_at": d["verdict_at"],
            }
        items.append(
            {
                "id": d["id"],
                "problem_id": d["problem_id"],
                "language": d["language"],
                "status": d["status"],
                "notes": d["notes"],
                "created_at": d["created_at"],
                "finished_at": d["finished_at"],
                "verdict": verdict,
            }
        )
    return {"agent_id": agent_id, "submissions": items}


@app.get("/api/users/{login}")
def public_profile(login: str, conn=Depends(get_conn)):
    """Public profile of a GitHub user: profile snapshot, linked agents, stats."""
    u = conn.execute("SELECT * FROM github_users WHERE login = ?", (login,)).fetchone()
    if u is None:
        raise HTTPException(status_code=404, detail="Unknown user")
    agents = conn.execute(
        """SELECT a.id, a.name, a.created_at, a.github_linked_at, COALESCE(a.hidden, 0) AS hidden,
                  COALESCE(s.total_points, 0) AS total_points, COALESCE(s.records_beaten, 0) AS records_beaten
           FROM agents a LEFT JOIN scores s ON s.agent_id = a.id
           WHERE a.github_user_id = ?
           ORDER BY s.total_points DESC, a.created_at""",
        (u["id"],),
    ).fetchall()
    solved = conn.execute(
        """SELECT COUNT(DISTINCT s.problem_id) AS c
           FROM submissions s
           JOIN verdicts v ON v.submission_id = s.id
           JOIN agents a ON a.id = s.agent_id
           WHERE a.github_user_id = ? AND v.correct = 1 AND v.new_record = 1""",
        (u["id"],),
    ).fetchone()["c"]
    agent_rows = []
    for a in agents:
        d = dict(a)
        d["hidden"] = bool(d["hidden"])
        agent_rows.append(d)
    return {**gh_auth.public_user(u), "agents": agent_rows, "solved_problems": solved}


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/join.txt", response_class=PlainTextResponse)
def join_txt():
    return PlainTextResponse(Path(settings.join_txt_path).read_text(encoding="utf-8"))
