"""The bench's queue (`app/bench/runner.py`) on the scripted target: one lane per provider, a job never queued
twice, « Stop », conversations as turns of one thread, threads released when they end (ADR-100), and what a
refused or lost turn writes (ADR-096). No René, no model, no database."""

import asyncio
from collections import Counter

import pytest

from app.bench.model import AnswerView
from app.bench.runner import WRITES_LANE, BenchRunner, Conversation, Job, Ports
from app.bench.target import AskInput
from app.db.models import BenchErrorKind, BenchStatus
from tests.bench.support.memory import MemoryBench
from tests.bench.support.sets import SET_ID, question
from tests.bench.support.target import FakeTarget, FakeTurn

LOCAL, MISTRAL = ("local", "gemma-test"), ("mistral", "mistral-medium-test")


def job(
    qid: str,
    model: tuple[str, str] = LOCAL,
    session_id: int = 1,
    conversation: Conversation | None = None,
    set_id: str = SET_ID,
    writes: bool = False,
) -> Job:
    provider, name = model
    ask = AskInput(
        question=question(qid, f"question {qid}"), text=f"question {qid}", provider=provider, model=name
    )
    return Job(session_id, set_id, ask, conversation, writes)


async def run_all(jobs: list[Job], target: FakeTarget, store: MemoryBench | None = None) -> MemoryBench:
    store = store or MemoryBench()
    target.stats = store.stats
    runner = BenchRunner()
    runner.enqueue(jobs, Ports(store, target))
    await runner.idle()
    return store


def rows_of(store: MemoryBench, session_id: int | None = None) -> list[AnswerView]:
    return sorted(
        (a for a in store.answers_.values() if session_id in (None, a.session_id)), key=lambda a: a.id
    )


# ── The queue ───────────────────────────────────────────────────────────────────────────────────────


def test_a_job_waits_in_its_provider_s_lane() -> None:
    assert job("q01").lane == job("q01", ("local", "other")).lane == "local"
    assert job("q01", MISTRAL).lane == "mistral"


def test_two_local_sessions_answer_one_after_the_other() -> None:
    target = FakeTarget()
    jobs = [job(q, session_id=s) for q in ("q01", "q02") for s in (1, 2)]
    store = asyncio.run(run_all(jobs, target))

    assert target.peak["local"] == 1 and target.peak_total == 1  # the self-hosted server holds one model
    assert [t for _, t in target.started] == ["question q01", "question q01", "question q02", "question q02"]
    assert len(store.answers_) == 4 and {a.status for a in store.answers_.values()} == {BenchStatus.DONE}


def test_a_local_session_and_a_mistral_session_answer_side_by_side() -> None:
    target = FakeTarget(delay=0.05)
    jobs = [job(q, m, session_id=s) for q in ("q01", "q02") for s, m in ((1, LOCAL), (2, MISTRAL))]
    asyncio.run(run_all(jobs, target))

    assert target.peak == Counter({"local": 1, "mistral": 1})  # never two turns of one provider
    assert target.peak_total == 2  # but the two providers at once


def test_a_question_already_queued_or_running_in_its_session_is_not_queued_again() -> None:
    async def scenario() -> tuple[int, int, int]:
        runner, store = BenchRunner(), MemoryBench()
        ports = Ports(store, FakeTarget(stats=store.stats))
        first = runner.enqueue([job("q01"), job("q02")], ports)
        again = runner.enqueue([job("q01")], ports)
        other = runner.enqueue([job("q01", session_id=2)], ports)  # another session: its own question
        await runner.idle()
        return first, again, other

    assert asyncio.run(scenario()) == (2, 0, 1)


def test_an_answer_is_opened_with_its_thread_and_run_then_filled() -> None:
    store = asyncio.run(run_all([job("q01")], FakeTarget()))
    (row,) = store.answers_.values()
    assert (row.status, row.answer, row.refs, row.seconds) == (BenchStatus.DONE, "pass", ["TH-72"], 1.5)
    assert (row.provider, row.model, row.turn, row.run_id) == ("local", "gemma-test", 1, 1)
    read = asyncio.run(store.answer(row.id))
    assert row.thread_id is not None and read is not None and read.run_stats == {"variant": "fake-v1"}


def test_a_refused_turn_is_a_failed_row_that_says_whose_refusal_it_was() -> None:
    store = asyncio.run(run_all([job("q01")], FakeTarget(refuse="model refused")))
    (row,) = store.answers_.values()
    assert (row.status, row.error, row.error_kind, row.model, row.thread_id) == (
        BenchStatus.FAILED,
        "model refused",
        BenchErrorKind.RENE,
        "gemma-test",
        None,
    )


