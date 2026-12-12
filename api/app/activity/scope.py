"""Who acts, and in which run (René v2 P4, ADR-064): the two facts every event records beside the fact itself.

**Who.** Behind the gate (René's own, ADR-122, `app/auth/`) the person signs in and Traefik's forward-auth
passes their name in the `Remote-User` header; Traefik strips that header from incoming requests, so only the
gate can set it (`docs/PRODUCTION_NOTES.md`,
ARCHITECTURE « Who did it »). Without a gate the person is `local`. One dependency reads the header,
`current_user`, applied to every route (`app/main.py`).

**The trust boundary.** The API cannot tell who wrote a header: it trusts `Remote-User` because the only way
in from outside is Traefik, whose entry points strip every `Remote-*` header a client sends before the gate's
forward-auth sets its own (`infra/prod/traefik/dynamic.yml`, checked by `tests/platform/test_prod_gate.py`);
the loopback `ops` entry point sets `ops` instead. Inside the stack's network the header is not checked
(Plane's webhooks and the health checks come from there, without one); with the gate on, such a request is
anonymous: it reads, but writes nothing (`app/auth/guard.py`) and is no admin (`roles.py`).
What the API does on its side: a request carrying the header twice, or a value with a comma
(two headers folded into one), means something in front let a client's header through: it is refused (400),
never guessed.

**Carried by the task, not passed along.** The person is also the task's *acting user* (a `ContextVar`), and a
run's id its *current run*. asyncio copies the context into every task a request starts, so a run launched in
the background (`graph_runs.GraphRunner`), a chat turn, a story resumed from its card and the graph nodes
inside them all record the person who launched them, and the run they belong to, without every store and
graph passing a name and an id down. Outside a request (`make analysis`, the start-up sweep) the person is
`local`; outside a run there is no current run.

- `current_user`: the dependency (the header, cleaned; also sets the acting user).
- `gate_header`: one gate header, refused when ambiguous (also read by `GET /me`, `app/activity/me.py`).
- `acting_user`, `current_run`: what an event reads when it is written.
- `enter_run`, `leave_run`: set by `app/db/runs.py` when a run opens and closes.
- `enter_thread`, `current_thread` (rev 2 layer 2, L7): the conversation a chat turn runs for, set by
  `assistant.turn.run_turn`. What the turn does (a story drafted, a guided step, a typed « oui ») is recorded
  in that conversation, so its own digest and its live lines leave it out: it said it already. Outside a turn
  (a page, a card's button, a run) there is none, unless the event names one.
- `carried` (rev 2 layer 4b): a fresh context holding only the acting user and the conversation, for a task
  that must start as a root graph (a story's or a bug sheet's draft, `stories/inflight.py`,
  `assistant/tools/writes/bug_sheet.py`): its events still name who asked and where.
"""

from contextvars import Context, ContextVar
from typing import Annotated

from fastapi import Depends, HTTPException, Request

REMOTE_USER = (
    "Remote-User"  # set by the gate (René's, `app/auth/`) through Traefik's forward-auth, nobody else
)
# set beside it by the same gate, stripped from clients by the same middleware (the account menu, `me.py`)
REMOTE_NAME, REMOTE_EMAIL, REMOTE_GROUPS = "Remote-Name", "Remote-Email", "Remote-Groups"
LOCAL = "local"  # the person without a gate (the column's default)
OPS = "ops"  # the loopback `ops` entry point's own name for its requests (Traefik's `ops-identity`)
SYSTEM = "system"  # no person: what the API saw by itself (a backlog changed in Plane)
USERNAME_CHARS = 64  # `activity_event.username`

_acting: ContextVar[str] = ContextVar("acting_user", default=LOCAL)
_run: ContextVar[int | None] = ContextVar("current_run", default=None)
_thread: ContextVar[str | None] = ContextVar("current_thread", default=None)


def clean_username(raw: str | None) -> str:
    """The header as a username: printable characters, trimmed, at most `USERNAME_CHARS`; empty → `local`."""
    printable = "".join(c for c in raw or "" if c.isprintable()).strip()
    return printable[:USERNAME_CHARS] or LOCAL


def acting_user() -> str:
    return _acting.get()


def act_as(username: str | None) -> str:
    """Sets the acting user of this task (and of the tasks it starts from now on); returns it, cleaned."""
    name = clean_username(username)
    _acting.set(name)
    return name


def gate_header(values: list[str], header: str, *, comma: bool = False) -> str | None:
    """The one value the gate set for `header`, or None. Two values mean a client's header got past the strip:
    refused (400), never guessed. So does a comma (a proxy folds repeated headers into one, comma-separated),
    unless the header may hold one (`comma`: a display name, the comma-separated groups)."""
    if len(values) > 1 or (not comma and any("," in value for value in values)):
        raise HTTPException(status_code=400, detail=f"ambiguous {header} header")
    return values[0] if values else None


def gate_username(values: list[str]) -> str | None:
    """The one `Remote-User` the gate set, or None without a gate."""
    return gate_header(values, REMOTE_USER)


async def current_user(request: Request) -> str:
    """The signed-in person: the gate's `Remote-User`, `local` without one. Async on purpose: FastAPI awaits
    it in the request's own task, so the acting user it sets reaches the endpoint and every task it starts (a
    sync dependency would run in a worker thread, and its context would be lost). Read from the raw headers,
    not declared as a header parameter: the OpenAPI schema does not invite clients to send it."""
    return act_as(gate_username(request.headers.getlist(REMOTE_USER)))


CurrentUser = Annotated[str, Depends(current_user)]


def current_run() -> int | None:
    return _run.get()


def enter_run(run_id: int) -> None:
    """The run this task now works for: the events written in it carry its id."""
    _run.set(run_id)


def leave_run(run_id: int) -> None:
    """The run is closed: later events of this task belong to no run (unless another one opened since)."""
    if _run.get() == run_id:
        _run.set(None)


def current_thread() -> str | None:
    return _thread.get()


def enter_thread(thread_id: str) -> None:
    """The conversation this task now works for (a chat turn's task): the events written in it carry it."""
    _thread.set(thread_id)


def carried() -> Context:
    """A fresh context (no run, no graph's config) carrying this task's acting user and conversation."""
    fresh = Context()
    fresh.run(act_as, acting_user())
    if (thread := current_thread()) is not None:
        fresh.run(enter_thread, thread)
    return fresh
