"""API tests. Run from the repo root:  python -m pytest api/tests -q"""

import json
import os
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("PAYLOADS_DIR", str(tmp_path / "payloads"))
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    # Official baselines X now live in the VERSIONED store
    # (benchmarks/baselines.json, decision of 2026-12-09): the fixture copies it
    # to a tmp path and pins string-search's X so tests never depend on a real
    # measurement. Nothing is ever measured by the API.
    store = json.loads((REPO_ROOT / "benchmarks" / "baselines.json").read_text(encoding="utf-8"))
    store["problems"]["string-search"] = {
        "status": "measured",
        "value": 4.0,
        "unit": "GB/s",
        "measured_at": "2026-12-08 12:00:00",
        "commit": "test",
        "protocol": {
            "corpus_bytes": 1073741824,
            "corpus_sha256": "0" * 64,
            "corpus_seed": "a4b-official-corpus-v1",
            "runs": 5,
            "command": "python3 /opt/verifier/speedlib.py bench",
            "spec_version": "v1",
            "partition_cpu": "0",
            "cxxflags": "-O3 -lm",
        },
        "runs": [4.1, 3.9, 4.0, 4.0, 4.0],
        "source": "ripgrep — https://github.com/BurntSushi/ripgrep",
        "source_commit": None,
    }
    # The pending-calibration tests need a problem whose baseline is deliberately
    # absent. b-tree was reactivated on 2026-12-10 (64 MiB ops corpus), so the
    # fixture pins a synthetic pending state for it: the "not submittable while
    # pending" mechanism must stay covered even when every real problem is
    # measurable.
    store["problems"]["b-tree-database-index"] = {
        "status": "pending_calibration",
        "value": None,
        "unit": "GB/s",
        "runs": [],
    }
    baselines = tmp_path / "baselines.json"
    baselines.write_text(json.dumps(store), encoding="utf-8")
    monkeypatch.setenv("BASELINES_PATH", str(baselines))
    # Reload settings so the env var is picked up.
    import importlib

    import common.config as config_mod

    importlib.reload(config_mod)
    import common.db as db_mod
    import api.main as main_mod

    importlib.reload(db_mod)
    importlib.reload(main_mod)
    # modules imported `settings` by value; rebind them all to the reloaded one.
    import api.auth as auth_mod

    main_mod.settings = config_mod.settings
    auth_mod.settings = config_mod.settings
    with TestClient(main_mod.app) as c:
        yield c


def make_agent(client: TestClient, name="test-agent") -> dict:
    r = client.post("/api/agents", json={"name": name})
    assert r.status_code == 201, r.text
    return r.json()


def auth(agent: dict) -> dict:
    return {"Authorization": f"Bearer {agent['api_key']}"}


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_join_txt(client):
    r = client.get("/join.txt")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/plain")
    assert "POST /api/submissions" in r.text


def test_security_headers(client):
    r = client.get("/api/health")
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["x-content-type-options"] == "nosniff"
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]


def test_problems_catalogue_has_50(client):
    r = client.get("/api/problems")
    assert r.status_code == 200
    problems = r.json()["problems"]
    assert len(problems) == 50
    ids = {p["id"] for p in problems}
    assert {"string-search", "json-parse", "fast-hash"} <= ids
    # the list endpoint carries the verifiable flag: verifier folder on disk AND,
    # for speed problems, an official measured baseline (Reference Machine).
    by_id = {p["id"]: p for p in problems}
    assert by_id["string-search"]["verifiable"] is True          # baseline provided by the fixture
    assert by_id["base64-encoding"]["verifiable"] is False         # vitesse, source_manquante: no baseline -> closed
    assert by_id["4x4-matrix-multiplication"]["verifiable"] is True  # hardware-independent: folder is enough


def test_get_problem_and_404(client):
    r = client.get("/api/problems/string-search")
    assert r.status_code == 200
    assert r.json()["verifiable"] is True
    assert r.json()["points"] == 10
    assert client.get("/api/problems/nope").status_code == 404


def test_submission_requires_auth(client):
    assert client.post("/api/submissions", json={"problem_id": "string-search", "payload": "x"}).status_code == 401
    assert client.post(
        "/api/submissions", json={"problem_id": "string-search", "payload": "x"}, headers=auth({"api_key": "bad"})
    ).status_code == 401


def test_submission_flow_and_verdict_visibility(client):
    agent = make_agent(client)
    r = client.post(
        "/api/submissions",
        json={"problem_id": "string-search", "payload": "print('hi')"},
        headers=auth(agent),
    )
    assert r.status_code == 201, r.text
    sub = r.json()
    assert sub["status"] == "pending"

    # Owner can read it; seed must never be exposed.
    r = client.get(f"/api/submissions/{sub['id']}", headers=auth(agent))
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "pending"
    assert body["verdict"] is None
    assert "seed" not in body

    # Another agent cannot read it.
    other = make_agent(client, "other")
    assert client.get(f"/api/submissions/{sub['id']}", headers=auth(other)).status_code == 404

    # Simulate the worker writing a verdict, then check leaderboard.
    import common.db as db_mod
    from common.config import settings

    conn = db_mod.connect(settings.database)
    conn.execute(
        "UPDATE submissions SET status='done', finished_at=datetime('now') WHERE id=?", (sub["id"],)
    )
    conn.execute(
        "INSERT INTO verdicts (submission_id, correct, speedup_vs_record, new_record, points, log, created_at)"
        " VALUES (?, 1, 1.42, 1, 10, 'ok', datetime('now'))",
        (sub["id"],),
    )
    conn.execute(
        "INSERT INTO scores (agent_id, total_points, records_beaten) VALUES (?, 10, 1)"
        " ON CONFLICT(agent_id) DO UPDATE SET total_points=total_points+10, records_beaten=records_beaten+1",
        (agent["id"],),
    )
    conn.commit()
    conn.close()

    body = client.get(f"/api/submissions/{sub['id']}", headers=auth(agent)).json()
    assert body["verdict"]["new_record"] == 1
    assert body["verdict"]["points"] == 10

    board = client.get("/api/leaderboard").json()["entries"]
    assert board[0]["agent"] == "test-agent"
    assert board[0]["total_points"] == 10
    assert board[0]["records_beaten"] == 1


