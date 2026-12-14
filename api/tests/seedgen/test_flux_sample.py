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
from app.analysis.routes import AnalysisRefused, get_analysis_starter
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
from app.seedgen.routes import (
    GenerateJob,
    LoadGate,
    Refused,
    ReviewUpdate,
    get_account_sink,
    get_generated_dir,
    get_job,
    get_load_gate,
    get_mailpit_factory,
    get_plane_factory,
)
from app.seedgen.sample import (
    REVIEW_TTL,
    SampleFailed,
    SampleFlow,
    dated,
    get_sample_clock,
    get_sample_flow,
    get_sample_rng,
    get_works,
)
from app.seedgen.sample_models import GeneratorModel, LlmFactory, get_generator_models
from app.seedgen.sample_preview import SampleSettings
from tests.ingest.support.graph import _sources
from tests.seedgen.support.fakes import FictionModel, batch, fiction_client, item
from tests.seedgen.support.loader import Accounts
from tests.seedgen.support.routes import RecordedMailpit
from tests.simulator.support.plane import REPO, RecordedPlane

PARIS = ZoneInfo("Europe/Paris")
DEMO_NOW = datetime(2026, 12, 4, 9, 0, tzinfo=PARIS)  # the golden state's: earlier than the real clock
NOW = datetime(2026, 12, 9, 14, 3, 27, 600000, tzinfo=UTC)
REVIEWER = {"Remote-User": "rev", "Remote-Groups": "reviewers"}


SETTINGS = {"channel": "email", "kind": "feature_request", "seed": 7}
MISTRAL = GeneratorModel(provider="mistral", label="Mistral", model="mistral-medium-2604", self_hosted=False)
START = {"settings": SETTINGS, "provider": "mistral", "model": "mistral-medium-2604"}
WRITE = {
    "channel": "intake",
    "kind": "bug",
    "account_id": "ACC-01",
    "author": "Claire Vasseur",
    "subject": "Jalons décalés",
    "text": "Depuis ce matin, les jalons glissent d'un jour quand on les déplace dans la vue Gantt.",
}


class FakeModels:
    """The modal's models: Mistral offered, the factory recorded (the flow tests never call it)."""

    def __init__(self) -> None:
        self.models = [MISTRAL]
        self.built: list[GeneratorModel] = []

    async def offered(self) -> list[GeneratorModel]:
        return list(self.models)

    async def default(self, offered: list[GeneratorModel]) -> GeneratorModel | None:
        return offered[0] if offered else None

    def factory(self, chosen: GeneratorModel) -> LlmFactory:
        self.built.append(chosen)
        return lambda guard: fiction_client(FictionModel())(guard)


class Clock:
    def __init__(self, at: datetime = NOW) -> None:
        self.at = at

    def __call__(self) -> datetime:
        return self.at


# ── The date ────────────────────────────────────────────────────────────────────────────────────────


def test_the_item_is_dated_the_instant_it_was_written_whatever_the_demo_clock() -> None:
    gen = dated(item(1, "email"), NOW, PARIS)
    assert (gen.days_ago, gen.time, gen.labels.days_ago) == (0, "15:03:27", 0)
    # the loader dates it from that instant: to the second, later than anything dated on DEMO_NOW
    assert written_at(gen, NOW, PARIS) == NOW.replace(microsecond=0) > DEMO_NOW


# ── The flow on fake works ──────────────────────────────────────────────────────────────────────────


