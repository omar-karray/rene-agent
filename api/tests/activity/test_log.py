"""Who acts and in which run (ADR-064, `app/activity/scope.py`), and the feed's writes and windows
(`app/activity/log.py`): the gate's header reaches the endpoint and the tasks it starts, an event fills in
who and which run from its task, a quiet record never fails its fact. Offline: SQL is compiled, not run."""

import asyncio
from datetime import UTC, datetime
from typing import Any

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.dialects import postgresql

from app.activity.log import ActivityQuery, event_values, record_quietly, runs_query, stage, window_filter
from app.activity.scope import (
    LOCAL,
    USERNAME_CHARS,
    acting_user,
    clean_username,
    current_run,
    current_thread,
    current_user,
    enter_run,
    enter_thread,
    leave_run,
)
from app.db.models import ActivityEvent
from app.domain.activity import NewEvent
from app.main import app as api
from tests.activity.support.fakes import FakeActivityLog, activity_rows


def test_the_header_is_cleaned_and_missing_means_local() -> None:
    assert clean_username(None) == LOCAL and clean_username("  ") == LOCAL
    assert clean_username(" alice\x00\n ") == "alice"
    assert len(clean_username("x" * 200)) == USERNAME_CHARS


def test_every_route_reads_the_person() -> None:
    assert any(d.dependency is current_user for d in api.router.dependencies)


def test_the_person_reaches_the_endpoint_and_the_tasks_it_starts() -> None:
    probe = FastAPI(dependencies=[Depends(current_user)])
    later: list[str] = []

    @probe.get("/who")
    async def who() -> dict[str, str]:
        async def background() -> None:
            await asyncio.sleep(0)
            later.append(acting_user())

        await asyncio.create_task(background())  # a detached run copies the request's context
        return {"now": acting_user()}

    client = TestClient(probe)
    assert client.get("/who", headers={"Remote-User": "alice"}).json() == {"now": "alice"}
    assert client.get("/who").json() == {"now": LOCAL}  # no gate: local, never the previous request's
    assert later == ["alice", LOCAL]


def test_an_event_reads_who_and_which_run_from_its_task_unless_it_says() -> None:
    async def go() -> tuple[dict[str, Any], dict[str, Any], int | None]:
        enter_run(7)
        told = event_values(NewEvent("ranking.updated", "pipeline", data={"ranked": 3}))
        said = event_values(NewEvent("backlog.changed", "system", username="system", run_id=2))
        leave_run(7)
        return told, said, current_run()

    told, said, after = asyncio.run(go())
    assert (told["username"], told["run_id"], told["data"]) == (LOCAL, 7, {"ranked": 3})
    assert (said["username"], said["run_id"]) == ("system", 2)
    assert after is None


def test_an_event_written_in_a_chat_turn_is_that_conversation_s_unless_it_says() -> None:
    """L7 (layer 2): a story drafted in a turn is the turn's conversation's, so its own digest and live lines
    leave it out; a card's event names the conversation that shows the card; outside a turn, none."""

    async def go() -> tuple[dict[str, Any], dict[str, Any]]:
        enter_thread("chat-1")
        drafted = event_values(NewEvent("story.drafted", "rene", refs=("US-7",)))
        card = event_values(NewEvent("proposal.decided", "po", thread_id="chat-2"))
        return drafted, card

    drafted, card = asyncio.run(go())
    assert (drafted["thread_id"], card["thread_id"]) == ("chat-1", "chat-2")
    assert event_values(NewEvent("story.pushed", "po"))["thread_id"] is None  # a page, outside a turn
    assert current_thread() is None  # the turn's task kept it to itself


class Recorder:
    def __init__(self) -> None:
        self.statements: list[Any] = []

    async def execute(self, statement: Any) -> None:
        self.statements.append(statement)


def test_stage_writes_in_the_callers_transaction_and_nothing_for_no_event() -> None:
    executor = Recorder()
    first = NewEvent("story.approved", "po", refs=("US-7", "REQ-34"))
    second = NewEvent("story.pushed", "po", refs=("US-7",))
    asyncio.run(stage(executor, first, second))  # type: ignore[arg-type]
    asyncio.run(stage(executor))  # type: ignore[arg-type]
    assert len(executor.statements) == 1
    assert [(r["type"], r["refs"]) for r in activity_rows(executor.statements)] == [
        ("story.approved", ["US-7", "REQ-34"]),
        ("story.pushed", ["US-7"]),
    ]


def test_a_quiet_record_never_fails_its_fact() -> None:
    changed = NewEvent("settings.changed", "po", data={"setting": "model", "graph": "analyze"})
    down = FakeActivityLog(down=True)
    asyncio.run(record_quietly(down, changed))
    up = FakeActivityLog()
    asyncio.run(record_quietly(up, changed))
    assert [e.type for e in up.events] == ["settings.changed"]


def test_a_window_is_indexed_conditions_only() -> None:
    window = ActivityQuery(
        after_id=3,
        before_id=90,
        since=datetime(2026, 12, 1, tzinfo=UTC),
        since_days=7,
        until=datetime(2026, 12, 8, tzinfo=UTC),
        usernames=("alice",),
        types=("run.failed",),
    )
    query = select(ActivityEvent.id).where(*window_filter(window))
    text = str(query.compile(dialect=postgresql.dialect()))
    for condition in (
        "activity_event.id >",
        "activity_event.id <",
        "activity_event.at >=",
        "now() -",
        "activity_event.at <",
        "activity_event.username IN",
        "activity_event.type IN",
    ):
        assert condition in text, condition
    assert window_filter(ActivityQuery()) == []


def test_the_latest_of_a_kind_is_its_runs_events_or_its_own_and_a_run_is_read_whole() -> None:
    """`get_activity(since="latest")` (ADR-073): the newest event of a prioritize run, or of a story."""
    window = ActivityQuery(types=("story.approved",), run_graphs=("stories",), run_ids=(746,))
    text = str(select(ActivityEvent.id).where(*window_filter(window)).compile(dialect=postgresql.dialect()))
    assert "activity_event.type IN" in text and "OR" in text
    assert "activity_event.data ->> %(data_1)s::TEXT) IN" in text  # the run's graph, in its events' data
    assert "activity_event.run_id IN" in text
    alone = ActivityQuery(run_graphs=("prioritize",))
    assert " OR " not in str(select(ActivityEvent.id).where(*window_filter(alone)).compile())


def test_the_clock_is_the_databases() -> None:
    log = FakeActivityLog()
    assert asyncio.run(log.clock()) == log.now


def test_the_runs_a_window_names_are_read_by_id_without_their_steps() -> None:
    text = str(runs_query([741, 740]).compile(dialect=postgresql.dialect()))
    assert "FROM run" in text and "run.id IN" in text and "run.stats - " in text
