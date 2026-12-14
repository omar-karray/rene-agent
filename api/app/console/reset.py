"""Developer console, « Reset analysis » (TC.9, ADR-049): clear what René derived, keep the dataset.

The feedback is the fixed input; themes, requests, evidence, scores, stories and René's own Plane work items
are rebuilt as often as models and prompts are tried. What each scope clears and keeps is decided in
`domain/reset.py`; this module counts it, clears it, and records the reset as a run.

- `GET /console/reset?scope=grouping|reading&forget_po=false`: the dialog's preview, counts of what would be
  cleared and kept. Changes nothing (Plane is read, never written, to count René's items).
- `POST /console/reset` `{scope, forget_po}`: 202 with the run id at once; the reset runs in the background
  like the other actions (`GraphRunner`), traced at `GET /runs/{id}/trace` with two nodes, `plane` then
  `database`. Refused (409) while any run of this API process goes on (seed, ingest, analysis, prioritize,
  another reset); analysis and prioritize refuse to start while it runs. Recorded as graph `reset`, its counts
  in `stats`, so it shows in the run history.
- `GET /console/reset/run`: the last reset of this process and whether it still runs (`RunStatus`).

What the PO shaped is kept unless `forget_po` (ADR-065): `app/changes/keep.py` says which rows, and each
statement below clears only the others. With `forget_po`, the PO's six facts are cleared first, then the same
statements clear every row, as before P6a.

Plane goes first, through `PlaneClient`, and only for work items tagged `external_source = po-copilot` (the
stories the PO approved, ADR-038): never the seed's backlog, intake or comments, never the simulator's. If
Plane cannot be read or a delete fails, the run fails there and the database is not touched: a pass that left
René's stories in the backlog would match its new requests to them. The database part is one transaction,
and it stages `analysis.reset` with what it cleared (ADR-064); the activity feed itself is kept (the trace).

This writes to Plane outside a LangGraph `interrupt()`: hard rule 4 governs René's writes, and this is an
operator's tool, reachable from the developer console and `make reanalyze` only, behind a typed or clicked
confirmation (ADR-049).

`python -m app.console.reset --scope grouping|reading [--forget-po] [--preview]` (`make reanalyze`) runs the
same code from the container. That process cannot see the API's runners, so it refuses while the `run` table
shows a run going on, whichever process runs it: its Postgres lock is held (`runs.open_runs`, ADR-056).
"""

import argparse
import asyncio
import sys
import time
from collections.abc import Awaitable, Callable, Iterable
from typing import Annotated, Protocol

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import ColumnElement, Table, delete, func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.activity.log import stage
from app.activity.scope import current_run
from app.changes import keep
from app.connectors.plane import PlaneClient, PlaneError, WorkItem
from app.console.seed import RunLog, SqlRunLog, get_run_log
from app.core.settings import Settings, get_settings
from app.db import runs
from app.db.models import (
    Account,
    Base,
    ChatThread,
    CustomerRequest,
    Evidence,
    Feedback,
    FeedbackNeed,
    LlmCall,
    Run,
    Score,
    Story,
    Theme,
    feedback_theme,
)
from app.db.session import dispose_engine, get_sessionmaker
from app.domain.activity import NewEvent, run_key
from app.domain.reset import PO_DECISIONS, SCOPES, ResetPlan, ResetPreview, Scope, plan, preview
from app.runtime.graph_runs import (
    GraphRunner,
    OnStarted,
    RunStatus,
    Started,
    get_analysis_runner,
    get_batch_runner,
    get_ingest_runner,
    get_prioritize_runner,
    get_reset_runner,
    get_seed_runner,
    get_trace_hub,
)
from app.runtime.trace import TraceHub
from app.stories.delivery.plane import EXTERNAL_SOURCE

router = APIRouter(prefix="/console", tags=["console"])

RUN_NAME = "reset"  # the `run` row's graph, and the trace's
NODES = ("plane", "database")