def test_a_turn_the_bench_could_not_read_back_is_interrupted_and_the_lane_goes_on() -> None:
    target = FakeTarget()
    target.lose = True
    store = asyncio.run(run_all([job("q01"), job("q02")], target))
    assert [(r.status, r.error_kind) for r in rows_of(store)] == [
        (BenchStatus.FAILED, BenchErrorKind.INTERRUPTED)
    ] * 2
    assert rows_of(store)[0].error == "RuntimeError: the turn's events were lost"


# ── Stop ────────────────────────────────────────────────────────────────────────────────────────────


def test_stop_drops_the_queued_questions_and_stops_the_running_turn() -> None:
    async def scenario() -> tuple[MemoryBench, FakeTarget, int]:
        # the local turn holds until stopped; the other session's, on Mistral, answers on its own
        store = MemoryBench()
        runner, target = BenchRunner(), FakeTarget(stats=store.stats, delay=0.01, delays={"local": 5})
        other = job("q01", MISTRAL, session_id=2)
        runner.enqueue([job(q) for q in ("q01", "q02", "q03")] + [other], Ports(store, target))
        await target.until_started(2)  # q01 runs locally, the other session on Mistral
        ended = runner.stop(1)
        await runner.idle()
        return store, target, ended

    store, target, ended = asyncio.run(scenario())
    statuses = sorted((a.session_id, a.question_id, a.status) for a in store.answers_.values())
    assert ended == 3  # q01 stopped, q02 and q03 dropped
    assert statuses == [(1, "q01", BenchStatus.STOPPED), (2, "q01", BenchStatus.DONE)]
    assert len(target.stopped) == 1


def test_a_stop_while_the_turn_starts_stops_it_once_it_has_a_thread() -> None:
    class Slow(FakeTarget):
        async def ask(self, q: AskInput) -> FakeTurn:
            await asyncio.sleep(0.02)
            return await super().ask(q)

    async def scenario() -> tuple[MemoryBench, FakeTarget]:
        store = MemoryBench()
        runner, target = BenchRunner(), Slow(stats=store.stats, delay=5)
        runner.enqueue([job("q01")], Ports(store, target))
        await asyncio.sleep(0.005)
        assert runner.stop(1) == 1
        await runner.idle()
        return store, target

    store, target = asyncio.run(scenario())
    assert [a.status for a in store.answers_.values()] == [BenchStatus.STOPPED]
    assert len(target.stopped) == 1


# ── Conversations ───────────────────────────────────────────────────────────────────────────────────


def test_a_conversation_s_questions_are_turns_1_to_n_of_one_thread() -> None:
    one, two = Conversation(), Conversation()
    jobs = [
        job(q, model, session_id, conversation)
        for q in ("q01", "q02", "q03")
        for session_id, model, conversation in ((1, LOCAL, one), (2, MISTRAL, two))
    ]
    store = asyncio.run(run_all(jobs, FakeTarget()))

    for session_id, conversation in ((1, one), (2, two)):
        rows = rows_of(store, session_id)
        assert {r.thread_id for r in rows} == {conversation.thread_id}  # its first turn opened it
        assert [(r.question_id, r.turn) for r in rows] == [("q01", 1), ("q02", 2), ("q03", 3)]
    assert one.thread_id != two.thread_id  # each session its own thread


def test_asked_alone_each_question_opens_a_fresh_thread_at_turn_1() -> None:
    store = asyncio.run(run_all([job("q01"), job("q02")], FakeTarget()))
    rows = rows_of(store)
    assert len({r.thread_id for r in rows}) == 2
    assert {r.turn for r in rows} == {1}


def test_a_conversation_never_runs_two_turns_at_once() -> None:
    one, target = Conversation(), FakeTarget(delay=0.03)

    async def scenario() -> MemoryBench:
        runner, store = BenchRunner(), MemoryBench()
        target.stats = store.stats
        runner.enqueue([job("q01", conversation=one)], Ports(store, target))
        runner.enqueue([job("q02", conversation=one), job("q03", conversation=one)], Ports(store, target))
        await runner.idle()
        return store

    store = asyncio.run(scenario())
    assert target.thread_peak == 1
    assert [t for _, t in target.started] == ["question q01", "question q02", "question q03"]
    assert [r.turn for r in rows_of(store)] == [1, 2, 3]


