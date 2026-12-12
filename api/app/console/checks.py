"""Developer console, « Checks » (TC.9): the self-checks of the stack, from the Runs page.

`make llm-check`, `connectors-check`, `storage-check`, `db-check`, `knowledge-check` and `pii-check` run a
Python module inside copilot-api; the console runs the same functions here, in the API process, and shows
their lines as a pass/fail list:

- `model` (`core/llm.llm_check`): every provider's health, then one real structured call on the active one
  (fictional text). On the API's own router, so it checks the provider the product uses now.
- `connectors` (`connectors/check.connectors_check`): a read-only round of Plane and Mailpit.
- `storage` (`core/storage.storage_check`): both backends' health, a put/get/list/delete round trip on the
  active one (under `probe/`, deleted after).
- `database` (`db/check.db_check`): schema at head and in sync, the embedding model (the API's own), vectors
  inserted then rolled back, a checkpoint paused and resumed (its thread deleted).
- `knowledge` (`retrieval/knowledge.knowledge_check`, ADR-052): the wiki and docs site pages read now against
  the knowledge index (stale, missing, orphan rows), and one full-text probe. Reads only.
- `privacy` (`privacy.pii_check`, TT.1, ADR-058): every call logged on Mistral scanned for our people's and
  customers' names, e-mail addresses, phone numbers and URLs: 0 expected. Reads only.

`POST /console/checks/{name}` runs one and answers with its report (a few seconds; the model check is one
model call). Refused (409) while the same check runs, and for `model` while an analysis or a prioritize run
uses the model. `GET /console/checks` gives each check's last report since this API process started (kept in
memory: a check is not a graph run and has no `run` row).

Who may run one (ADR-107, `app/activity/roles.py`): the checks that only read (`connectors`, `knowledge`,
`privacy`) are anyone's; the others write (a probe object, rows rolled back, a checkpoint) or spend a model
call, and are an admin's: a reviewer gets 403.

Docker-level commands (`make up`, `demo-bake`, `demo-reset`, deploys, `nuke`) stay make-only: the API runs in
a container and never drives Docker.
"""

import time
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from functools import lru_cache
from typing import Annotated, Literal, get_args

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from app.activity.roles import LiveSettings, require_admin
from app.connectors.check import connectors_check
from app.console.privacy import pii_check
from app.core.checks import CheckLine, passed
from app.core.embeddings import get_embedder
from app.core.llm import llm_check
from app.core.settings import Settings, get_settings
from app.core.storage import storage_check
from app.db.check import db_check
from app.db.session import get_sessionmaker
from app.platform.llm import Router
from app.platform.storage import StorageDep
from app.retrieval.knowledge import SqlChunkStore, knowledge_check
from app.retrieval.knowledge_search import SqlChunkQueries
from app.runtime.graph_runs import GraphRunner, get_analysis_runner, get_prioritize_runner

router = APIRouter(prefix="/console", tags=["console"])

CheckName = Literal["model", "connectors", "storage", "database", "knowledge", "privacy"]
CHECKS: tuple[CheckName, ...] = get_args(CheckName)
MAKE_TARGETS: dict[CheckName, str] = {
    "model": "llm-check",
    "connectors": "connectors-check",
    "storage": "storage-check",
    "database": "db-check",
    "knowledge": "knowledge-check",
    "privacy": "pii-check",
}
READ_ONLY_CHECKS: frozenset[CheckName] = frozenset({"connectors", "knowledge", "privacy"})  # write nothing


class LineView(BaseModel):
    name: str
    ok: bool
    detail: str
    seconds: float | None
    required: bool  # False: shown for information (an inactive provider or backend), never fails the check


class CheckReport(BaseModel):
    check: CheckName
    target: str  # the make target that runs the same code
    ok: bool  # every required line passed
    at: datetime  # when it ran, by the real clock (a log, like a run's `started_at`)
    seconds: float
    lines: list[LineView]


Check = Callable[[], Awaitable[list[CheckLine]]]


def get_checks(
    llm: Router, storage: StorageDep, settings: Annotated[Settings, Depends(get_settings)]
) -> dict[CheckName, Check]:
    """The live checks (the tests override this with fakes)."""
    return {
        "model": lambda: llm_check(llm),
        "connectors": lambda: connectors_check(settings),
        "storage": lambda: storage_check(storage),
        "database": lambda: db_check(get_embedder),
        "knowledge": lambda: knowledge_check(
            settings.repo_dir, SqlChunkStore(get_sessionmaker()), SqlChunkQueries(get_sessionmaker())
        ),
        "privacy": pii_check,
    }


@dataclass
class CheckBoard:
    """This process's last report per check, and the checks running now."""

    last: dict[CheckName, CheckReport] = field(default_factory=dict)
    running: set[CheckName] = field(default_factory=set)


@lru_cache
def get_board() -> CheckBoard:
    return CheckBoard()


Board = Annotated[CheckBoard, Depends(get_board)]


@router.get("/checks")
async def last_checks(board: Board) -> dict[CheckName, CheckReport | None]:
    """Each check's last report since this API process started; None: not run yet."""
    return {name: board.last.get(name) for name in CHECKS}


async def require_admin_to_write_check(name: CheckName, request: Request, settings: LiveSettings) -> None:
    """A check that only reads is anyone's; one that writes or calls a model is an admin's (ADR-107)."""
    if name not in READ_ONLY_CHECKS:
        await require_admin(request, settings)


@router.post("/checks/{name}", dependencies=[Depends(require_admin_to_write_check)])
async def run_check(
    name: CheckName,
    board: Board,
    checks: Annotated[dict[CheckName, Check], Depends(get_checks)],
    analysis: Annotated[GraphRunner, Depends(get_analysis_runner)],
    prioritize: Annotated[GraphRunner, Depends(get_prioritize_runner)],
) -> CheckReport:
    """Runs one check now and answers with its lines (the same as its make target prints)."""
    if name in board.running:
        raise HTTPException(status_code=409, detail=f"the {name} check is already running")
    if name == "model" and (analysis.busy or prioritize.busy):
        raise HTTPException(status_code=409, detail="a run is using the model: check it once the run is done")
    board.running.add(name)
    at, started = datetime.now(UTC), time.perf_counter()
    try:
        lines = await checks[name]()
    finally:
        board.running.discard(name)
    report = CheckReport(
        check=name,
        target=MAKE_TARGETS[name],
        ok=passed(lines),
        at=at,
        seconds=round(time.perf_counter() - started, 2),
        lines=[LineView.model_validate(asdict(line)) for line in lines],
    )
    board.last[name] = report
    return report
