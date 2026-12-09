"""Developer console, « Dataset generator » (TC.7): the feedback generator's endpoints, `/console/generate/*`.

- `GET /console/generate/options`: what the form offers (modules from the canon, channels, kinds, the
  "auto" mixes, the limits) and whether the cloud model is configured.
- `POST /console/generate` (`GenerateSettings`): starts a generation in the background, answers 202 with the
  batch id. 409 while another generation runs, 422 for an unknown module, 503 when the cloud model is not
  configured (`MISTRAL_API_KEY`).
- `GET /console/generate/job`: the current (or last) generation: each node's progress, the error if it failed,
  the batch it wrote. The console polls it while a run goes on.
- `GET /console/generate/batches`: every batch file, newest first, with its review counts.
- `GET /console/generate/batches/{batch}`: one batch, whole (items, labels, new accounts, dropped, usage).
- `PUT /console/generate/batches/{batch}/items/{item}` (`ReviewUpdate`): accept, reject or reset an item, and
  optionally edit its subject or body (the checks run again on an edit, their findings become warnings).
  409 once the item is loaded: it is in a channel, the file must keep saying what was sent.
- `POST /console/generate/batches/{batch}/load`: the accepted items into their channels (`loader.py`), then
  an ingest started by itself (TC.13) through the ingest route's own starter, so the items reach René's
  feedback table without a second click. The report carries the ingest's run id to follow, or why it did not
  start (the load stands either way). 409 while a generation, a load, an ingest, an analysis or a prioritize
  run goes on (items landing mid-run would be half-read); 503 when the Plane project or a backlog item is
  missing (`make seed`); 502 when Plane, Mailpit, storage or the database fails mid-way (nothing written is
  lost; the next load writes the rest). A load that wrote something is recorded as `batch.loaded` (ADR-064),
  after the fact and quietly: the items are in Plane and Mailpit, not in a transaction of ours.

The bodies of « start », « review » and « load » are functions of their own (`start_generation`,
`review_item`, `load_accepted`): Flux's « Recevoir un retour client » (`sample.py`) runs the same three on one
item, so the product and the console cannot drift. They raise `Refused` (a status and a detail); the routes
answer it as is.

Batches and their review state are files (`seed/generated/`, writable in copilot-api), so a reload keeps
them. Nothing here reads René's database; the load writes accounts into it, like `make seed`.
"""

import asyncio
import contextlib
import logging
import smtplib
import time
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.activity.log import ActivityLog, get_activity_log, record_quietly
from app.connectors.mailpit import MailpitClient, MailpitError
from app.connectors.plane import PlaneClient, PlaneError
from app.console.models import AssignmentStore, get_assignment_store
from app.core.clock import now
from app.core.llm import LLMClient, LLMError, ProviderConfig
from app.core.settings import Settings, get_settings
from app.core.storage import Storage, StorageError
from app.db.models import Account
from app.db.session import DatabaseNotConfigured, get_sessionmaker
from app.domain.activity import NewEvent
from app.domain.vocabulary import Channel, FeedbackKind
from app.ingest.routes import IngestRefused, IngestStarter, get_ingest_starter
from app.platform.storage import StorageDep
from app.runtime.graph_runs import GraphRunner, get_analysis_runner, get_ingest_runner, get_prioritize_runner
from app.seed.load import insert_accounts
from app.seedgen.batch import (
    Batch,
    BatchSummary,
    GenItem,
    ReviewStatus,
    list_batches,
    new_batch_id,
    read_batch,
    summary,
    write_batch,
)
from app.seedgen.canon import Canon
from app.seedgen.checks import TextIndex, check_draft
from app.seedgen.graph import NODES, Node, SeedgenContext, generate, prepare
from app.seedgen.guard import CanonGuard
from app.seedgen.loader import (
    AccountSink,
    BacklogItemMissing,
    LoadReport,
    ProjectMissing,
    load_batch,
    with_account_ids,
)
from app.seedgen.plan import (
    DATASET_CHANNEL_MIX,
    DATASET_KIND_MIX,
    MAX_INJECTIONS,
    MAX_ITEMS,
    MAX_WINDOW_DAYS,
    GenerateSettings,
    Slot,
    SlotAuthor,
)
from app.seedgen.writers import StructuredLLM

