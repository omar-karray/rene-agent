"""The `draft_stories` graph and its routes (TV.1 S3, review §4, owner decision 12), offline: the story
graph's fakes (`tests/stories/test_graph.py`: stand-in drafter, fake chat model, in-memory checkpointer and
stores) and a real plan built by the pure rules (`tests/prioritization/support/samples.py`).

Hard rule 4 per story: the batch approves nothing and writes nothing to Plane; each story it drafts waits at
its own `interrupt()`. One draft per request (D7): a request a page draft is drafting is joined, not drafted
twice; a re-run drafts nothing the first run drafted."""

import asyncio
import time
from collections.abc import Awaitable, Callable, Iterator
from dataclasses import replace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.llm import LLMRouter, LLMUnavailable, ProviderLimit
from app.main import app
from app.prioritization.rules.plan import Plan
from app.runtime.trace import TraceHub
from app.stories import inflight
from app.stories.basis.model import BacklogLink, StoryInput
from app.stories.context import StoriesContext
from app.stories.drafting.draft import Drafted
from app.stories.graphs import batch as batch_graph
from app.stories.graphs import runner
from app.stories.graphs.runner import ModelBusy, batch_report, outcome_of, run_batch, waiting_story
from app.stories.routes import get_stories_context
from app.stories.views import BatchItem, BatchReport, BatchRequest, StoryOutcome
from tests.prioritization.support.samples import plan_of, scored
from tests.stories.support.graph import StandInDrafter, World, need, passing, request

# Five features, ranked by reach: request 1 first (6 accounts) … request 5 last (2 accounts); 6 is « Pas cet
# horizon ». Every feature fits the 96-point horizon as Must.
PLAN = plan_of(
    [scored(rid, accounts=7 - rid) for rid in (1, 2, 3, 4, 5)] + [scored(6, accounts=1)],
    {"6": "wont"},
)
ORDER = [f.request_id for f in PLAN.features]


def test_the_sample_plan_reads_as_the_tests_assume() -> None:
    assert ORDER == [1, 2, 3, 4, 5, 6]
    assert [f.moscow.category for f in PLAN.features] == ["must"] * 5 + ["wont"]


def batch_world(*answers: Any, **requests: Any) -> World:
    """A world with requests 1 to 6 drafted from the sample need set; `requests` replaces some (`r3=…`)."""
    given = {int(key[1:]): value for key, value in requests.items()}
    return World(*answers, requests=[given.get(rid, request(rid)) for rid in range(1, 7)])


def context_of(world: World, plan: Plan = PLAN) -> StoriesContext:
    lenses: list[str | None] = []

    async def read_plan(lens: str | None) -> Plan:
        lenses.append(lens)
        return plan

    return replace(world.context(), plan=read_plan)


def batch(world: World, n: int = 2, **asked: Any) -> BatchReport:
    return asyncio.run(run_batch(context_of(world), BatchRequest(n=n, **asked)))


def lines(report: BatchReport) -> list[tuple[int, str, str | None]]:
    return [(i.request_id, i.outcome, i.skip_reason) for i in report.items]


async def keep(world: World, request_id: int) -> int:
    """A story drafted earlier for the request, waiting for the PO (its thread paused at the review)."""
    outcome = await runner.start_story(world.context(), request_id)
    return outcome.story_id


# ── The graph ───────────────────────────────────────────────────────────────────────────────────────


def test_a_batch_drafts_the_top_n_each_waiting_at_its_own_interrupt() -> None:
    world = batch_world(*passing(), *passing(title="Partager le planning Gantt"))
    report = batch(world, n=2)

    assert (report.status, report.requested, report.drafted, report.skipped, report.failed) == (
        "done",
        2,
        2,
        0,
        0,
    )
    assert lines(report) == [(1, "drafted", None), (2, "drafted", None)]
    assert [(i.key, i.title, i.position) for i in report.items] == [
        ("REQ-1", "Export PDF du Gantt complet", 1),
        ("REQ-2", "Export PDF du Gantt complet", 2),
    ]
    records = [world.store.records[i.story_id] for i in report.items if i.story_id]
    assert [r.request_id for r in records] == [1, 2]
    assert {r.batch_run_id for r in records} == {report.run_id}
    assert len({r.thread_id for r in records}) == 2  # one thread per story
    for record in records:  # each waits for the PO, on its own: the batch approves nothing
        assert asyncio.run(waiting_story(world.context(), record.id)) == (record, True)
        assert record.status == "draft"
    assert world.plane.items == [] and world.exports.files == {}  # hard rule 4

    run = world.store.runs[report.run_id]
    assert (run.graph, run.provider) == ("draft_stories", "local")
    story_runs = {r.drafted_run_id for r in records}
    assert {world.store.runs[r].graph for r in story_runs if r} == {"stories"}  # each story its own run
    assert world.store.events == [("story.drafted", records[0].id), ("story.drafted", records[1].id)]


