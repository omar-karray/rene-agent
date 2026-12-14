"""René API entry point.

Routers per concern (health, LLM, storage, system, console + graphs & runs + seed + reset + checks + run
comparison + generator, webhooks, ingest, analysis, prioritize, stories, catalog, requests and their evidence,
triage, feedback, insights, assistant, activity), plus an SSE probe that proves streaming passes
through Traefik unbuffered (T0.2).
"""

import asyncio
import json
import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Query
from fastapi.responses import StreamingResponse

from app import __version__
from app.activity.me import router as me_router
from app.activity.roles import require_admin_to_write
from app.activity.routes import router as activity_router
from app.activity.scope import current_user
from app.analysis.guided.routes import get_guided_follow
from app.analysis.guided.routes import router as guided_router
from app.analysis.routes import router as analysis_router
from app.assistant.routes import router as assistant_router
from app.auth.guard import guard_writes
from app.auth.routes import router as auth_router
from app.backlog.routes import router as backlog_router
from app.backlog.webhooks import router as webhooks_router
from app.bench.routes.results import router as bench_results_router
from app.bench.routes.review import router as bench_review_router
from app.bench.routes.run import router as bench_run_router
from app.bench.routes.sessions import router as bench_sessions_router
from app.bench.routes.sets import router as bench_question_sets_router
from app.bench.routes.turns import router as bench_turns_router
from app.bench.targets.rene.generator_routes import router as rene_generator_router
from app.bench.targets.rene.set_routes import router as bench_sets_router
from app.bugs.routes import router as bugs_router
from app.changes.routes import get_changes_after
from app.changes.routes import router as changes_router
from app.console.catalog import plug_console
from app.console.checks import router as console_checks_router
from app.console.graphs import router as console_graphs_router
from app.console.knowledge import router as console_knowledge_router
from app.console.knowledge import start_refresh
from app.console.models import router as console_models_router
from app.console.outcomes import router as console_outcomes_router
from app.console.prompts import router as console_prompts_router
from app.console.providers import router as console_providers_router
from app.console.reset import router as console_reset_router
from app.console.seed import router as console_seed_router
from app.core import brand
from app.core.settings import Settings, get_settings
from app.db import runs
from app.db.checkpointer import close_shared_checkpointer
from app.db.session import dispose_engine, get_sessionmaker
from app.evalruns.routes import router as evalruns_router
from app.ingest.routes import router as ingest_router
from app.kit.console.routes import router as kit_console_router
from app.live.routes import router as live_router
from app.platform.health import router as health_router
from app.platform.llm import router as llm_router
from app.platform.storage import router as storage_router
from app.platform.system import router as system_router
from app.prioritization.routes import router as prioritize_router
from app.prioritization.strategy import router as strategy_router
from app.retrieval.routes import router as knowledge_router
from app.screens.catalog import router as catalog_router
from app.screens.evidence import router as evidence_router
from app.screens.feed import router as feed_router
from app.screens.feedback import router as feedback_router
from app.screens.home import router as home_router
from app.screens.insights import router as insights_router
from app.screens.picker import router as picker_router
from app.screens.requests import router as request_router
from app.screens.seen import router as seen_router
from app.screens.triage import router as triage_router
from app.seedgen.routes import router as seedgen_router
from app.seedgen.sample import router as sample_router
from app.simulator.routes import router as simulate_router
from app.stories.routes import router as stories_router

logger = logging.getLogger(__name__)


def log_app_info() -> None:
    """The `app.*` loggers at INFO, beside uvicorn's own lines and in their format. Uvicorn configures only
    its loggers; without this, Python's fallback shows warnings only, and an info line such as the knowledge
    index's start-up refresh (« refreshing as run #N ») never reaches `docker compose logs`."""
    logger = logging.getLogger("app")
    if logger.handlers:  # the module imported twice (tests, reload): one handler only
        return
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(levelname)s:     %(name)s: %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False  # not printed a second time by a root handler


async def close_dead_runs_quietly() -> None:
    """The runs a stopped process left open (the API restarted mid-run), closed as interrupted, so the
    console never shows them running (ADR-056). Never raises: a database out of reach must not stop
    the API."""
    try:
        closed = await runs.close_dead_runs(get_sessionmaker())
    except Exception as e:  # the next `open_runs` closes them anyway
        logger.warning("runs: start-up check skipped (%s: %s)", type(e).__name__, e)
        return
    if closed:
        logger.info("runs: closed as interrupted, their process is gone: %s", ", ".join(closed))


def start_closing_dead_runs(settings: Settings) -> asyncio.Task[None] | None:
    """At API start-up, when `CLOSE_DEAD_RUNS_ON_START` is on: in the background, start-up does not wait."""
    return asyncio.create_task(close_dead_runs_quietly()) if settings.close_dead_runs_on_start else None


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    log_app_info()
    sweep = start_closing_dead_runs(get_settings())
    # The knowledge index brought in step with its sources, in the background: start-up does not wait for it,
    # and with nothing changed it does nothing (ADR-052, `console.knowledge.start_refresh`).
    refresh = start_refresh(get_settings())
    yield
    if sweep is not None and not sweep.done():
        sweep.cancel()
    if refresh is not None and not refresh.done():
        refresh.cancel()  # still reading the state; a rebuild it started belongs to its runner
    await close_shared_checkpointer()  # the graphs' checkpointer pool, if a request opened it
    await dispose_engine()  # the engine is built on first use (app/db/session.py); close its pool


