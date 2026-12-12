"""The developer console is read-only for reviewers (ADR-107, `app/activity/roles.py`).

The guard that cannot rot: every route of the app that is not a read is either guarded by one of the role
dependencies or named below, with its reason. A console action added without a guard fails here. Then the
behaviour, through the API's own app: a reviewer (`Remote-User` + `Remote-Groups: reviewers`) gets 403 on
every guarded route; an admin and the local person (no gate) pass; a reviewer still reads and still asks René
in the chat. Offline: fakes only, no model, no database.
"""

import asyncio
import re
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.dependencies.models import Dependant
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from app.activity.roles import READ_ONLY, require_admin, require_admin_to_write
from app.console.checks import CHECKS, CheckBoard, get_board, get_checks, require_admin_to_write_check
from app.core.checks import CheckLine
from app.core.storage import LocalBackend, Storage
from app.main import app
from app.platform.storage import get_storage
from app.runtime.graph_runs import GraphRunner, get_analysis_runner, get_prioritize_runner
from tests.assistant.support.api import connect, follow, thread_of
from tests.assistant.support.chat import STOP, Chat
from tests.console.support.read_only import REVIEWER
from tests.support.fakes import answer_json

ADMIN = {"Remote-User": "owner", "Remote-Groups": "reviewers,admins"}
NO_GROUP = {"Remote-User": "someone"}
READS = {"GET", "HEAD", "OPTIONS"}
GUARDS: set[Callable[..., Any]] = {require_admin, require_admin_to_write, require_admin_to_write_check}

# The writes a reviewer keeps, each with its reason. Everything else that is not a read must be guarded.
OPEN: dict[tuple[str, str], str] = {
    # ── René's sign-in (ADR-122): anyone signs in and out, before any role is known; Origin-checked.
    ("POST", "/auth/sign-in"): "the sign-in itself",
    ("POST", "/auth/sign-out"): "the sign-out itself",
    # ── René's chat: reviewers test the assistant (in the app and on the console's assistant page). The model
    # chosen for a turn is that turn's only (ADR-062), never a global setting.
    ("POST", "/assistant/threads"): "chat",
    ("POST", "/assistant/threads/{thread_id}/messages"): "chat",
    ("DELETE", "/assistant/threads/{thread_id}/turn"): "chat",
    ("PATCH", "/assistant/threads/{thread_id}"): "chat",
    ("DELETE", "/assistant/threads/{thread_id}"): "chat",
    ("PUT", "/assistant/threads/{thread_id}/focus"): "chat",
    ("POST", "/assistant/threads/{thread_id}/skill"): "chat",
    ("PATCH", "/assistant/threads/{thread_id}/skill"): "chat",
    ("DELETE", "/assistant/threads/{thread_id}/skill"): "chat",
    # ── The product's screens (the PO's own decisions): not restricted, the owner decides later (ADR-107).
    ("POST", "/analysis/guided/start"): "product: Flux's guided analysis",
    ("POST", "/analysis/guided/decision"): "product: Flux's guided analysis",
    ("POST", "/analysis/guided/resume"): "product: Flux's guided analysis",
    # Flux's « Recevoir un retour client » (ADR-109): fictional data only, through the generator's own
    # functions (whose console routes stay an admin's); one flow at a time for the whole API.
    ("POST", "/flux/sample"): (
        "product: one fictional feedback written by the generator, for testing René; one at a time"
    ),
    ("POST", "/flux/sample/write"): "product: the tester's own fictional feedback, no model; one at a time",
    ("POST", "/flux/sample/send"): (
        "product: the reviewed fictional feedback, sent; then left unread or analysed (the analysis "
        "starter's own refusals); one at a time"
    ),
    ("DELETE", "/flux/sample"): "product: the PO's fictional feedback discarded, nothing sent",
    # Flux as the PO's inbox: a person marks what they opened, for themself only (`feedback_seen`)
    ("PUT", "/feed/seen"): "product: the reader's own « ouvert » marks, no change to the analysis",
    ("POST", "/changes"): "product: a PO's change",
    ("POST", "/changes/preview"): "product: a change previewed, nothing written",
    ("POST", "/changes/{entry_id}/undo"): "product: a PO's undo",
    ("POST", "/proposals/{proposal_id}/decision"): "product: a PO's decision on René's proposal",
    ("POST", "/prioritize/run"): "product: Priorisation's re-run (also on the console, greyed there)",
    ("POST", "/prioritize/preview"): "product: the what-if, nothing written",
    ("POST", "/prioritize/explain/{request_id}"): "product: « Expliquer »",
    ("POST", "/stories/draft"): "product: a story drafted",
    ("POST", "/stories/batch"): "product: stories drafted in a batch",
    ("POST", "/stories/{story_id}/resume"): "product: the PO's approval (the interrupt, rule 4)",
    ("POST", "/stories/{story_id}/push"): "product: a push to Plane again",
    ("DELETE", "/stories/{story_id}"): "product: the PO deletes a draft or a rejected story (soft, ADR-114)",
    ("POST", "/stories/{story_id}/restore"): "product: the delete's undo (ADR-114)",
    ("POST", "/digest/send"): "product: Home's weekly digest",
    # ── Neither: their own protection, or no change.
    ("POST", "/webhooks/plane"): "Plane's webhook: its own HMAC signature, from inside the stack (no gate)",
    ("POST", "/console/providers/{provider}/check"): "a server's health asked: no write, no model call",
    # ── Rev 2 layer 4b (ADR-123): a bug's sheet, the PO's own decisions, as a story's.
    ("POST", "/bugs/sheets"): "product: a bug's sheet drafted",
    ("POST", "/bugs/sheets/{sheet_id}/resume"): "product: the PO's review of a sheet (the interrupt, rule 4)",
    ("POST", "/bugs/sheets/{sheet_id}/send"): "product: a failed send to Plane, sent again",
    ("DELETE", "/bugs/sheets/{sheet_id}"): "product: the PO deletes a draft or a rejected sheet (soft)",
    ("POST", "/bugs/sheets/{sheet_id}/restore"): "product: the delete's undo",
}


