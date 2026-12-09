"""What the signed-in person may do: the developer console is read-only for reviewers (ADR-107).

The gate (Authelia) names each person's groups in `Remote-Groups`, from its users file: `admins` (the
owner) and `reviewers` (outside evaluators). A reviewer reads everything the console shows and tests René in
the chat, but launches and changes nothing from the console: no run, reset, seed, generation, bench or eval
launch, no model, provider or storage switch, no check that writes. The product's screens (the PO's
approvals, renames, pushes) are not restricted here.

**Enforced in the API, not only in the web.** The web greys the console's buttons from `GET /me`'s `can_act`;
a request sent by hand gets the same 403 here. `tests/test_console_read_only.py` walks every route of the app:
each one that is not a read is guarded by one of these dependencies or named, with its reason, in an
allowlist, so a console action added without a guard fails `make test`.

**Without a gate** (the local stack, the tests, the stack's own network: Plane's webhooks) there is no
`Remote-User`: the person is `local`, with every right, as before. **Behind the gate the rule fails closed:**
a person in no group, or in another group than `admins`, is not an admin.

- `is_admin`: the rule (also `GET /me`'s `can_act`).
- `require_admin`: the dependency on one route (any method); `AdminOnly`, the same for `dependencies=[…]`.
- `require_admin_to_write`: the dependency on a whole console router (`app/main.py`): its reads stay open,
  every other method is an admin's.
"""

from fastapi import Depends, HTTPException, Request

from app.activity.scope import REMOTE_GROUPS, REMOTE_USER, gate_header, gate_username

ADMINS = "admins"  # the users file's group that may act everywhere (`infra/prod/authelia/users.example.yml`)
READS = frozenset({"GET", "HEAD", "OPTIONS"})
READ_ONLY = "read-only account: console actions are for admins"


def gate_groups(request: Request) -> list[str]:
    """The gate's groups for this request, trimmed, deduplicated, in its order; [] without the header."""
    raw = gate_header(request.headers.getlist(REMOTE_GROUPS), REMOTE_GROUPS, comma=True) or ""
    cleaned = ("".join(c for c in part if c.isprintable()).strip() for part in raw.split(","))
    return list(dict.fromkeys(group for group in cleaned if group))


def is_admin(request: Request) -> bool:
    """True without a gate (`local`), or when the gate puts the person in `admins`; false otherwise."""
    if gate_username(request.headers.getlist(REMOTE_USER)) is None:
        return True
    return ADMINS in gate_groups(request)


async def require_admin(request: Request) -> None:
    """403 for anyone but an admin. Async: FastAPI awaits it in the request's task, no worker thread."""
    if not is_admin(request):
        raise HTTPException(status_code=403, detail=READ_ONLY)


async def require_admin_to_write(request: Request) -> None:
    """A console router's guard: its reads are open to every signed-in person, the rest is an admin's."""
    if request.method not in READS:
        await require_admin(request)


AdminOnly = Depends(require_admin)
