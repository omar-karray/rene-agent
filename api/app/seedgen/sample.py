"""Flux's « Recevoir un retour client » (owner, 2026-12-09 and report R4 of 2026-12-12, ADR-109): one
fictional
customer feedback for testing René, written by the generator or by the tester, reviewed, delivered to its
channel, read by ingest, then left unread or sent into the analysis pipeline.

The only modal the admins and the reviewers use (both groups; the gate lets no one else in): it writes
fictional data only, through the console generator's own functions (`routes.start_generation`, `review_item`,
`load_accepted`) and the analysis route's own starter (`analysis.routes.get_analysis_starter`), so the doors
cannot drift. The console's generator routes and `POST /analysis/run` stay an admin's.

    GET  /flux/sample/options      the models offered, today's default, a first draw, « Écrire »'s lists
    GET  /flux/sample/draw         another draw of the settings
    GET  /flux/sample/preview      the planned item and the prompt as the call sends it (`sample_preview.py`)

    POST /flux/sample {settings, provider, model}  generating ──→ review ──(POST /flux/sample/send
    POST /flux/sample/write {…}                    ─────────────→ review    {text, after})──→ delivering
                                                        │                                       │
                                          DELETE ← cancelled, nothing sent         ingesting ───┴→ done (FB-…)
                                                                                   any step → error

- `POST /flux/sample` (202): the generator writes the item the settings plan (`SampleSettings`, drawn by code,
  each changed by the tester or not) with the chosen model (`sample_models.py`: the catalog's models verified
  for JSON; a cloud one behind the canon guard, rule 12). 503 when no model is offered, 422 for a model not
  offered or an unknown module; 409 while a flow runs, or the console's generator, a load, an ingest, an
  analysis or a prioritization. The person whose flow waits in `review` may post again: « Régénérer » (the
  item they had is rejected in its batch file, nothing is sent).
- `POST /flux/sample/write` (200): « Écrire », the tester's own text, no model (`sample_written.py`); straight
  to `review`. Same refusals but the model's.
- `GET /flux/sample`: the flow (`SampleView`). Only its owner (the person who started it) sees the item and
  may send or cancel it; the others see that one is going on.
- `POST /flux/sample/send {text, after}` (202): the text (edited or not) goes through the console's review
  path (accepted, the checks run again on an edit), then in the background: the load into its channel (which
  starts ingest), the wait for that ingest, the feedback found by the channel's own id (`LoadReport.refs`).
  `after`: `unread` leaves it unread in Flux, nothing else starts; `analyse` then starts the analysis run (the
  pipeline's, the console's: the runs table, the activity feed, its live trace; it reads every unread
  feedback, this one included), never René's chat. A refused start is said (`analysis_refused`): the
  feedback stays in Flux, unread.
- `DELETE /flux/sample`: « Annuler »: nothing is sent; the item is rejected in its batch file. While the
  generator still writes, the flow is dropped at once and its item rejected when it lands.

**Dated now.** The item carries the instant it was written (the real clock, not the demo clock: the owner's
call, ADR-109), to the second, in every channel; so it is the newest in the Flux, even when `DEMO_NOW` is
earlier. A tester's item is dated the same way: one rule for both doors.

**One at a time, never stuck.** A flow left in `review` blocks the others for `REVIEW_TTL` at most: then it is
dropped (its item rejected) the next time anyone looks. The clock and the random source are dependencies, so
the tests inject both.

Errors are codes (`SampleError`), the web words them; `detail` is the technical line (English).
"""

