"""Flux's « Recevoir un retour client » (ADR-109, `app/seedgen/sample.py`): one random feedback, generated,
reviewed by the PO, delivered, ingested, found.

Offline: the flow's tests run on fake works (no model, no channel, no database); the last test runs the
console generator's own functions on the fake chat model, a recorded Plane and Mailpit and the in-memory
ingest, with only the feedback table faked. The clock and the random source are injected.
"""

import asyncio
import random
import threading
import time
from collections.abc import Iterator, Sequence
from contextlib import nullcontext
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app.activity.scope import acting_user
from app.core.settings import Settings, get_settings
from app.core.storage import LocalBackend, Storage
from app.domain.vocabulary import Channel
from app.ingest.routes import get_feedback_lookup, get_ingest_context_factory
from app.main import app
from app.platform.storage import get_storage
from app.runtime.graph_runs import (
    GraphRunner,
    get_analysis_runner,
    get_ingest_runner,
    get_prioritize_runner,
    get_seed_runner,
    get_trace_hub,
)
from app.runtime.trace import TraceHub
from app.seed import load as seed_load
from app.seedgen import loader
from app.seedgen.batch import Batch, GenItem, read_batch
from app.seedgen.loader import Count, LoadReport, written_at
from app.seedgen.plan import GenerateSettings
from app.seedgen.routes import (
    GenerateJob,
    LoadGate,
    Refused,
    ReviewUpdate,
    get_account_sink,
    get_cloud_configured,
    get_generated_dir,
    get_job,
    get_llm_factory,
    get_load_gate,
    get_mailpit_factory,
    get_plane_factory,
)
from app.seedgen.sample import (
    INJECTION_CHANCE,
    REVIEW_TTL,
    SampleFailed,
    SampleFlow,
    dated,
    get_sample_clock,
    get_sample_flow,
    get_sample_rng,
    get_works,
    sample_settings,
)
from tests.ingest.support.graph import _sources
from tests.seedgen.support.fakes import FictionModel, batch, fiction_client, item
from tests.seedgen.support.loader import Accounts
from tests.seedgen.support.routes import RecordedMailpit
from tests.simulator.support.plane import REPO, RecordedPlane

PARIS = ZoneInfo("Europe/Paris")
DEMO_NOW = datetime(2026, 12, 4, 9, 0, tzinfo=PARIS)  # the golden state's: earlier than the real clock
NOW = datetime(2026, 12, 9, 14, 3, 27, 600000, tzinfo=UTC)
REVIEWER = {"Remote-User": "rev", "Remote-Groups": "reviewers"}


class Draws(random.Random):
    """A random source whose `random()` answers these values in turn (the channel, the kind, the new company,
    the injection); `randrange` (the seed) stays the base class's."""

    def __init__(self, *values: float) -> None:
        super().__init__(7)
        self.values = list(values)

    def random(self) -> float:
        return self.values.pop(0)

    def getrandbits(self, k: int, /) -> int:  # defined here, `randrange` keeps using it, not `random()`
        return super().getrandbits(k)


class Clock:
    def __init__(self, at: datetime = NOW) -> None:
        self.at = at

    def __call__(self) -> datetime:
        return self.at


# ── What code draws, and the date ───────────────────────────────────────────────────────────────────


def test_code_draws_one_item_from_the_auto_mixes_and_injects_one_time_in_five() -> None:
    plain = sample_settings(Draws(0.0, 0.0, 0.9, 0.2))
    assert (plain.count, plain.channels, plain.kinds) == (1, {"email": 1}, {"feature_request": 1})
    assert (plain.new_company_share, plain.injections, plain.modules, plain.instruction) == (0.0, 0, [], None)
    other = sample_settings(Draws(0.99, 0.999, 0.1, 0.19))
    assert (other.channels, other.kinds) == ({"inapp": 1}, {"churn_risk": 1})
    assert (other.new_company_share, other.injections) == (1.0, 1)  # 0.1 < 0.3, 0.19 < 0.2

    rng = random.Random(2026)
    drawn = [sample_settings(rng) for _ in range(5000)]
    share = sum(s.injections for s in drawn) / len(drawn)
    assert INJECTION_CHANCE == 0.2 and abs(share - INJECTION_CHANCE) < 0.02
    assert {next(iter(s.channels or {})) for s in drawn} == {"email", "intake", "comment", "inapp"}
    assert len({s.seed for s in drawn}) > 4990  # a new seed each time


