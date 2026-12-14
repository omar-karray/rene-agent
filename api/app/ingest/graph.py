"""The `ingest` graph (T3.2, ARCHITECTURE §4.1): the four feedback channels into the `feedback` table. No LLM.

    START ─┬─ fetch_mailpit ─────────┐
           ├─ fetch_plane_intake ────┤
           ├─ fetch_plane_comments ──┼─ normalize_messages ─ drop_duplicates ─ save_feedback ─┐
           └─ fetch_storage_drops ───┘                                                        │
    ┌─────────────────────────────────────────────────────────────────────────────────────────┘
    └─ attribute_relayed ─ archive_payloads ─ END

Every step is named verb + object in the product's words, the node and its function alike (ARCHITECTURE §4).

- The four fetches run in parallel (one LangGraph superstep) and `normalize_messages` waits for all of them.
- A source that fails (Plane down, storage unreachable) records `error` in its channel's stats and returns
  nothing: the other channels are still ingested, and the next run picks the missing ones up. One unreadable
  item (a mail Mailpit lost, a malformed drop) counts as `failed` and the rest of its channel goes on.
- Idempotent: mails already stored are not even downloaded again (their Message-ID is in the list),
  `drop_duplicates` drops every other known `(channel, source_ref)`, and the insert ignores conflicts. A
  re-run inserts nothing.
- `attribute_relayed` (TT.3, ADR-040) handles messages Cadenza's own staff wrote (the support inbox's domain,
  which belongs to no account): each is marked `internal_author` and linked to the one account its text names
  by its full name (`ingest.normalize.named_account`). It reads every stored row still without an account, so
  the rows of earlier runs are handled too; a staff row naming no account is marked and never retried.
- `archive_payloads` comes last and only for the rows just inserted: a payload is archived once, and a storage
  failure never loses a row (`Storage.put_best_effort`).
- Per channel, `fetched = new + skipped + failed`; `skipped` holds what was stored already, Plane comments
  written by the team (`ingest.normalize`), and duplicates.
- René's own work items (his `external_source`: a story, or a bug he sent, LB.7) are not read for comments:
  what is said under them is the team's work on his item, never a customer's new feedback.
- The run work log (ADR-126, `runtime/work.py`): a feedback's history starts at its arrival. `save_feedback`
  ends one row per feedback the run brought in (not stored under its own key before): `new` when this run
  stored it, else the id of the feedback that already holds it (the same words from another channel, or a
  row another run stored meanwhile). An item a fetch could not load fails under its source key (`draft`).
  Rows re-read and stored already (intake, comments, drops: every run) say nothing. Channels and codes only.

Dependencies come in the run's context (`IngestContext`), so tests run the same graph on in-memory fakes.
`run_ingest` wraps a run in a `run` row: started, then finished with the stats, or with the error if the run
crashes. `python -m app.ingest.graph` (`make ingest`) and `POST /ingest/run` both call it; the API runs it in
the background and publishes its live trace (`runtime/trace.py`) like analyze and prioritize, ending with the
per-channel report in the `done` event.
"""

import asyncio
import json
import logging
import operator
import sys
import time
from collections import Counter
from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Annotated, Self, TypedDict, assert_never

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from pydantic import BaseModel, ConfigDict, ValidationError

from app.connectors.mailpit import Mail, MailpitClient, MailpitError, support_query
from app.connectors.plane import Comment, IntakeItem, PlaneClient, PlaneError, PlaneNotFound
from app.core.clock import now
from app.core.settings import Settings, get_settings
from app.core.storage import Storage, StorageError
from app.db.session import dispose_engine, get_sessionmaker
from app.domain.vocabulary import CHANNELS, Channel
from app.ingest.normalize import (
    INAPP_PREFIX,
    AccountDirectory,
    InappDrop,
    NewFeedback,
    from_comment,
    from_drop,
    from_intake,
    from_mail,
    is_staff,
    named_account,
    staff_domain,
)
from app.ingest.store import FeedbackKey, IngestStore, Relayed, SqlIngestStore
from app.runtime.call_numbers import CallNumbers
from app.runtime.recorder import StepRecorder
from app.runtime.trace import TraceHandler, TraceHub
from app.runtime.work import NULL_WORK, SqlWorkSink, WorkLog, WorkSink, work_of
from app.stories.delivery.plane import EXTERNAL_SOURCE as RENE_SOURCE

log = logging.getLogger(__name__)