import asyncio
import logging
import random
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, Literal, Protocol
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.activity.scope import acting_user
from app.analysis.routes import AnalysisRefused, AnalysisStarter, get_analysis_starter
from app.core.instruction import MAX_INSTRUCTION
from app.core.settings import Settings, get_settings
from app.domain.keys import format_key
from app.domain.vocabulary import Channel, FeedbackKind, Segment
from app.ingest.routes import get_feedback_lookup
from app.seed.world import segment_of
from app.seedgen.batch import Batch, GenItem, Origin, list_batches, read_batch, write_batch
from app.seedgen.canon import Canon
from app.seedgen.guard import CanonGuard
from app.seedgen.loader import LoadReport
from app.seedgen.plan import DATASET_CHANNEL_MIX, DATASET_KIND_MIX, PlanError
from app.seedgen.routes import (
    GenerateJob,
    Generating,
    Loading,
    LoadOutcome,
    Refused,
    ReviewUpdate,
    get_canon,
    get_generated_dir,
    get_job,
    get_loading,
    load_accepted,
    review_item,
    start_generation,
)
from app.seedgen.sample_models import (
    GeneratorModel,
    GeneratorModels,
    LlmFactory,
    get_generator_models,
    pick,
)
from app.seedgen.sample_preview import (
    SamplePreview,
    SampleSettings,
    draw_settings,
    preview,
    to_generate,
)
from app.seedgen.sample_written import MAX_TEXT, WriteBody, WriteRefused, written_batch

log = logging.getLogger(__name__)
router = APIRouter(prefix="/flux/sample", tags=["flux"])

REVIEW_TTL = timedelta(minutes=15)  # a flow waiting on its PO stops blocking the others after this

SampleStep = Literal["idle", "generating", "review", "delivering", "ingesting", "done", "error"]
# What went wrong: the generator failed, its checks dropped the item twice, the delivery failed, ingest did
# not start or did not save the feedback.
SampleError = Literal["generation", "dropped", "delivery", "ingest"]
After = Literal["analyse", "unread"]  # what follows the delivery (the modal's switch)
RUNNING: frozenset[SampleStep] = frozenset({"generating", "delivering", "ingesting"})
NO_MODEL = "no model can write the feedback: none verified for JSON answers is configured (Settings → Models)"


def dated(item: GenItem, at: datetime, tz: ZoneInfo) -> GenItem:
    """The item dated `at`, to the second: the loader writes `days_ago` days before its clock's day at `time`,
    so with `at` as its clock, day 0 at `at`'s local time is `at` itself."""
    local = at.astimezone(tz)
    return item.model_copy(
        update={
            "days_ago": 0,
            "time": local.strftime("%H:%M:%S"),
            "labels": item.labels.model_copy(update={"days_ago": 0}),
        }
    )


# ── The views ───────────────────────────────────────────────────────────────────────────────────────


class SampleItem(BaseModel):
    """The feedback as the review shows it: the text that may be edited, and what code or the tester chose."""

    id: str  # GEN-…, its batch's
    channel: Channel
    subject: str | None  # e-mail and Intake ticket only; not editable here
    text: str
    company: str  # the customer company (canon or new); "" for a tester's feedback with no account
    new_company: bool
    author: str
    role: str
    kind: FeedbackKind
    comment_on: str | None  # a Plane comment's work item, by its title
    received_at: datetime  # the instant it is dated (now)
    injection: bool  # carries an instruction addressed to an AI (a security test); a tester's: unknown, False
    origin: Origin  # `generator`: the model wrote it; `tester`: the person did, no model
    provider: str  # the model that wrote it (its batch's): the modal's chip, the generator's, not René's
    model: str  # both "" for a tester's feedback


class SampleView(BaseModel):
    step: SampleStep
    yours: bool  # the person asking started it: only they see the item, send or cancel it
    item: SampleItem | None = None  # from `review` on, its owner only
    feedback_id: int | None = None  # `done`
    feedback_key: str | None = None  # FB-…
    error: SampleError | None = None
    detail: str | None = None  # the technical line under the error (English)
    expires_at: datetime | None = None  # `review`: when it stops blocking the others
    after: After | None = None  # from the send on: what follows the delivery
    analysis_run_id: int | None = None  # `done` with `analyse`: the run to follow (`GET /runs/{id}/trace`)
    analysis_refused: str | None = None  # `done` with `analyse`: why it did not start (English)


def item_view(item: GenItem, at: datetime, wrote: tuple[str, str]) -> SampleItem:
    return SampleItem(
        id=item.id,
        channel=item.channel,
        subject=item.subject,
        text=item.body,
        company=item.account_name,
        new_company=item.new_account,
        author=item.author.name,
        role=item.author.role,
        kind=item.labels.kind,
        comment_on=item.comment_on_title,
        received_at=at,
        injection="suspicious_instruction" in item.labels.flags,
        origin=item.origin,
        provider=wrote[0],
        model=wrote[1],
    )


