"""Each fact's event (ADR-064), as the place that records the fact builds it: counts, keys and code
identifiers, never a title or a quote; tied to its run when there is one."""

import asyncio

from app.activity.scope import SYSTEM, enter_run
from app.backlog.snapshot import BacklogSnapshot, PlaneItem, SnapshotCache, backlog_diff
from app.console.assignments import model_event
from app.console.reset import reset_event
from app.core.llm import ModelChoice
from app.domain.reset import plan
from app.ingest.store import ingested_event
from app.seedgen.loader import Count, LoadReport
from app.seedgen.routes import loaded_event
from app.stories.store import story_event


def test_ingested_feedback_counts_per_channel_and_names_its_run() -> None:
    async def go() -> None:
        enter_run(281)
        made = ingested_event(["email", "inapp", "email"])
        assert made.data == {"total": 3, "by_channel": {"email": 2, "inapp": 1}}
        assert made.refs == ("RUN-281",) and made.actor == "pipeline"

    asyncio.run(go())
    assert ingested_event(["intake"]).refs == ()  # outside a run


def item(sequence: int, group: str = "unstarted", title: str = "Export") -> PlaneItem:
    return PlaneItem(
        id=f"w-{sequence}", sequence_id=sequence, ref=f"CAD-{sequence}", title=title, state="x", group=group
    )


def snapshot(*items: PlaneItem) -> BacklogSnapshot:
    return BacklogSnapshot(project="CAD", items=items)


def test_a_backlog_diff_counts_added_removed_and_moved_items_by_key() -> None:
    before = snapshot(item(1), item(2), item(3))
    after = snapshot(item(1, title="Export PDF"), item(3, group="completed"), item(12))
    diff = backlog_diff(before, after)
    assert diff is not None
    assert diff.data == {"added": 1, "removed": 1, "moved": 1, "total": 3}
    assert diff.refs == ("CAD-2", "CAD-3", "CAD-12")  # in Plane's order, by sequence
    assert (diff.actor, diff.username) == ("system", SYSTEM)
    assert backlog_diff(before, snapshot(item(1, title="Renamed"), item(2), item(3))) is None  # a title only


def test_the_cache_tells_each_refresh_with_the_snapshot_it_replaces() -> None:
    reads = iter([snapshot(item(1)), snapshot(item(1), item(2))])
    told: list[tuple[int, int]] = []

    async def load() -> BacklogSnapshot:
        return next(reads)

    async def on_change(before: BacklogSnapshot, after: BacklogSnapshot) -> None:
        told.append((len(before.items), len(after.items)))

    async def go() -> None:
        cache = SnapshotCache(load, ttl=0, on_change=on_change)
        await cache.get()  # the first read replaces nothing
        await cache.get(refresh=True)

    asyncio.run(go())
    assert told == [(1, 2)]


def test_a_generated_batch_tells_what_it_wrote_per_channel() -> None:
    report = LoadReport(
        batch="b-7",
        accounts=Count(written=1),
        email=Count(written=2, already=1),
        intake=Count(),
        comment=Count(written=1),
        inapp=Count(already=4),
        loaded=[],
    )
    made = loaded_event(report)
    assert made is not None and made.type == "batch.loaded"
    assert made.data == {
        "batch": "b-7",
        "written": 3,
        "by_channel": {"email": 2, "comment": 1},
        "accounts": 1,
    }
    nothing = report.model_copy(update={"accounts": Count(), "email": Count(), "comment": Count()})
    assert loaded_event(nothing) is None


def test_a_story_tells_its_key_its_request_and_plane_item() -> None:
    pushed = story_event("pushed", 7, 34, "w-9")
    assert (pushed.type, pushed.refs, pushed.data) == (
        "story.pushed",
        ("US-7", "REQ-34"),
        {"plane_issue_id": "w-9"},
    )
    approved = story_event("approved", 7, 34, None)
    assert (approved.type, approved.data) == ("story.approved", {})
    sent = story_event("pushed", 7, 34, "w-9", plane_ref="CAD-12")
    assert sent.data == {"plane_issue_id": "w-9", "plane_ref": "CAD-12"}  # René's « C'est envoyé » line
    restored = story_event("restored", 7, 34)
    assert (restored.type, restored.actor, restored.refs) == ("story.restored", "po", ("US-7", "REQ-34"))


def test_a_setting_and_a_reset_say_what_changed_by_code_name() -> None:
    chosen = model_event("analyze", ModelChoice("mistral", "mistral-large"))
    assert chosen.data == {
        "setting": "model",
        "graph": "analyze",
        "provider": "mistral",
        "model": "mistral-large",
    }
    assert model_event("analyze", None).data["provider"] is None  # back to the environment default

    async def go() -> None:
        enter_run(55)
        reset = reset_event(plan("grouping"), {"themes": 4})
        assert (reset.type, reset.refs, reset.data) == (
            "analysis.reset",
            ("RUN-55",),
            {"scope": "grouping", "forget_po": False, "cleared": {"themes": 4}},
        )

    asyncio.run(go())