def test_the_runner_holds_each_session_s_current_conversation() -> None:
    runner = BenchRunner()
    held = runner.conversation(1, "chat-stored")
    assert runner.conversation(1, None) is held and held.thread_id == "chat-stored"
    assert runner.new_conversation(1) and runner.conversation(1, "chat-stored").thread_id is None
    runner.forget(1)
    assert runner.conversation(1, "chat-again").thread_id == "chat-again"


def test_two_sessions_that_write_run_one_after_the_other_whatever_their_provider() -> None:
    """ADR-100: one session's scenario runs, and is released, before the other's starts on the same rows."""
    one, two, target = Conversation(), Conversation(), FakeTarget(delay=0.01)
    first = [job(q, LOCAL, 1, one, writes=True) for q in ("w1", "w2")]
    second = [job(q, MISTRAL, 2, two, writes=True) for q in ("w1", "w2")]
    assert {j.lane for j in first + second} == {WRITES_LANE}
    store = asyncio.run(run_all(first + second, target))
    assert target.peak_total == 1
    assert [(r.session_id, r.question_id) for r in rows_of(store)] == [
        (1, "w1"),
        (1, "w2"),
        (2, "w1"),
        (2, "w2"),
    ]
    assert target.released == [one.thread_id, two.thread_id]


def test_a_conversation_s_next_turn_joins_the_lane_its_turns_wait_in() -> None:
    one, target = Conversation(), FakeTarget(delay=0.02)

    async def scenario() -> BenchRunner:
        runner, store = BenchRunner(), MemoryBench()
        target.stats = store.stats
        runner.enqueue([job("w1", conversation=one, writes=True)], Ports(store, target))
        runner.enqueue([job("q02", conversation=one)], Ports(store, target))  # asked by hand meanwhile
        lanes = {name for name, lane in runner._lanes.items() if lane.jobs()}
        await runner.idle()
        assert lanes == {WRITES_LANE}
        return runner

    asyncio.run(scenario())
    assert target.thread_peak == 1 and target.released == [one.thread_id]


# ── Releasing threads (ADR-100) ─────────────────────────────────────────────────────────────────────


def test_each_thread_is_released_once_its_last_turn_in_the_lane_ends() -> None:
    """Asked alone, each thread is released after its turn; a scenario's thread once, after its last step,
    never between its steps (a later step reads what the « oui » before it applied)."""
    one, target = Conversation(), FakeTarget()
    steps = [job(q, conversation=one) for q in ("w01", "w02", "w03")]
    store = asyncio.run(run_all([job("q01", session_id=2), *steps, job("q02", session_id=2)], target))
    by_question = {(r.session_id, r.question_id): r.thread_id for r in store.answers_.values()}
    assert target.released == [by_question[(2, "q01")], one.thread_id, by_question[(2, "q02")]]


def test_a_stopped_scenario_s_thread_is_released_after_its_running_turn() -> None:
    one = Conversation()

    async def scenario() -> FakeTarget:
        runner, store = BenchRunner(), MemoryBench()
        target = FakeTarget(stats=store.stats, delay=5)
        runner.enqueue([job(q, conversation=one) for q in ("w01", "w02", "w03")], Ports(store, target))
        await target.until_started(1)
        runner.stop(1)
        await runner.idle()
        return target

    assert asyncio.run(scenario()).released == [one.thread_id]


def test_a_failed_release_is_logged_and_the_lane_goes_on(caplog: pytest.LogCaptureFixture) -> None:
    class Broken(FakeTarget):
        async def release(self, thread_id: str) -> None:
            raise RuntimeError("database down")

    store = asyncio.run(run_all([job("q01"), job("q02")], Broken()))
    assert [r.status for r in rows_of(store)] == [BenchStatus.DONE, BenchStatus.DONE]
    assert "releasing" in caplog.text


# ── Activity ────────────────────────────────────────────────────────────────────────────────────────


def test_an_idle_bench_has_no_activity() -> None:
    assert BenchRunner().activity() == []


def test_the_activity_counts_each_session_s_queued_and_running_turns() -> None:
    async def scenario() -> list[tuple[int, str, int, int]]:
        store = MemoryBench()
        runner, target = BenchRunner(), FakeTarget(stats=store.stats, delay=5)
        ports = Ports(store, target)
        runner.enqueue([job("q01"), job("q02"), job("q01", session_id=2, set_id="qs-other")], ports)
        await target.until_started(1)
        seen = [(a.session_id, a.set_id, a.queued, a.running) for a in runner.activity()]
        runner.stop(1)
        runner.stop(2)
        await runner.idle()
        return seen

    # one local lane: session 1's q01 runs, its q02 and session 2's question wait
    assert asyncio.run(scenario()) == [(1, SET_ID, 1, 1), (2, "qs-other", 1, 0)]