# ── What the flow talks to (the tests give fakes) ───────────────────────────────────────────────────


class SampleFailed(Exception):
    def __init__(self, error: SampleError, detail: str | None = None) -> None:
        super().__init__(detail or error)
        self.error, self.detail = error, detail


class Works(Protocol):
    """The generator, the review, the load, the feedback table and the analysis, as the flow uses them."""

    def refusal(self) -> str | None:
        """Why no flow can start or send now (another run or writer goes on), or None."""
        ...

    def start(self, settings: SampleSettings, llm_for: LlmFactory) -> str:
        """Starts the generation on `llm_for`'s client; returns its batch id. Raises `Refused`."""
        ...

    async def written(self, batch_id: str) -> Batch:
        """The batch once the generation ended. Raises `SampleFailed("generation")`."""
        ...

    def taken_tags(self) -> list[str]:
        """The tags of the batch files there are (a new one must not repeat them)."""
        ...

    def save(self, batch: Batch) -> None: ...

    def review(self, batch_id: str, item_id: str, update: ReviewUpdate) -> GenItem:
        """The console's review path. Raises `Refused`."""
        ...

    async def deliver(self, batch_id: str, at: datetime) -> LoadReport:
        """The console's load, dated `at`, which starts ingest. Raises `Refused`; `SampleFailed("ingest")`
        when ingest did not start."""
        ...

    async def ingested(self) -> None:
        """Returns once the ingest the delivery started has ended."""
        ...

    async def find(self, channel: Channel, source_ref: str) -> int | None:
        """The feedback ingest made of the channel's message, or None."""
        ...

    async def analyse(self) -> int:
        """Starts the analysis run; its id. Raises `AnalysisRefused`."""
        ...


class FeedbackFinder(Protocol):
    """A stored feedback by its channel's own id (`ingest.store.SqlFeedbackLookup`): the generator itself
    never reads René's database, ingest's store does."""

    async def find(self, channel: str, source_ref: str) -> int | None: ...


RUN_NAMES = {"ingest": "an ingest", "analyze": "an analysis", "prioritize": "a prioritization"}


@dataclass
class LiveWorks:
    """The console generator's own functions (`routes.py`), the feedback table and the analysis starter."""

    gen: Generating
    loading: Loading
    finder: FeedbackFinder
    start_analysis: AnalysisStarter

    def refusal(self) -> str | None:
        for runner in (self.loading.ingest, self.loading.analysis, self.loading.prioritize):
            if runner.busy:
                return f"{RUN_NAMES.get(runner.graph, runner.graph)} is running: try again once it is done"
        if self.gen.job.busy:
            return "the console's generator is writing: try again once it is done"
        if self.loading.gate.busy:
            return "a load is writing into the channels: try again once it is done"
        return None

    def start(self, settings: SampleSettings, llm_for: LlmFactory) -> str:
        return start_generation(replace(self.gen, llm_for=llm_for, configured=True), to_generate(settings))

    async def written(self, batch_id: str) -> Batch:
        job = self.gen.job
        if job.task is not None:
            await asyncio.shield(job.task)  # `_run` never raises: it records the error on the job
        if job.error is not None:
            raise SampleFailed("generation", job.error)
        return read_batch(self.gen.directory, batch_id)

    def taken_tags(self) -> list[str]:
        directory = self.gen.directory
        return [b.tag for b in list_batches(directory)] if directory.is_dir() else []

    def save(self, batch: Batch) -> None:
        write_batch(self.gen.directory, batch)

    def review(self, batch_id: str, item_id: str, update: ReviewUpdate) -> GenItem:
        return review_item(self.gen.directory, self.gen.canon, batch_id, item_id, update)

    async def deliver(self, batch_id: str, at: datetime) -> LoadOutcome:
        outcome = await load_accepted(self.loading, batch_id, clock=at)
        if outcome.ingest.run_id is None:
            raise SampleFailed("ingest", outcome.ingest.refused)
        return outcome

    async def ingested(self) -> None:
        task = self.loading.ingest.task
        if task is not None:
            await asyncio.shield(task)  # the runner's task records its own failure; it never raises

    async def find(self, channel: Channel, source_ref: str) -> int | None:
        return await self.finder.find(channel, source_ref)

    async def analyse(self) -> int:
        return await self.start_analysis()


