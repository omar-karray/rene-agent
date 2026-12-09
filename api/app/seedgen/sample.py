"""Flux's « Recevoir un retour client » (owner, 2026-12-09, ADR-109): one random customer feedback, written by
the generator, reviewed by the PO, delivered to its channel, read by ingest, then analysed with René.

A product action, open to every signed-in person (reviewers included, `tests/test_console_read_only.py`): it
writes fictional data only, through the console generator's own functions (`routes.start_generation`,
`review_item`, `load_accepted`), so the two doors cannot drift. The console's generator routes stay an
admin's.

    POST /flux/sample          generating ──→ review ──(POST /flux/sample/send {text})──→ delivering
                                                │                                             │
                                  DELETE ← cancelled, nothing sent                 ingesting ─┴→ done (FB-…)
                                                                                   any step → error

- `POST /flux/sample` (202): code draws the item (`sample_settings`): a random seed, the channel and the kind
  drawn from the generator's « auto » mixes (dealing one item by largest remainder would always give the
  largest share: an e-mail feature request), a new company with the generator's default share, all modules,
  and an injection attempt with probability 1/5 (`INJECTION_CHANCE`), so René's `suspicious_instruction` path
  shows live. The cloud model writes it behind its canon guard (rule 12, `guard.py`). 503 without the cloud
  model; 409 while a flow runs, or the console's generator, a load, an ingest, an analysis or a
  prioritization. The person whose flow waits in `review` may post again: « Régénérer » (the item they had is
  rejected in its batch file, nothing is sent).
- `GET /flux/sample`: the flow (`SampleView`). Only its owner (the person who started it) sees the item and
  may send or cancel it; the others see that one is going on.
- `POST /flux/sample/send {text}` (202): the PO's text (edited or not) goes through the console's review path
  (accepted, the checks run again on an edit), then in the background: the load into its channel (which
  starts ingest), the wait for that ingest, the feedback found by the channel's own id (`LoadReport.refs`).
- `DELETE /flux/sample`: « Annuler »: nothing is sent; the item is rejected in its batch file. While the
  generator still writes, the flow is dropped at once and its item rejected when it lands.

**Dated now.** The item carries the instant the generator wrote it (the real clock, not the demo clock: the
owner's call, ADR-109), to the second, in every channel (the mail's `Date`, Plane's relay line, the drop's
`submitted_at`); so it is the newest in the Flux, even when `DEMO_NOW` is earlier. The batch file says so:
`days_ago` 0, `time` HH:MM:SS in the demo time zone.

**One at a time, never stuck.** A flow left in `review` blocks the others for `REVIEW_TTL` at most: then it is
dropped (its item rejected) the next time anyone looks. The clock and the random source are dependencies, so
the tests inject both.

Errors are codes (`SampleError`), the web words them; `detail` is the technical line (English).
"""

import asyncio
import logging
import random
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Annotated, Any, Literal, Protocol
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.activity.scope import acting_user
from app.core.settings import Settings, get_settings
from app.domain.keys import format_key
from app.domain.vocabulary import Channel, FeedbackKind
from app.ingest.routes import get_feedback_lookup
from app.seedgen.batch import Batch, GenItem, read_batch, write_batch
from app.seedgen.loader import LoadReport
from app.seedgen.plan import DATASET_CHANNEL_MIX, DATASET_KIND_MIX, GenerateSettings
from app.seedgen.routes import (
    Generating,
    Loading,
    LoadOutcome,
    Refused,
    ReviewUpdate,
    get_generating,
    get_loading,
    load_accepted,
    review_item,
    start_generation,
)

log = logging.getLogger(__name__)
router = APIRouter(prefix="/flux/sample", tags=["flux"])

INJECTION_CHANCE = 0.2  # one feedback in five carries an injection attempt (owner, 2026-12-09)
REVIEW_TTL = timedelta(minutes=15)  # a flow waiting on its PO stops blocking the others after this
MAX_TEXT = 4000  # characters: a long e-mail; the generator's longest band is 260 words

SampleStep = Literal["idle", "generating", "review", "delivering", "ingesting", "done", "error"]
# What went wrong: the generator failed, its checks dropped the item twice, the delivery failed, ingest did
# not start or did not save the feedback.
SampleError = Literal["generation", "dropped", "delivery", "ingest"]
RUNNING: frozenset[SampleStep] = frozenset({"generating", "delivering", "ingesting"})