RAW_PREFIX = "raw/"
MAX_CONCURRENT = 8  # per-item calls in flight: below botocore's pool of 10 connections to the S3 store

Payload = Mail | IntakeItem | Comment | InappDrop


# ── Stats ───────────────────────────────────────────────────────────────────────────────────────────


class ChannelStats(BaseModel):
    """What one run did with one channel. `error`: the source failed, nothing was read from it."""

    model_config = ConfigDict(frozen=True)

    fetched: int = 0
    new: int = 0
    skipped: int = 0
    failed: int = 0
    archived: int = 0
    error: str | None = None

    def __add__(self, other: Self) -> Self:
        return type(self)(
            fetched=self.fetched + other.fetched,
            new=self.new + other.new,
            skipped=self.skipped + other.skipped,
            failed=self.failed + other.failed,
            archived=self.archived + other.archived,
            error=self.error or other.error,
        )


Stats = dict[Channel, ChannelStats]


def add_stats(left: Stats, right: Stats) -> Stats:
    """State reducer: parallel nodes each add their counts to the channels they touched."""
    return {
        c: left.get(c, ChannelStats()) + right.get(c, ChannelStats())
        for c in CHANNELS
        if c in left or c in right
    }


def _counted(field: str, channels: Sequence[Channel]) -> Stats:
    """`{channel: ChannelStats(field=n)}` for every channel that occurs in `channels`."""
    return {c: ChannelStats.model_validate({field: n}) for c, n in Counter(channels).items()}


class IngestReport(BaseModel):
    run_id: int
    channels: dict[Channel, ChannelStats]
    total: ChannelStats
    relayed: int = 0  # staff messages linked by `attribute_relayed` to the one account they name (ADR-040)
    seconds: float


# ── State and context ───────────────────────────────────────────────────────────────────────────────


class IngestState(TypedDict, total=False):
    fetched: Annotated[list[Payload], operator.add]  # the four fetches append concurrently
    stats: Annotated[Stats, add_stats]
    candidates: list[NewFeedback]  # normalize_messages: one row per customer payload
    unique: list[NewFeedback]  # drop_duplicates: not stored yet, no repeats
    repeats: list[NewFeedback]  # drop_duplicates: new by key, but the words of a stored or earlier row
    inserted: list[NewFeedback]  # save_feedback: what the database actually took
    relayed: int  # attribute_relayed: staff messages linked to the account they name


@dataclass(frozen=True)
class IngestContext:
    """Everything a run talks to, injected: the real clients in the API, fakes in the tests."""

    mailpit: MailpitClient
    plane: PlaneClient
    storage: Storage
    store: IngestStore
    # the demo clock (`DEMO_NOW`): dates the raw archive; run rows use the database clock (`app/db/runs.py`)
    clock: Callable[[], datetime]
    support_inbox: str
    plane_project: str  # identifier, e.g. CAD
    works: WorkSink | None = None  # where the run work log goes (None: kept nowhere)
    work: WorkLog = NULL_WORK  # the run's log, set by `run_ingest`


Context = Runtime[IngestContext]


# ── Fetch (parallel) ────────────────────────────────────────────────────────────────────────────────


def _source_down(channel: Channel, error: Exception) -> IngestState:
    log.warning("ingest: %s source failed: %s", channel, error)
    return {"stats": {channel: ChannelStats(error=f"{type(error).__name__}: {error}")}}


async def _each[T, R](
    items: Sequence[T], call: Callable[[T], Awaitable[R]], errors: tuple[type[Exception], ...] = ()
) -> tuple[list[R], list[tuple[T, Exception]]]:
    """`call` on every item, `MAX_CONCURRENT` at a time. An item failing with `errors` is logged and returned
    with its error; any other exception propagates."""
    gate = asyncio.Semaphore(MAX_CONCURRENT)

    async def gated(item: T) -> R:
        async with gate:
            return await call(item)

    results = await asyncio.gather(*(gated(item) for item in items), return_exceptions=True)
    fetched: list[R] = []
    failed: list[tuple[T, Exception]] = []
    for item, result in zip(items, results, strict=True):
        if isinstance(result, errors):
            log.warning("ingest: unreadable item, counted as failed: %s", result)
            failed.append((item, result))
        elif isinstance(result, BaseException):
            raise result
        else:
            fetched.append(result)
    return fetched, failed


def _unloaded(work: WorkLog, step: str, channel: Channel, failed: Sequence[tuple[str, Exception]]) -> int:
    """The items a fetch could not load, each failed in the work log under its source key; how many."""
    for key, error in failed:
        work.fail(
            step, "feedback", key, {"channel": channel, "reason": "unloadable", "error": type(error).__name__}
        )
    return len(failed)