# ── The flow: one at a time for the whole API ───────────────────────────────────────────────────────


class SampleFlow:
    """The flow in progress (or the last one), as the Flux page polls it."""

    def __init__(self) -> None:
        self.step: SampleStep = "idle"
        self.owner: str | None = None
        self.round = 0  # each start or cancel opens a new round: a task of an older round writes no state
        self.batch_id: str | None = None
        self.item: GenItem | None = None
        self.wrote: tuple[str, str] = ("", "")  # the provider and model its batch was written with
        self.at: datetime | None = None  # the instant the item is dated
        self.review_since: datetime | None = None
        self.feedback_id: int | None = None
        self.error: SampleError | None = None
        self.detail: str | None = None
        self.after: After | None = None
        self.analysis_run_id: int | None = None
        self.analysis_refused: str | None = None
        self.task: asyncio.Task[Any] | None = None
        self.works: Works | None = None  # what its start was given: an expired review is set aside with it

    def expired(self, now: datetime) -> bool:
        return (
            self.step == "review" and self.review_since is not None and now - self.review_since > REVIEW_TTL
        )

    def blocks(self, now: datetime) -> bool:
        return self.step in RUNNING or (self.step == "review" and not self.expired(now))

    def reset(self) -> None:
        self.round += 1
        self.step, self.owner, self.batch_id, self.item, self.at = "idle", None, None, None, None
        self.review_since, self.feedback_id, self.error, self.detail = None, None, None, None
        self.wrote, self.after, self.analysis_run_id, self.analysis_refused = ("", ""), None, None, None
        self.works = None

    def fail(self, error: SampleError, detail: str | None) -> None:
        self.step, self.error, self.detail = "error", error, (detail or "")[:500] or None

    def in_review(self, item: GenItem, at: datetime, now: datetime, wrote: tuple[str, str]) -> None:
        self.wrote, self.item, self.at, self.review_since, self.step = wrote, item, at, now, "review"

    def view(self, user: str, now: datetime) -> SampleView:
        yours = self.owner is not None and self.owner == user
        item = None
        if yours and self.item is not None and self.at is not None:
            item = item_view(self.item, self.at, self.wrote)
        done = self.step == "done" and self.feedback_id is not None
        return SampleView(
            step=self.step,
            yours=yours,
            item=item,
            feedback_id=self.feedback_id if done else None,
            feedback_key=format_key("feedback", self.feedback_id) if done and self.feedback_id else None,
            error=self.error if yours else None,
            detail=self.detail if yours else None,
            expires_at=self.review_since + REVIEW_TTL
            if self.step == "review" and self.review_since
            else None,
            after=self.after,
            analysis_run_id=self.analysis_run_id if done else None,
            analysis_refused=self.analysis_refused if done and yours else None,
        )


def _reject(works: Works, batch_id: str | None, item: GenItem | None) -> None:
    """The item set aside in its batch file (the console shows it rejected): nothing was sent."""
    if batch_id is None or item is None:
        return
    try:
        works.review(batch_id, item.id, ReviewUpdate(status="rejected"))
    except (Refused, OSError, ValueError) as e:  # the file is the console's record; the flow goes on
        log.warning("flux sample: %s not marked rejected (%s)", item.id, e)


def settle(flow: SampleFlow, now: datetime) -> None:
    """A review left unanswered past `REVIEW_TTL` is dropped: its item rejected, the flow idle."""
    if flow.expired(now):
        if flow.works is not None:
            _reject(flow.works, flow.batch_id, flow.item)
        flow.reset()