log = logging.getLogger(__name__)
router = APIRouter(prefix="/console/generate", tags=["console"])

GENERATED = Path("seed") / "generated"  # under the repository root


class Refused(Exception):
    """A generator action that cannot run: the HTTP status and the detail the console's routes answer."""

    def __init__(self, status: int, detail: str) -> None:
        super().__init__(detail)
        self.status, self.detail = status, detail


@contextlib.contextmanager
def answered() -> Iterator[None]:
    """A route's body: `Refused` becomes the HTTP error it names."""
    try:
        yield
    except Refused as e:
        raise HTTPException(status_code=e.status, detail=e.detail) from e


# ── The job: one generation at a time, in this API process ─────────────────────────────────────────


class StepView(BaseModel):
    node: Node
    status: Literal["waiting", "running", "done", "skipped"]
    done: int = 0
    total: int = 0
    rounds: int = 0  # `draft` and `check`: how many times they ran (2 when some items were redrafted)
    seconds: float = 0.0  # from the node's first start to its last report


class JobView(BaseModel):
    running: bool
    batch: str | None  # the batch this run writes (or wrote)
    settings: GenerateSettings | None
    started_at: datetime | None
    seconds: float | None
    steps: list[StepView]
    error: str | None


class GenerateJob:
    """The generation in progress (or the last one), as the console polls it. Also its `Progress`."""

    def __init__(self) -> None:
        self.task: asyncio.Task[Any] | None = None
        self.batch: str | None = None
        self.settings: GenerateSettings | None = None
        self.started_at: datetime | None = None
        self._t0 = 0.0
        self._t1: float | None = None
        self.error: str | None = None
        self.steps: dict[Node, StepView] = {}
        self._started: dict[Node, float] = {}

    @property
    def busy(self) -> bool:
        return self.task is not None and not self.task.done()

    def begin(self, batch: str, settings: GenerateSettings) -> None:
        self.batch, self.settings, self.error = batch, settings, None
        self.started_at = datetime.now(UTC)
        self._t0, self._t1 = time.perf_counter(), None
        self.steps = {n: StepView(node=n, status="waiting") for n in NODES}
        self._started = {}

    def step(self, node: Node, done: int, total: int) -> None:
        view = self.steps[node]
        if done == 0:
            view.rounds += 1
        first = self._started.setdefault(node, time.perf_counter())
        view.seconds = round(time.perf_counter() - first, 1)
        view.status, view.done, view.total = ("done" if done >= total else "running"), done, total

    def end(self, error: str | None) -> None:
        self.error, self._t1 = error, time.perf_counter()
        for view in self.steps.values():
            if view.status == "waiting" and error is None:
                view.status = "skipped"

    def view(self) -> JobView:
        seconds = None
        if self.started_at is not None:
            seconds = round((self._t1 or time.perf_counter()) - self._t0, 1)
        return JobView(
            running=self.busy,
            batch=self.batch,
            settings=self.settings,
            started_at=self.started_at,
            seconds=seconds,
            steps=list(self.steps.values()) or [StepView(node=n, status="waiting") for n in NODES],
            error=self.error,
        )


class LoadGate:
    def __init__(self) -> None:
        self.busy = False


@lru_cache
def get_job() -> GenerateJob:
    return GenerateJob()


@lru_cache
def get_load_gate() -> LoadGate:
    return LoadGate()


# ── Dependencies (the tests override them) ──────────────────────────────────────────────────────────


LlmFactory = Callable[[CanonGuard], StructuredLLM]


def cloud_config() -> ProviderConfig:
    return ProviderConfig.from_env("mistral")


async def get_generator_model(
    store: Annotated[AssignmentStore, Depends(get_assignment_store)],
) -> str | None:
    """The Mistral model the console chose for the generator (Settings → Models, `seedgen`), or None."""
    chosen = (await store.all()).get("seedgen")
    return None if chosen is None else chosen.model