async def fetch_mailpit(state: IngestState, runtime: Context) -> IngestState:
    """Customer mail to the support inbox; only the mails not stored yet are downloaded in full."""
    ctx = runtime.context
    try:
        summaries = await ctx.mailpit.search(support_query(ctx.support_inbox))
    except MailpitError as e:
        return _source_down("email", e)
    stored = {ref for channel, ref in await ctx.store.known_keys() if channel == "email"}
    new = [s.id for s in summaries if s.message_id not in stored]
    mails, unloaded = await _each(new, ctx.mailpit.message, (MailpitError,))
    failed = _unloaded(ctx.work, "fetch_mailpit", "email", unloaded)
    stats = ChannelStats(fetched=len(summaries), skipped=len(summaries) - len(new), failed=failed)
    return {"fetched": list(mails), "stats": {"email": stats}}


async def _project_id(plane: PlaneClient, identifier: str) -> str:
    project = next((p for p in await plane.projects() if p.identifier == identifier), None)
    if project is None:
        raise PlaneNotFound(f"no project {identifier!r} in the workspace", 404)
    return project.id


async def fetch_plane_intake(state: IngestState, runtime: Context) -> IngestState:
    """Every intake ticket of the project, whatever its triage status."""
    plane = runtime.context.plane
    try:
        project_id = await _project_id(plane, runtime.context.plane_project)
        intake = await plane.intake_items(project_id)
    except PlaneError as e:
        return _source_down("intake", e)
    return {"fetched": list(intake), "stats": {"intake": ChannelStats(fetched=len(intake))}}


async def fetch_plane_comments(state: IngestState, runtime: Context) -> IngestState:
    """Every comment under the project's work items but René's own (`normalize_messages` keeps the relayed
    ones)."""
    plane = runtime.context.plane
    try:
        project_id = await _project_id(plane, runtime.context.plane_project)
        items = [i for i in await plane.work_items(project_id) if i.external_source != RENE_SOURCE]
        comments = [c for item in items for c in await plane.comments(project_id, item.id)]
    except PlaneError as e:
        return _source_down("comment", e)
    return {"fetched": list(comments), "stats": {"comment": ChannelStats(fetched=len(comments))}}


async def fetch_storage_drops(state: IngestState, runtime: Context) -> IngestState:
    """The in-app widget's JSON drops."""
    ctx = runtime.context
    storage = ctx.storage
    try:
        keys = [o.key for o in await storage.list_objects(INAPP_PREFIX) if o.key.endswith(".json")]
    except StorageError as e:
        return _source_down("inapp", e)

    async def read(key: str) -> InappDrop:
        return InappDrop.model_validate_json(await storage.get(key))

    drops, unloaded = await _each(keys, read, (StorageError, ValidationError))
    failed = _unloaded(ctx.work, "fetch_storage_drops", "inapp", unloaded)
    return {"fetched": list(drops), "stats": {"inapp": ChannelStats(fetched=len(keys), failed=failed)}}


# ── Normalize → drop duplicates → save → attribute → archive ────────────────────────────────────────


def _normalize(payload: Payload, accounts: AccountDirectory) -> NewFeedback | None:
    match payload:
        case Mail():
            return from_mail(payload, accounts)
        case IntakeItem():
            return from_intake(payload, accounts)
        case Comment():
            return from_comment(payload, accounts)
        case InappDrop():
            return from_drop(payload, accounts)
        case _:
            assert_never(payload)


async def normalize_messages(state: IngestState, runtime: Context) -> IngestState:
    """One row per customer payload; Plane comments written by the team are skipped."""
    accounts = AccountDirectory(await runtime.context.store.account_domains())
    fetched = state.get("fetched", [])
    rows = [_normalize(payload, accounts) for payload in fetched]
    team_comments: list[Channel] = ["comment" for row in rows if row is None]
    return {"candidates": [row for row in rows if row], "stats": _counted("skipped", team_comments)}