def operations() -> Iterator[tuple[str, str, Dependant]]:
    """Every (method, path, dependant) the app serves. FastAPI 0.165 keeps an included router as one entry
    whose `effective_route_contexts` are its routes, with the include's dependencies merged in."""
    for route in app.routes:
        contexts = (
            [route] if isinstance(route, APIRoute) else getattr(route, "effective_route_contexts", list)()
        )
        for context in contexts:
            for method in context.methods:
                # the schema writes a converter's parameter bare: `{model_id:path}` is `{model_id}` there
                yield method, re.sub(r"\{(\w+):\w+\}", r"{\1}", context.path), context.dependant


def guards(dependant: Dependant) -> set[Callable[..., Any]]:
    found = {dependant.call} & GUARDS if dependant.call is not None else set()
    for sub in dependant.dependencies:
        found |= guards(sub)
    return found


WRITES = {(method, path): guards(d) for method, path, d in operations() if method not in READS}


def test_the_walk_sees_every_write_the_openapi_schema_lists() -> None:
    """The walker reads FastAPI's internals: should they change, it must not go blind silently."""
    listed = {
        (method.upper(), path)
        for path, item in app.openapi()["paths"].items()
        for method in item
        if method.upper() not in READS
    }
    assert listed and listed <= set(WRITES)


def test_every_write_is_guarded_or_named_as_open() -> None:
    unguarded = sorted(op for op, found in WRITES.items() if not found and op not in OPEN)
    assert not unguarded, (
        f"guard these with `require_admin` (app/activity/roles.py) or name them in OPEN: {unguarded}"
    )


def test_the_open_list_names_only_live_unguarded_routes() -> None:
    stale = sorted(op for op in OPEN if op not in WRITES or WRITES[op])
    assert not stale, f"gone or now guarded: drop from OPEN {stale}"