def generator_config(config: ProviderConfig, model: str | None) -> ProviderConfig:
    """Mistral, on the console's model when it is still one the lab may run (else the default: an .env
    change must not leave the generator on a model nobody allows)."""
    if model is None or model not in config.allowed_in("lab"):
        return config
    return replace(config, model=model)


def get_llm_factory(model: Annotated[str | None, Depends(get_generator_model)]) -> LlmFactory:
    """The cloud client with the run's canon guard as its redactor (rule 12's gate): this client only."""
    config = generator_config(cloud_config(), model)
    return lambda guard: LLMClient(config, redactor=guard)


def get_cloud_configured() -> bool:
    return cloud_config().configured


def get_generated_dir(settings: Annotated[Settings, Depends(get_settings)]) -> Path:
    return settings.repo_dir / GENERATED


def get_canon(settings: Annotated[Settings, Depends(get_settings)]) -> Canon:
    return Canon.load(settings.repo_dir)


def get_plane_factory(settings: Annotated[Settings, Depends(get_settings)]) -> Callable[[], PlaneClient]:
    return lambda: PlaneClient.from_settings(settings)


def get_mailpit_factory(settings: Annotated[Settings, Depends(get_settings)]) -> Callable[[], MailpitClient]:
    return lambda: MailpitClient.from_settings(settings)


class SqlAccounts:
    async def insert(self, rows: Sequence[dict[str, object]]) -> int:
        async with get_sessionmaker()() as session, session.begin():
            return len((await session.scalars(insert_accounts(rows))).all())

    async def ids_by_domain(self) -> dict[str, str]:
        async with get_sessionmaker()() as session:
            rows = (await session.execute(select(Account.domain, Account.id))).tuples().all()
        return {domain.lower(): account_id for domain, account_id in rows}


def get_account_sink() -> AccountSink:
    return SqlAccounts()


SettingsDep = Annotated[Settings, Depends(get_settings)]
DirDep = Annotated[Path, Depends(get_generated_dir)]
CanonDep = Annotated[Canon, Depends(get_canon)]
JobDep = Annotated[GenerateJob, Depends(get_job)]


# ── Options and generation ──────────────────────────────────────────────────────────────────────────


class ModuleOption(BaseModel):
    id: str
    name: str
    status: str


class Options(BaseModel):
    modules: list[ModuleOption]
    channels: dict[Channel, int]  # the "auto" mix, the frozen dataset's
    kinds: dict[FeedbackKind, int]
    max_items: int
    max_injections: int
    max_window_days: int
    defaults: GenerateSettings
    cloud_configured: bool
    model: str
    running: bool


@router.get("/options")
async def options(
    canon: CanonDep, job: JobDep, configured: Annotated[bool, Depends(get_cloud_configured)]
) -> Options:
    return Options(
        modules=[ModuleOption(id=m.id, name=m.name, status=m.status) for m in canon.world.modules],
        channels=dict(DATASET_CHANNEL_MIX),
        kinds=dict(DATASET_KIND_MIX),
        max_items=MAX_ITEMS,
        max_injections=MAX_INJECTIONS,
        max_window_days=MAX_WINDOW_DAYS,
        defaults=GenerateSettings(),
        cloud_configured=configured,
        model=cloud_config().model,
        running=job.busy,
    )


class Started(BaseModel):
    batch: str


async def _run(job: GenerateJob, settings: GenerateSettings, prepared: SeedgenContext) -> None:
    try:
        await generate(settings, prepared)
    except (LLMError, OSError) as e:
        job.end(f"{type(e).__name__}: {e}"[:500])
    except Exception as e:  # a bug: shown to the owner, logged with its trace
        log.exception("generation failed")
        job.end(f"{type(e).__name__}: {e}"[:500])
    else:
        job.end(None)


NOT_CONFIGURED = "the cloud model is not configured (MISTRAL_API_KEY in .env)"