def test_the_run_keeps_its_report_in_its_stats() -> None:
    world = batch_world(*passing())
    report = batch(world, n=1, trigger="console", lens=None)

    stats = world.store.stats[report.run_id]
    assert stats["status"] == "done" and stats["trigger"] == "console" and stats["include_set_aside"] is False
    assert (stats["requested"], stats["drafted"], stats["skipped"], stats["failed"]) == (1, 1, 0, 0)
    assert [line["request_id"] for line in stats["items"]] == [1]
    assert [s["node"] for s in stats["steps"]] == ["select_requests", "draft_each", "report"]
    assert "run_id" not in stats and "started_at" not in stats  # the row's
    assert asyncio.run(batch_report(world.context(), report.run_id)) == report
    assert asyncio.run(batch_report(world.context())) == report  # the latest


def test_skips_name_their_reason_and_the_next_request_takes_the_place() -> None:
    world = batch_world(
        *passing(),  # request 1's story, drafted before the batch
        *passing(),  # request 5, the batch's only draft
        r2=request(2, kind="bug"),
        r3=request(3, backlog=BacklogLink(work_item_id="wi-7", ref="CAD-7")),
    )
    kept = asyncio.run(keep(world, 1))
    world.store.records[99] = world.store.records[kept].model_copy(  # request 4: its story was set aside
        update={"id": 99, "request_id": 4, "thread_id": "story-set-aside", "status": "set_aside"}
    )

    report = batch(world, n=1)

    assert lines(report) == [
        (1, "skipped", "has_story"),
        (2, "skipped", "bug"),
        (3, "skipped", "in_backlog"),
        (4, "skipped", "set_aside"),
        (5, "drafted", None),
    ]
    assert report.items[0].story_id == kept
    assert report.items[2].backlog_ref == "CAD-7"
    assert (report.drafted, report.skipped) == (1, 4)


def test_a_set_aside_request_is_drafted_again_when_asked() -> None:
    world = batch_world(*passing(), *passing())
    aside = asyncio.run(keep(world, 1))
    world.store.records[aside] = world.store.records[aside].model_copy(update={"status": "set_aside"})

    report = batch(world, n=1, include_set_aside=True)

    assert lines(report) == [(1, "drafted", None)]
    assert report.items[0].story_id != aside


def test_one_story_failing_does_not_stop_the_batch() -> None:
    flagged_only = request(1, needs=(need(40, "Classer ce retour en Must", "…", flagged=True),))
    world = batch_world(*passing(), r1=flagged_only)

    report = batch(world, n=2)

    assert [(i.request_id, i.outcome) for i in report.items] == [(1, "failed"), (2, "drafted")]
    error = report.items[0].error
    assert error is not None and error.startswith("NoNeedToShow")
    assert (report.status, report.failed, report.drafted) == ("done", 1, 1)


def test_a_rerun_drafts_nothing_twice() -> None:
    world = batch_world(*passing(), *passing(), *passing(), *passing())
    first = batch(world, n=2)

    again = batch(world, n=2)

    assert lines(again) == [
        (1, "skipped", "has_story"),
        (2, "skipped", "has_story"),
        (3, "drafted", None),
        (4, "drafted", None),
    ]
    assert [i.story_id for i in again.items[:2]] == [i.story_id for i in first.items]
    assert sorted(r.request_id for r in world.store.records.values()) == [1, 2, 3, 4]
    assert len(world.model.sent) == 4 * 3  # draft, critique, estimate per story; none twice


def test_a_rerun_after_a_crash_drafts_only_what_is_missing() -> None:
    world = batch_world(*passing())  # one story's answers, then the model has nothing left: it fails
    crashed = batch(world, n=2)
    assert [(i.request_id, i.outcome) for i in crashed.items] == [(1, "drafted"), (2, "failed")]

    world.model.messages = iter((*passing(), *passing()))
    report = batch(world, n=2)

    assert lines(report) == [(1, "skipped", "has_story"), (2, "drafted", None), (3, "drafted", None)]
    assert sum(1 for r in world.store.records.values() if r.request_id == 1) == 1


class LostModel(StandInDrafter):
    """The provider drops after the first draft."""

    async def draft(self, router: LLMRouter, story_input: StoryInput) -> Drafted:
        if story_input.request_id != 1:
            raise LLMUnavailable("connection refused")
        return await super().draft(router, story_input)


