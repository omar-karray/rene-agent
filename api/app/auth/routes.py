"""The gate's HTTP face (ADR-122): sign in, sign out, who is signed in, and Traefik's forward-auth.

    POST /auth/sign-in    {username, password, remember, returnTo}: 200 {redirect} + the session cookie (the
                          session behind the cookie sent, if any, ends); 401 {code: invalid}; 429 {code:
                          locked | throttled, retry_after} + Retry-After; 503 {code: busy, retry_after} +
                          Retry-After; 403 {code: origin}; 409 {code: gate_off}
    POST /auth/sign-out   the session deleted, the cookie cleared: 200 {signed_out: true}; 403 {code: origin}
    GET  /auth/session    {gate, signed_in, username, name, group}: the sign-in page's « who is here »
    GET  /auth/forward    Traefik's question (`X-Forwarded-Host/-Uri/-Method`): 200 + `Remote-*`; 302 to the
                          sign-in page for a page load; 401 {code: session_required}; 403 {code: denied}

The bodies carry codes, never sentences: the web words them in its dictionaries. Behind Traefik these are
`/api/auth/…` (the prefix is stripped); the forward is asked on the stack's network (`http://copilot-api:8000`),
and the rules table refuses it through the public entry.

**The Origin check.** Signing in and out are POSTs a page of another site could send: both are refused unless
the `Origin` header is René's own (`WEB_PUBLIC_URL`'s). The cookie is `SameSite=Lax` and `HttpOnly` besides,
and over https `Secure` and named `__Secure-rene_auth` (`gate.cookie_name`). Every other write of the API is
checked by `guard.py`.

**One regulator per process** (`REGULATOR`): the locks, the argon2 slots and the sweep's clock are shared by
every request, while the `Gate` around them is made per request.
"""

from datetime import timedelta
from typing import Annotated, Any
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.auth.gate import (
    Asked,
    Gate,
    Refusal,
    Refused,
    cookie_name,
    forward,
    remote_headers,
    safe_return,
    sign_in,
    sign_out,
    signed_in,
)
from app.auth.guard import origin_of
from app.auth.passwords import MAX_PASSWORD, Passwords
from app.auth.policy import Policy, real_clock
from app.auth.regulation import Regulator
from app.auth.rules import names_of
from app.auth.store import SqlAuthStore
from app.core.settings import Settings, get_settings
from app.db.session import get_sessionmaker

router = APIRouter(prefix="/auth", tags=["auth"])

PASSWORDS = Passwords()  # one per process: its stand-in digest is made once
REGULATOR = Regulator()  # one per process: the sign-ins' locks, argon2 slots and sweep clock


def policy_of(settings: Settings) -> Policy:
    return Policy(
        session=timedelta(hours=settings.auth_session_hours),
        inactivity=timedelta(minutes=settings.auth_inactivity_minutes),
        remember=timedelta(days=settings.auth_remember_days),
    )


def get_gate(settings: Annotated[Settings, Depends(get_settings)]) -> Gate:
    """The live gate: Postgres, argon2id, the wall clock. The tests override this one dependency."""
    return Gate(
        store=SqlAuthStore(get_sessionmaker()),
        passwords=PASSWORDS,
        clock=real_clock,
        policy=policy_of(settings),
        names=names_of(settings),
        on=settings.auth_gate == "on",
        regulator=REGULATOR,
    )


LiveGate = Annotated[Gate, Depends(get_gate)]
LiveSettings = Annotated[Settings, Depends(get_settings)]


def coded(status: int, code: str, **extra: Any) -> JSONResponse:
    return JSONResponse({"code": code, **extra}, status_code=status)


def same_origin(request: Request, settings: Settings) -> bool:
    origin = request.headers.get("origin")
    return origin is not None and origin.lower() == origin_of(settings.web_public_url)


def secure(settings: Settings) -> bool:
    return urlsplit(settings.web_public_url).scheme == "https"


def session_cookie(settings: Settings) -> str:
    """The cookie's name for this site: `__Secure-rene_auth` over https, `rene_auth` locally."""
    return cookie_name("https" if secure(settings) else "http")


def set_cookie(response: Response, token: str, max_age: int | None, settings: Settings) -> None:
    response.set_cookie(
        session_cookie(settings),
        token,
        max_age=max_age,  # None: a browser-session cookie, as without « rester connecté »
        path="/",
        domain=settings.auth_cookie_domain.strip().lstrip(".") or None,  # none: host-only (the local stack)
        secure=secure(settings),
        httponly=True,
        samesite="lax",
    )