async def drop_duplicates(state: IngestState, runtime: Context) -> IngestState:
    """Drops rows stored already, then repeats of the same author's same words (`content_hash`): within this
    run or against what is stored, across channels. The earliest written is the one kept."""
    store = runtime.context.store
    candidates = sorted(state.get("candidates", []), key=lambda r: (r.received_at, r.channel, r.source_ref))
    stored = await store.known_keys()
    fresh = [r for r in candidates if (r.channel, r.source_ref) not in stored]
    seen = await store.known_hashes({r.content_hash for r in fresh})
    unique: list[NewFeedback] = []
    for row in fresh:
        if row.content_hash not in seen:
            unique.append(row)
            seen.add(row.content_hash)
    dropped = Counter(r.channel for r in candidates) - Counter(r.channel for r in unique)
    repeats = [r for r in fresh if r not in unique]
    return {"unique": unique, "repeats": repeats, "stats": _counted("skipped", list(dropped.elements()))}


async def save_feedback(state: IngestState, runtime: Context) -> IngestState:
    """Insert, ignoring conflicts: a row another run stored meanwhile counts as skipped. Each feedback brought
    in ends in the work log under the id that holds it, `new` or not (`told_arrivals`)."""
    ctx = runtime.context
    rows = state.get("unique", [])
    keys = await ctx.store.insert(rows)
    inserted = [r for r in rows if (r.channel, r.source_ref) in keys]
    lost = [r.channel for r in rows if (r.channel, r.source_ref) not in keys]
    stats = add_stats(_counted("new", [r.channel for r in inserted]), _counted("skipped", lost))
    await told_arrivals(ctx, [*rows, *state.get("repeats", [])], keys)
    return {"inserted": inserted, "stats": stats}


async def told_arrivals(
    ctx: IngestContext, arrived: Sequence[NewFeedback], inserted: set[FeedbackKey]
) -> None:
    """`save_feedback` in the work log: one `end` per feedback arrived, under the id of the row that holds it,
    with its channel and whether this run stored it (one read of the ids, nothing when none arrived)."""
    if not arrived:
        return
    ids = await ctx.store.ids_of(arrived)
    for row in arrived:
        key = (row.channel, row.source_ref)
        if (feedback_id := ids.get(key)) is not None:
            ctx.work.end(
                "save_feedback", "feedback", feedback_id, {"channel": row.channel, "new": key in inserted}
            )


async def attribute_relayed(state: IngestState, runtime: Context) -> IngestState:
    """Staff messages relaying a customer: marked, and linked to the one account they name (ADR-040)."""
    ctx = runtime.context
    domain = staff_domain(ctx.support_inbox)
    staff = [row for row in await ctx.store.unattributed() if is_staff(row.author, domain)]
    if not staff:
        return {"relayed": 0}
    names = await ctx.store.account_names()
    marks = [Relayed(key=row.key, account_id=named_account(row.text, names)) for row in staff]
    await ctx.store.mark_relayed(marks)
    return {"relayed": sum(mark.account_id is not None for mark in marks)}


def raw_key(row: NewFeedback, day: str) -> str:
    """`raw/{channel}/{ingest day}/{source_ref}.json` (a `/` in a ref would add a level: replaced)."""
    return f"{RAW_PREFIX}{row.channel}/{day}/{row.source_ref.replace('/', '_')}.json"


async def archive_payloads(state: IngestState, runtime: Context) -> IngestState:
    """Best-effort copy of each new row's payload, under the day it was ingested (demo clock)."""
    ctx = runtime.context
    rows = state.get("inserted", [])
    day = ctx.clock().date().isoformat()

    async def archive(row: NewFeedback) -> bool:
        body = json.dumps(row.raw, ensure_ascii=False, indent=2).encode()
        return await ctx.storage.put_best_effort(raw_key(row, day), body, "application/json")

    written, _ = await _each(rows, archive)
    return {"stats": _counted("archived", [row.channel for row, ok in zip(rows, written, strict=True) if ok])}


# ── Graph and run ───────────────────────────────────────────────────────────────────────────────────

FETCHES = {
    "fetch_mailpit": fetch_mailpit,
    "fetch_plane_intake": fetch_plane_intake,
    "fetch_plane_comments": fetch_plane_comments,
    "fetch_storage_drops": fetch_storage_drops,
}


def build_graph() -> StateGraph[IngestState, IngestContext, IngestState, IngestState]:
    graph = StateGraph(IngestState, context_schema=IngestContext)
    for name, fetch in FETCHES.items():
        graph.add_node(name, fetch)
        graph.add_edge(START, name)
    # Each node is added by its function: its name is the function's, so the two can never drift apart.
    graph.add_node(normalize_messages)
    graph.add_node(drop_duplicates)
    graph.add_node(save_feedback)
    graph.add_node(attribute_relayed)
    graph.add_node(archive_payloads)
    graph.add_edge(list(FETCHES), "normalize_messages")  # waits for all four
    graph.add_edge("normalize_messages", "drop_duplicates")
    graph.add_edge("drop_duplicates", "save_feedback")
    graph.add_edge("save_feedback", "attribute_relayed")
    graph.add_edge("attribute_relayed", "archive_payloads")
    graph.add_edge("archive_payloads", END)
    return graph