# Each name of `domain/reset.py` and its rows. Deletion follows `CLEARED_ALWAYS`: rows that point at others
# first (a story and a score point at a request, a request at a theme). The table is `request` since TU.8.
DELETED: dict[str, type[Base] | Table] = {
    "scores": Score,
    "stories": Story,
    "evidence": Evidence,
    "requests": CustomerRequest,
    "theme links": feedback_theme,
    "themes": Theme,
}
# Rows kept whose link to what is cleared is set back to NULL (ADR-057): every need is open again.
UNLINKED = {"need links": FeedbackNeed.request_id}
# Rows the reading wrote, deleted by scope `reading` with the feedback columns below (their vectors go too).
READING_ROWS: dict[str, type[Base] | Table] = {"needs": FeedbackNeed}
KEPT_ROWS: dict[str, type[Base] | Table] = {
    "feedback": Feedback,
    "accounts": Account,
    "runs": Run,
    "model calls": LlmCall,
    "chat threads": ChatThread,
}
# The table each of the PO's facts is counted in (`domain/reset.PO_DECISIONS`, `changes/keep.counted`).
PO_TABLES: dict[str, type[Base]] = {
    "PO-kept themes": Theme,
    "PO-kept requests": CustomerRequest,
    "not-a-request needs": FeedbackNeed,
    "later needs": FeedbackNeed,
    "frozen readings": Feedback,
    "out-of-analysis feedback": Feedback,
}
# The feedback columns René's reading writes (`analyze.embed`), and the vector made from it; ingest's stay.
READING_COLUMNS = (
    "kind",
    "sentiment",
    "urgency",
    "key_quote",
    "language",
    "suspicious_instruction",
    "feature_requests",
    "processed_at",
)
EMBEDDING_COLUMNS = ("embedding", "embedding_model")
# LangGraph's checkpoint tables (`db/checkpointer.py`): a story's paused thread goes with the story.
CHECKPOINT_TABLES = ("checkpoint_writes", "checkpoint_blobs", "checkpoints")


# ── Plane: René's own work items ────────────────────────────────────────────────────────────────────


def renes(items: Iterable[WorkItem]) -> list[WorkItem]:
    """The work items René pushed (approved stories, ADR-038), and nothing else in the project."""
    return [w for w in items if w.external_source == EXTERNAL_SOURCE]


class PlaneItems(Protocol):
    async def count(self) -> int: ...

    async def delete(self) -> list[str]:
        """Deletes René's work items; returns their external ids. Raises `PlaneError`."""
        ...


class LivePlaneItems:
    """René's work items in the project ingest reads (`PLANE_PROJECT`); a project not created yet has none."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def _ours(self, plane: PlaneClient) -> tuple[str | None, list[WorkItem]]:
        project = next(
            (p for p in await plane.projects() if p.identifier == self._settings.plane_project), None
        )
        if project is None:
            return None, []
        return project.id, renes(await plane.work_items(project.id))

    async def count(self) -> int:
        async with PlaneClient.from_settings(self._settings) as plane:
            return len((await self._ours(plane))[1])

    async def delete(self) -> list[str]:
        async with PlaneClient.from_settings(self._settings) as plane:
            project, ours = await self._ours(plane)
            deleted: list[str] = []
            for item in ours:
                if project is not None and await plane.delete_work_item(project, item.id):
                    deleted.append(item.external_id or item.id)
            return deleted


# ── Database ────────────────────────────────────────────────────────────────────────────────────────


class ResetStore(Protocol):
    async def counts(self, chosen: ResetPlan) -> dict[str, int]:
        """Rows by name: every name of `domain/reset.py` but Plane's; a cleared name counts the rows this plan
        clears (what the PO shaped left out, unless it forgets their decisions)."""
        ...

    async def clear(self, chosen: ResetPlan) -> dict[str, int]:
        """Clears what the plan names, in one transaction; returns the rows cleared by name."""
        ...

    async def open_runs(self) -> list[str]:
        """Runs going on (their lock is held, ADR-056), as « analyze #12 »."""
        ...


class SqlResetStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def counts(self, chosen: ResetPlan) -> dict[str, int]:
        held = not chosen.forget_po
        async with self._sessions() as session:
            found = {
                name: await _count(session, table, keep.clears(name, keep=held))
                for name, table in (DELETED | READING_ROWS).items()
            }
            found |= {name: await _count(session, table, None) for name, table in KEPT_ROWS.items()}
            for name, column in UNLINKED.items():  # `count(column)`: the links set, not the rows
                linked = select(func.count(column)).where(keep.clears(name, keep=held))
                found[name] = await session.scalar(linked) or 0
            found |= await _reading_counts(session, keep.clears("readings", keep=held))
            found |= {
                name: await _count(session, PO_TABLES[name], keep.counted(name)) for name in PO_DECISIONS
            }
        return found

    async def clear(self, chosen: ResetPlan) -> dict[str, int]:
        cleared: dict[str, int] = {}
        async with self._sessions() as session, session.begin():
            if chosen.forget_po:
                cleared |= await keep.forget(session)
            held = not chosen.forget_po
            threads = list(await session.scalars(select(Story.thread_id).where(Story.thread_id.is_not(None))))
            if threads:
                for table in CHECKPOINT_TABLES:
                    await session.execute(
                        text(f"DELETE FROM {table} WHERE thread_id = ANY(:threads)"),  # fixed table names
                        {"threads": threads},
                    )
            for name in chosen.clears:
                if name in UNLINKED:
                    column = UNLINKED[name]
                    result = await session.execute(
                        update(column.class_)
                        .where(column.is_not(None), keep.clears(name, keep=held))
                        .values({column.key: None})
                    )
                    cleared[name] = result.rowcount  # type: ignore[attr-defined]
                elif (rows := DELETED.get(name, READING_ROWS.get(name))) is not None:
                    if name == "requests":  # a kept request in a theme not kept stays, unthemed
                        await session.execute(
                            update(CustomerRequest).where(keep.detached()).values(theme_id=None)
                        )
                    result = await session.execute(delete(rows).where(keep.clears(name, keep=held)))
                    cleared[name] = result.rowcount  # type: ignore[attr-defined]
            if chosen.readings:
                kept_out = keep.clears("readings", keep=held)
                cleared |= await _reading_counts(session, kept_out)
                columns = (*READING_COLUMNS, *EMBEDDING_COLUMNS)
                await session.execute(
                    update(Feedback)
                    .where(Feedback.processed_at.is_not(None) | Feedback.embedding.is_not(None), kept_out)
                    .values(dict.fromkeys(columns))
                )
            await stage(session, reset_event(chosen, cleared))
        return cleared

    async def open_runs(self) -> list[str]:
        return await runs.open_runs(self._sessions)


def reset_event(chosen: ResetPlan, cleared: dict[str, int]) -> NewEvent:
    """`analysis.reset`: its scope and the rows it cleared by name, tied to its `reset` run."""
    run_id = current_run()
    refs = (run_key(run_id),) if run_id is not None else ()
    data = {"scope": chosen.scope, "forget_po": chosen.forget_po, "cleared": cleared}
    return NewEvent("analysis.reset", "po", refs=refs, data=data)


async def _count(session: AsyncSession, table: type[Base] | Table, where: ColumnElement[bool] | None) -> int:
    query = select(func.count()).select_from(table)
    return await session.scalar(query if where is None else query.where(where)) or 0


async def _reading_counts(session: AsyncSession, where: ColumnElement[bool]) -> dict[str, int]:
    row = (
        await session.execute(
            select(func.count(Feedback.processed_at), func.count(Feedback.embedding)).where(where)
        )
    ).one()
    return {"readings": row[0], "embeddings": row[1]}


# ── The run ─────────────────────────────────────────────────────────────────────────────────────────


class ResetReport(BaseModel):
    """The `done` event's report; the run row keeps the same (without `run_id`)."""

    run_id: int
    scope: Scope
    forget_po: bool = False  # the PO's decisions were cleared too
    plane_deleted: list[str]  # René's work items taken out of Plane, by external id (`story-12`)
    cleared: dict[str, int]  # rows by name, as `domain/reset.py` names them
    seconds: float