def clear_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        session_cookie(settings),
        path="/",
        domain=settings.auth_cookie_domain.strip().lstrip(".") or None,
        secure=secure(settings),
        httponly=True,
        samesite="lax",
    )


def client_address(request: Request) -> str:
    """The client's IP as Traefik passed it (uvicorn reads `X-Forwarded-For` behind the proxy)."""
    return (request.client.host if request.client else "")[:64]


class SignIn(BaseModel):
    username: str = Field(max_length=254)
    password: str = Field(max_length=MAX_PASSWORD)
    remember: bool = False
    returnTo: str | None = Field(default=None, max_length=4096)


@router.post("/sign-in")
async def sign_in_route(body: SignIn, request: Request, gate: LiveGate, settings: LiveSettings) -> Response:
    """A new session for the right name and password, its cookie, and where to go next."""
    if not same_origin(request, settings):
        return coded(403, "origin")
    if not gate.on:
        return coded(409, "gate_off")
    presented = request.cookies.get(session_cookie(settings))
    outcome = await sign_in(
        gate, body.username, body.password, body.remember, client_address(request), presented
    )
    if isinstance(outcome, Refused):
        if outcome.retry_after is None:
            return coded(401, outcome.code.value)
        status = 503 if outcome.code is Refusal.BUSY else 429
        refused = coded(status, outcome.code.value, retry_after=outcome.retry_after)
        refused.headers["Retry-After"] = str(outcome.retry_after)
        return refused
    answer = JSONResponse({"redirect": safe_return(body.returnTo, gate.names)})
    lifetime = int((outcome.times.expires_at - outcome.times.created_at).total_seconds())
    set_cookie(answer, outcome.token, lifetime if outcome.times.remember else None, settings)
    return answer


@router.post("/sign-out")
async def sign_out_route(request: Request, gate: LiveGate, settings: LiveSettings) -> Response:
    """The session ends (its row deleted) and the cookie is cleared, signed in or not."""
    if not same_origin(request, settings):
        return coded(403, "origin")
    await sign_out(gate, request.cookies.get(session_cookie(settings)))
    answer = JSONResponse({"signed_out": True})
    clear_cookie(answer, settings)
    return answer


class SessionView(BaseModel):
    gate: bool  # AUTH_GATE is on
    signed_in: bool
    username: str | None
    name: str | None
    group: str | None


@router.get("/session")
async def session_route(request: Request, gate: LiveGate, settings: LiveSettings) -> SessionView:
    """Who the cookie signs in, read by the API itself (the route is open: no `Remote-*` header comes)."""
    token = request.cookies.get(session_cookie(settings))
    account = await signed_in(gate, token) if gate.on else None
    return SessionView(
        gate=gate.on,
        signed_in=account is not None,
        username=account.username if account else None,
        name=account.display_name if account else None,
        group=account.group.value if account else None,
    )


def is_navigation(request: Request, path: str) -> bool:
    """A browser loading a page (redirected to the sign-in page), not a script's call (answered 401)."""
    if request.headers.get("x-forwarded-method", "GET").upper() not in {"GET", "HEAD"}:
        return False
    if path.startswith("/api/"):
        return False
    mode = request.headers.get("sec-fetch-mode")
    if mode is not None:
        return mode == "navigate"
    return "text/html" in request.headers.get("accept", "")


@router.get("/forward")
async def forward_route(request: Request, gate: LiveGate, settings: LiveSettings) -> Response:
    """Traefik's forward-auth: may the original request pass, and as whom."""
    headers = request.headers
    uri = headers.get("x-forwarded-uri", "/")
    asked = Asked(
        host=headers.get("x-forwarded-host", ""),
        uri=uri,
        method=headers.get("x-forwarded-method", "GET"),
        token=request.cookies.get(session_cookie(settings)),
        navigation=is_navigation(request, urlsplit(uri).path),
    )
    verdict = await forward(gate, asked)
    if verdict.status == 302 and verdict.location:
        return Response(status_code=302, headers={"Location": verdict.location, "Cache-Control": "no-store"})
    if verdict.status != 200:
        return coded(verdict.status, verdict.code or "denied")
    return Response(status_code=200, headers=dict(remote_headers(verdict.person)) if verdict.person else None)