@dataclass(frozen=True)
class Generating:
    """What a generation needs, built the same way for the console's `start` and Flux's sample."""

    settings: Settings
    canon: Canon
    directory: Path
    job: GenerateJob
    llm_for: LlmFactory
    configured: bool


def get_generating(
    settings: SettingsDep,
    canon: CanonDep,
    directory: DirDep,
    job: JobDep,
    llm_for: Annotated[LlmFactory, Depends(get_llm_factory)],
    configured: Annotated[bool, Depends(get_cloud_configured)],
) -> Generating:
    return Generating(settings, canon, directory, job, llm_for, configured)


def start_generation(gen: Generating, body: GenerateSettings) -> str:
    """Starts a generation in the background (`gen.job.task`); returns its batch id. Raises `Refused`: 409
    while one runs, 503 without the cloud model, 422 for an unknown module."""
    job = gen.job
    if job.busy:
        raise Refused(409, "a generation is already running")
    if not gen.configured:
        raise Refused(503, NOT_CONFIGURED)
    known = {m.id for m in gen.canon.world.modules}
    if unknown := sorted(set(body.modules) - known):
        raise Refused(422, f"unknown module(s) {unknown}")
    created_at = datetime.now(UTC)
    taken = [b.tag for b in list_batches(gen.directory)] if gen.directory.is_dir() else []
    batch_id, tag = new_batch_id(created_at, body.seed, taken)
    prepared = prepare(
        llm_for=gen.llm_for,
        canon=gen.canon,
        repo_dir=gen.settings.repo_dir,
        out_dir=gen.directory,
        batch_id=batch_id,
        tag=tag,
        created_at=created_at,
        progress=job,
    )
    job.begin(batch_id, body)
    job.task = asyncio.create_task(_run(job, body, prepared))
    return batch_id


@router.post("", status_code=202)
async def start(body: GenerateSettings, gen: Annotated[Generating, Depends(get_generating)]) -> Started:
    with answered():
        return Started(batch=start_generation(gen, body))


@router.get("/job")
async def job_view(job: JobDep) -> JobView:
    return job.view()


# ── Batches and review ──────────────────────────────────────────────────────────────────────────────


def _read(directory: Path, batch_id: str) -> Batch:
    try:
        return read_batch(directory, batch_id)
    except (ValueError, FileNotFoundError) as e:
        raise Refused(404, f"no batch {batch_id!r}") from e


@router.get("/batches")
async def batches(directory: DirDep) -> list[BatchSummary]:
    return [summary(b) for b in list_batches(directory)] if directory.is_dir() else []


@router.get("/batches/{batch_id}")
async def batch(batch_id: str, directory: DirDep) -> Batch:
    with answered():
        return _read(directory, batch_id)


class ReviewUpdate(BaseModel):
    status: ReviewStatus
    subject: str | None = Field(default=None, description="New subject; omitted: unchanged")
    body: str | None = Field(default=None, description="New body; omitted: unchanged")


def _recheck(item: GenItem, canon: Canon, batch: Batch) -> list[str]:
    """An edited text goes through the checks again (locally, nothing is sent); what they find becomes the
    item's warnings: the PO's edit is the PO's call."""
    author = item.author
    slot = Slot(
        index=1,
        channel=item.channel,
        kind=item.labels.kind,
        module=item.labels.module,
        account_id=item.account_id,
        company=None,
        author=SlotAuthor(name=author.name, email=author.email, role=author.role, persona=author.persona),
        days_ago=item.days_ago,
        time=item.time,
        length_band="m",  # unused by the checks: `words` holds the band
        words=item.words,
        sentiment=item.labels.sentiment,
        urgency=item.labels.urgency,
        injection="suspicious_instruction" in item.labels.flags,
        comment_on=item.comment_on,
    )
    verdict = check_draft(
        slot,
        subject=item.subject or "",
        body=item.body,
        author_name=author.name,
        known_texts=TextIndex(i.body for i in batch.items if i.id != item.id),
        known_people=frozenset(),
    )
    return verdict.failures + verdict.warnings