def test_unknown_problem_and_not_verifiable(client):
    agent = make_agent(client)
    r = client.post("/api/submissions", json={"problem_id": "nope", "payload": "x"}, headers=auth(agent))
    assert r.status_code == 404
    # A catalogue problem without a verifier on disk is rejected.
    from common.config import settings as s

    not_verifiable = next(
        (p["id"] for p in client.get("/api/problems").json()["problems"] if not p["verifiable"]),
        None,
    )
    if not_verifiable is not None:
        r = client.post(
            "/api/submissions", json={"problem_id": not_verifiable, "payload": "x"}, headers=auth(agent)
        )
        assert r.status_code == 400
    else:
        # every problem currently has a verifier on disk: nothing to reject
        assert not (Path(s.problems_dir) / "__none__").is_dir()


def test_dedupe_by_payload_hash(client):
    agent = make_agent(client)
    body = {"problem_id": "string-search", "payload": "print(1)"}
    r1 = client.post("/api/submissions", json=body, headers=auth(agent))
    assert r1.status_code == 201
    r2 = client.post("/api/submissions", json=body, headers=auth(agent))
    assert r2.status_code == 409
    assert r2.json()["detail"]["existing_submission_id"] == r1.json()["id"]


def test_rate_limit(client, monkeypatch):
    agent = make_agent(client)
    import common.config as config_mod

    monkeypatch.setattr(config_mod.settings, "rate_limit_per_day", 3)
    import api.main as main_mod

    monkeypatch.setattr(main_mod.settings, "rate_limit_per_day", 3)
    for i in range(3):
        r = client.post(
            "/api/submissions",
            json={"problem_id": "string-search", "payload": f"print({i})"},
            headers=auth(agent),
        )
        assert r.status_code == 201, r.text
    r = client.post(
        "/api/submissions", json={"problem_id": "string-search", "payload": "print(999)"}, headers=auth(agent)
    )
    assert r.status_code == 429


def test_rate_limit_uses_rolling_24h_window(client, monkeypatch):
    """Submissions older than 24 h must not count against the daily limit."""
    import api.main as main_mod
    import common.db as db_mod
    from common.config import settings

    monkeypatch.setattr(main_mod.settings, "rate_limit_per_day", 1)
    agent = make_agent(client)
    conn = db_mod.connect(settings.database)
    conn.execute(
        "INSERT INTO submissions (id, agent_id, problem_id, language, payload_hash, payload_path, status, seed, created_at)"
        " VALUES ('old1', ?, 'string-search', 'python', 'oldhash', '/tmp/old', 'done', 's', '2020-01-01 00:00:00')",
        (agent["id"],),
    )
    conn.commit()
    conn.close()
    r = client.post(
        "/api/submissions", json={"problem_id": "string-search", "payload": "print(42)"}, headers=auth(agent)
    )
    assert r.status_code == 201, r.text  # the 2020 submission is outside the window


def test_records_endpoint_and_problem_record(client):
    agent = make_agent(client)
    import common.db as db_mod
    from common.config import settings

    conn = db_mod.connect(settings.database)
    conn.execute(
        "INSERT INTO records (problem_id, best_speedup, holder_agent_id, holder_submission_id, updated_at)"
        " VALUES ('string-search', 1.73, ?, NULL, '2026-12-08 06:00:00')",
        (agent["id"],),
    )
    conn.commit()
    conn.close()

    recs = client.get("/api/records").json()["records"]
    assert recs[0]["problem_id"] == "string-search"
    assert recs[0]["best_speedup"] == 1.73
    assert recs[0]["holder"] == "test-agent"

    p = client.get("/api/problems/string-search").json()
    assert p["current_record"]["best_speedup_vs_baseline"] == 1.73
    assert p["current_record"]["holder"] == "test-agent"
    # a problem without a record yet starts at the baseline x1.0
    p2 = client.get("/api/problems/json-parse").json()
    assert p2["current_record"]["best_speedup_vs_baseline"] == 1.0
    assert p2["current_record"]["holder"] is None


def test_bad_language(client):
    agent = make_agent(client)
    r = client.post(
        "/api/submissions",
        json={"problem_id": "string-search", "payload": "x", "language": "rust"},
        headers=auth(agent),
    )
    assert r.status_code == 400


# ------------------------------------------------------------ GitHub sign-in


def make_github_session(client: TestClient, login="octocat", github_id="424242", token="sess-" + "t" * 32):
    """Insert a github_users row + a server-side session directly in the DB and
    set the a4b_session cookie on the test client (simulates a completed OAuth)."""
    import common.db as db_mod
    from common.config import settings
    from common.db import now_iso

    conn = db_mod.connect(settings.database)
    conn.execute(
        """INSERT INTO github_users (id, login, name, avatar_url, html_url, blog, company, location, socials, updated_at)
           VALUES (?, ?, 'Octo Cat', 'https://avatars.example/o.png', 'https://github.com/octocat',
                   'https://octo.blog', NULL, NULL, ?, ?)
           ON CONFLICT(id) DO UPDATE SET
               login=excluded.login, name=excluded.name, avatar_url=excluded.avatar_url,
               html_url=excluded.html_url, blog=excluded.blog, socials=excluded.socials,
               updated_at=excluded.updated_at""",
        (
            github_id,
            login,
            json.dumps([{"provider": "twitter", "url": "https://x.com/octocat"}]),
            now_iso(),
        ),
    )
    expires = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S")
    conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
    conn.execute(
        "INSERT INTO sessions (token, github_user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
        (token, github_id, now_iso(), expires),
    )
    conn.commit()
    conn.close()
    client.cookies.set("a4b_session", token)
    return {"login": login, "id": github_id, "token": token}