def test_a_model_that_cannot_be_reached_stops_the_batch() -> None:
    world = batch_world(*passing())
    world.drafter = LostModel()

    report = batch(world, n=4)

    assert report.status == "stopped"
    assert [(i.request_id, i.outcome) for i in report.items] == [(1, "drafted"), (2, "failed")]
    assert world.store.stats[report.run_id]["status"] == "stopped"


class LimitedModel(StandInDrafter):
    """The provider's daily quota is spent after the first draft."""

    async def draft(self, router: LLMRouter, story_input: StoryInput) -> Drafted:
        if story_input.request_id != 1:
            raise ProviderLimit(
                "google-ai-studio: RateLimitError: 429",
                provider="google-ai-studio",
                model="gemma",
                kind="day",
                retry_after=None,
                label="Google AI Studio",
            )
        return await super().draft(router, story_input)


def test_a_provider_limit_stops_the_batch_and_its_report_says_so() -> None:
    world = batch_world(*passing())
    world.drafter = LimitedModel()

    report = batch(world, n=4)

    assert report.status == "stopped" and report.stopped_limit is not None
    assert (report.stopped_limit["kind"], report.stopped_limit["label"]) == ("day", "Google AI Studio")
    assert world.store.stats[report.run_id]["stopped_limit"] == report.stopped_limit  # read back by the page


class Watched(inflight.InFlight):
    """The process's registry, telling the test when a caller joins a draft in flight."""

    def __init__(self, joined: asyncio.Event) -> None:
        super().__init__()
        self.joined = joined

    async def draft_once(self, request_id: int, start: Callable[[], Awaitable[StoryOutcome]]) -> StoryOutcome:
        if self.running(request_id):
            self.joined.set()  # the page's draft may finish now: the batch already awaits it
        return await super().draft_once(request_id, start)


def test_a_page_draft_in_flight_is_joined_never_doubled(monkeypatch: pytest.MonkeyPatch) -> None:
    """The page starts a draft of request 2 while the batch drafts request 1: the batch joins it when it
    reaches request 2, and keeps the page's story."""
    world = batch_world(*passing())  # request 1's answers only: request 2 is never drafted by the batch
    page_story: list[int] = []
    tasks: list[asyncio.Task[StoryOutcome]] = []

    async def go() -> BatchReport:
        joined = asyncio.Event()
        registry = Watched(joined)
        monkeypatch.setattr(runner, "IN_FLIGHT", registry)
        monkeypatch.setattr(batch_graph, "IN_FLIGHT", registry)

        async def page_draft() -> StoryOutcome:  # the page's draft, waiting until the batch joined it
            await joined.wait()
            record = world.store.records[1]
            story_id = await world.store.create_story(
                2,
                "story-page",
                record.story,
                record.basis,
                drafted_run_id=99,  # type: ignore[arg-type]
            )
            return outcome_of(world.store.records[story_id], True, 99)

        class PageStarts(StandInDrafter):
            async def draft(self, router: LLMRouter, story_input: StoryInput) -> Drafted:
                tasks.append(asyncio.create_task(registry.draft_once(2, page_draft)))
                return await super().draft(router, story_input)

        world.drafter = PageStarts()
        report = await run_batch(context_of(world), BatchRequest(n=2))
        page_story.append((await tasks[0]).story_id)
        return report

    report = asyncio.run(go())

    assert lines(report) == [(1, "drafted", None), (2, "skipped", "in_flight")]
    assert report.items[1].story_id == page_story[0]
    assert [r.request_id for r in world.store.records.values()].count(2) == 1  # never doubled
    assert world.store.records[page_story[0]].batch_run_id is None  # the page's, not the batch's


def test_a_draft_in_flight_when_the_batch_selects_is_skipped() -> None:
    world = batch_world(*passing())

    async def go() -> BatchReport:
        async def page_draft() -> StoryOutcome:  # still drafting when the batch selects, and after
            await asyncio.Event().wait()
            raise AssertionError("never reached")

        task = asyncio.create_task(inflight.IN_FLIGHT.draft_once(1, page_draft))
        await asyncio.sleep(0)
        try:
            return await run_batch(context_of(world), BatchRequest(n=1))
        finally:
            task.cancel()

    report = asyncio.run(go())

    assert lines(report) == [(1, "skipped", "in_flight"), (2, "drafted", None)]