def review_item(directory: Path, canon: Canon, batch_id: str, item_id: str, body: ReviewUpdate) -> GenItem:
    """Accepts, rejects or resets an item, with the PO's edit if any (the checks run again on it, their
    findings become warnings); written to the batch file. Raises `Refused`: 404, 409 once loaded, 422."""
    current = _read(directory, batch_id)
    item = next((i for i in current.items if i.id == item_id), None)
    if item is None:
        raise Refused(404, f"no item {item_id!r} in {batch_id}")
    if item.loaded_at is not None:
        raise Refused(409, f"{item_id} is already loaded: its text stays as sent")
    if item.channel in ("comment", "inapp") and body.subject:
        raise Refused(422, f"a {item.channel} item has no subject")
    changed = False
    if (
        body.subject is not None
        and item.channel in ("email", "intake")
        and body.subject.strip() != item.subject
    ):
        item.subject, changed = body.subject.strip(), True
    if body.body is not None and body.body.strip() and body.body.strip() != item.body:
        item.body, changed = body.body.strip(), True
    if changed:
        item.warnings = _recheck(item, canon, current)
    item.review.status, item.review.at = body.status, datetime.now(UTC)
    item.review.edited = item.review.edited or changed
    write_batch(directory, current)
    return item


@router.put("/batches/{batch_id}/items/{item_id}")
async def review(
    batch_id: str, item_id: str, body: ReviewUpdate, directory: DirDep, canon: CanonDep
) -> GenItem:
    with answered():
        return review_item(directory, canon, batch_id, item_id, body)


class IngestStart(BaseModel):
    """The ingest a load starts by itself: its run to follow live, or why none started."""

    run_id: int | None = None
    refused: str | None = None


class LoadOutcome(LoadReport):
    """The load's report per channel, and the ingest it started."""

    ingest: IngestStart


async def _ingest_after_load(start: IngestStarter) -> IngestStart:
    """Ingest right after a load, so what was just written is read without a second click. The load has
    already succeeded and is on disk: a refusal or a failure to start is reported, never raised."""
    try:
        return IngestStart(run_id=await start())
    except IngestRefused as e:
        return IngestStart(refused=str(e))
    except Exception as e:  # the run row could not be written (database down, ...): the load still stands
        log.exception("the ingest after a load did not start")
        return IngestStart(refused=f"{type(e).__name__}: {e}"[:500])


def loaded_event(report: LoadReport) -> NewEvent | None:
    """`batch.loaded`: what this load wrote into the channels, per channel; None when it wrote nothing (every
    accepted item was already there)."""
    channels = {
        "email": report.email,
        "intake": report.intake,
        "comment": report.comment,
        "inapp": report.inapp,
    }
    by_channel = {channel: count.written for channel, count in channels.items() if count.written}
    if not by_channel and not report.accounts.written:
        return None
    data = {
        "batch": report.batch,
        "written": sum(by_channel.values()),
        "by_channel": by_channel,
        "accounts": report.accounts.written,
    }
    return NewEvent("batch.loaded", "po", data=data)


def _next_step(ingest: IngestStart) -> str:
    """The report's one line on what happens next, in the console's words."""
    if ingest.run_id is not None:
        return f"Ingest #{ingest.run_id} is reading the loaded items; once it is done, run the analysis."
    return f"Ingest did not start ({ingest.refused}): run it from the Runs page."


@dataclass(frozen=True)
class Loading:
    """What a load needs, built the same way for the console's « Load accepted » and Flux's sample."""

    settings: Settings
    directory: Path
    storage: Storage
    job: GenerateJob
    gate: LoadGate
    accounts: AccountSink
    plane: Callable[[], PlaneClient]
    mailpit: Callable[[], MailpitClient]
    ingest: GraphRunner
    analysis: GraphRunner
    prioritize: GraphRunner
    start_ingest: IngestStarter
    activity: ActivityLog