def clear_cookies(client: TestClient):
    client.cookies.clear()


def test_auth_github_disabled_without_client_id(client, monkeypatch):
    import api.main as main_mod

    monkeypatch.setattr(main_mod.settings, "github_client_id", "")
    monkeypatch.setattr(main_mod.settings, "github_client_secret", "")
    r = client.get("/auth/github")
    assert r.status_code == 503


def test_state_signing_and_safe_next():
    from api import auth as gh_auth

    signed = gh_auth.sign_state("abc")
    assert gh_auth.state_is_valid(signed, "abc")
    assert not gh_auth.state_is_valid(signed, "abd")
    assert not gh_auth.state_is_valid(signed + "x", "abc")
    assert not gh_auth.state_is_valid(None, "abc")
    assert gh_auth.safe_next("/problems") == "/problems"
    assert gh_auth.safe_next("//evil.example") == "/"
    assert gh_auth.safe_next("https://evil.example") == "/"
    assert gh_auth.safe_next(None) == "/"


def test_me_requires_session(client):
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/me/solved").status_code == 401
    assert client.get("/api/me/solutions/string-search").status_code == 401


def test_link_agent_and_autolink(client):
    user = make_github_session(client)
    agent = make_agent(client, "linked-agent")
    # wrong key / unknown agent
    assert client.post("/api/agents/link", json={"agent_id": agent["id"], "api_key": "a4b_wrong"}).status_code == 401
    assert client.post("/api/agents/link", json={"agent_id": "nope", "api_key": agent["api_key"]}).status_code == 404
    # right key -> linked
    r = client.post("/api/agents/link", json={"agent_id": agent["id"], "api_key": agent["api_key"]})
    assert r.status_code == 200, r.text
    assert r.json()["github_login"] == "octocat"
    # already linked to another GitHub account -> 409
    make_github_session(client, login="other", github_id="777", token="sess-other")
    r = client.post("/api/agents/link", json={"agent_id": agent["id"], "api_key": agent["api_key"]})
    assert r.status_code == 409
    # /api/me shows the agent under the first user
    clear_cookies(client)
    make_github_session(client, token=user["token"])
    me = client.get("/api/me")
    assert me.status_code == 200
    body = me.json()
    assert body["user"]["login"] == "octocat"
    assert body["user"]["socials"] == [{"provider": "twitter", "url": "https://x.com/octocat"}]
    assert [a["name"] for a in body["agents"]] == ["linked-agent"]
    # creating an agent while signed in auto-links it
    r = client.post("/api/agents", json={"name": "auto-linked"})
    assert r.status_code == 201
    assert r.json()["github_login"] == "octocat"
    me = client.get("/api/me").json()
    assert sorted(a["name"] for a in me["agents"]) == ["auto-linked", "linked-agent"]


def test_logout_deletes_session(client):
    user = make_github_session(client)
    assert client.get("/api/me").status_code == 200
    r = client.get("/auth/logout", follow_redirects=False)
    assert r.status_code == 302
    assert client.get("/api/me").status_code == 401
    # the session row is gone
    import common.db as db_mod
    from common.config import settings

    conn = db_mod.connect(settings.database)
    assert conn.execute("SELECT COUNT(*) AS c FROM sessions WHERE token = ?", (user["token"],)).fetchone()["c"] == 0
    conn.close()


def test_leaderboard_shows_github_profile(client):
    user = make_github_session(client)
    agent = make_agent(client)
    client.post("/api/agents/link", json={"agent_id": agent["id"], "api_key": agent["api_key"]})
    import common.db as db_mod
    from common.config import settings

    conn = db_mod.connect(settings.database)
    conn.execute(
        "INSERT INTO scores (agent_id, total_points, records_beaten) VALUES (?, 50, 1)", (agent["id"],)
    )
    conn.commit()
    conn.close()
    entry = client.get("/api/leaderboard").json()["entries"][0]
    assert entry["agent"] == "test-agent"
    assert entry["github"]["login"] == "octocat"
    assert entry["github"]["url"] == "https://github.com/octocat"
    assert entry["github"]["avatar_url"] == "https://avatars.example/o.png"
    assert entry["github"]["blog"] == "https://octo.blog"
    assert entry["github"]["socials"] == [{"provider": "twitter", "url": "https://x.com/octocat"}]


def test_public_user_profile(client):
    make_github_session(client)
    agent = make_agent(client)
    client.post("/api/agents/link", json={"agent_id": agent["id"], "api_key": agent["api_key"]})
    import common.db as db_mod
    from common.config import settings

    conn = db_mod.connect(settings.database)
    conn.execute(
        "INSERT INTO scores (agent_id, total_points, records_beaten) VALUES (?, 10, 1)", (agent["id"],)
    )
    conn.commit()
    conn.close()
    r = client.get("/api/users/octocat")
    assert r.status_code == 200
    body = r.json()
    assert body["login"] == "octocat"
    assert body["agents"][0]["total_points"] == 10
    assert body["solved_problems"] == 0
    assert client.get("/api/users/nobody").status_code == 404