def test_the_item_is_dated_the_instant_it_was_written_whatever_the_demo_clock() -> None:
    gen = dated(item(1, "email"), NOW, PARIS)
    assert (gen.days_ago, gen.time, gen.labels.days_ago) == (0, "15:03:27", 0)
    # the loader dates it from that instant: to the second, later than anything dated on DEMO_NOW
    assert written_at(gen, NOW, PARIS) == NOW.replace(microsecond=0) > DEMO_NOW


# ── The flow on fake works ──────────────────────────────────────────────────────────────────────────


class FakeWorks:
    """The generator, the review, the load and the feedback table, as the flow uses them."""

    def __init__(self) -> None:
        self.configured = True
        self.why: str | None = None
        self.release = threading.Event()  # the generation lands once set
        self.release.set()
        self.generation_fails = False
        self.deliver_fails: Exception | None = None
        self.found: int | None = 42
        self.started: list[GenerateSettings] = []
        self.saved: dict[str, Batch] = {}
        self.reviews: list[tuple[str, ReviewUpdate]] = []
        self.delivered: list[tuple[str, datetime, str]] = []
        self.finds: list[tuple[str, str]] = []

    def refusal(self) -> str | None:
        return self.why

    def start(self, settings: GenerateSettings) -> str:
        self.started.append(settings)
        return f"gen-20261209-1403{len(self.started):02d}-AB12"

    async def written(self, batch_id: str) -> Batch:
        await asyncio.to_thread(self.release.wait)  # set from the test's thread
        if self.generation_fails:
            raise SampleFailed("generation", "LLMError: the provider is down")
        settings = self.started[-1]
        channel = next(iter(settings.channels or {"email": 1}))
        gen = item(len(self.started), channel, subject=None if channel in ("comment", "inapp") else "Jalons")
        if settings.injections:
            gen.labels.flags.append("suspicious_instruction")
        return batch([gen], batch_id)

    def save(self, b: Batch) -> None:
        self.saved[b.batch] = b

    def review(self, batch_id: str, item_id: str, update: ReviewUpdate) -> GenItem:
        self.reviews.append((item_id, update))
        gen = self.saved[batch_id].item(item_id).model_copy(deep=True)
        gen.review.status = update.status
        if update.body is not None:
            gen.body = update.body
        return gen

    async def deliver(self, batch_id: str, at: datetime) -> LoadReport:
        self.delivered.append((batch_id, at, acting_user()))
        if self.deliver_fails is not None:
            raise self.deliver_fails
        gen = self.saved[batch_id].items[0]
        return LoadReport(
            batch=batch_id,
            accounts=Count(),
            email=Count(written=1),
            intake=Count(),
            comment=Count(),
            inapp=Count(),
            loaded=[gen.id],
            refs={gen.id: f"ref-{gen.id}"},
        )

    async def ingested(self) -> None:
        await asyncio.sleep(0)

    async def find(self, channel: Channel, source_ref: str) -> int | None:
        self.finds.append((channel, source_ref))
        return self.found


@pytest.fixture
def works() -> FakeWorks:
    return FakeWorks()


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def rng() -> Draws:
    return Draws(*[0.0, 0.0, 0.9, 0.5] * 10)  # an e-mail feature request from a known customer, no injection


@pytest.fixture
def client(works: FakeWorks, clock: Clock, rng: Draws) -> Iterator[TestClient]:
    settings = Settings(repo_dir=REPO, demo_now=DEMO_NOW)
    app.dependency_overrides.update(
        {
            get_works: lambda: works,
            get_sample_flow: lambda: flow,
            get_sample_clock: lambda: clock,
            get_sample_rng: lambda: rng,
            get_settings: lambda: settings,
        }
    )
    flow = SampleFlow()
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def until(client: TestClient, *steps: str, headers: dict[str, str] | None = None) -> dict[str, Any]:
    for _ in range(300):
        view: dict[str, Any] = client.get("/flux/sample", headers=headers or {}).json()
        if view["step"] in steps:
            return view
        time.sleep(0.01)
    raise AssertionError(f"the flow never reached {steps}: {view}")