# The listeners a lower layer leaves open, filled where the app is assembled so the lower layer imports
# nothing of what sits on top of it: once the PO decided René's card that replaced the guided analysis's,
# the session goes on (`ChangesContext.after`, rev 2 layer 4a).
LISTENERS: dict[Callable[..., Any], Callable[..., Any]] = {get_changes_after: get_guided_follow}

# Every request names its person (`Remote-User` from the production gate, `local` without one): the activity
# feed records who did what (ADR-064, `app/activity/scope.py`). Every write is checked first: a person when
# the gate is on, and René's own origin (ADR-122, `app/auth/guard.py`).
app = FastAPI(
    title=f"{brand.NAME} API",
    version=__version__,
    lifespan=lifespan,
    dependencies=[Depends(current_user), Depends(guard_writes)],
)
app.dependency_overrides.update(LISTENERS)
app.include_router(health_router)
app.include_router(activity_router)  # who did what (console), run ends for the chat's notices (ADR-064)
app.include_router(live_router)  # René live: what each run does to each object now (R7, ADR-126)
app.include_router(me_router)  # the signed-in person, for the account menu (ADR-071)
app.include_router(auth_router)  # René's own sign-in, and the forward-auth Traefik asks (ADR-122)
app.include_router(webhooks_router)
app.include_router(llm_router)
app.include_router(storage_router)
app.include_router(system_router)
app.include_router(analysis_router)
app.include_router(guided_router)  # the guided analysis, the Flux panel's (P7)
# « Recevoir un retour client »: one fictional feedback through the generator, open to reviewers (ADR-109)
app.include_router(sample_router)
# The console's own routers: every signed-in person reads them, only an admin acts (ADR-107,
# `app/activity/roles.py`). The checks and the providers' test are guarded per route (some only read); the
# console's actions living in a product router (`/ingest/run`, `/analysis/run`, `/storage/active`,
# `/simulate/inject`) too. `tests/console/test_read_only.py` fails on any unguarded write.
CONSOLE = [Depends(require_admin_to_write)]
app.include_router(console_graphs_router, dependencies=CONSOLE)
app.include_router(console_models_router, dependencies=CONSOLE)  # one model per graph (ADR-062)
app.include_router(console_providers_router)  # each provider's .env keys, read-only, and a test (ADR-078)
app.include_router(
    kit_console_router, dependencies=CONSOLE
)  # providers, keys, models, the model file (ADR-121)
plug_console()  # the kit's routes on René's catalog store, router and gate; René's graphs' needs
app.include_router(console_prompts_router, dependencies=CONSOLE)
app.include_router(console_seed_router, dependencies=CONSOLE)
app.include_router(console_reset_router, dependencies=CONSOLE)
app.include_router(console_checks_router)
app.include_router(console_knowledge_router, dependencies=CONSOLE)
app.include_router(console_outcomes_router, dependencies=CONSOLE)
app.include_router(seedgen_router, dependencies=CONSOLE)  # the feedback generator: a dev tool (TC.7)
# The bench (ADR-120): a session is one model asked a set, each answer graded 1 to 5 by the PO
for bench_router in (
    bench_sessions_router,
    bench_run_router,
    bench_review_router,
    bench_turns_router,
    bench_results_router,
):
    app.include_router(bench_router, dependencies=CONSOLE)
app.include_router(evalruns_router, dependencies=CONSOLE)  # the step evals (TC.32, ADR-095)
app.include_router(bench_question_sets_router, dependencies=CONSOLE)  # sets: list, import, generate (core)
app.include_router(rene_generator_router, dependencies=CONSOLE)  # René's generator form (its options)
app.include_router(bench_sets_router, dependencies=CONSOLE)  # René's lead sources: resolved, copied (TC.32)
app.include_router(ingest_router)
app.include_router(simulate_router)
app.include_router(prioritize_router)  # v2 (TV.1 V3): the plan, the what-if, runs, « Expliquer »
app.include_router(stories_router)
app.include_router(catalog_router)
app.include_router(request_router)
app.include_router(changes_router)  # the PO renames, decides René's proposals, undoes (ADR-063)
app.include_router(evidence_router)
app.include_router(triage_router)
app.include_router(feedback_router)
app.include_router(insights_router)
app.include_router(assistant_router)
app.include_router(picker_router)  # René's `@` picker: objects named by key or words, found by code
app.include_router(home_router)
app.include_router(strategy_router)
app.include_router(feed_router)
app.include_router(seen_router)  # the PO's « ouvert » marks on the feed (Flux as an inbox)
app.include_router(backlog_router)
app.include_router(knowledge_router)  # a section of the wiki or the docs, for René's chips
app.include_router(bugs_router)  # rev 2 layer 4b, LB: a bug's sheet, sent to Plane on the PO's click

# Headers that keep proxies (Traefik, browsers) from buffering or caching an event stream.
SSE_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"}


async def _ticks(count: int, interval: float) -> AsyncIterator[str]:
    for i in range(1, count + 1):
        payload = {"tick": i, "of": count, "at": datetime.now(UTC).isoformat(timespec="milliseconds")}
        yield f"event: tick\ndata: {json.dumps(payload)}\n\n"
        if i < count:
            await asyncio.sleep(interval)
    yield "event: done\ndata: {}\n\n"


@app.get("/debug/sse")
async def debug_sse(
    ticks: Annotated[int, Query(ge=1, le=20)] = 5,
    interval: Annotated[float, Query(ge=0.0, le=5.0)] = 1.0,
) -> StreamingResponse:
    """Emit `ticks` server-sent events, `interval` seconds apart, then a `done` event."""
    return StreamingResponse(_ticks(ticks, interval), media_type="text/event-stream", headers=SSE_HEADERS)