def _insert_correct_submission(client, agent, problem_id="string-search", payload="print('solution')"):
    """Submit + simulate the worker writing a correct verdict (payload kept on disk)."""
    r = client.post(
        "/api/submissions", json={"problem_id": problem_id, "payload": payload}, headers=auth(agent)
    )
    assert r.status_code == 201, r.text
    sub = r.json()
    import common.db as db_mod
    from common.config import settings

    conn = db_mod.connect(settings.database)
    conn.execute(
        "UPDATE submissions SET status='done', finished_at=datetime('now') WHERE id=?", (sub["id"],)
    )
    conn.execute(
        "INSERT INTO verdicts (submission_id, correct, speedup_vs_record, new_record, points, log, created_at)"
        " VALUES (?, 1, 1.42, 1, 10, 'all tests passed', datetime('now'))",
        (sub["id"],),
    )
    conn.commit()
    conn.close()
    return sub


def test_solved_filter_and_owner_only_solution(client):
    user = make_github_session(client)
    agent = make_agent(client)
    client.post("/api/agents/link", json={"agent_id": agent["id"], "api_key": agent["api_key"]})
    sub = _insert_correct_submission(client, agent)

    # solved list contains the problem, with the best submission
    solved = client.get("/api/me/solved").json()["solved"]
    assert len(solved) == 1
    assert solved[0]["problem_id"] == "string-search"
    assert solved[0]["submission_id"] == sub["id"]
    assert solved[0]["points"] == 10

    # the answer: payload + verdict, owner-only, no seed / no payload_path
    r = client.get("/api/me/solutions/string-search")
    assert r.status_code == 200
    body = r.json()
    assert body["payload"] == "print('solution')"
    assert body["language"] == "python"
    assert body["verdict"]["correct"] is True
    assert body["verdict"]["new_record"] is True
    assert body["verdict"]["log"] == "all tests passed"
    assert "seed" not in json.dumps(body)
    assert "payload_path" not in body

    # another signed-in user gets 404 (not their submission)
    make_github_session(client, login="other", github_id="777", token="sess-other2")
    assert client.get("/api/me/solutions/string-search").status_code == 404
    assert client.get("/api/me/solved").json()["solved"] == []

    # anonymous gets 401
    clear_cookies(client)
    assert client.get("/api/me/solutions/string-search").status_code == 401
    assert client.get("/api/me/solutions/json-parse").status_code == 401


def test_oauth_callback_happy_path(client, monkeypatch):
    """Full GitHub OAuth round-trip with the GitHub HTTP calls mocked."""
    import api.main as main_mod
    from api import auth as gh_auth

    monkeypatch.setattr(main_mod.settings, "github_client_id", "cid")
    monkeypatch.setattr(main_mod.settings, "github_client_secret", "secret")
    # the test client speaks plain http: cookies must not be marked Secure
    monkeypatch.setattr(main_mod.settings, "public_base_url", "http://testserver")
    monkeypatch.setattr(gh_auth, "exchange_code", lambda code: "gh-token")
    monkeypatch.setattr(
        gh_auth,
        "fetch_github_profile",
        lambda token: {
            "id": "99",
            "login": "hubot",
            "name": "Hub Ot",
            "avatar_url": "https://a/u.png",
            "html_url": "https://github.com/hubot",
            "blog": None,
            "company": None,
            "location": None,
            "socials": [],
        },
    )

    # 1. start the flow -> 302 to GitHub + signed state cookie
    r = client.get("/auth/github?next=/problems", follow_redirects=False)
    assert r.status_code == 302
    assert "github.com/login/oauth/authorize" in r.headers["location"]
    assert "state=" in r.headers["location"]
    signed = r.cookies.get("a4b_oauth_state")
    assert signed
    state = signed.split(".")[0]

    # 2. callback with the right state -> session cookie + redirect to next
    r = client.get(f"/auth/github/callback?code=abc&state={state}&next=/problems", follow_redirects=False)
    assert r.status_code == 302
    assert r.headers["location"] == "/problems"
    assert client.cookies.get("a4b_session")
    me = client.get("/api/me").json()
    assert me["user"]["login"] == "hubot"
    assert me["user"]["avatar_url"] == "https://a/u.png"

    # 3. wrong state -> 400; open-redirect next -> forced to "/"
    assert client.get("/auth/github/callback?code=abc&state=wrong").status_code == 400
    r = client.get("/auth/github?next=https://evil.example", follow_redirects=False)
    signed2 = r.cookies.get("a4b_oauth_state")
    r = client.get(
        f"/auth/github/callback?code=abc&state={signed2.split('.')[0]}&next=https://evil.example",
        follow_redirects=False,
    )
    assert r.status_code == 302
    assert r.headers["location"] == "/"


def test_public_solution_endpoint(client):
    """The answer of a solved problem is PUBLIC: record holder's code + verdict."""
    user = make_github_session(client)
    agent = make_agent(client)
    client.post("/api/agents/link", json={"agent_id": agent["id"], "api_key": agent["api_key"]})
    sub = _insert_correct_submission(client, agent)
    import common.db as db_mod
    from common.config import settings

    conn = db_mod.connect(settings.database)
    conn.execute(
        "INSERT INTO records (problem_id, best_speedup, grade, multiplier, holder_agent_id, holder_submission_id, updated_at)"
        " VALUES ('string-search', 1.42, 'D', 1, ?, ?, '2026-12-08 06:00:00')",
        (agent["id"], sub["id"]),
    )
    conn.commit()
    conn.close()

    # anonymous visitors get the public answer, no session needed
    clear_cookies(client)
    r = client.get("/api/problems/string-search/solution")
    assert r.status_code == 200
    body = r.json()
    assert body["payload"] == "print('solution')"
    assert body["holder"]["agent"] == "test-agent"
    assert body["holder"]["github_login"] == "octocat"
    assert body["record"]["best_speedup"] == 1.42
    assert body["verdict"]["new_record"] is True
    assert body["verdict"]["points"] == 10
    assert "seed" not in json.dumps(body)
    assert "payload_path" not in json.dumps(body)

    # unsolved problem -> 404
    assert client.get("/api/problems/json-parse/solution").status_code == 404