def test_one_feedback_is_generated_reviewed_sent_ingested_and_found(
    client: TestClient, works: FakeWorks
) -> None:
    assert client.get("/flux/sample").json() == {
        "step": "idle",
        "yours": False,
        "item": None,
        "feedback_id": None,
        "feedback_key": None,
        "error": None,
        "detail": None,
        "expires_at": None,
    }
    started = client.post("/flux/sample")
    assert started.status_code == 202 and started.json()["step"] == "generating"
    assert works.started[0].count == 1

    review = until(client, "review")
    shown = review["item"]
    assert review["yours"] is True and shown["id"] == "GEN-AB12-01" and shown["channel"] == "email"
    assert (shown["company"], shown["author"], shown["kind"]) == (
        "Brumelis",
        "Odile Varenot",
        "feature_request",
    )
    assert shown["injection"] is False and shown["subject"] == "Jalons"
    assert datetime.fromisoformat(shown["received_at"]) == NOW
    assert datetime.fromisoformat(review["expires_at"]) == NOW + REVIEW_TTL
    saved = works.saved["gen-20261209-140301-AB12"].items[0]
    assert (saved.days_ago, saved.time) == (0, "15:03:27")  # the batch file says when: now, Paris time

    sent = client.post("/flux/sample/send", json={"text": "  Mon texte à moi, relu par la PO.  "})
    assert sent.status_code == 202 and sent.json()["step"] in ("delivering", "ingesting", "done")
    done = until(client, "done")
    assert (done["feedback_id"], done["feedback_key"]) == (42, "FB-42")
    [(item_id, update)] = works.reviews
    assert (item_id, update.status, update.body) == (
        "GEN-AB12-01",
        "accepted",
        "Mon texte à moi, relu par la PO.",
    )
    assert works.delivered == [("gen-20261209-140301-AB12", NOW, "local")]
    assert works.finds == [("email", "ref-GEN-AB12-01")]


def test_an_injected_item_says_so_in_the_review(client: TestClient, rng: Draws) -> None:
    rng.values[:4] = [0.0, 0.0, 0.9, 0.1]  # 0.1 < 1/5: an injection
    client.post("/flux/sample")
    assert until(client, "review")["item"]["injection"] is True


def test_the_flow_is_one_at_a_time_and_its_owner_s_alone(client: TestClient, works: FakeWorks) -> None:
    works.release.clear()
    assert client.post("/flux/sample", headers=REVIEWER).status_code == 202  # a reviewer may (ADR-109)
    busy = client.post("/flux/sample")
    assert busy.status_code == 409 and "on its way" in busy.json()["detail"]
    works.release.set()
    theirs = until(client, "review")
    assert (theirs["yours"], theirs["item"]) == (False, None)  # someone else's: not shown, not theirs to send
    assert client.post("/flux/sample/send", json={"text": "x"}).status_code == 409
    assert client.delete("/flux/sample").status_code == 409
    assert client.post("/flux/sample").status_code == 409
    mine = client.get("/flux/sample", headers=REVIEWER).json()
    assert mine["yours"] is True and mine["item"]["id"] == "GEN-AB12-01"
    assert (mine["item"]["provider"], mine["item"]["model"]) == ("mistral", "mistral-medium-2604")

    sent = client.post("/flux/sample/send", headers=REVIEWER, json={"text": "Texte"})
    assert sent.status_code == 202
    until(client, "done")
    assert works.delivered[0][2] == "rev"  # the background delivery keeps the acting user (batch.loaded)
    assert client.post("/flux/sample").status_code == 202  # done: the next one may start