def url(path: str) -> str:
    """A path with its parameters filled: a check's name must be one (its guard reads it), the rest any."""
    return path.replace("{name}", "model").replace("{", "").replace("}", "")


GUARDED = sorted(op for op, found in WRITES.items() if found)


@pytest.mark.parametrize(("method", "path"), GUARDED)
def test_a_reviewer_is_refused_every_console_action(method: str, path: str) -> None:
    """Refused before anything runs: the guard is resolved before the route's own dependencies and body."""
    refused = TestClient(app).request(method, url(path), headers=REVIEWER, json={})
    assert (refused.status_code, refused.json()) == (403, {"detail": READ_ONLY})


def test_the_console_actions_cover_each_console_router() -> None:
    prefixes = {
        "/console/bench/",
        "/console/checks/",
        "/console/evals/",
        "/console/generate",
        "/console/knowledge/",
        "/console/models/",
        "/console/question-sets",
        "/console/reset",
        "/console/seed/",
        "/analysis/run",
        "/ingest/run",
        "/simulate/inject",
        "/storage/active",
    }
    assert {p for p in prefixes if not any(path.startswith(p) for _, path in GUARDED)} == set()


def test_a_person_in_no_group_is_not_an_admin() -> None:
    refused = TestClient(app).put("/storage/active", headers=NO_GROUP, json={"backend": "local"})
    assert refused.status_code == 403


# ── an admin and the local person pass; a reviewer reads and runs the checks that only read ─────────


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    async def lines() -> list[CheckLine]:
        await asyncio.sleep(0)
        return [CheckLine("probe", True, "ok")]

    board = CheckBoard()
    app.dependency_overrides[get_checks] = lambda: dict.fromkeys(CHECKS, lines)
    app.dependency_overrides[get_board] = lambda: board
    app.dependency_overrides[get_analysis_runner] = lambda: GraphRunner("analyze")
    app.dependency_overrides[get_prioritize_runner] = lambda: GraphRunner("prioritize")
    storage = Storage({"local": LocalBackend(tmp_path)}, active="local")
    app.dependency_overrides[get_storage] = lambda: storage
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


@pytest.mark.parametrize("headers", [ADMIN, {}], ids=["admin", "local"])
def test_an_admin_and_the_local_person_act(client: TestClient, headers: dict[str, str]) -> None:
    assert client.post("/console/checks/database", headers=headers).json()["ok"] is True
    assert client.put("/storage/active", headers=headers, json={"backend": "local"}).json() == {
        "active": "local"
    }
    # past the console router's guard: refused by the body's validation (no provider), not by the role
    assert client.put("/console/models/analyze", headers=headers, json={}).status_code == 422


def test_a_reviewer_reads_and_runs_the_checks_that_only_read(client: TestClient) -> None:
    for name in ("connectors", "knowledge", "privacy"):
        assert client.post(f"/console/checks/{name}", headers=REVIEWER).status_code == 200, name
    for name in ("model", "storage", "database"):
        assert client.post(f"/console/checks/{name}", headers=REVIEWER).status_code == 403, name
    seen = client.get("/console/checks", headers=REVIEWER).json()
    assert seen["connectors"]["ok"] is True and seen["model"] is None
    assert client.get("/health/storage", headers=REVIEWER).status_code == 200


def test_a_reviewer_still_asks_rene_in_the_chat() -> None:
    chat = Chat(STOP, STOP, answer_json("Bonjour."))
    for client in connect(chat):
        client.headers.update(REVIEWER)
        thread = thread_of(client)
        started = client.post(f"/assistant/threads/{thread}/messages", json={"text": "Quels retours ?"})
        assert started.status_code == 202
        assert follow(client, thread)[-1]["reason"] == "answered"
        assert client.patch(f"/assistant/threads/{thread}", json={"title": "Essai"}).status_code == 200