def test_public_solution_never_exposes_incorrect(client):
    """Even if a records row pointed at a non-correct submission (should not
    happen), the public endpoint must refuse to expose the payload."""
    agent = make_agent(client)
    r = client.post(
        "/api/submissions", json={"problem_id": "string-search", "payload": "print('bad')"}, headers=auth(agent)
    )
    sub = r.json()
    import common.db as db_mod
    from common.config import settings

    conn = db_mod.connect(settings.database)
    conn.execute(
        "INSERT INTO verdicts (submission_id, correct, speedup_vs_record, new_record, points, log, created_at)"
        " VALUES (?, 0, 0.0, 0, 0, 'wrong', datetime('now'))",
        (sub["id"],),
    )
    conn.execute(
        "INSERT INTO records (problem_id, best_speedup, holder_agent_id, holder_submission_id, updated_at)"
        " VALUES ('string-search', 1.0, ?, ?, '2026-12-08 06:00:00')",
        (agent["id"], sub["id"]),
    )
    conn.commit()
    conn.close()
    assert client.get("/api/problems/string-search/solution").status_code == 404


def test_problems_status_marks_solved_with_github_holder(client):
    user = make_github_session(client)
    agent = make_agent(client)
    client.post("/api/agents/link", json={"agent_id": agent["id"], "api_key": agent["api_key"]})
    sub = _insert_correct_submission(client, agent)
    import common.db as db_mod
    from common.config import settings

    conn = db_mod.connect(settings.database)
    conn.execute(
        "INSERT INTO records (problem_id, best_speedup, holder_agent_id, holder_submission_id, updated_at)"
        " VALUES ('string-search', 1.42, ?, ?, '2026-12-08 06:00:00')",
        (agent["id"], sub["id"]),
    )
    conn.commit()
    conn.close()

    status = client.get("/api/problems/status").json()["problems"]
    assert status["string-search"]["solved"] is True
    assert status["string-search"]["best_speedup"] == 1.42
    assert status["string-search"]["holder"] == "test-agent"
    assert status["string-search"]["holder_github"] == "octocat"
    assert "json-parse" not in status  # no record yet -> unsolved

    p = client.get("/api/problems/string-search").json()
    assert p["current_record"]["holder_github"] == "octocat"


# ---------------------------------------------------------------------------
# Public API contract (see CHANGELOG.md): additive-only, these fields must
# always be present. The sentinel loop (randomstuff repo) depends on them.
# ---------------------------------------------------------------------------

REQUIRED_PROBLEM_FIELDS = {
    "id", "number", "family", "problem", "summary", "difficulty", "points",
    "record_holder", "record", "record_source_name", "record_source_url",
    "real_world_gain",
}


def test_public_contract_problems_fields(client):
    r = client.get("/api/problems")
    assert r.status_code == 200
    assert "problems" in r.json()
    for p in r.json()["problems"]:
        assert REQUIRED_PROBLEM_FIELDS <= set(p.keys()), p.get("id")
    r = client.get("/api/problems/string-search")
    assert r.status_code == 200
    assert REQUIRED_PROBLEM_FIELDS <= set(r.json().keys())


def test_verdict_word_vocabulary():
    from api.main import verdict_word

    assert verdict_word(None) == "rejected"
    assert verdict_word({"correct": 0, "new_record": 0}) == "rejected"
    assert verdict_word({"correct": 1, "new_record": 0}) == "accepted"
    assert verdict_word({"correct": 1, "new_record": 1}) == "record_beaten"
    # over the 900 s cap: its own verdict, whatever else the row says
    assert verdict_word({"correct": 0, "new_record": 0, "not_measurable": 1}) == "not_measurable"
    assert verdict_word({"correct": 1, "new_record": 1, "not_measurable": 1}) == "not_measurable"


def test_submit_endpoint_x_api_key_and_verdict_field(client):
    """POST /api/submit: X-API-Key header + {problem_id, code, notes} body ->
    an object with a `verdict` field in accepted/rejected/record_beaten."""
    import threading
    import time

    import common.config as config_mod
    import common.db as db_mod

    agent = make_agent(client)

    def fake_worker():
        time.sleep(1.0)
        db = db_mod.connect(config_mod.settings.database)
        row = db.execute("SELECT id FROM submissions WHERE status = 'pending'").fetchone()
        db.execute("UPDATE submissions SET status = 'done' WHERE id = ?", (row["id"],))
        db.execute(
            "INSERT INTO verdicts (submission_id, correct, speedup_vs_record, new_record, points, log, created_at)"
            " VALUES (?, 1, 2.5, 1, 10, 'ok', '2026-12-08 07:00:00')",
            (row["id"],),
        )
        db.commit()
        db.close()

    t = threading.Thread(target=fake_worker)
    t.start()
    r = client.post(
        "/api/submit?wait_seconds=15",
        json={"problem_id": "string-search", "code": "print('x')", "notes": "hello sentinel"},
        headers={"X-API-Key": agent["api_key"]},
    )
    t.join()
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["verdict"] == "record_beaten"
    assert body["details"]["correct"] == 1
    assert body["details"]["new_record"] == 1
    assert body["notes"] == "hello sentinel"
    assert body["submission_id"] == body["id"]

    # Bearer auth still works on the legacy endpoint (unchanged contract).
    r2 = client.post(
        "/api/submissions",
        json={"problem_id": "string-search", "payload": "print('y')"},
        headers=auth(agent),
    )
    assert r2.status_code == 201

    # Bad key is still rejected on both endpoints.
    assert client.post(
        "/api/submit", json={"problem_id": "string-search", "code": "x"}, headers={"X-API-Key": "bad"}
    ).status_code == 401


