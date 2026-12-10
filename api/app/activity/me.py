"""The signed-in person, for the account menu of both top bars: `GET /me`.

In production the gate (Authelia, ADR-071) sets `Remote-User` and, beside it, `Remote-Name`, `Remote-Email`
and `Remote-Groups` (comma-separated) on every request it lets through; Traefik deletes any a client sent
first (`infra/prod/traefik/dynamic.yml`, `tests/platform/test_prod_gate.py`). They are read here the way
`current_user` reads `Remote-User` (`scope.py`): from the raw headers, never declared as header parameters
(the OpenAPI schema does not invite clients to send them), and a header sent twice is refused (400).
Without `Remote-User` there is no gate: the person is `local`, the other headers are ignored, and there is no
sign-out.

`can_act` says whether the person may launch and change things from the developer console (`roles.is_admin`,
ADR-107): the web greys the console's actions from it rather than reimplementing the rule; the API refuses
them anyway.

The sign-out link is Authelia's portal page `/logout` (`AUTH_PUBLIC_URL`), with `rd` = René's public address
(`WEB_PUBLIC_URL`): Authelia ends the session, then sends the browser back to René only when that address is
inside the session cookie's domain (its « safe redirection » check), else to its own portal. Back on René, the
gate asks the person to sign in again.
"""

from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from app.activity.roles import gate_groups, is_admin
from app.activity.scope import LOCAL, REMOTE_EMAIL, REMOTE_NAME, REMOTE_USER, clean_username, gate_header
from app.core.settings import Settings, get_settings

router = APIRouter(tags=["activity"])

TEXT_CHARS = 128  # a display name or an e-mail address, as the menu shows it


class Me(BaseModel):
    username: str  # `local` without a gate
    name: str | None  # the users file's display name
    email: str | None
    groups: list[str]  # the users file's groups (`admins`, `reviewers`), in the gate's order
    gated: bool  # signed in through the gate
    logout_url: str | None  # Authelia's sign-out, back to René; None without a gate or a configured portal
    can_act: bool  # may launch and change things from the console: an admin, or `local` (ADR-107)


def clean_text(raw: str | None) -> str | None:
    """Printable characters, trimmed, at most `TEXT_CHARS`; empty → None."""
    printable = "".join(c for c in raw or "" if c.isprintable()).strip()
    return printable[:TEXT_CHARS] or None


def logout_url(settings: Settings) -> str | None:
    portal = settings.auth_public_url.strip().rstrip("/")
    if not portal:
        return None
    return f"{portal}/logout?{urlencode({'rd': settings.web_public_url.strip().rstrip('/') + '/'})}"


def me_of(request: Request, settings: Settings) -> Me:
    headers = request.headers
    username = gate_header(headers.getlist(REMOTE_USER), REMOTE_USER)
    if username is None:
        return Me(
            username=LOCAL, name=None, email=None, groups=[], gated=False, logout_url=None, can_act=True
        )
    name = gate_header(headers.getlist(REMOTE_NAME), REMOTE_NAME, comma=True)  # « Doe, Jane » is a name
    email = gate_header(headers.getlist(REMOTE_EMAIL), REMOTE_EMAIL)
    return Me(
        username=clean_username(username),
        name=clean_text(name),
        email=clean_text(email),
        groups=[group[:TEXT_CHARS] for group in gate_groups(request)],
        gated=True,
        logout_url=logout_url(settings),
        can_act=is_admin(request),
    )


@router.get("/me")
async def me(request: Request, settings: Annotated[Settings, Depends(get_settings)]) -> Me:
    """The signed-in person (name, e-mail, groups) and their sign-out link; `local` without a gate."""
    return me_of(request, settings)