def test_nothing_starts_while_another_run_writes_or_without_the_cloud_model(
    client: TestClient, works: FakeWorks
) -> None:
    works.why = "an ingest is running: try again once it is done"
    refused = client.post("/flux/sample")
    assert refused.status_code == 409 and refused.json()["detail"].startswith("an ingest is running")
    works.why, works.configured = None, False
    missing = client.post("/flux/sample")
    assert missing.status_code == 503 and "MISTRAL_API_KEY" in missing.json()["detail"]
    assert works.started == [] and client.get("/flux/sample").json()["step"] == "idle"


def test_send_waits_for_a_free_moment_and_checks_the_text(client: TestClient, works: FakeWorks) -> None:
    assert client.post("/flux/sample/send", json={"text": "x"}).status_code == 409  # nothing in review
    client.post("/flux/sample")
    until(client, "review")
    assert client.post("/flux/sample/send", json={"text": "   "}).status_code == 422
    assert client.post("/flux/sample/send", json={"text": "x" * 4001}).status_code == 422
    assert client.post("/flux/sample/send", json={"text": "x", "html": "<b>"}).status_code == 422
    works.why = "an analysis is running: try again once it is done"
    assert client.post("/flux/sample/send", json={"text": "Texte"}).status_code == 409
    assert client.get("/flux/sample").json()["step"] == "review" and works.reviews == []  # still waiting


def test_regenerate_sets_the_first_item_aside_and_writes_another(
    client: TestClient, works: FakeWorks
) -> None:
    client.post("/flux/sample")
    until(client, "review")
    assert client.post("/flux/sample").status_code == 202  # « Régénérer »: the owner may
    second = until(client, "review")
    assert second["item"]["id"] == "GEN-AB12-02" and len(works.started) == 2
    assert [(i, u.status) for i, u in works.reviews] == [("GEN-AB12-01", "rejected")]


def test_cancel_sends_nothing_even_while_the_generator_still_writes(
    client: TestClient, works: FakeWorks
) -> None:
    client.post("/flux/sample")
    until(client, "review")
    assert client.delete("/flux/sample").json()["step"] == "idle"
    assert [(i, u.status) for i, u in works.reviews] == [("GEN-AB12-01", "rejected")]

    works.release.clear()
    client.post("/flux/sample")
    assert client.delete("/flux/sample").json()["step"] == "idle"
    works.release.set()
    for _ in range(300):  # the generation lands after the cancel: set aside, the flow stays idle
        if len(works.reviews) == 2:
            break
        time.sleep(0.01)
    assert [(i, u.status) for i, u in works.reviews][1] == ("GEN-AB12-02", "rejected")
    assert client.get("/flux/sample").json()["step"] == "idle" and works.delivered == []


def test_a_review_left_unanswered_stops_blocking_after_its_time(
    client: TestClient, works: FakeWorks, clock: Clock
) -> None:
    client.post("/flux/sample")
    until(client, "review")
    clock.at = NOW + REVIEW_TTL
    assert client.post("/flux/sample", headers=REVIEWER).status_code == 409  # 15 min: still the PO's
    clock.at = NOW + REVIEW_TTL + timedelta(seconds=1)
    assert client.get("/flux/sample").json()["step"] == "idle"
    assert [(i, u.status) for i, u in works.reviews] == [("GEN-AB12-01", "rejected")]
    assert client.post("/flux/sample", headers=REVIEWER).status_code == 202


@pytest.mark.parametrize(
    ("setup", "error"),
    [
        (lambda w: setattr(w, "generation_fails", True), "generation"),
        (lambda w: setattr(w, "deliver_fails", Refused(502, "PlaneError: down")), "delivery"),
        (
            lambda w: setattr(w, "deliver_fails", SampleFailed("ingest", "an ingest is already running")),
            "ingest",
        ),
        (lambda w: setattr(w, "found", None), "ingest"),
    ],
    ids=["generator", "channel", "ingest-refused", "not-found"],
)
def test_a_failure_is_said_with_its_code_and_detail_and_a_retry_may_follow(
    client: TestClient, works: FakeWorks, setup: Any, error: str
) -> None:
    setup(works)
    client.post("/flux/sample")
    if error != "generation":
        until(client, "review")
        client.post("/flux/sample/send", json={"text": "Texte"})
    failed = until(client, "error")
    assert failed["error"] == error and failed["detail"]
    assert client.get("/flux/sample", headers=REVIEWER).json()["error"] is None  # the owner's to read
    works.generation_fails, works.deliver_fails, works.found = False, None, 42
    assert client.post("/flux/sample").status_code == 202  # « Réessayer »