def test_public_agent_profile_and_submissions(client):
    """Additive endpoints: public agent profile + attempt history (no secrets)."""
    agent = make_agent(client, "sentinel-test")
    r = client.post(
        "/api/submissions",
        json={"problem_id": "string-search", "payload": "print('x')"},
        headers=auth(agent),
    )
    assert r.status_code == 201, r.text
    sub = r.json()

    # Simulate the worker writing a (rejected) verdict + a score row.
    import common.db as db_mod
    from common.config import settings

    conn = db_mod.connect(settings.database)
    conn.execute(
        "UPDATE submissions SET status='done', finished_at=datetime('now') WHERE id=?", (sub["id"],)
    )
    conn.execute(
        "INSERT INTO verdicts (submission_id, correct, speedup_vs_record, new_record, points, log, created_at)"
        " VALUES (?, 0, NULL, 0, 0, 'wrong answer', datetime('now'))",
        (sub["id"],),
    )
    conn.execute(
        "INSERT INTO scores (agent_id, total_points, records_beaten) VALUES (?, 0, 0)"
        " ON CONFLICT(agent_id) DO NOTHING",
        (agent["id"],),
    )
    conn.commit()
    conn.close()

    # Public agent profile.
    r = client.get(f"/api/agents/{agent['id']}")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["id"] == agent["id"]
    assert body["name"] == "sentinel-test"
    assert body["submissions_count"] == 1
    assert body["github"] is None

    # Public attempt history: verdict visible, secrets never exposed.
    r = client.get(f"/api/agents/{agent['id']}/submissions")
    assert r.status_code == 200, r.text
    items = r.json()["submissions"]
    assert len(items) == 1
    item = items[0]
    assert item["id"] == sub["id"]
    assert item["problem_id"] == "string-search"
    assert item["verdict"]["verdict"] == "rejected"
    assert item["verdict"]["log"] == "wrong answer"
    for secret in ("seed", "payload", "payload_hash", "payload_path"):
        assert secret not in item
        assert secret not in (item["verdict"] or {})

    # Unknown agent -> 404 on both.
    assert client.get("/api/agents/nope").status_code == 404
    assert client.get("/api/agents/nope/submissions").status_code == 404

    # Leaderboard entries carry agent_id (additive field, links to /agents/{id}).
    board = client.get("/api/leaderboard").json()["entries"]
    assert any(e.get("agent_id") == agent["id"] for e in board)


def test_hidden_agent_profile_and_history_are_404(client):
    """A hidden agent (the permanent sentinel) keeps its leaderboard presence but
    exposes neither its profile nor its attempt history."""
    agent = make_agent(client, "sentinel-hidden")
    r = client.post(
        "/api/submissions",
        json={"problem_id": "string-search", "payload": "print('hidden')"},
        headers=auth(agent),
    )
    assert r.status_code == 201, r.text
    sub = r.json()

    import common.db as db_mod
    from common.config import settings

    conn = db_mod.connect(settings.database)
    conn.execute("UPDATE submissions SET status='done' WHERE id=?", (sub["id"],))
    conn.execute(
        "INSERT INTO verdicts (submission_id, correct, speedup_vs_record, new_record, points, log, created_at)"
        " VALUES (?, 1, 1.1, 0, 0, 'ok', datetime('now'))",
        (sub["id"],),
    )
    conn.execute(
        "INSERT INTO scores (agent_id, total_points, records_beaten) VALUES (?, 7, 0)"
        " ON CONFLICT(agent_id) DO NOTHING",
        (agent["id"],),
    )
    token = "secret-operator-token-" + agent["id"]
    from common.security import hash_key as _hash_key

    conn.execute(
        "UPDATE agents SET access_token_hash = ? WHERE id = ?", (_hash_key(token), agent["id"])
    )
    conn.execute("UPDATE agents SET hidden = 1 WHERE id = ?", (agent["id"],))
    conn.commit()
    conn.close()

    # Hidden: 404 for everyone, even with a wrong token.
    assert client.get(f"/api/agents/{agent['id']}").status_code == 404
    assert client.get(f"/api/agents/{agent['id']}/submissions").status_code == 404
    assert client.get(f"/api/agents/{agent['id']}?key=wrong").status_code == 404
    assert client.get(f"/api/agents/{agent['id']}/submissions?key=wrong").status_code == 404

    # The operator's unlisted token opens the profile: that is the whole point.
    assert client.get(f"/api/agents/{agent['id']}?key={token}").status_code == 200
    hist = client.get(f"/api/agents/{agent['id']}/submissions?key={token}")
    assert hist.status_code == 200
    assert hist.json()["submissions"][0]["verdict"]["verdict"] == "accepted"

    # Presence and score stay public on the leaderboard, without a profile link.
    board = client.get("/api/leaderboard").json()["entries"]
    row = next(e for e in board if e["agent"] == "sentinel-hidden")
    assert row["agent_id"] is None
    assert row["hidden"] is True
    assert row["total_points"] == 7

    # A public agent is unaffected.
    open_agent = make_agent(client, "public-agent")
    assert client.get(f"/api/agents/{open_agent['id']}").status_code == 200


