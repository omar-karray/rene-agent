"""The signed-in person, for the account menu of both top bars: `GET /me`.

Behind the gate (René's own, ADR-122, `app/auth/`, Traefik's forward-auth) each request it lets through
carries `Remote-User` and, beside it, `Remote-Name`, `Remote-Email` and `Remote-Groups` (comma-separated);
Traefik deletes any a client sent first (`infra/prod/traefik/dynamic.yml`,
`tests/platform/test_prod_gate.py`). They are read here the way `current_user` reads `Remote-User`
(`scope.py`): from the raw headers, never declared as header parameters (the OpenAPI schema does not invite
clients to send them); a header sent twice is refused (400). The gate sends the name and e-mail
percent-encoded in UTF-8 (« Hélène » arrives as « H%C3%A9l%C3%A8ne »): decoded here. Without `Remote-User`
there is no gate (`AUTH_GATE=off`, the loopback entry point, the stack's network): the person is `local`, the
other headers are ignored. `gated` tells the web whether « Se déconnecter » ends a session
(`POST /api/auth/sign-out`) or only shows the sign-in.

`can_act` says whether the person may launch and change things from the developer console (`roles.is_admin`,
ADR-107): the web greys the console's actions from it rather than reimplementing the rule; the API refuses
them anyway.
"""

from urllib.parse import unquote

from fastapi import APIRouter, Request
from pydantic import BaseModel

from app.activity.roles import gate_groups, is_admin
from app.activity.scope import LOCAL, REMOTE_EMAIL, REMOTE_NAME, REMOTE_USER, clean_username, gate_header

router = APIRouter(tags=["activity"])

TEXT_CHARS = 128  # a display name or an e-mail address, as the menu shows it


class Me(BaseModel):
    username: str  # `local` without a gate
    name: str | None  # the users file's display name
    email: str | None
    groups: list[str]  # the users file's groups (`admins`, `reviewers`), in the gate's order
    gated: bool  # signed in through the gate: « Se déconnecter » ends a session
    can_act: bool  # may launch and change things from the console: an admin, or `local` (ADR-107)


def clean_text(raw: str | None) -> str | None:
    """The gate's percent-encoded UTF-8 (`app/auth/gate.py::remote_headers`) as text: printable characters,
    trimmed, at most `TEXT_CHARS`; empty → None."""
    printable = "".join(c for c in unquote(raw or "") if c.isprintable()).strip()
    return printable[:TEXT_CHARS] or None


def me_of(request: Request) -> Me:
    headers = request.headers
    username = gate_header(headers.getlist(REMOTE_USER), REMOTE_USER)
    if username is None:
        return Me(username=LOCAL, name=None, email=None, groups=[], gated=False, can_act=True)
    name = gate_header(headers.getlist(REMOTE_NAME), REMOTE_NAME, comma=True)  # « Doe, Jane » is a name
    email = gate_header(headers.getlist(REMOTE_EMAIL), REMOTE_EMAIL)
    return Me(
        username=clean_username(username),
        name=clean_text(name),
        email=clean_text(email),
        groups=[group[:TEXT_CHARS] for group in gate_groups(request)],
        gated=True,
        can_act=is_admin(request),
    )


@router.get("/me")
async def me(request: Request) -> Me:
    """The signed-in person (name, e-mail, groups) and what they may do; `local` without a gate."""
    return me_of(request)