async def _generate(
    flow: SampleFlow, works: Works, batch_id: str, at: Callable[[], datetime], tz: ZoneInfo
) -> None:
    turn = flow.round
    try:
        batch = await works.written(batch_id)
        if not batch.items:
            raise SampleFailed("dropped", "; ".join(r for d in batch.dropped for r in d.reasons) or None)
        when = at()
        item = dated(batch.items[0], when, tz)
        works.save(batch.model_copy(update={"items": [item, *batch.items[1:]]}))
    except SampleFailed as e:
        if flow.round == turn:
            flow.fail(e.error, e.detail)
        return
    except Exception as e:  # a bug: shown to the PO as the generator's failure, logged with its trace
        log.exception("flux sample: the generation failed")
        if flow.round == turn:
            flow.fail("generation", f"{type(e).__name__}: {e}")
        return
    if flow.round != turn:  # cancelled (or replaced) while the generator wrote: set aside
        _reject(works, batch_id, item)
        return
    flow.in_review(item, when, at(), (batch.provider, batch.model))


async def _follow(works: Works, after: After) -> tuple[int | None, str | None]:
    """What follows a feedback found: nothing (`unread`), or the analysis run (its id, or why it did not
    start: the feedback stays in Flux, unread)."""
    if after == "unread":
        return None, None
    try:
        return await works.analyse(), None
    except AnalysisRefused as e:
        return None, str(e)
    except Exception as e:  # the run row could not be written (database down, ...): said, never raised
        log.exception("flux sample: the analysis did not start")
        return None, f"{type(e).__name__}: {e}"[:500]


async def _deliver(
    flow: SampleFlow, works: Works, batch_id: str, item: GenItem, when: datetime, after: After
) -> None:
    turn = flow.round
    try:
        report = await works.deliver(batch_id, when)
        if flow.round != turn:
            return
        flow.step = "ingesting"
        await works.ingested()
        ref = report.refs.get(item.id)
        found = await works.find(item.channel, ref) if ref else None
        if found is None:
            raise SampleFailed("ingest", f"no feedback for {item.channel} {ref} after the ingest")
    except Refused as e:
        if flow.round == turn:
            flow.fail("delivery", f"{e.status}: {e.detail}")
        return
    except SampleFailed as e:
        if flow.round == turn:
            flow.fail(e.error, e.detail)
        return
    except Exception as e:
        log.exception("flux sample: the delivery failed")
        if flow.round == turn:
            flow.fail("delivery", f"{type(e).__name__}: {e}")
        return
    if flow.round != turn:
        return
    run_id, refused = await _follow(works, after)
    if flow.round == turn:
        flow.feedback_id, flow.analysis_run_id, flow.analysis_refused = found, run_id, refused
        flow.step = "done"


# ── Dependencies (the tests override them) ──────────────────────────────────────────────────────────


@lru_cache
def get_sample_flow() -> SampleFlow:
    return SampleFlow()


def get_sample_clock() -> Callable[[], datetime]:
    """The real clock: the item is dated when it is written (ADR-109), not on the demo clock."""
    return lambda: datetime.now(UTC)


def get_sample_rng() -> random.Random:
    return random.Random()  # seeded from the system: a new feedback each time


def _chosen_per_run(guard: CanonGuard) -> Any:
    raise RuntimeError("the sample's model is chosen per run: LiveWorks.start passes it")


def get_works(
    settings: Annotated[Settings, Depends(get_settings)],
    canon: Annotated[Canon, Depends(get_canon)],
    directory: Annotated[Path, Depends(get_generated_dir)],
    job: Annotated[GenerateJob, Depends(get_job)],
    loading: Annotated[Loading, Depends(get_loading)],
    finder: Annotated[FeedbackFinder, Depends(get_feedback_lookup)],
    start_analysis: Annotated[AnalysisStarter, Depends(get_analysis_starter)],
) -> Works:
    """The console generator's pieces without its model: the console's factory reads the console's choice
    (`routes.get_llm_factory`); the sample takes the model the tester picked, per run (`LiveWorks.start`)."""
    gen = Generating(settings, canon, directory, job, llm_for=_chosen_per_run, configured=False)
    return LiveWorks(gen, loading, finder, start_analysis)