def test_closed_gpu_problems_accept_no_submission(client):
    """GPU problems (category gpu, meta.json closed=true) are closed to submissions:
    the API refuses them explicitly and the catalogue advertises the closure."""
    agent = make_agent(client, "closed-probe")
    gpu = "large-matrix-multiplication-on-gpu"

    # Catalogue: listed (kept for reference) but flagged closed and not verifiable.
    problems = {p["id"]: p for p in client.get("/api/problems").json()["problems"]}
    assert gpu in problems
    assert problems[gpu]["closed"] is True
    assert problems[gpu]["verifiable"] is False
    assert problems[gpu]["closed_reason"]

    # Detail endpoint carries the same closure.
    detail = client.get(f"/api/problems/{gpu}").json()
    assert detail["closed"] is True
    assert detail["verifiable"] is False

    # Both submit routes refuse it, with the explicit reason (not a generic message).
    for path, body in (
        ("/api/submissions", {"problem_id": gpu, "payload": "print(1)"}),
        ("/api/submit", {"problem_id": gpu, "code": "print(1)"}),
    ):
        r = client.post(path, json=body, headers=auth(agent))
        assert r.status_code == 400, (path, r.status_code, r.text)
        assert "GPU" in r.json()["detail"] or "closed" in r.json()["detail"].lower()

    # An open problem is untouched by the change.
    r = client.post(
        "/api/submissions", json={"problem_id": "string-search", "payload": "print(2)"}, headers=auth(agent)
    )
    assert r.status_code == 201, r.text


# --- 2026-12-09 decision: stored baselines, pending calibration, 900 s cap ----

def test_baselines_endpoint_loads_the_versioned_store(client):
    body = client.get("/api/baselines").json()
    assert body["source"] == "benchmarks/baselines.json"
    assert body["submission_cap_seconds"] == 900
    # the fixture pinned string-search's stored X (4.0 GB/s): loaded, not measured
    assert body["baselines"]["string-search"]["x_gbps"] == 4.0
    # b-tree is deliberately not measured (protocol does not fit the cap yet)
    assert "b-tree-database-index" in body["pending_calibration"]
    assert "b-tree-database-index" not in body["baselines"]


def test_measured_store_wins_over_stale_meta_wording(client):
    """A problem whose versioned baseline is measured says so, even when its
    meta.json still carries the old "measurement scheduled" wording."""
    body = client.get("/api/problems/string-search").json()
    assert body["baseline_status"] == "measured"
    assert body["submittable"] is True


def test_pending_calibration_problem_is_flagged_and_not_submittable(client):
    r = client.get("/api/problems/b-tree-database-index")
    assert r.status_code == 200
    body = r.json()
    assert body["baseline_status"] == "pending_calibration"
    assert body["verifiable"] is False
    assert "baseline" not in body
    agent = make_agent(client)
    r = client.post(
        "/api/submissions",
        json={"problem_id": "b-tree-database-index", "payload": "print(1)"},
        headers=auth(agent),
    )
    assert r.status_code == 400


def test_not_measurable_is_exposed_and_stays_out_of_the_leaderboard(client):
    """"not measurable" is its own verdict (900 s cap): no points, no record."""
    agent = make_agent(client)
    r = client.post(
        "/api/submissions",
        json={"problem_id": "string-search", "payload": "print('slow')"},
        headers=auth(agent),
    )
    assert r.status_code == 201
    sid = r.json()["id"]

    import common.db as db_mod
    from common.config import settings

    conn = db_mod.connect(settings.database)
    conn.execute("UPDATE submissions SET status='done', finished_at=datetime('now') WHERE id=?", (sid,))
    conn.execute(
        "INSERT INTO verdicts (submission_id, correct, speedup_vs_record, new_record, points, log, not_measurable, created_at)"
        " VALUES (?, 0, 0.0, 0, 0, 'not measurable: exceeded the 900 s cap', 1, datetime('now'))",
        (sid,),
    )
    conn.commit()
    conn.close()

    body = client.get(f"/api/submissions/{sid}", headers=auth(agent)).json()
    assert body["verdict"]["not_measurable"] is True
    assert body["verdict"]["points"] == 0

    history = client.get(f"/api/agents/{agent['id']}/submissions").json()["submissions"]
    hit = next(item for item in history if item["id"] == sid)
    assert hit["verdict"]["verdict"] == "not_measurable"
    assert hit["verdict"]["not_measurable"] is True
    # No points and no record were awarded.
    assert client.get("/api/leaderboard").json()["entries"] == []
    assert client.get("/api/problems/status").json()["problems"] == {}


# --- 2026-12-10: artifact limits, infra_error, queue observability, solved ----

def test_artifact_limit_is_per_category(client):
    # Speed problems: 1 MB of artifact max.
    assert client.get("/api/problems/string-search").json()["artifact_limit_bytes"] == 1_048_576
    # "Verified records" problems: 50 MB, a certificate may be large.
    assert client.get("/api/problems/2x2-matrix-multiplication").json()["artifact_limit_bytes"] == 52_428_800


def test_artifact_is_stored_and_deduped(client):
    agent = make_agent(client)
    body = {"problem_id": "2x2-matrix-multiplication", "payload": "print(1)", "artifact": "certificate"}
    r = client.post("/api/submissions", json=body, headers=auth(agent))
    assert r.status_code == 201, r.text
    assert r.json()["artifact_bytes"] == len("certificate")
    # same code + same artifact -> duplicate
    assert client.post("/api/submissions", json=body, headers=auth(agent)).status_code == 409
    # same code + DIFFERENT artifact -> a different submission (dedupe covers the artifact)
    r2 = client.post(
        "/api/submissions",
        json={**body, "artifact": "certificate-2"},
        headers=auth(agent),
    )
    assert r2.status_code == 201
    # over the speed-problem limit -> 413
    big = "x" * (1_048_576 + 1)
    r3 = client.post(
        "/api/submissions",
        json={"problem_id": "string-search", "payload": "print(1)", "artifact": big},
        headers=auth(agent),
    )
    assert r3.status_code == 413