class FakeWorks:
    """The generator, the review, the load, the feedback table and the analysis, as the flow uses them."""

    def __init__(self) -> None:
        self.why: str | None = None
        self.release = threading.Event()  # the generation lands once set
        self.release.set()
        self.generation_fails = False
        self.deliver_fails: Exception | None = None
        self.found: int | None = 42
        self.analysis_refused: str | None = None
        self.started: list[SampleSettings] = []
        self.saved: dict[str, Batch] = {}
        self.reviews: list[tuple[str, ReviewUpdate]] = []
        self.delivered: list[tuple[str, datetime, str]] = []
        self.finds: list[tuple[str, str]] = []
        self.analyses: list[str] = []

    def refusal(self) -> str | None:
        return self.why

    def start(self, settings: SampleSettings, llm_for: LlmFactory) -> str:
        self.started.append(settings)
        return f"gen-20261209-1403{len(self.started):02d}-AB12"

    async def written(self, batch_id: str) -> Batch:
        await asyncio.to_thread(self.release.wait)  # set from the test's thread
        if self.generation_fails:
            raise SampleFailed("generation", "LLMError: the provider is down")
        settings = self.started[-1]
        channel = settings.channel
        gen = item(len(self.started), channel, subject=None if channel in ("comment", "inapp") else "Jalons")
        if settings.injection:
            gen.labels.flags.append("suspicious_instruction")
        return batch([gen], batch_id)

    def taken_tags(self) -> list[str]:
        return [b.tag for b in self.saved.values()]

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

    async def analyse(self) -> int:
        self.analyses.append(acting_user())
        if self.analysis_refused is not None:
            raise AnalysisRefused(self.analysis_refused)
        return 312


@pytest.fixture
def works() -> FakeWorks:
    return FakeWorks()


