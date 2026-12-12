"""Every write the API takes, checked before its route runs (ADR-122, the security review of 2026-12-12).

One dependency on the whole app (`app/main.py`, beside `current_user`), so no route can forget it. It looks at
unsafe methods only (POST, PUT, PATCH, DELETE); reads pass as before.

1. **A person, when the gate is on.** A write must carry the `Remote-User` that the gate (or the loopback
   `ops` entry point, `Remote-User: ops`) set. Without one it came from the stack's network, or through one of
   the gate's open routes: 403 `session_required`. With `AUTH_GATE=off` (the ungated stack, the tests)
   nothing changes.
2. **From René's own pages (CSRF).** Plane and Mailpit are served from sibling names of the same site, so the
   `SameSite=Lax` cookie alone does not stop a page there from posting to René. A browser says where a
   request comes from; a write passes when `Origin` is René's own (`WEB_PUBLIC_URL`'s) or `Sec-Fetch-Site`
   is `same-origin` (the console on `:8081` is the latter), else 403 `origin`. A request with neither header
   is not a browser's: a script through `ops` (`make e2e`, `restore.sh`), the tests. It passes, because rule
   1 has already asked for the gate's person (or the gate is off). The web makes no server-side call to the
   API (no server action, no `API_INTERNAL_URL` read): every write comes from the browser, same origin.

Routes that prove who calls them by other means are outside both rules, each with its reason (`SELF_CHECKED`).
"""

from typing import Annotated
from urllib.parse import urlsplit

from fastapi import Depends, HTTPException, Request
from fastapi.routing import APIRoute

from app.activity.scope import REMOTE_USER, gate_username
from app.core.settings import Settings, get_settings

SAFE = frozenset({"GET", "HEAD", "OPTIONS"})
SELF_CHECKED = {  # route path (as declared, without `/api`) → how it checks its caller itself
    "/auth/sign-in": "anonymous by nature; its own Origin check (app/auth/routes.py)",
    "/auth/sign-out": "its own Origin check; signing out needs no session",
    "/webhooks/plane": "Plane's worker, from the stack's network; its HMAC signature (backlog/webhooks.py)",
}


def origin_of(url: str) -> str:
    parts = urlsplit(url.strip())
    return f"{parts.scheme}://{parts.netloc}".lower()


def refusal(request: Request, settings: Settings) -> str | None:
    """Why this write is refused (`session_required`, `origin`), or None."""
    if request.method in SAFE:
        return None
    route = request.scope.get("route")
    if isinstance(route, APIRoute) and route.path in SELF_CHECKED:
        return None
    signed = gate_username(request.headers.getlist(REMOTE_USER)) is not None
    if settings.auth_gate == "on" and not signed:
        return "session_required"
    origin = request.headers.get("origin")
    fetch_site = request.headers.get("sec-fetch-site")
    if origin is None and fetch_site is None:
        return None  # not a browser: rule 1 vouched for it
    if fetch_site == "same-origin" or (origin or "").lower() == origin_of(settings.web_public_url):
        return None
    return "origin"


async def guard_writes(request: Request, settings: Annotated[Settings, Depends(get_settings)]) -> None:
    """403 with a code for a write the rules refuse. Async: no worker thread for a header check."""
    if code := refusal(request, settings):
        raise HTTPException(status_code=403, detail={"code": code})