# ── What code draws ─────────────────────────────────────────────────────────────────────────────────


def sample_settings(rng: random.Random) -> GenerateSettings:
    """One item's generator settings, drawn by code (rule 1): the channel and the kind from the « auto »
    mixes, a new company with the default share, an injection with `INJECTION_CHANCE`, a random seed; all
    modules."""
    channels, kinds = list(DATASET_CHANNEL_MIX), list(DATASET_KIND_MIX)
    channel = rng.choices(channels, weights=[DATASET_CHANNEL_MIX[c] for c in channels])[0]
    kind = rng.choices(kinds, weights=[DATASET_KIND_MIX[k] for k in kinds])[0]
    new_company = rng.random() < GenerateSettings().new_company_share
    injected = rng.random() < INJECTION_CHANCE
    return GenerateSettings(
        count=1,
        channels={channel: 1},
        kinds={kind: 1},
        new_company_share=1.0 if new_company else 0.0,
        injections=1 if injected else 0,
        window_days=1,  # the plan's date is replaced by the instant it is written (`dated`)
        seed=rng.randrange(2**31),
    )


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
    """The generated feedback as the review modal shows it: the text the PO may edit, and what code chose."""

    id: str  # GEN-…, its batch's
    channel: Channel
    subject: str | None  # e-mail and Intake ticket only; not editable here
    text: str
    company: str  # the customer company (canon or new)
    new_company: bool
    author: str
    role: str
    kind: FeedbackKind
    comment_on: str | None  # a Plane comment's work item, by its title
    received_at: datetime  # the instant it is dated (now)
    injection: bool  # carries an instruction addressed to an AI (a security test)
    provider: str  # the model that wrote it (its batch's): the modal's chip, the generator's, not René's
    model: str


class SampleView(BaseModel):
    step: SampleStep
    yours: bool  # the person asking started it: only they see the item, send or cancel it
    item: SampleItem | None = None  # from `review` on, its owner only
    feedback_id: int | None = None  # `done`
    feedback_key: str | None = None  # FB-…
    error: SampleError | None = None
    detail: str | None = None  # the technical line under the error (English)
    expires_at: datetime | None = None  # `review`: when it stops blocking the others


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
        provider=wrote[0],
        model=wrote[1],
    )


# ── What the flow talks to (the tests give fakes) ───────────────────────────────────────────────────


class SampleFailed(Exception):
    def __init__(self, error: SampleError, detail: str | None = None) -> None:
        super().__init__(detail or error)
        self.error, self.detail = error, detail


class Works(Protocol):
    """The generator, the review, the load and the feedback table, as the flow uses them."""

    @property
    def configured(self) -> bool: ...

    def refusal(self) -> str | None:
        """Why no flow can start or send now (another run or writer goes on), or None."""
        ...

    def start(self, settings: GenerateSettings) -> str:
        """Starts the generation; returns its batch id. Raises `Refused`."""
        ...

    async def written(self, batch_id: str) -> Batch:
        """The batch once the generation ended. Raises `SampleFailed("generation")`."""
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


class FeedbackFinder(Protocol):
    """A stored feedback by its channel's own id (`ingest.store.SqlFeedbackLookup`): the generator itself
    never reads René's database, ingest's store does."""

    async def find(self, channel: str, source_ref: str) -> int | None: ...


RUN_NAMES = {"ingest": "an ingest", "analyze": "an analysis", "prioritize": "a prioritization"}


