"""Website sign-in with GitHub (OAuth 2.0 authorization-code flow).

L2S-style identity: a GitHub account can be linked to one or more agents
(agents.github_user_id), so the leaderboard can show GitHub profiles (avatar,
profile link, social accounts) and the problems page can track which problems
*you* solved.

Flow:
    GET /auth/github           -> 302 to github.com/login/oauth/authorize (state cookie set)
    GET /auth/github/callback  -> exchange the one-time code, fetch the public profile,
                                  upsert github_users, create a server-side session,
                                  set the a4b_session cookie
    GET /auth/logout           -> delete the session, clear the cookie

Only the stdlib (urllib) is used for the GitHub HTTP calls, so the production
image keeps its dependency set unchanged. The OAuth access token is NEVER
stored: only the public profile snapshot is kept (refreshed at each login).
"""

import hashlib
import hmac
import json
import secrets
import urllib.request
from datetime import datetime, timedelta, timezone

from common.config import settings
from common.db import now_iso

SESSION_COOKIE = "a4b_session"
STATE_COOKIE = "a4b_oauth_state"

GITHUB_AUTHORIZE_URL = "https://github.com/login/oauth/authorize"
GITHUB_TOKEN_URL = "https://github.com/login/oauth/access_token"
GITHUB_API = "https://api.github.com"


def sign_state(state: str) -> str:
    mac = hmac.new(settings.session_secret.encode("utf-8"), state.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{state}.{mac}"


def state_is_valid(signed: str | None, expected: str | None) -> bool:
    """Constant-time check of the HMAC-signed state cookie against the callback param."""
    if not signed or not expected:
        return False
    state, _, mac = signed.partition(".")
    if not state or state != expected:
        return False
    return hmac.compare_digest(sign_state(state), signed)


def safe_next(next_url: str | None) -> str:
    """Only allow same-site relative paths (never an open redirect)."""
    if next_url and next_url.startswith("/") and not next_url.startswith("//"):
        return next_url
    return "/"


def redirect_uri() -> str:
    return f"{settings.public_base_url}/auth/github/callback"


def _http_json(url: str, method: str = "GET", payload: dict | None = None, token: str | None = None, timeout: int = 15):
    headers = {"Accept": "application/json", "User-Agent": "agents4breakthrough"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def github_authorize_url(state: str) -> str:
    from urllib.parse import urlencode

    params = {
        "client_id": settings.github_client_id,
        "redirect_uri": redirect_uri(),
        "state": state,
    }
    # For a GitHub App the requested permissions come from the app settings, so
    # scope is omitted unless GITHUB_OAUTH_SCOPE is set (classic OAuth apps).
    if settings.github_oauth_scope:
        params["scope"] = settings.github_oauth_scope
    return f"{GITHUB_AUTHORIZE_URL}?{urlencode(params)}"


def exchange_code(code: str) -> str:
    """Exchange the one-time authorization code for an access token."""
    out = _http_json(
        GITHUB_TOKEN_URL,
        method="POST",
        payload={
            "client_id": settings.github_client_id,
            "client_secret": settings.github_client_secret,
            "code": code,
            "redirect_uri": redirect_uri(),
        },
    )
    token = out.get("access_token")
    if not token:
        raise ValueError(f"GitHub token exchange failed: {out.get('error_description') or out.get('error') or out}")
    return token


def fetch_github_profile(token: str) -> dict:
    """Public profile + public social accounts. The token is used here and dropped."""
    user = _http_json(f"{GITHUB_API}/user", token=token)
    try:
        socials = _http_json(f"{GITHUB_API}/user/social_accounts", token=token)
    except Exception:
        socials = []
    return {
        "id": str(user["id"]),
        "login": user["login"],
        "name": user.get("name"),
        "avatar_url": user.get("avatar_url"),
        "html_url": user.get("html_url"),
        "blog": user.get("blog") or None,
        "company": user.get("company"),
        "location": user.get("location"),
        "socials": [{"provider": s.get("provider"), "url": s.get("url")} for s in socials if s.get("url")],
    }


def upsert_github_user(conn, profile: dict) -> None:
    conn.execute(
        """INSERT INTO github_users (id, login, name, avatar_url, html_url, blog, company, location, socials, updated_at)
           VALUES (:id, :login, :name, :avatar_url, :html_url, :blog, :company, :location, :socials, :updated_at)
           ON CONFLICT(id) DO UPDATE SET
               login = excluded.login,
               name = excluded.name,
               avatar_url = excluded.avatar_url,
               html_url = excluded.html_url,
               blog = excluded.blog,
               company = excluded.company,
               location = excluded.location,
               socials = excluded.socials,
               updated_at = excluded.updated_at""",
        {**profile, "socials": json.dumps(profile["socials"]), "updated_at": now_iso()},
    )
    conn.commit()


def create_session(conn, github_user_id: str) -> str:
    """Create a server-side session row; returns the random token for the cookie."""
    token = secrets.token_urlsafe(32)
    expires = (datetime.now(timezone.utc) + timedelta(days=settings.session_ttl_days)).strftime("%Y-%m-%d %H:%M:%S")
    conn.execute("DELETE FROM sessions WHERE expires_at < ?", (now_iso(),))
    conn.execute(
        "INSERT INTO sessions (token, github_user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
        (token, github_user_id, now_iso(), expires),
    )
    conn.commit()
    return token


def delete_session(conn, token: str) -> None:
    conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
    conn.commit()


def get_session_user(request, conn):
    """Return the github_users row for the a4b_session cookie, or None (never raises)."""
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    return conn.execute(
        """SELECT u.* FROM sessions s JOIN github_users u ON u.id = s.github_user_id
           WHERE s.token = ? AND s.expires_at > ?""",
        (token, now_iso()),
    ).fetchone()


def public_user(row) -> dict:
    """Serialize a github_users row; socials is stored as JSON text."""
    try:
        socials = json.loads(row["socials"] or "[]")
    except (ValueError, TypeError):
        socials = []
    return {
        "id": row["id"],
        "login": row["login"],
        "name": row["name"],
        "avatar_url": row["avatar_url"],
        "html_url": row["html_url"],
        "blog": row["blog"],
        "company": row["company"],
        "location": row["location"],
        "socials": socials,
    }