FlowDep = Annotated[SampleFlow, Depends(get_sample_flow)]
WorksDep = Annotated[Works, Depends(get_works)]
ClockDep = Annotated[Callable[[], datetime], Depends(get_sample_clock)]
RngDep = Annotated[random.Random, Depends(get_sample_rng)]
ModelsDep = Annotated[GeneratorModels, Depends(get_generator_models)]
CanonDep = Annotated[Canon, Depends(get_canon)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


# ── Reads: the modal's options, a draw, the preview ─────────────────────────────────────────────────


class ModuleOption(BaseModel):
    id: str
    name: str


class ContactOption(BaseModel):
    name: str
    role: str


class AccountOption(BaseModel):
    id: str
    name: str
    segment: Segment
    contacts: list[ContactOption]


class BacklogOption(BaseModel):
    id: str
    title: str
    module: str


class SampleOptions(BaseModel):
    models: list[GeneratorModel]  # empty: no model can write (the modal says it; « Écrire » still works)
    default: GeneratorModel | None
    draw: SampleSettings  # a first draw, so the modal opens on settings
    channels: list[Channel]
    kinds: list[FeedbackKind]
    modules: list[ModuleOption]
    accounts: list[AccountOption]  # « Écrire »: the canon's customers and who may sign
    backlog: list[BacklogOption]  # « Écrire »: what a Plane comment may sit under
    max_text: int
    max_instruction: int


@router.get("/options")
async def sample_options(models: ModelsDep, canon: CanonDep, rng: RngDep) -> SampleOptions:
    offered = await models.offered()
    world = canon.world
    return SampleOptions(
        models=offered,
        default=await models.default(offered),
        draw=draw_settings(rng),
        channels=list(DATASET_CHANNEL_MIX),
        kinds=list(DATASET_KIND_MIX),
        modules=[ModuleOption(id=m.id, name=m.name) for m in world.modules],
        accounts=[
            AccountOption(
                id=a.id,
                name=a.name,
                segment=segment_of(world, a.seats),
                contacts=[ContactOption(name=c.name, role=c.role) for c in a.contacts],
            )
            for a in world.accounts
        ],
        backlog=[BacklogOption(id=b.id, title=b.title, module=b.module) for b in world.backlog],
        max_text=MAX_TEXT,
        max_instruction=MAX_INSTRUCTION,
    )


@router.get("/draw")
async def sample_draw(rng: RngDep) -> SampleSettings:
    """« Tirer à nouveau »: code draws other settings (`draw_settings`)."""
    return draw_settings(rng)


class PreviewQuery(SampleSettings):
    provider: str
    model: str


async def _chosen(models: GeneratorModels, provider: str, model: str) -> GeneratorModel:
    offered = await models.offered()
    if not offered:
        raise HTTPException(status_code=503, detail=NO_MODEL)
    chosen = pick(offered, provider, model)
    if chosen is None:
        raise HTTPException(
            status_code=422, detail=f"{provider}/{model} cannot write the feedback: not an offered model"
        )
    return chosen


@router.get("/preview")
async def sample_preview(
    query: Annotated[PreviewQuery, Query()], models: ModelsDep, canon: CanonDep
) -> SamplePreview:
    """« Ce qui est envoyé au modèle »: the planned item and the first call's messages, as that call sends
    them (`sample_preview.preview`: the run's own functions and client). No model call."""
    chosen = await _chosen(models, query.provider, query.model)
    settings = SampleSettings.model_validate(query.model_dump(exclude={"provider", "model"}))
    try:
        return preview(settings, canon, models.factory(chosen))
    except PlanError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e


# ── Writes ──────────────────────────────────────────────────────────────────────────────────────────


class StartBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    settings: SampleSettings
    provider: str
    model: str


class SendBody(BaseModel):
    """The text, edited or not: customer data, kept as text (rule 11); and what follows the delivery."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=MAX_TEXT)
    after: After = "unread"

    @field_validator("text")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("the text is empty")
        return value


def _own(flow: SampleFlow, user: str) -> None:
    if flow.owner != user:
        raise HTTPException(status_code=409, detail="this customer feedback is someone else's to send")


def _may_start(flow: SampleFlow, works: Works, user: str, now: datetime) -> bool:
    """409 unless a new item may start now; True when it replaces the person's own item in review."""
    replace_own = flow.step == "review" and flow.owner == user
    if flow.blocks(now) and not replace_own:
        raise HTTPException(status_code=409, detail=f"a customer feedback is on its way ({flow.step})")
    if (why := works.refusal()) is not None:
        raise HTTPException(status_code=409, detail=why)
    return replace_own


@router.get("")
async def sample_view(flow: FlowDep, clock: ClockDep) -> SampleView:
    settle(flow, clock())
    return flow.view(acting_user(), clock())


@router.post("", status_code=202)
async def sample_start(
    body: StartBody,
    flow: FlowDep,
    works: WorksDep,
    models: ModelsDep,
    canon: CanonDep,
    clock: ClockDep,
    settings: SettingsDep,
) -> SampleView:
    """« Générer » (or « Régénérer »): the generator writes the item the settings plan, on the chosen
    model."""
    user, now = acting_user(), clock()
    settle(flow, now)
    chosen = await _chosen(models, body.provider, body.model)
    if body.settings.module is not None and body.settings.module not in {m.id for m in canon.world.modules}:
        raise HTTPException(status_code=422, detail=f"unknown module {body.settings.module!r}")
    replace_own = _may_start(flow, works, user, now)
    try:
        batch_id = works.start(body.settings, models.factory(chosen))
    except Refused as e:
        raise HTTPException(status_code=e.status, detail=e.detail) from e
    if replace_own:
        _reject(works, flow.batch_id, flow.item)
    flow.reset()
    flow.step, flow.owner, flow.batch_id, flow.works = "generating", user, batch_id, works
    tz = ZoneInfo(settings.demo_timezone)
    flow.task = asyncio.create_task(_generate(flow, works, batch_id, clock, tz))
    return flow.view(user, now)


@router.post("/write")
async def sample_write(
    body: WriteBody, flow: FlowDep, works: WorksDep, canon: CanonDep, clock: ClockDep, settings: SettingsDep
) -> SampleView:
    """« Écrire »: the tester's own feedback, no model, straight to the review."""
    user, now = acting_user(), clock()
    settle(flow, now)
    replace_own = _may_start(flow, works, user, now)
    try:
        batch = written_batch(body, canon, now, ZoneInfo(settings.demo_timezone), works.taken_tags())
    except WriteRefused as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    works.save(batch)
    if replace_own:
        _reject(works, flow.batch_id, flow.item)
    flow.reset()
    flow.owner, flow.batch_id, flow.works = user, batch.batch, works
    flow.in_review(batch.items[0], now, now, ("", ""))
    return flow.view(user, now)


@router.post("/send", status_code=202)
async def sample_send(body: SendBody, flow: FlowDep, works: WorksDep, clock: ClockDep) -> SampleView:
    """« Valider et envoyer »: the text accepted through the console's review, then delivered."""
    user, now = acting_user(), clock()
    settle(flow, now)
    if flow.step != "review" or flow.item is None or flow.batch_id is None or flow.at is None:
        raise HTTPException(status_code=409, detail=f"no customer feedback waits to be sent ({flow.step})")
    _own(flow, user)
    if (why := works.refusal()) is not None:
        raise HTTPException(status_code=409, detail=why)
    try:
        item = works.review(
            flow.batch_id, flow.item.id, ReviewUpdate(status="accepted", body=body.text.strip())
        )
    except Refused as e:
        raise HTTPException(status_code=e.status, detail=e.detail) from e
    flow.item, flow.step, flow.after = item, "delivering", body.after
    flow.task = asyncio.create_task(_deliver(flow, works, flow.batch_id, item, flow.at, body.after))
    return flow.view(user, now)


@router.delete("")
async def sample_cancel(flow: FlowDep, works: WorksDep, clock: ClockDep) -> SampleView:
    """« Annuler »: nothing is sent. A delivery under way cannot be called back (409)."""
    user, now = acting_user(), clock()
    settle(flow, now)
    if flow.step == "idle":
        return flow.view(user, now)
    _own(flow, user)
    if flow.step in ("delivering", "ingesting"):
        raise HTTPException(status_code=409, detail="the customer feedback is already on its way")
    if flow.step == "review":
        _reject(works, flow.batch_id, flow.item)
    flow.reset()  # `generating`: the generation's task sets its item aside when it lands
    return flow.view(user, now)