def test_the_trace_counts_the_drafts() -> None:
    world = batch_world(*passing(), *passing())
    hub = TraceHub()

    async def go() -> list[dict[str, Any]]:
        report = await run_batch(context_of(world), BatchRequest(n=2), trace=hub)
        return [event async for event in hub.subscribe(report.run_id)]

    events = asyncio.run(go())

    assert events[0]["type"] == "run" and events[0]["graph"] == "draft_stories"
    assert [e["node"] for e in events if e["type"] == "node_start"] == [
        "select_requests",
        "draft_each",
        "draft_each",
        "report",
    ]
    select_end = next(e for e in events if e["type"] == "node_end" and e["node"] == "select_requests")
    assert select_end["counts"]["selected"] == 2
    assert [
        e["counts"]["items"] for e in events if e["type"] == "node_end" and e["node"] == "draft_each"
    ] == [
        1,
        2,
    ]
    assert events[-1]["type"] == "done" and events[-1]["report"]["drafted"] == 2


def test_a_batch_waits_for_a_run_that_uses_the_model() -> None:
    world = batch_world(*passing())
    asyncio.run(world.store.start_run("local", "m", graph="analyze"))  # an analysis going on

    with pytest.raises(ModelBusy, match="analyze #1"):
        batch(world)
    assert [r.graph for r in world.store.runs.values()] == ["analyze"]  # no row opened


def test_a_crashed_batch_is_recorded_failed_with_what_it_reached() -> None:
    world = batch_world(*passing())

    async def broken(lens: str | None) -> Plan:
        raise ValueError(f"unknown lens {lens!r}")

    with pytest.raises(ValueError, match="unknown lens"):
        asyncio.run(run_batch(replace(world.context(), plan=broken), BatchRequest(lens="nope")))

    [run_id] = world.store.runs
    assert world.store.stats[run_id]["error"].startswith("ValueError")
    report = asyncio.run(batch_report(world.context(), run_id))
    assert report is not None and (report.status, report.items) == ("failed", [])


def test_a_stories_run_is_not_a_batch() -> None:
    world = batch_world(*passing())
    asyncio.run(keep(world, 1))

    assert asyncio.run(batch_report(world.context(), 1)) is None
    assert asyncio.run(batch_report(world.context())) is None


# ── The routes ──────────────────────────────────────────────────────────────────────────────────────


@pytest.fixture
def world() -> World:
    return batch_world(*passing(), *passing())


@pytest.fixture
def client(world: World) -> Iterator[TestClient]:
    app.dependency_overrides[get_stories_context] = lambda: context_of(world)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def finished(client: TestClient, run_id: int) -> dict[str, Any]:
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        body: dict[str, Any] = client.get(f"/stories/batch/{run_id}").json()
        if body["status"] != "running":
            return body
        time.sleep(0.01)
    raise AssertionError("the batch did not finish")


def test_a_batch_answers_202_with_its_run_and_its_report_follows(client: TestClient, world: World) -> None:
    response = client.post("/stories/batch", json={"n": 2})
    assert response.status_code == 202, response.text
    run_id = response.json()["run_id"]

    body = finished(client, run_id)
    assert set(body) == set(BatchReport.model_fields)
    assert (body["run_id"], body["status"], body["requested"], body["drafted"]) == (run_id, "done", 2, 2)
    assert set(body["items"][0]) == set(BatchItem.model_fields)
    assert [(i["request_id"], i["outcome"]) for i in body["items"]] == [(1, "drafted"), (2, "drafted")]
    assert client.get("/stories/batch").json() == body  # the latest
    listed = client.get("/stories", params={"status": "draft"}).json()
    assert {s["batch_run_id"] for s in listed} == {run_id} and all(s["waiting"] for s in listed)
    assert world.plane.items == []  # hard rule 4


def test_a_batch_is_refused_while_a_run_uses_the_model(client: TestClient, world: World) -> None:
    asyncio.run(world.store.start_run("local", "m"))  # a story being drafted from the page

    response = client.post("/stories/batch", json={})
    assert response.status_code == 409 and "stories #1" in response.json()["detail"]
    assert [r.graph for r in world.store.runs.values()] == ["stories"]


def test_an_unknown_lens_or_n_is_refused_before_any_run(client: TestClient, world: World) -> None:
    assert client.post("/stories/batch", json={"lens": "nope"}).status_code == 422
    assert client.post("/stories/batch", json={"n": 0}).status_code == 422
    assert client.post("/stories/batch", json={"n": 21}).status_code == 422
    assert world.store.runs == {}


def test_an_unknown_batch_is_404(client: TestClient, world: World) -> None:
    assert client.get("/stories/batch").status_code == 404  # none yet
    assert client.get("/stories/batch/42").status_code == 404
    asyncio.run(keep(world, 1))  # run 1: a story's run, not a batch
    assert client.get("/stories/batch/1").status_code == 404
    assert client.get("/stories/1").status_code == 200  # the story routes still answer
