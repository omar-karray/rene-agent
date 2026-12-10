"""What the bench is running now, across sessions (TC.34 part 4, `GET /console/bench/activity`).

The runner's lanes read in memory: every session with a turn queued or running, its set, and per chat how many
turns are queued and how many run. Nothing when the bench is idle; a launch from the terminal (`make
eval-assistant`, the same route as the console's) shows the same way. A read: open to reviewers (ADR-107).
Offline: the store in memory, the turns scripted (`FakeTurns`), held until stopped.
"""

import asyncio
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from app.bench.model import SessionActivity, SlotActivity
from app.bench.runner import BenchRunner, Job, Ports
from app.db.models import BenchSlot
from app.questiongen.store import write_set
from tests.bench.support.runner import (
    LOCAL,
    MISTRAL,
    SET_ID,
    Bench,
    FakeTurns,
    MemoryBench,
    bench_client,
    question,
    question_set,
)
from tests.console.support.read_only import REVIEWER

A, B = BenchSlot.A, BenchSlot.B
OTHER_SET = "qs-20261207-100000-EF12"
HELD = 30.0  # a turn's length: longer than any test, so it runs until stopped


def job(qid: str, slot: BenchSlot, session_id: int = 1, set_id: str = SET_ID) -> Job:
    choice = LOCAL if slot == A else MISTRAL
    return Job(session_id, qid, slot, f"question {qid}", None, choice, set_id=set_id)


def slots(a: tuple[int, int] = (0, 0), b: tuple[int, int] = (0, 0)) -> dict[BenchSlot, SlotActivity]:
    """(queued, running) per chat."""
    return {A: SlotActivity(queued=a[0], running=a[1]), B: SlotActivity(queued=b[0], running=b[1])}


async def _held(jobs: list[Job], started: int) -> list[SessionActivity]:
    """The activity once `started` turns run, then every session stopped."""
    runner, store, turns = BenchRunner(), MemoryBench(), FakeTurns(delay=HELD)
    runner.enqueue(jobs, Ports(store, turns))
    await turns.until_started(started)
    seen = runner.activity()
    for session_id in {j.session_id for j in jobs}:
        runner.stop(session_id)
    await runner.idle()
    assert runner.activity() == []  # nothing left once stopped
    return seen


# ── The runner ──────────────────────────────────────────────────────────────────────────────────────


def test_an_idle_bench_has_no_activity() -> None:
    assert BenchRunner().activity() == []


def test_a_session_s_queued_and_running_turns_are_counted_per_chat() -> None:
    """René A on the Mac mini, René B on Mistral: a lane each, so one turn of each runs and the rest wait."""
    jobs = [job("q01", A), job("q02", A), job("q01", B), job("q02", B), job("q03", B)]
    (seen,) = asyncio.run(_held(jobs, started=2))
    assert seen == SessionActivity(session_id=1, set_id=SET_ID, slots=slots(a=(1, 1), b=(2, 1)))


def test_two_chats_in_one_lane_run_one_turn_and_queue_the_rest() -> None:
    """Both chats on one provider: one turn runs in all, the other chat's turns only wait."""
    jobs = [
        Job(1, "q01", A, "question q01", None, LOCAL, set_id=SET_ID),
        Job(1, "q01", B, "question q01", None, LOCAL, set_id=SET_ID),
    ]
    (seen,) = asyncio.run(_held(jobs, started=1))
    assert seen.slots == slots(a=(0, 1), b=(1, 0))


def test_two_sessions_on_two_sets_are_listed_apart_by_session() -> None:
    jobs = [
        job("q01", A, session_id=2, set_id=OTHER_SET),
        job("q01", B, session_id=1),
        job("q02", B, session_id=1),
    ]
    seen = asyncio.run(_held(jobs, started=2))
    assert seen == [
        SessionActivity(session_id=1, set_id=SET_ID, slots=slots(b=(1, 1))),
        SessionActivity(session_id=2, set_id=OTHER_SET, slots=slots(a=(0, 1))),
    ]


# ── The route ───────────────────────────────────────────────────────────────────────────────────────


@pytest.fixture
def bench(tmp_path: Path) -> Iterator[Bench]:
    write_set(tmp_path, question_set(question("q01", "Combien ?")).model_copy(update={"set": OTHER_SET}))
    yield from bench_client(tmp_path, turns=FakeTurns(delay=HELD))


def _activity(bench: Bench, **headers: str) -> Any:
    got = bench.client.get("/console/bench/activity", headers=headers)
    assert got.status_code == 200, got.text
    return got.json()


def _until_running(bench: Bench, n: int) -> Any:
    for _ in range(500):
        seen = _activity(bench)
        if sum(s["slots"][c]["running"] for s in seen for c in ("a", "b")) >= n:
            return seen
        time.sleep(0.005)
    raise AssertionError("the turns never started")


def test_the_route_lists_each_active_session_with_its_set_and_chats(bench: Bench) -> None:
    assert _activity(bench) == []
    first = bench.session()
    other = bench.client.post("/console/bench/sessions", json={"set_id": OTHER_SET}).json()["id"]
    asked = bench.client.post(
        f"/console/bench/sessions/{first}/ask-all", json={"chats": {"a": LOCAL.model_dump(exclude_none=True)}}
    )
    assert asked.status_code == 202, asked.text
    mistral = {"b": MISTRAL.model_dump(exclude_none=True)}
    assert (
        bench.client.post(f"/console/bench/sessions/{other}/ask-all", json={"chats": mistral}).status_code
        == 202
    )

    seen = _until_running(bench, 2)
    assert seen == [
        SessionActivity(session_id=first, set_id=SET_ID, slots=slots(a=(1, 1))).model_dump(mode="json"),
        SessionActivity(session_id=other, set_id=OTHER_SET, slots=slots(b=(0, 1))).model_dump(mode="json"),
    ]
    assert seen[0]["slots"] == {"a": {"queued": 1, "running": 1}, "b": {"queued": 0, "running": 0}}
    assert _activity(bench, **REVIEWER) == seen  # a read: reviewers see it too (ADR-107)

    for session_id in (first, other):
        bench.client.post(f"/console/bench/sessions/{session_id}/stop")
        bench.settle(session_id)
    assert _activity(bench) == []
