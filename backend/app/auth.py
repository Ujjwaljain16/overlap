"""Who is asking. Locally there is one user; hosted, a Supabase Auth session token, verified here.

Tokens are checked against the project's published signing keys (JWKS): signature, expiry, audience and
issuer. Nothing is trusted from the browser beyond the token itself; the user's email, when needed for a test
send, comes from a server-side lookup (see recipient_for), not from a token claim.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import httpx
import jwt
from fastapi import HTTPException, Request

from app.config import Settings
from app.db import LOCAL_USER


@dataclass(frozen=True)
class Identity:
    user_id: str
    anonymous: bool
    token: str | None = None


LOCAL = Identity(LOCAL_USER, anonymous=False)


@lru_cache(maxsize=4)
def _jwks(url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(url, cache_keys=True, lifespan=3600, timeout=10)


def signing_key(settings: Settings, token: str) -> object:
    return _jwks(f"{settings.supabase_url}/auth/v1/.well-known/jwks.json").get_signing_key_from_jwt(token).key


def verify(settings: Settings, token: str) -> Identity:
    claims = jwt.decode(token, signing_key(settings, token), algorithms=["ES256", "RS256"],
                        audience="authenticated", issuer=f"{settings.supabase_url}/auth/v1",
                        options={"require": ["exp", "sub", "aud", "iss"]})
    return Identity(str(claims["sub"]), anonymous=bool(claims.get("is_anonymous")), token=token)


def current_user(request: Request) -> Identity:
    settings: Settings = request.app.state.settings
    if settings.auth_mode == "none":
        return LOCAL
    header = request.headers.get("authorization", "")
    if not header.lower().startswith("bearer "):
        raise HTTPException(401, "Sign in to continue")
    try:
        return verify(settings, header[7:].strip())
    except (jwt.PyJWTError, jwt.PyJWKClientError) as exc:
        raise HTTPException(401, "Your session has expired or isn't valid: sign in again") from exc


def recipient_for(settings: Settings, who: Identity, transport: httpx.BaseTransport | None = None) \
        -> tuple[str | None, str]:
    """Where a test email may go, and why. None means: store it in the outbox only, deliver nothing.

    Locally it is TEST_INBOX. Hosted it is the signed-in user's own email, read from Supabase Auth on the
    server and used only if confirmed; demo (anonymous) sessions, unconfirmed emails and any lookup failure
    fall back to the outbox."""
    if settings.auth_mode == "none":
        return settings.test_inbox, "your TEST_INBOX"
    if who.anonymous or not who.token:
        return None, "demo sessions keep test emails in the outbox; sign in with Google to receive them"
    try:
        with httpx.Client(timeout=10, transport=transport) as client:
            r = client.get(f"{settings.supabase_url}/auth/v1/user",
                           headers={"apikey": settings.supabase_anon_key, "Authorization": f"Bearer {who.token}"})
    except httpx.HTTPError:
        return None, "couldn't confirm your email just now, so the test stays in the outbox"
    if r.status_code != 200:
        return None, "couldn't confirm your email just now, so the test stays in the outbox"
    data = r.json()
    email, confirmed = data.get("email"), data.get("email_confirmed_at")
    if data.get("id") != who.user_id or not email or not confirmed:
        return None, "your sign-in email isn't confirmed, so the test stays in the outbox"
    return email, "your own sign-in email"