@dataclass
class LiveWorks:
    """The console generator's own functions (`routes.py`), and the feedback table."""

    gen: Generating
    loading: Loading
    finder: FeedbackFinder

    @property
    def configured(self) -> bool:
        return self.gen.configured

    def refusal(self) -> str | None:
        for runner in (self.loading.ingest, self.loading.analysis, self.loading.prioritize):
            if runner.busy:
                return f"{RUN_NAMES.get(runner.graph, runner.graph)} is running: try again once it is done"
        if self.gen.job.busy:
            return "the console's generator is writing: try again once it is done"
        if self.loading.gate.busy:
            return "a load is writing into the channels: try again once it is done"
        return None

    def start(self, settings: GenerateSettings) -> str:
        return start_generation(self.gen, settings)

    async def written(self, batch_id: str) -> Batch:
        job = self.gen.job
        if job.task is not None:
            await asyncio.shield(job.task)  # `_run` never raises: it records the error on the job
        if job.error is not None:
            raise SampleFailed("generation", job.error)
        return read_batch(self.gen.directory, batch_id)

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
        self.works = None

    def fail(self, error: SampleError, detail: str | None) -> None:
        self.step, self.error, self.detail = "error", error, (detail or "")[:500] or None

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
    flow.wrote = (batch.provider, batch.model)
    flow.item, flow.at, flow.review_since, flow.step = item, when, at(), "review"


async def _deliver(flow: SampleFlow, works: Works, batch_id: str, item: GenItem, when: datetime) -> None:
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
    if flow.round == turn:
        flow.feedback_id, flow.step = found, "done"


# ── Dependencies (the tests override them) ──────────────────────────────────────────────────────────


@lru_cache
def get_sample_flow() -> SampleFlow:
    return SampleFlow()


def get_sample_clock() -> Callable[[], datetime]:
    """The real clock: the item is dated when it is written (ADR-109), not on the demo clock."""
    return lambda: datetime.now(UTC)


def get_sample_rng() -> random.Random:
    return random.Random()  # seeded from the system: a new feedback each time


def get_works(
    gen: Annotated[Generating, Depends(get_generating)],
    loading: Annotated[Loading, Depends(get_loading)],
    finder: Annotated[FeedbackFinder, Depends(get_feedback_lookup)],
) -> Works:
    return LiveWorks(gen, loading, finder)


FlowDep = Annotated[SampleFlow, Depends(get_sample_flow)]
WorksDep = Annotated[Works, Depends(get_works)]
ClockDep = Annotated[Callable[[], datetime], Depends(get_sample_clock)]


# ── Routes ──────────────────────────────────────────────────────────────────────────────────────────


class SendBody(BaseModel):
    """The PO's text, edited or not: customer data, kept as text (rule 11)."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=MAX_TEXT)

    @field_validator("text")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("the text is empty")
        return value


def _own(flow: SampleFlow, user: str) -> None:
    if flow.owner != user:
        raise HTTPException(status_code=409, detail="this customer feedback is someone else's to send")


@router.get("")
async def sample_view(flow: FlowDep, clock: ClockDep) -> SampleView:
    settle(flow, clock())
    return flow.view(acting_user(), clock())


@router.post("", status_code=202)
async def sample_start(
    flow: FlowDep,
    works: WorksDep,
    clock: ClockDep,
    rng: Annotated[random.Random, Depends(get_sample_rng)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> SampleView:
    """« Recevoir un retour client »: the generator writes one item (or another one: « Régénérer »)."""
    user, now = acting_user(), clock()
    settle(flow, now)
    if not works.configured:
        raise HTTPException(
            status_code=503,
            detail="the cloud model is not configured (MISTRAL_API_KEY): no feedback to write",
        )
    regenerate = flow.step == "review" and flow.owner == user
    if flow.blocks(now) and not regenerate:
        raise HTTPException(status_code=409, detail=f"a customer feedback is on its way ({flow.step})")
    if (why := works.refusal()) is not None:
        raise HTTPException(status_code=409, detail=why)
    try:
        batch_id = works.start(sample_settings(rng))
    except Refused as e:
        raise HTTPException(status_code=e.status, detail=e.detail) from e
    if regenerate:
        _reject(works, flow.batch_id, flow.item)
    flow.reset()
    flow.step, flow.owner, flow.batch_id, flow.works = "generating", user, batch_id, works
    tz = ZoneInfo(settings.demo_timezone)
    flow.task = asyncio.create_task(_generate(flow, works, batch_id, clock, tz))
    return flow.view(user, now)


@router.post("/send", status_code=202)
async def sample_send(body: SendBody, flow: FlowDep, works: WorksDep, clock: ClockDep) -> SampleView:
    """« Valider et envoyer »: the PO's text accepted through the console's review, then delivered."""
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
    flow.item, flow.step = item, "delivering"
    flow.task = asyncio.create_task(_deliver(flow, works, flow.batch_id, item, flow.at))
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