GRAPH = build_graph().compile(name="ingest")


async def run_ingest(
    context: IngestContext,
    *,
    trace: TraceHub | None = None,
    on_started: Callable[[int], None] | None = None,
) -> IngestReport:
    """One ingest run, recorded in the `run` table.

    `trace`: publish the run live (`/runs/{id}/trace`), names and numbers only, ending with the report;
    `on_started`: told the run id once its row exists (the API answers `POST /ingest/run` with it at once).
    """
    run_id = await context.store.start_run("ingest")
    async with work_of(run_id, "ingest", context.works, CallNumbers()) as (work, handlers):
        return await _run(replace(context, work=work), run_id, handlers, trace=trace, on_started=on_started)


async def _run(
    context: IngestContext,
    run_id: int,
    handlers: list[BaseCallbackHandler],
    *,
    trace: TraceHub | None,
    on_started: Callable[[int], None] | None,
) -> IngestReport:
    recorder = StepRecorder()
    callbacks: list[BaseCallbackHandler] = [recorder, *handlers]
    if trace is not None:
        trace.open(run_id)
        callbacks.append(TraceHandler(run_id, trace))
        await trace.publish(run_id, {"type": "run", "run_id": run_id, "graph": "ingest"})
    if on_started is not None:
        on_started(run_id)
    config: RunnableConfig = {"callbacks": callbacks}
    started = time.perf_counter()

    def steps() -> list[dict[str, object]]:
        return [step.model_dump() for step in recorder.steps()]

    try:
        state = await GRAPH.ainvoke({"stats": {}}, config, context=context)
    except Exception as e:
        error = f"{type(e).__name__}: {e}"[:500]
        if trace is not None:  # first: a follower is never left waiting, even if the database is what failed
            await trace.publish(run_id, {"type": "error", "detail": error}, last=True)
        await context.store.finish_run(run_id, {"error": error, "steps": steps()})
        raise
    stats: Stats = state.get("stats", {})
    channels = {c: stats.get(c, ChannelStats()) for c in CHANNELS}
    report = IngestReport(
        run_id=run_id,
        channels=channels,
        total=sum(channels.values(), ChannelStats()),
        relayed=state.get("relayed", 0),
        seconds=round(time.perf_counter() - started, 2),
    )
    run_stats = report.model_dump(mode="json", exclude={"run_id"}, exclude_none=True) | {"steps": steps()}
    await context.store.finish_run(run_id, run_stats)
    if trace is not None:
        await trace.publish(run_id, {"type": "done", "report": report.model_dump(mode="json")}, last=True)
    return report


@asynccontextmanager
async def ingest_context(settings: Settings, storage: Storage) -> AsyncIterator[IngestContext]:
    """The live dependencies, clients closed on exit."""
    async with MailpitClient.from_settings(settings) as mailpit, PlaneClient.from_settings(settings) as plane:
        yield IngestContext(
            mailpit=mailpit,
            plane=plane,
            storage=storage,
            store=SqlIngestStore(get_sessionmaker()),
            clock=lambda: now(settings),
            support_inbox=settings.support_inbox,
            plane_project=settings.plane_project,
            works=SqlWorkSink(get_sessionmaker()),
        )


# ── `python -m app.ingest.graph` (make ingest) ─────────────────────────────────────────────────────


def _print(report: IngestReport) -> None:
    rows = [*report.channels.items(), ("total", report.total)]
    for name, s in rows:
        line = f"{name:8} fetched {s.fetched:4}  new {s.new:4}  skipped {s.skipped:4}  failed {s.failed:3}"
        print(f"{line}  archived {s.archived:4}" + (f"  ERROR {s.error}" if s.error else ""))
    print(f"relayed  {report.relayed:4} staff message(s) linked to the account they name")
    print(f"run {report.run_id} in {report.seconds:.2f} s")


async def _main() -> int:
    settings = get_settings()
    try:
        async with ingest_context(settings, Storage.from_settings(settings)) as context:
            report = await run_ingest(context)
    finally:
        await dispose_engine()
    _print(report)
    return 1 if report.total.error else 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s %(message)s")
    sys.exit(asyncio.run(_main()))
