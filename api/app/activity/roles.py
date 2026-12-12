"""What the signed-in person may do: the developer console is read-only for reviewers (ADR-107).

The gate (René's own, ADR-122, `app/auth/`) names each person's group in `Remote-Groups`, from their account:
`admins` (the owner) and `reviewers` (outside evaluators). A reviewer reads everything the console shows and
tests René in the chat, but launches and changes nothing from the console: no run, reset, seed, generation,
bench or eval launch, no model, provider or storage switch, no check that writes. The product's screens (the
PO's approvals, renames, pushes) are not restricted here.

**Enforced in the API, not only in the web.** The web greys the console's buttons from `GET /me`'s `can_act`;
a request sent by hand gets the same 403 here. `tests/console/test_read_only.py` walks every route of the app:
each one that is not a read is guarded by one of these dependencies or named, with its reason, in an
allowlist, so a console action added without a guard fails `make test`.

**Without a gate** (`AUTH_GATE=off`: the ungated local stack, the tests) there is no `Remote-User`: the
person is `local`, with every right, as before. **With the gate on, the rule fails closed:** a request with no
`Remote-User` is anonymous, not `local` (the security review, 2026-12-12: it came from the stack's network, or
through one of the gate's open routes), and is no admin; nor is a person in no group, or in another group than
`admins`. The loopback `ops` entry point names its requests itself (`Remote-User: ops`, `Remote-Groups:
admins`, Traefik's `ops-identity` middleware after the strip), so scripts and the console on `:8081` keep
their rights. Anonymous writes are refused before any route by `app/auth/guard.py`.

- `is_admin`: the rule (also `GET /me`'s `can_act`), given whether the gate is on.
- `require_admin`: the dependency on one route (any method); `AdminOnly`, the same for `dependencies=[…]`.
- `require_admin_to_write`: the dependency on a whole console router (`app/main.py`): its reads stay open,
  every other method is an admin's.
"""

from typing import Annotated

from fastapi import Depends, HTTPException, Request

from app.activity.scope import REMOTE_GROUPS, REMOTE_USER, gate_header, gate_username
from app.core.settings import Settings, get_settings

ADMINS = "admins"  # the group that may act everywhere (`app/db/models.py::AuthGroup`)
READS = frozenset({"GET", "HEAD", "OPTIONS"})
READ_ONLY = "read-only account: console actions are for admins"


def gate_groups(request: Request) -> list[str]:
    """The gate's groups for this request, trimmed, deduplicated, in its order; [] without the header."""
    raw = gate_header(request.headers.getlist(REMOTE_GROUPS), REMOTE_GROUPS, comma=True) or ""
    cleaned = ("".join(c for c in part if c.isprintable()).strip() for part in raw.split(","))
    return list(dict.fromkeys(group for group in cleaned if group))


def gate_is_on(settings: Settings) -> bool:
    return settings.auth_gate == "on"


def is_admin(request: Request, gated: bool) -> bool:
    """With the gate off and no `Remote-User`: `local`, an admin. Otherwise only a person the gate (or the
    `ops` entry point) puts in `admins`: never an anonymous request while the gate is on."""
    if gate_username(request.headers.getlist(REMOTE_USER)) is None:
        return not gated
    return ADMINS in gate_groups(request)


def is_admin_here(request: Request) -> bool:
    """`is_admin` with the gate's setting read here: for a caller that is no FastAPI dependency (the
    console kit's plug, `app/console/catalog.py`)."""
    return is_admin(request, gate_is_on(get_settings()))


LiveSettings = Annotated[Settings, Depends(get_settings)]


async def require_admin(request: Request, settings: LiveSettings) -> None:
    """403 for anyone but an admin. Async: FastAPI awaits it in the request's task, no worker thread."""
    if not is_admin(request, gate_is_on(settings)):
        raise HTTPException(status_code=403, detail=READ_ONLY)


async def require_admin_to_write(request: Request, settings: LiveSettings) -> None:
    """A console router's guard: its reads are open to every signed-in person, the rest is an admin's."""
    if request.method not in READS:
        await require_admin(request, settings)


AdminOnly = Depends(require_admin)