async def run_reset(
    scope: Scope,
    store: ResetStore,
    plane: PlaneItems,
    log: RunLog,
    hub: TraceHub | None = None,
    on_started: OnStarted | None = None,
    *,
    forget_po: bool = False,
) -> ResetReport:
    """Plane, then the database; recorded in the `run` table and, from the API, published live."""
    chosen = plan(scope, forget_po=forget_po)
    run_id = await log.start(RUN_NAME)
    if hub is not None:
        hub.open(run_id)
        await hub.publish(run_id, {"type": "run", "run_id": run_id, "graph": RUN_NAME})
    if on_started is not None:
        on_started(run_id)
    started = time.perf_counter()
    steps: list[dict[str, object]] = []

    async def step[T](
        node: str, work: Callable[[], Awaitable[T]], counts: Callable[[T], dict[str, int]]
    ) -> T:
        if hub is not None:
            await hub.publish(run_id, {"type": "node_start", "node": node})
        began = time.perf_counter()
        try:
            result = await work()
        except Exception:
            steps.append(_step(node, began, error=True))
            raise
        steps.append(_step(node, began))
        if hub is not None:
            end = {
                "type": "node_end",
                "node": node,
                "seconds": steps[-1]["seconds"],
                "counts": counts(result),
            }
            await hub.publish(run_id, end)
        return result

    try:
        deleted = await step("plane", plane.delete, lambda ids: {"deleted": len(ids)})
        cleared = await step("database", lambda: store.clear(chosen), lambda rows: rows)
    except Exception as e:  # Plane unreachable, a delete refused, or a bug: the follower first, then the row
        error = f"{type(e).__name__}: {e}"[:500]
        if hub is not None:
            await hub.publish(run_id, {"type": "error", "detail": error}, last=True)
        await log.finish(run_id, {"scope": scope, "forget_po": forget_po, "error": error, "steps": steps})
        raise
    report = ResetReport(
        run_id=run_id,
        scope=scope,
        forget_po=forget_po,
        plane_deleted=deleted,
        cleared=cleared,
        seconds=round(time.perf_counter() - started, 2),
    )
    await log.finish(run_id, report.model_dump(mode="json", exclude={"run_id"}) | {"steps": steps})
    if hub is not None:
        await hub.publish(run_id, {"type": "done", "report": report.model_dump(mode="json")}, last=True)
    return report


def _step(node: str, began: float, *, error: bool = False) -> dict[str, object]:
    """One step in the step recorder's shape (`runtime/recorder.py`): the runs table reads it."""
    seconds = round(time.perf_counter() - began, 3)
    return {"node": node, "runs": 1, "seconds": seconds, "llm_calls": 0, "errors": int(error)}


async def reset_preview(
    scope: Scope, store: ResetStore, plane: PlaneItems, *, forget_po: bool = False
) -> ResetPreview:
    chosen = plan(scope, forget_po=forget_po)
    counts: dict[str, int | None] = dict(await store.counts(chosen))
    plane_error: str | None = None
    try:
        counts["plane work items"] = await plane.count()
    except PlaneError as e:
        plane_error = f"{type(e).__name__}: {e}"[:300]
    return preview(chosen, counts, plane_error)


# ── Routes ──────────────────────────────────────────────────────────────────────────────────────────


def get_reset_store() -> ResetStore:
    return SqlResetStore(get_sessionmaker())


def get_plane_items(settings: Annotated[Settings, Depends(get_settings)]) -> PlaneItems:
    return LivePlaneItems(settings)


class ResetBody(BaseModel):
    scope: Scope
    forget_po: bool = False  # « Also forget the PO's decisions »: off, their work is kept


Store = Annotated[ResetStore, Depends(get_reset_store)]
Plane = Annotated[PlaneItems, Depends(get_plane_items)]
Runner = Annotated[GraphRunner, Depends(get_reset_runner)]