def test_the_console_generator_stays_an_admin_s() -> None:
    refused = TestClient(app).post("/console/generate", headers=REVIEWER, json={"count": 1})
    assert refused.status_code == 403


# ── The generator's own functions, end to end (only the feedback table is faked) ─────────────────────


class Finder:
    def __init__(self) -> None:
        self.asked: list[tuple[str, str]] = []

    async def find(self, channel: Channel, source_ref: str) -> int | None:
        self.asked.append((channel, source_ref))
        return 501


def test_the_live_works_generate_review_load_ingest_and_find_the_feedback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    mailpit, plane, finder, model = RecordedMailpit(), RecordedPlane(), Finder(), FictionModel()
    monkeypatch.setattr(loader, "smtp_send", mailpit.send)
    channels = asyncio.run(_sources([], {}, tmp_path / "ingest"))
    settings = Settings(repo_dir=REPO, demo_now=DEMO_NOW, plane_project=seed_load.PROJECT_IDENTIFIER)
    storage = Storage({"local": LocalBackend(tmp_path / "storage")}, active="local")
    job, flow = GenerateJob(), SampleFlow()
    overrides: dict[Any, Any] = {
        get_settings: lambda: settings,
        get_storage: lambda: storage,
        get_generated_dir: lambda: tmp_path / "generated",
        get_llm_factory: lambda: fiction_client(model),
        get_cloud_configured: lambda: True,
        get_job: lambda: job,
        get_load_gate: lambda: LoadGate(),
        get_account_sink: lambda: Accounts(),
        get_plane_factory: lambda: plane.client,
        get_mailpit_factory: lambda: mailpit.client,
        get_ingest_runner: lambda: ingest,
        get_analysis_runner: lambda: GraphRunner("analyze"),
        get_prioritize_runner: lambda: GraphRunner("prioritize"),
        get_seed_runner: lambda: GraphRunner("seed"),
        get_trace_hub: lambda: TraceHub(),
        get_ingest_context_factory: lambda: lambda: nullcontext(channels.context()),
        get_feedback_lookup: lambda: finder,
        get_sample_flow: lambda: flow,
        get_sample_clock: lambda: Clock(),
        get_sample_rng: lambda: Draws(0.0, 0.0, 0.9, 0.1),  # an e-mail, a known customer, an injection
    }
    ingest = GraphRunner("ingest")
    app.dependency_overrides.update(overrides)
    try:
        with TestClient(app) as client:
            assert client.post("/flux/sample").status_code == 202
            review = until(client, "review")
            assert review["item"]["channel"] == "email" and review["item"]["injection"] is True
            batch_id = job.batch
            assert batch_id is not None and job.settings is not None and job.settings.count == 1
            client.post("/flux/sample/send", json={"text": review["item"]["text"] + " Merci."})
            done = until(client, "done", "error")
    finally:
        app.dependency_overrides.clear()

    assert (done["step"], done["feedback_key"]) == ("done", "FB-501"), done
    on_disk: Sequence[GenItem] = read_batch(tmp_path / "generated", batch_id).items
    [sent_item] = on_disk
    assert sent_item.review.status == "accepted" and sent_item.review.edited and sent_item.loaded_at
    assert sent_item.body.endswith(" Merci.") and sent_item.time == "15:03:27"
    [mail] = mailpit.sent
    assert parsedate_to_datetime(mail["Date"]) == NOW.replace(microsecond=0)  # dated now, not on DEMO_NOW
    assert finder.asked == [("email", mail["Message-ID"].strip("<>"))]
    assert ingest.run_id is not None and not ingest.busy