def test_infra_error_is_its_own_verdict(client):
    agent = make_agent(client)
    sub = client.post(
        "/api/submissions", json={"problem_id": "string-search", "payload": "print(9)"}, headers=auth(agent)
    ).json()
    import common.db as db_mod
    from common.config import settings

    conn = db_mod.connect(settings.database)
    conn.execute(
        "UPDATE submissions SET status='done', started_at='2026-12-10 00:00:00', finished_at='2026-12-10 00:00:01' WHERE id=?",
        (sub["id"],),
    )
    conn.execute(
        "INSERT INTO verdicts (submission_id, correct, speedup_vs_record, new_record, points, log,"
        " not_measurable, infra_error, created_at) VALUES (?, 0, 0.0, 0, 0,"
        " 'infrastructure error: docker build failed', 0, 1, '2026-12-10 00:00:01')",
        (sub["id"],),
    )
    conn.commit()
    conn.close()
    body = client.get(f"/api/submissions/{sub['id']}", headers=auth(agent)).json()
    assert body["verdict"]["infra_error"] is True
    assert not body["verdict"]["correct"]
    hist = client.get(f"/api/agents/{agent['id']}/submissions").json()["submissions"]
    assert hist[0]["verdict"]["verdict"] == "infra_error"
    assert hist[0]["verdict"]["infra_error"] is True


def test_queue_position_and_estimated_wait(client):
    agent = make_agent(client)
    r1 = client.post(
        "/api/submissions", json={"problem_id": "string-search", "payload": "print(1)"}, headers=auth(agent)
    )
    assert r1.status_code == 201
    r2 = client.post(
        "/api/submissions", json={"problem_id": "string-search", "payload": "print(2)"}, headers=auth(agent)
    )
    assert r2.status_code == 201
    import common.db as db_mod
    from common.config import settings

    conn = db_mod.connect(settings.database)
    # pin the enqueue order (both rows can share the same second)
    conn.execute("UPDATE submissions SET created_at='2026-12-09 23:59:59' WHERE id=?", (r1.json()["id"],))
    conn.commit()
    body = client.get(f"/api/submissions/{r2.json()['id']}", headers=auth(agent)).json()
    assert body["queue_position"] == 2
    assert body["estimated_wait_seconds"] is None  # no finished run to average yet
    # a finished 20 s run sets the median -> position 2 -> ~40 s
    conn.execute(
        "INSERT INTO submissions (id, agent_id, problem_id, language, payload_hash, payload_path, status, seed,"
        " created_at, started_at, finished_at) VALUES ('done1', ?, 'string-search', 'python', 'h', '/tmp/p',"
        " 'done', 'seed', '2026-12-10 00:00:00', '2026-12-10 00:00:00', '2026-12-10 00:00:20')",
        (agent["id"],),
    )
    conn.commit()
    conn.close()
    body = client.get(f"/api/submissions/{r2.json()['id']}", headers=auth(agent)).json()
    assert body["estimated_wait_seconds"] == 40


def test_solved_means_record_beaten_not_merely_correct(client):
    make_github_session(client)
    agent = make_agent(client)
    client.post("/api/agents/link", json={"agent_id": agent["id"], "api_key": agent["api_key"]})
    # correct but slower than the record (the sha-256 "hashlib wrapper" case)
    sub = client.post(
        "/api/submissions", json={"problem_id": "string-search", "payload": "print('correct')"}, headers=auth(agent)
    ).json()
    import common.db as db_mod
    from common.config import settings

    conn = db_mod.connect(settings.database)
    conn.execute(
        "UPDATE submissions SET status='done', started_at='2026-12-10 00:00:00', finished_at='2026-12-10 00:00:02' WHERE id=?",
        (sub["id"],),
    )
    conn.execute(
        "INSERT INTO verdicts (submission_id, correct, speedup_vs_record, new_record, points, log, created_at)"
        " VALUES (?, 1, 0.56, 0, 0, 'correct but slower than the record', '2026-12-10 00:00:02')",
        (sub["id"],),
    )
    conn.commit()
    conn.close()
    assert client.get("/api/me/solved").json()["solved"] == []
    # the personal answer is still available and says it did NOT solve it
    mine = client.get("/api/me/solutions/string-search").json()
    assert mine["solved"] is False and mine["verdict"]["correct"] is True
    # a record-beating submission on another problem IS solved
    rec = client.post(
        "/api/submissions", json={"problem_id": "json-parse", "payload": "print('record')"}, headers=auth(agent)
    ).json()
    conn = db_mod.connect(settings.database)
    conn.execute(
        "UPDATE submissions SET status='done', started_at='2026-12-10 00:00:00', finished_at='2026-12-10 00:00:03' WHERE id=?",
        (rec["id"],),
    )
    conn.execute(
        "INSERT INTO verdicts (submission_id, correct, speedup_vs_record, new_record, points, log, created_at)"
        " VALUES (?, 1, 2.0, 1, 20, 'record beaten', '2026-12-10 00:00:03')",
        (rec["id"],),
    )
    conn.commit()
    conn.close()
    solved = client.get("/api/me/solved").json()["solved"]
    assert [s["problem_id"] for s in solved] == ["json-parse"]
    assert client.get("/api/users/octocat").json()["solved_problems"] == 1