@router.get("/reset")
async def reset_dry_run(
    store: Store,
    plane: Plane,
    scope: Annotated[Scope, Query()] = "grouping",
    forget_po: Annotated[bool, Query()] = False,
) -> ResetPreview:
    """What a reset of this scope would clear and keep, counted now; nothing is changed."""
    return await reset_preview(scope, store, plane, forget_po=forget_po)


@router.post("/reset", status_code=202)
async def reset_run(
    body: ResetBody,
    store: Store,
    plane: Plane,
    log: Annotated[RunLog, Depends(get_run_log)],
    hub: Annotated[TraceHub, Depends(get_trace_hub)],
    runner: Runner,
    seed: Annotated[GraphRunner, Depends(get_seed_runner)],
    ingest: Annotated[GraphRunner, Depends(get_ingest_runner)],
    analysis: Annotated[GraphRunner, Depends(get_analysis_runner)],
    prioritize: Annotated[GraphRunner, Depends(get_prioritize_runner)],
    batch: Annotated[GraphRunner, Depends(get_batch_runner)],
) -> Started:
    """Starts the reset; follow it at `GET /runs/{run_id}/trace`, whose `done` event holds the counts."""
    if busy := [r.graph for r in (runner, seed, ingest, analysis, prioritize, batch) if r.busy]:
        raise HTTPException(status_code=409, detail=f"a {busy[0]} run is going on: reset once it is done")
    return Started(
        run_id=await runner.launch(
            lambda on_started: run_reset(
                body.scope, store, plane, log, hub, on_started, forget_po=body.forget_po
            )
        )
    )


@router.get("/reset/run")
async def reset_status(runner: Runner) -> RunStatus:
    """The last reset this API process started and whether it still runs (like `GET /ingest/run`)."""
    return runner.status()


# ── `python -m app.console.reset` (make reanalyze) ──────────────────────────────────────────────────


def _print_preview(shown: ResetPreview) -> None:
    def count(n: int | None) -> str:
        return "?" if n is None else str(n)

    print(
        f"Reset analysis, scope {shown.scope}"
        + (", forgetting the PO's decisions" if shown.forget_po else "")
    )
    print("  clears: " + ", ".join(f"{line.what} {count(line.count)}" for line in shown.clears))
    print("  keeps:  " + ", ".join(f"{line.what} {count(line.count)}" for line in shown.keeps))
    print(f"  {shown.next_analysis}")
    if shown.plane_error:
        print(f"  Plane cannot be read ({shown.plane_error}): the reset would stop before the database.")


async def _main(scope: Scope, forget_po: bool, preview_only: bool) -> int:
    settings = get_settings()
    store, plane = SqlResetStore(get_sessionmaker()), LivePlaneItems(settings)
    try:
        if preview_only:
            _print_preview(await reset_preview(scope, store, plane, forget_po=forget_po))
            return 0
        if busy := await store.open_runs():
            print(f"refused: a run is in progress ({', '.join(busy)}); wait for it to end")
            return 1
        report = await run_reset(scope, store, plane, SqlRunLog(get_sessionmaker()), forget_po=forget_po)
    finally:
        await dispose_engine()
    cleared = ", ".join(f"{name} {n}" for name, n in report.cleared.items())
    print(f"reset #{report.run_id} ({scope}): Plane work items {len(report.plane_deleted)}, {cleared}")
    print(f"{report.seconds:.1f} s. Next: Analysis, then Prioritize (console Runs page, or make analysis).")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Reset analysis: clear what René derived, keep the dataset.")
    parser.add_argument("--scope", choices=SCOPES, default="grouping")
    parser.add_argument(
        "--forget-po", action="store_true", help="also clear what the PO shaped (kept by default)"
    )
    parser.add_argument(
        "--preview", action="store_true", help="count what would be cleared and kept, change nothing"
    )
    args = parser.parse_args()
    sys.exit(asyncio.run(_main(args.scope, args.forget_po, args.preview)))