def get_loading(
    settings: SettingsDep,
    directory: DirDep,
    storage: StorageDep,
    job: JobDep,
    gate: Annotated[LoadGate, Depends(get_load_gate)],
    accounts: Annotated[AccountSink, Depends(get_account_sink)],
    plane: Annotated[Callable[[], PlaneClient], Depends(get_plane_factory)],
    mailpit: Annotated[Callable[[], MailpitClient], Depends(get_mailpit_factory)],
    ingest: Annotated[GraphRunner, Depends(get_ingest_runner)],
    analysis: Annotated[GraphRunner, Depends(get_analysis_runner)],
    prioritize: Annotated[GraphRunner, Depends(get_prioritize_runner)],
    start_ingest: Annotated[IngestStarter, Depends(get_ingest_starter)],
    activity: Annotated[ActivityLog, Depends(get_activity_log)],
) -> Loading:
    return Loading(
        settings=settings,
        directory=directory,
        storage=storage,
        job=job,
        gate=gate,
        accounts=accounts,
        plane=plane,
        mailpit=mailpit,
        ingest=ingest,
        analysis=analysis,
        prioritize=prioritize,
        start_ingest=start_ingest,
        activity=activity,
    )


def load_refusal(loading: Loading) -> str | None:
    """Why no load can start now (a run, a generation or another load goes on), or None."""
    running = [r.graph for r in (loading.ingest, loading.analysis, loading.prioritize) if r.busy]
    if running:
        return f"a run is going on ({', '.join(running)}): load after it"
    if loading.job.busy:
        return "a generation is running: load after it"
    if loading.gate.busy:
        return "a load is already writing"
    return None


async def load_accepted(loading: Loading, batch_id: str, *, clock: datetime | None = None) -> LoadOutcome:
    """The batch's accepted items into their channels, then the ingest started (see the module doc). `clock`:
    the instant the items are dated from (default the demo clock). Raises `Refused`: 404, 422 with nothing
    accepted, 409 while busy, 503 without the seed, 502 when a channel fails."""
    settings, directory = loading.settings, loading.directory
    current = _read(directory, batch_id)
    if not any(i.review.status == "accepted" for i in current.items):
        raise Refused(422, "no accepted item to load")
    if (why := load_refusal(loading)) is not None:
        raise Refused(409, why)
    loading.gate.busy = True
    try:
        async with contextlib.AsyncExitStack() as stack:
            plane_client = await stack.enter_async_context(loading.plane())
            mailpit_client = await stack.enter_async_context(loading.mailpit())
            report = await load_batch(
                current,
                accounts=loading.accounts,
                plane=plane_client,
                mailpit=mailpit_client,
                storage=loading.storage,
                project_identifier=settings.plane_project,
                inbox=settings.support_inbox,
                smtp=(settings.smtp_host, settings.smtp_port),
                clock=clock or now(settings),
                tz=ZoneInfo(settings.demo_timezone),
            )
    except (ProjectMissing, BacklogItemMissing) as e:
        raise Refused(503, str(e)) from e
    except (
        PlaneError,
        MailpitError,
        StorageError,
        SQLAlchemyError,
        DatabaseNotConfigured,
        smtplib.SMTPException,
        OSError,
    ) as e:
        raise Refused(502, f"{type(e).__name__}: {e}"[:500]) from e
    finally:
        loading.gate.busy = False
    current = with_account_ids(current, report.renamed)  # the file names its accounts as René does (ADR-076)
    stamp = datetime.now(UTC)
    for item in current.items:
        if item.id in report.loaded and item.loaded_at is None:
            item.loaded_at = stamp
    write_batch(directory, current)
    if (event := loaded_event(report)) is not None:
        await record_quietly(loading.activity, event)
    ingest_run = await _ingest_after_load(loading.start_ingest)
    return LoadOutcome(
        **report.model_dump(exclude={"next"}),
        refs=report.refs,
        next=_next_step(ingest_run),
        ingest=ingest_run,
    )


@router.post("/batches/{batch_id}/load")
async def load(batch_id: str, loading: Annotated[Loading, Depends(get_loading)]) -> LoadOutcome:
    with answered():
        return await load_accepted(loading, batch_id)