@pytest.fixture
def models() -> FakeModels:
    return FakeModels()


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def client(works: FakeWorks, models: FakeModels, clock: Clock) -> Iterator[TestClient]:
    settings = Settings(repo_dir=REPO, demo_now=DEMO_NOW)
    app.dependency_overrides.update(
        {
            get_works: lambda: works,
            get_generator_models: lambda: models,
            get_sample_flow: lambda: flow,
            get_sample_clock: lambda: clock,
            get_sample_rng: lambda: random.Random(7),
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


def test_one_feedback_is_generated_reviewed_sent_ingested_found_and_left_unread(
    client: TestClient, works: FakeWorks, models: FakeModels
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
        "after": None,
        "analysis_run_id": None,
        "analysis_refused": None,
    }
    started = client.post("/flux/sample", json=START)
    assert started.status_code == 202 and started.json()["step"] == "generating"
    assert works.started[0] == SampleSettings.model_validate(SETTINGS) and models.built == [MISTRAL]

    review = until(client, "review")
    shown = review["item"]
    assert review["yours"] is True and shown["id"] == "GEN-AB12-01" and shown["channel"] == "email"
    assert (shown["company"], shown["author"], shown["kind"], shown["origin"]) == (
        "Brumelis",
        "Odile Varenot",
        "feature_request",
        "generator",
    )
    assert shown["injection"] is False and shown["subject"] == "Jalons"
    assert datetime.fromisoformat(shown["received_at"]) == NOW
    assert datetime.fromisoformat(review["expires_at"]) == NOW + REVIEW_TTL
    saved = works.saved["gen-20261209-140301-AB12"].items[0]
    assert (saved.days_ago, saved.time) == (0, "15:03:27")  # the batch file says when: now, Paris time

    sent = client.post("/flux/sample/send", json={"text": "  Mon texte à moi, relu par la PO.  "})
    assert sent.status_code == 202 and sent.json()["after"] == "unread"  # the default: nothing else starts
    done = until(client, "done")
    assert (done["feedback_id"], done["feedback_key"]) == (42, "FB-42")
    assert (done["analysis_run_id"], done["analysis_refused"]) == (None, None) and works.analyses == []
    [(item_id, update)] = works.reviews
    assert (item_id, update.status, update.body) == (
        "GEN-AB12-01",
        "accepted",
        "Mon texte à moi, relu par la PO.",
    )
    assert works.delivered == [("gen-20261209-140301-AB12", NOW, "local")]
    assert works.finds == [("email", "ref-GEN-AB12-01")]


def test_lancer_l_analyse_starts_the_pipeline_run_once_the_feedback_is_found(
    client: TestClient, works: FakeWorks
) -> None:
    client.post("/flux/sample", json=START)
    until(client, "review")
    sent = client.post("/flux/sample/send", json={"text": "Texte", "after": "analyse"})
    assert sent.status_code == 202 and sent.json()["after"] == "analyse"
    done = until(client, "done")
    assert (done["feedback_key"], done["analysis_run_id"], done["analysis_refused"]) == ("FB-42", 312, None)
    assert works.analyses == ["local"]  # once, after the find, as the person who sent it


def test_an_analysis_that_cannot_start_is_said_and_the_feedback_stays_unread(
    client: TestClient, works: FakeWorks
) -> None:
    works.analysis_refused = "a prioritize run is running: analyze once it is done"
    client.post("/flux/sample", json=START)
    until(client, "review")
    client.post("/flux/sample/send", json={"text": "Texte", "after": "analyse"})
    done = until(client, "done")
    assert (done["feedback_key"], done["analysis_run_id"]) == ("FB-42", None)
    assert done["analysis_refused"].startswith("a prioritize run is running")


def test_a_failed_delivery_starts_no_analysis(client: TestClient, works: FakeWorks) -> None:
    works.found = None
    client.post("/flux/sample", json=START)
    until(client, "review")
    client.post("/flux/sample/send", json={"text": "Texte", "after": "analyse"})
    assert until(client, "error")["error"] == "ingest" and works.analyses == []


def test_ecrire_makes_no_model_call_and_ends_in_the_same_review_and_send(
    client: TestClient, works: FakeWorks, models: FakeModels
) -> None:
    written = client.post("/flux/sample/write", json=WRITE)
    assert written.status_code == 200 and written.json()["step"] == "review"
    shown = written.json()["item"]
    assert (shown["origin"], shown["provider"], shown["model"]) == ("tester", "", "")
    assert (shown["channel"], shown["company"], shown["author"], shown["kind"], shown["subject"]) == (
        "intake",
        "Groupe Hexalis",
        "Claire Vasseur",
        "bug",
        "Jalons décalés",
    )
    assert datetime.fromisoformat(shown["received_at"]) == NOW
    assert works.started == [] and models.built == []  # no generation, no model client built
    [saved] = works.saved.values()
    assert (saved.provider, saved.model, saved.usage.calls, saved.items[0].time) == ("", "", 0, "15:03:27")

    client.post("/flux/sample/send", json={"text": shown["text"], "after": "analyse"})
    done = until(client, "done")
    assert (done["feedback_key"], done["analysis_run_id"]) == ("FB-42", 312)
    assert works.delivered[0][0] == saved.batch


@pytest.mark.parametrize(
    ("change", "status"),
    [
        ({"account_id": "ACC-99"}, 422),  # not in the canon
        ({"author": "Personne Inconnue"}, 422),  # not a contact of the account
        ({"subject": None}, 422),  # an Intake ticket has a subject
        (
            {"channel": "inapp", "subject": None, "comment_on": "BL-01"},
            422,
        ),  # only a comment sits under an item
        ({"channel": "comment", "subject": None, "comment_on": "BL-99"}, 422),
        ({"author": None}, 422),  # an account comes with who signs
        ({"text": "   "}, 422),
    ],
)
def test_ecrire_takes_only_what_the_canon_has(
    client: TestClient, change: dict[str, Any], status: int
) -> None:
    assert client.post("/flux/sample/write", json=WRITE | change).status_code == status
    assert client.get("/flux/sample").json()["step"] == "idle"


def test_ecrire_with_no_account_signs_with_a_sender_no_account_matches(
    client: TestClient, works: FakeWorks
) -> None:
    body = {"channel": "comment", "kind": "ux", "comment_on": "BL-01", "text": "La colonne déborde."}
    shown = client.post("/flux/sample/write", json=body).json()["item"]
    assert (shown["company"], shown["comment_on"]) == ("", "Exporter une liste de tâches en CSV")
    [saved] = works.saved.values()
    gen = saved.items[0]
    assert (gen.account_id, gen.labels.segment, gen.author.email) == ("", None, "client@sans-compte.test")
    assert (gen.labels.module, gen.labels.need, gen.origin) == ("tasks", "", "tester")


def test_an_injected_item_says_so_in_the_review(client: TestClient) -> None:
    client.post("/flux/sample", json=START | {"settings": SETTINGS | {"injection": True}})
    assert until(client, "review")["item"]["injection"] is True


def test_the_flow_is_one_at_a_time_and_its_owner_s_alone(client: TestClient, works: FakeWorks) -> None:
    works.release.clear()
    assert client.post("/flux/sample", headers=REVIEWER, json=START).status_code == 202  # a reviewer may
    busy = client.post("/flux/sample", json=START)
    assert busy.status_code == 409 and "on its way" in busy.json()["detail"]
    assert client.post("/flux/sample/write", json=WRITE).status_code == 409
    works.release.set()
    theirs = until(client, "review")
    assert (theirs["yours"], theirs["item"]) == (False, None)  # someone else's: not shown, not theirs to send
    assert client.post("/flux/sample/send", json={"text": "x"}).status_code == 409
    assert client.delete("/flux/sample").status_code == 409
    assert client.post("/flux/sample", json=START).status_code == 409
    mine = client.get("/flux/sample", headers=REVIEWER).json()
    assert mine["yours"] is True and mine["item"]["id"] == "GEN-AB12-01"
    assert (mine["item"]["provider"], mine["item"]["model"]) == ("mistral", "mistral-medium-2604")

    sent = client.post("/flux/sample/send", headers=REVIEWER, json={"text": "Texte"})
    assert sent.status_code == 202
    until(client, "done")
    assert works.delivered[0][2] == "rev"  # the background delivery keeps the acting user (batch.loaded)
    assert client.post("/flux/sample", json=START).status_code == 202  # done: the next one may start


def test_a_reviewer_runs_the_whole_flow_and_nothing_else_opens_to_them(
    client: TestClient, works: FakeWorks
) -> None:
    for read in ("/flux/sample/options", "/flux/sample/draw"):
        assert client.get(read, headers=REVIEWER).status_code == 200
    assert client.post("/flux/sample/write", headers=REVIEWER, json=WRITE).status_code == 200
    assert client.delete("/flux/sample", headers=REVIEWER).status_code == 200  # « Annuler », their own
    assert client.post("/flux/sample", headers=REVIEWER, json=START).status_code == 202
    until(client, "review", headers=REVIEWER)
    client.post("/flux/sample/send", headers=REVIEWER, json={"text": "Texte", "after": "analyse"})
    done = until(client, "done", headers=REVIEWER)
    assert done["analysis_run_id"] == 312 and works.analyses == ["rev"]
    # the console's doors stay an admin's: the analysis route itself, the console's generator
    assert TestClient(app).post("/analysis/run", headers=REVIEWER).status_code == 403
    assert TestClient(app).post("/console/generate", headers=REVIEWER, json={"count": 1}).status_code == 403


def test_nothing_starts_while_another_run_writes_or_without_a_model(
    client: TestClient, works: FakeWorks, models: FakeModels
) -> None:
    works.why = "an ingest is running: try again once it is done"
    refused = client.post("/flux/sample", json=START)
    assert refused.status_code == 409 and refused.json()["detail"].startswith("an ingest is running")
    assert client.post("/flux/sample/write", json=WRITE).status_code == 409
    works.why = None
    other = client.post("/flux/sample", json=START | {"model": "mistral-large"})
    assert other.status_code == 422 and "not an offered model" in other.json()["detail"]
    unknown = client.post("/flux/sample", json=START | {"settings": SETTINGS | {"module": "nowhere"}})
    assert unknown.status_code == 422
    models.models = []
    missing = client.post("/flux/sample", json=START)
    assert missing.status_code == 503 and "no model can write" in missing.json()["detail"]
    assert works.started == [] and client.get("/flux/sample").json()["step"] == "idle"
    assert client.post("/flux/sample/write", json=WRITE).status_code == 200  # « Écrire » needs no model


def test_the_options_offer_the_models_a_draw_and_what_ecrire_needs(
    client: TestClient, models: FakeModels
) -> None:
    options = client.get("/flux/sample/options").json()
    assert options["models"] == [MISTRAL.model_dump()] and options["default"] == MISTRAL.model_dump()
    assert SampleSettings.model_validate(options["draw"]).module is None
    assert options["channels"] == ["email", "intake", "comment", "inapp"]
    hexalis = next(a for a in options["accounts"] if a["id"] == "ACC-01")
    assert (
        hexalis["name"] == "Groupe Hexalis"
        and {"name": "Claire Vasseur", "role": "Directrice PMO"} in hexalis["contacts"]
    )
    assert "email" not in hexalis["contacts"][0]  # no address leaves for the modal
    assert {"id": "BL-01", "title": "Exporter une liste de tâches en CSV", "module": "tasks"} in options[
        "backlog"
    ]
    assert (options["max_text"], options["max_instruction"]) == (4000, 500)
    models.models = []
    assert client.get("/flux/sample/options").json()["default"] is None


def test_the_preview_route_shows_the_prompt_and_refuses_what_is_not_offered(client: TestClient) -> None:
    query = SETTINGS | {
        "provider": "mistral",
        "model": "mistral-medium-2604",
        "instruction": "un client pressé",
    }
    shown = client.get("/flux/sample/preview", params=query)
    assert shown.status_code == 200, shown.text
    [call] = shown.json()["calls"]
    assert call["prompt"] == "seedgen_draft" and "un client pressé" in call["messages"][1]["text"]
    assert shown.json()["masked"] is True
    assert client.get("/flux/sample/preview", params=query | {"model": "x"}).status_code == 422
    assert client.get("/flux/sample/preview", params=query | {"instruction": "a@b.test"}).status_code == 422


def test_send_waits_for_a_free_moment_and_checks_the_text(client: TestClient, works: FakeWorks) -> None:
    assert client.post("/flux/sample/send", json={"text": "x"}).status_code == 409  # nothing in review
    client.post("/flux/sample", json=START)
    until(client, "review")
    assert client.post("/flux/sample/send", json={"text": "   "}).status_code == 422
    assert client.post("/flux/sample/send", json={"text": "x" * 4001}).status_code == 422
    assert client.post("/flux/sample/send", json={"text": "x", "html": "<b>"}).status_code == 422
    assert client.post("/flux/sample/send", json={"text": "x", "after": "chat"}).status_code == 422
    works.why = "an analysis is running: try again once it is done"
    assert client.post("/flux/sample/send", json={"text": "Texte"}).status_code == 409
    assert client.get("/flux/sample").json()["step"] == "review" and works.reviews == []  # still waiting


def test_regenerate_sets_the_first_item_aside_and_writes_another(
    client: TestClient, works: FakeWorks
) -> None:
    client.post("/flux/sample", json=START)
    until(client, "review")
    assert client.post("/flux/sample", json=START).status_code == 202  # « Régénérer »: the owner may
    second = until(client, "review")
    assert second["item"]["id"] == "GEN-AB12-02" and len(works.started) == 2
    assert [(i, u.status) for i, u in works.reviews] == [("GEN-AB12-01", "rejected")]
    assert (
        client.post("/flux/sample/write", json=WRITE).status_code == 200
    )  # « Écrire » instead: set aside too
    assert [(i, u.status) for i, u in works.reviews][1] == ("GEN-AB12-02", "rejected")


def test_cancel_sends_nothing_even_while_the_generator_still_writes(
    client: TestClient, works: FakeWorks
) -> None:
    client.post("/flux/sample", json=START)
    until(client, "review")
    assert client.delete("/flux/sample").json()["step"] == "idle"
    assert [(i, u.status) for i, u in works.reviews] == [("GEN-AB12-01", "rejected")]

    works.release.clear()
    client.post("/flux/sample", json=START)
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
    client.post("/flux/sample", json=START)
    until(client, "review")
    clock.at = NOW + REVIEW_TTL
    assert client.post("/flux/sample", headers=REVIEWER, json=START).status_code == 409  # 15 min: the PO's
    clock.at = NOW + REVIEW_TTL + timedelta(seconds=1)
    assert client.get("/flux/sample").json()["step"] == "idle"
    assert [(i, u.status) for i, u in works.reviews] == [("GEN-AB12-01", "rejected")]
    assert client.post("/flux/sample", headers=REVIEWER, json=START).status_code == 202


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
    client.post("/flux/sample", json=START)
    if error != "generation":
        until(client, "review")
        client.post("/flux/sample/send", json={"text": "Texte"})
    failed = until(client, "error")
    assert failed["error"] == error and failed["detail"]
    assert client.get("/flux/sample", headers=REVIEWER).json()["error"] is None  # the owner's to read
    works.generation_fails, works.deliver_fails, works.found = False, None, 42
    assert client.post("/flux/sample", json=START).status_code == 202  # « Réessayer »


# ── The generator's own functions, end to end (only the feedback table and the analysis are faked) ────


class Finder:
    def __init__(self) -> None:
        self.asked: list[tuple[str, str]] = []

    async def find(self, channel: Channel, source_ref: str) -> int | None:
        self.asked.append((channel, source_ref))
        return 501


class FictionModels(FakeModels):
    """Mistral offered, its client the cloud client on the fake model with the run's guard."""

    def __init__(self, model: FictionModel) -> None:
        super().__init__()
        self.model = model

    def factory(self, chosen: GeneratorModel) -> LlmFactory:
        self.built.append(chosen)
        return fiction_client(self.model)


def test_the_live_works_generate_review_load_ingest_find_and_analyse_the_feedback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    mailpit, plane, finder, model = RecordedMailpit(), RecordedPlane(), Finder(), FictionModel()
    monkeypatch.setattr(loader, "smtp_send", mailpit.send)
    channels = asyncio.run(_sources([], {}, tmp_path / "ingest"))
    settings = Settings(repo_dir=REPO, demo_now=DEMO_NOW, plane_project=seed_load.PROJECT_IDENTIFIER)
    storage = Storage({"local": LocalBackend(tmp_path / "storage")}, active="local")
    job, flow = GenerateJob(), SampleFlow()
    analyses: list[int] = []

    async def start_analysis() -> int:
        analyses.append(77)
        return 77

    overrides: dict[Any, Any] = {
        get_settings: lambda: settings,
        get_storage: lambda: storage,
        get_generated_dir: lambda: tmp_path / "generated",
        get_generator_models: lambda: FictionModels(model),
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
        get_analysis_starter: lambda: start_analysis,
        get_sample_flow: lambda: flow,
        get_sample_clock: lambda: Clock(),
    }
    ingest = GraphRunner("ingest")
    app.dependency_overrides.update(overrides)
    injected = START | {"settings": SETTINGS | {"injection": True}}
    try:
        with TestClient(app) as client:
            assert client.post("/flux/sample", json=injected).status_code == 202
            review = until(client, "review")
            assert review["item"]["channel"] == "email" and review["item"]["injection"] is True
            batch_id = job.batch
            assert batch_id is not None and job.settings is not None and job.settings.count == 1
            text = review["item"]["text"] + " Merci."
            client.post("/flux/sample/send", json={"text": text, "after": "analyse"})
            done = until(client, "done", "error")
    finally:
        app.dependency_overrides.clear()

    assert (done["step"], done["feedback_key"], done["analysis_run_id"]) == ("done", "FB-501", 77), done
    on_disk: Sequence[GenItem] = read_batch(tmp_path / "generated", batch_id).items
    [sent_item] = on_disk
    assert sent_item.review.status == "accepted" and sent_item.review.edited and sent_item.loaded_at
    assert sent_item.body.endswith(" Merci.") and sent_item.time == "15:03:27"
    [mail] = mailpit.sent
    assert parsedate_to_datetime(mail["Date"]) == NOW.replace(microsecond=0)  # dated now, not on DEMO_NOW
    assert finder.asked == [("email", mail["Message-ID"].strip("<>"))]
    assert ingest.run_id is not None and not ingest.busy and analyses == [77]
