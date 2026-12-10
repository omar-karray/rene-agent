"""The question workbench (TC.15): the queue's rules, an answer filled from a finished turn, failed and
stopped answers, relaunches, the PO's notes and verdicts, the report, and the records « Reset analysis »
never touches. Its conversations (TC.17): turns numbered in their thread, one at a time, a new conversation,
the mode recorded per answer, the report read conversation by conversation.

Offline: the store is in memory on the SQL store's protocol, the turns are scripted (`FakeTurns`) or René's
real graph on a scripted model (`tests.test_assistant_routes.connect`); the cascade and the reset's reach are
read from the model's metadata, as `test_db_models` reads the schema.
"""

import asyncio
import itertools
import time
from collections import Counter
from collections.abc import Collection, Iterable, Iterator, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import Table
from sqlalchemy.dialects import postgresql

from app.assistant.graph.state import PageContext
from app.assistant.tools.sets.names import ToolSetName
from app.assistant.tools.sets.registry import TOOLSETS
from app.bench.model import (
    INTERRUPTED,
    NO_ANSWER,
    STOPPED,
    AnswerFill,
    AnswerView,
    Judgement,
    KeptAnswer,
    ModelChoice,
    NewAnswer,
    Notes,
    NoteView,
    RunRecord,
    SessionView,
    TurnEnd,
    conversation_view,
    edited_text,
    filled,
    models_of,
    next_turn,
    session_name,
    threads_of,
)
from app.bench.report import ERASED, NO_RUN, RUN_GONE, as_markdown, build
from app.bench.routes import (
    _jobs,
    get_bench_runner,
    get_bench_store,
    get_bench_turns,
    get_bench_withdraw,
    get_run_reader,
)
from app.bench.runner import (
    WRITES_LANE,
    Asked,
    BenchRunner,
    Conversation,
    Job,
    Ports,
    TurnRefused,
    Withdraw,
    lane_of,
)
from app.bench.store import CallRecord, RunCalls, answers_query
from app.bench.turns import message_of
from app.console.reset import DELETED, KEPT_ROWS, READING_ROWS
from app.core.llm import LLMRouter
from app.db.models import Base, BenchAnswer, BenchErrorKind, BenchMode, BenchSlot, BenchStatus, BenchVerdict
from app.main import app
from app.platform.llm import get_llm_router
from app.questiongen.routes import get_sets_dir
from app.questiongen.store import (
    Expected,
    ExpectedCite,
    ExpectedFigure,
    QuestionSet,
    SetQuestion,
    StateRead,
    Usage,
    read_set,
    write_set,
)
from app.questiongen.subjects import SetSettings
from tests.fakes import MemoryThreads, answer_json, tool_call, with_usage
from tests.test_assistant_graph import ENV, STOP, Chat, MemoryRuns
from tests.test_assistant_routes import connect

T0 = datetime(2026, 12, 7, 9, 0, tzinfo=UTC)
SET_ID = "qs-20261207-090000-ABCD"
LOCAL = ModelChoice(provider="local")
MISTRAL = ModelChoice(provider="mistral", model="mistral-small-test")
# Mistral's allowed models (ADR-066): the slot's model must be one of them, as in the PO's chat.
BENCH_ENV = {
    **ENV,
    "MISTRAL_MODEL": "mistral-medium-test",
    "MISTRAL_MODELS": "mistral-medium-test,mistral-small-test",
}


# ── A question set and a store in memory ────────────────────────────────────────────────────────────


def question(qid: str, text: str) -> SetQuestion:
    return SetQuestion(
        id=qid,
        layer="objects",
        question=text,
        bind={},
        tools=["get_themes"],
        angle="theme-size",
        text=text,
        expected=Expected(
            figures=[ExpectedFigure(label="retours du thème", value="16")],
            cites=[ExpectedCite(type="theme", ids=[72], label="thème « Journal d'audit »")],
        ),
        refs=["theme:72"],
    )


def question_set(*questions: SetQuestion) -> QuestionSet:
    state = StateRead(
        demo_now=T0,
        analysis_run=280,
        prioritize_run=237,
        feedback=541,
        themes=36,
        requests=54,
        ranked=33,
        stories=1,
        backlog=35,
        accounts=52,
        sections=1254,
    )
    return QuestionSet(
        set=SET_ID,
        created_at=T0,
        settings=SetSettings(),
        provider="mistral",
        model="mistral-medium-test",
        prompts={"questiongen": "1"},
        usage=Usage(),
        seconds=1.0,
        state=state,
        questions=list(questions) or [question("q01", "Combien de retours au thème 72 ?")],
    )


class MemoryBench:
    """The bench's tables in memory, on the same rules as `SqlBenchStore`; `runs`: the run log the report
    quotes (a run missing from it is gone)."""

    def __init__(self) -> None:
        self.rows: dict[int, SessionView] = {}
        self.notes_: dict[tuple[int, str], NoteView] = {}
        self.answers_: dict[int, AnswerView] = {}
        self.runs: dict[int, RunCalls] = {}
        self.prompts: dict[str, str] = {}
        self.known_runs: set[int] = set()  # the run rows `keep_answers` finds
        self._ids = itertools.count(1)
        self._ticks = itertools.count(1)

    def _now(self) -> datetime:
        return T0 + timedelta(seconds=next(self._ticks))

    def _touch(self, session_id: int) -> None:
        """As the SQL update does: nothing for a session that does not exist."""
        if session_id in self.rows:
            self.rows[session_id] = self.rows[session_id].model_copy(update={"updated_at": self._now()})

    async def create_session(self, set_id: str, label: str) -> SessionView:
        at = self._now()
        row = SessionView(id=next(self._ids), set_id=set_id, label=label, created_at=at, updated_at=at)
        self.rows[row.id] = row
        return row

    def _view(self, s: SessionView) -> SessionView:
        mine = [a for a in self.answers_.values() if a.session_id == s.id]
        return s.model_copy(update={"answers": len(mine), "models": models_of(mine)})

    async def sessions(self, set_id: str) -> list[SessionView]:
        found = [self._view(s) for s in self.rows.values() if s.set_id == set_id]
        return sorted(found, key=lambda s: (s.updated_at, s.id), reverse=True)

    async def session(self, session_id: int) -> SessionView | None:
        return self._view(self.rows[session_id]) if session_id in self.rows else None

    async def delete_session(self, session_id: int) -> bool:
        """As the foreign keys' cascade does: the notes and the answers go with the session."""
        if self.rows.pop(session_id, None) is None:
            return False
        self.notes_ = {k: v for k, v in self.notes_.items() if k[0] != session_id}
        self.answers_ = {k: v for k, v in self.answers_.items() if v.session_id != session_id}
        return True

    async def notes(self, session_id: int) -> list[NoteView]:
        return [n for (s, _), n in self.notes_.items() if s == session_id]

    async def save_notes(self, session_id: int, question_id: str, set_text: str, notes: Notes) -> NoteView:
        note = NoteView(
            question_id=question_id,
            text=edited_text(notes.text, set_text),
            expected=notes.expected,
            observation=notes.observation,
            updated_at=self._now(),
        )
        self.notes_[(session_id, question_id)] = note
        self._touch(session_id)
        return note

    async def answers(self, session_id: int) -> list[AnswerView]:
        return sorted(
            (a for a in self.answers_.values() if a.session_id == session_id),
            key=lambda a: (a.asked_at, a.id),
        )

    async def add_answer(self, new: NewAnswer) -> int:
        answer_id = next(self._ids)
        self.answers_[answer_id] = AnswerView(
            id=answer_id,
            **new.model_dump(),
            answer=None,
            refs=[],
            tools=[],
            seconds=None,
            input_tokens=None,
            output_tokens=None,
            verdict=None,
            comment=None,
            asked_at=self._now(),
        )
        self._touch(new.session_id)
        return answer_id

    async def keep_answers(self, rows: Sequence[KeptAnswer]) -> int:
        """As the SQL store does: whole rows in their order, a run id it does not hold written as none."""
        for row in rows:
            answer_id = next(self._ids)
            values = row.model_dump() | {"run_id": row.run_id if row.run_id in self.known_runs else None}
            self.answers_[answer_id] = AnswerView(
                id=answer_id, **values, verdict=None, comment=None, asked_at=self._now()
            )
        if rows:
            self._touch(rows[0].session_id)
        return len(rows)

    async def finish_answer(self, answer_id: int, fill: AnswerFill) -> None:
        values = fill.model_dump(exclude_none=True, exclude={"provider", "model"})
        values |= {k: v for k, v in (("provider", fill.provider), ("model", fill.model)) if v}
        self.answers_[answer_id] = self.answers_[answer_id].model_copy(update=values)

    async def judge(self, session_id: int, answer_id: int, judgement: Judgement) -> AnswerView | None:
        found = self.answers_.get(answer_id)
        if found is None or found.session_id != session_id:
            return None
        self.answers_[answer_id] = found.model_copy(update=judgement.model_dump())
        self._touch(session_id)
        return self.answers_[answer_id]

    async def settle_orphans(self, session_id: int, pending: Collection[tuple[str, str]], error: str) -> int:
        orphans = [
            a
            for a in self.answers_.values()
            if a.session_id == session_id
            and a.status == BenchStatus.RUNNING
            and (a.question_id, a.slot) not in pending
        ]
        for a in orphans:
            self.answers_[a.id] = a.model_copy(
                update={
                    "status": BenchStatus.FAILED,
                    "error": error,
                    "error_kind": BenchErrorKind.INTERRUPTED,
                }
            )
        return len(orphans)

    async def calls(self, run_ids: Iterable[int]) -> tuple[dict[int, RunCalls], dict[str, str]]:
        return {i: self.runs[i] for i in set(run_ids) if i in self.runs}, dict(self.prompts)


# ── Scripted turns ──────────────────────────────────────────────────────────────────────────────────


def answered_entries(text: str = "Le thème TH-72 compte 16 retours.", turn: int = 1) -> list[dict[str, Any]]:
    usage = {
        "input_tokens": 900,
        "output_tokens": 40,
        "calls": 2,
        "context_tokens": 500,
        "context_window": None,
    }
    return [
        {"kind": "user", "turn": turn, "text": "Combien ?", "at": "2026-12-07T09:00:00+00:00"},
        {
            "kind": "tool",
            "turn": turn,
            "id": "call-1",
            "name": "get_themes",
            "args": {"limit": 5},
            "summary": {"count": 1, "ids": {"theme": [72]}},
            "ms": 12,
        },
        {
            "kind": "answer",
            "turn": turn,
            "text": text,
            "refs": [{"type": "theme", "id": 72}],
            "provider": "local",
            "model": "gemma-test",
            "seconds": 0.4,
            "fallback": False,
            "at": "2026-12-07T09:00:03+00:00",
            "usage": usage,
        },
    ]


class FakeTurns:
    """René's chat, scripted: each turn answers after `delay` seconds (or its provider's, `delays`) unless
    stopped; it records how many turns of each provider (and of each thread) run at once, and in which order
    the questions started."""

    def __init__(
        self, delay: float = 0.02, refuse: str | None = None, delays: dict[str, float] | None = None
    ) -> None:
        self.delay = delay
        self.delays = delays or {}
        self.refuse = refuse
        self.active: Counter[str] = Counter()
        self.peak: Counter[str] = Counter()
        self.peak_total = 0
        self.started: list[tuple[str, str]] = []  # (provider, text)
        self.stopped: list[str] = []
        self.turns: Counter[str] = Counter()  # per thread, the turns started in it
        self.in_thread: Counter[str] = Counter()  # per thread, the turns running now
        self.thread_peak = 0
        self._stops: dict[str, asyncio.Event] = {}
        self._asked = asyncio.Event()  # set by each start
        self._runs = itertools.count(1)
        self.toolsets: dict[int, ToolSetName] = {}  # per run, the tool set its run row records
        self.contexts: dict[str, PageContext | None] = {}  # per question text, the screen it was sent with

    def model_name(self, choice: ModelChoice) -> str:
        return choice.model or f"{choice.provider}-configured"

    async def ask(
        self, text: str, context: PageContext | None, choice: ModelChoice, thread_id: str | None
    ) -> Asked:
        if self.refuse is not None:
            raise TurnRefused(self.refuse)
        n = next(self._runs)
        thread = thread_id or f"chat-{n:032x}"
        self._stops[thread] = asyncio.Event()
        self.turns[thread] += 1
        self.in_thread[thread] += 1
        self.thread_peak = max(self.thread_peak, self.in_thread[thread])
        self.active[choice.provider] += 1
        self.peak[choice.provider] = max(self.peak[choice.provider], self.active[choice.provider])
        self.peak_total = max(self.peak_total, sum(self.active.values()))
        self.started.append((choice.provider, text))
        self.contexts[text] = context
        self.toolsets[n] = choice.tools or "v1"  # the global setting when the chat names none
        self._asked.set()
        return Asked(
            thread_id=thread,
            turn=self.turns[thread],
            run_id=n,
            provider=choice.provider,
            model=self.model_name(choice),
        )

    async def wait(self, asked: Asked) -> TurnEnd:
        try:
            await asyncio.wait_for(
                self._stops[asked.thread_id].wait(), self.delays.get(asked.provider, self.delay)
            )
            reason = "stopped"
        except TimeoutError:
            reason = "answered"
        finally:
            self.active[asked.provider] -= 1
            self.in_thread[asked.thread_id] -= 1
        ran = TOOLSETS[self.toolsets[asked.run_id]]
        stats = {"seconds": 1.5, "toolset": ran.name, "toolset_revision": ran.revision}
        run = RunRecord(provider=asked.provider, model=asked.model, stats=stats)
        entries = answered_entries(turn=asked.turn)
        entries = entries if reason == "answered" else entries[:2]
        return TurnEnd(reason=reason, entries=entries, run=run)  # type: ignore[arg-type]

    async def until_started(self, n: int) -> None:
        while len(self.started) < n:
            self._asked.clear()
            await self._asked.wait()

    def stop(self, thread_id: str) -> None:
        self.stopped.append(thread_id)
        self._stops[thread_id].set()


def recorder(into: list[str]) -> Withdraw:
    """The bench's tidy-up, recorded: the threads taken back, in order."""

    async def withdraw(thread_id: str) -> None:
        into.append(thread_id)

    return withdraw


def job(qid: str, slot: BenchSlot, choice: ModelChoice, session_id: int = 1) -> Job:
    return Job(session_id, qid, slot, f"question {qid}", None, choice, set_id=SET_ID)


async def _run_all(jobs: list[Job], turns: FakeTurns, store: MemoryBench | None = None) -> MemoryBench:
    store = store or MemoryBench()
    await store.create_session(SET_ID, "test")
    runner = BenchRunner()
    runner.enqueue(jobs, Ports(store, turns))
    await runner.idle()
    return store


# ── The queue ───────────────────────────────────────────────────────────────────────────────────────


def test_a_chat_waits_in_its_provider_s_lane() -> None:
    assert lane_of(LOCAL) == lane_of(ModelChoice(provider="local", model="other")) == "local"
    assert lane_of(MISTRAL) == "mistral"


def test_two_local_chats_answer_one_after_the_other_question_by_question() -> None:
    turns = FakeTurns()
    jobs = [job(q, s, LOCAL) for q in ("q01", "q02") for s in (BenchSlot.A, BenchSlot.B)]
    store = asyncio.run(_run_all(jobs, turns))

    assert turns.peak["local"] == 1 and turns.peak_total == 1  # the Mac mini holds one model
    assert [t for _, t in turns.started] == ["question q01", "question q01", "question q02", "question q02"]
    assert len(store.answers_) == 4 and {a.status for a in store.answers_.values()} == {BenchStatus.DONE}


def test_a_local_chat_and_a_mistral_chat_answer_side_by_side() -> None:
    turns = FakeTurns(delay=0.05)
    jobs = [job(q, s, c) for q in ("q01", "q02") for s, c in ((BenchSlot.A, LOCAL), (BenchSlot.B, MISTRAL))]
    asyncio.run(_run_all(jobs, turns))

    assert turns.peak == Counter({"local": 1, "mistral": 1})  # never two turns of one provider
    assert turns.peak_total == 2  # but the two providers at once


def test_a_question_already_queued_or_running_in_a_chat_is_not_queued_again() -> None:
    async def scenario() -> tuple[int, int, int]:
        runner, store, turns = BenchRunner(), MemoryBench(), FakeTurns()
        first = runner.enqueue(
            [job("q01", BenchSlot.A, LOCAL), job("q02", BenchSlot.A, LOCAL)], Ports(store, turns)
        )
        again = runner.enqueue(
            [job("q01", BenchSlot.A, MISTRAL)], Ports(store, turns)
        )  # same chat, new model
        other = runner.enqueue([job("q01", BenchSlot.B, LOCAL)], Ports(store, turns))
        await runner.idle()
        return first, again, other

    assert asyncio.run(scenario()) == (2, 0, 1)


# ── A finished turn → its answer ────────────────────────────────────────────────────────────────────


def test_an_answer_is_filled_from_the_thread_and_the_run() -> None:
    run = RunRecord(provider="local", model="gemma-3-27b", stats={"seconds": 7.25})
    fill = filled(TurnEnd(reason="answered", entries=answered_entries(), run=run), 1)

    assert fill.status == BenchStatus.DONE
    assert fill.answer == "Le thème TH-72 compte 16 retours."
    assert fill.refs == ["TH-72"]  # typed keys
    assert fill.tools == [
        {
            "name": "get_themes",
            "args": {"limit": 5},
            "summary": {"count": 1, "ids": {"theme": [72]}},
            "ms": 12,
        }
    ]
    assert (fill.input_tokens, fill.output_tokens) == (900, 40)
    assert (fill.provider, fill.model, fill.seconds) == (
        "local",
        "gemma-3-27b",
        7.25,
    )  # the run's, not the ask's
    assert fill.toolset is None  # a run row from before ADR-073 does not say
    old = run.model_copy(update={"stats": {"seconds": 7.25, "toolset": "six"}})  # before ADR-084
    fill = filled(TurnEnd(reason="answered", entries=answered_entries(), run=old), 1)
    assert (fill.toolset, fill.toolset_revision) == ("v2", None)  # read as today's name, no revision
    new = run.model_copy(update={"stats": {"toolset": "v2", "toolset_revision": "v2.2"}})
    fill = filled(TurnEnd(reason="answered", entries=answered_entries(), run=new), 1)
    assert (fill.toolset, fill.toolset_revision) == ("v2", "v2.2")


def test_a_failed_turn_keeps_its_reason_and_a_stopped_one_its_tools() -> None:
    failed = filled(
        TurnEnd(reason="failed", error="modèle injoignable : timeout", entries=answered_entries()[:2]), 1
    )
    stopped = filled(TurnEnd(reason="stopped", entries=answered_entries()[:2]), 1)
    silent = filled(TurnEnd(reason="answered", entries=answered_entries()[:2]), 1)

    assert (failed.status, failed.error, failed.answer) == (
        BenchStatus.FAILED,
        "modèle injoignable : timeout",
        None,
    )
    assert (stopped.status, stopped.error) == (BenchStatus.STOPPED, STOPPED)
    assert [t["name"] for t in stopped.tools] == ["get_themes"]
    assert (silent.status, silent.error) == (BenchStatus.FAILED, NO_ANSWER)


def test_a_refused_turn_is_a_failed_row_naming_the_configured_model() -> None:
    store = asyncio.run(_run_all([job("q01", BenchSlot.A, LOCAL)], FakeTurns(refuse="model refused")))
    (row,) = store.answers_.values()
    assert (row.status, row.error, row.model, row.thread_id) == (
        BenchStatus.FAILED,
        "model refused",
        "local-configured",
        None,
    )


def test_stop_drops_the_queued_questions_and_stops_the_running_turn() -> None:
    async def scenario() -> tuple[MemoryBench, FakeTurns, int]:
        # the local turn holds until stopped; the other session's, on Mistral, answers on its own
        runner, store, turns = BenchRunner(), MemoryBench(), FakeTurns(delay=0.01, delays={"local": 5})
        other = job("q01", BenchSlot.A, MISTRAL, session_id=2)  # another session goes on
        runner.enqueue(
            [job(q, BenchSlot.A, LOCAL) for q in ("q01", "q02", "q03")] + [other], Ports(store, turns)
        )
        await turns.until_started(2)  # q01 runs locally, the other session on Mistral
        ended = runner.stop(1)
        await runner.idle()
        return store, turns, ended

    store, turns, ended = asyncio.run(scenario())
    statuses = sorted((a.session_id, a.question_id, a.status) for a in store.answers_.values())
    assert ended == 3  # q01 stopped, q02 and q03 dropped
    assert statuses == [(1, "q01", BenchStatus.STOPPED), (2, "q01", BenchStatus.DONE)]
    assert len(turns.stopped) == 1


def test_a_stop_while_the_turn_starts_stops_it_once_it_has_a_thread() -> None:
    class Slow(FakeTurns):
        async def ask(
            self, text: str, context: PageContext | None, choice: ModelChoice, thread_id: str | None
        ) -> Asked:
            await asyncio.sleep(0.02)
            return await super().ask(text, context, choice, thread_id)

    async def scenario() -> tuple[MemoryBench, FakeTurns]:
        runner, store, turns = BenchRunner(), MemoryBench(), Slow(delay=5)
        runner.enqueue([job("q01", BenchSlot.A, LOCAL)], Ports(store, turns))
        await asyncio.sleep(0.005)
        assert runner.stop(1) == 1
        await runner.idle()
        return store, turns

    store, turns = asyncio.run(scenario())
    assert [a.status for a in store.answers_.values()] == [BenchStatus.STOPPED]
    assert len(turns.stopped) == 1


def test_the_bench_message_carries_the_slot_s_provider_and_model() -> None:
    message = message_of("Combien ?", None, MISTRAL)
    assert (message.text, message.provider, message.model, message.context, message.tools) == (
        "Combien ?",
        "mistral",
        "mistral-small-test",
        None,
        None,  # no tool set named: the global setting, as the product chat
    )


def test_a_chat_may_name_its_tool_set_and_the_message_carries_it() -> None:
    """The workbench compares the classic tools and the six chat by chat (ADR-073), as it compares models; a
    choice stored by the browser before ADR-084 names a set by its old name, read as today's."""
    v2 = ModelChoice(provider="local", tools="v2")
    assert message_of("Combien ?", None, v2).tools == "v2"
    assert ModelChoice(provider="local", tools="six").tools == "v2"  # type: ignore[arg-type]
    assert ModelChoice.model_validate({"provider": "local", "tools": "classic"}).tools == "v1"
    with pytest.raises(ValidationError):
        ModelChoice.model_validate({"provider": "local", "tools": "nine"})


# ── The routes, on scripted turns ───────────────────────────────────────────────────────────────────


class Bench:
    def __init__(self, client: TestClient, store: MemoryBench, turns: FakeTurns, runner: BenchRunner) -> None:
        self.client, self.store, self.turns, self.runner = client, store, turns, runner

    def session(self) -> int:
        created = self.client.post(
            "/console/bench/sessions", json={"set_id": SET_ID, "label": "  Gemma vs Mistral "}
        )
        assert created.status_code == 201
        assert created.json()["label"] == "Gemma vs Mistral"
        return int(created.json()["id"])

    def detail(self, session_id: int) -> dict[str, Any]:
        got = self.client.get(f"/console/bench/sessions/{session_id}")
        assert got.status_code == 200
        return dict(got.json())

    def settle(self, session_id: int) -> dict[str, Any]:
        """The session once nothing of it is queued or running."""
        for _ in range(500):
            detail = self.detail(session_id)
            if detail["progress"] == {"queued": 0, "running": 0}:
                return detail
            time.sleep(0.005)
        raise AssertionError("the bench never settled")


def bench_client(
    tmp_path: Path, turns: FakeTurns | None = None, qs: QuestionSet | None = None
) -> Iterator[Bench]:
    write_set(
        tmp_path,
        qs
        or question_set(question("q01", "Combien de retours au thème 72 ?"), question("q02", "Et le 73 ?")),
    )
    store, runner, fake = MemoryBench(), BenchRunner(), turns or FakeTurns()
    withdrawn: list[str] = []
    scripted = Chat().model
    app.dependency_overrides.update(
        {
            get_sets_dir: lambda: tmp_path,
            get_bench_store: lambda: store,
            get_bench_runner: lambda: runner,
            get_bench_turns: lambda: fake,
            get_bench_withdraw: lambda: recorder(withdrawn),
            get_llm_router: lambda: LLMRouter(BENCH_ENV, models={"local": scripted, "mistral": scripted}),
        }
    )
    try:
        with TestClient(app) as client:
            yield Bench(client, store, fake, runner)
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def bench(tmp_path: Path) -> Iterator[Bench]:
    yield from bench_client(tmp_path)


def test_a_session_merges_the_set_s_questions_with_the_po_s_notes(bench: Bench) -> None:
    sid = bench.session()
    put = bench.client.put(
        f"/console/bench/sessions/{sid}/questions/q01",
        json={
            "text": "Combien de retours au thème 72, et de comptes ?",
            "expected": " 16 retours ",
            "observation": "",
        },
    )
    assert put.status_code == 200
    assert (
        bench.client.put(f"/console/bench/sessions/{sid}/questions/q02", json={"text": "Et le 73 ?"}).json()[
            "text"
        ]
        is None
    )  # the set's own text is no edit

    q01, q02 = bench.detail(sid)["questions"]
    assert (q01["text"], q01["set_text"], q01["edited"]) == (
        "Combien de retours au thème 72, et de comptes ?",
        "Combien de retours au thème 72 ?",
        True,
    )
    assert (q01["po_expected"], q01["observation"]) == ("16 retours", None)
    assert q01["expected"]["figures"] == [{"label": "retours du thème", "value": "16"}]
    assert (q02["text"], q02["edited"]) == ("Et le 73 ?", False)
    assert q01["chats"]["a"] == {"latest": None, "attempts": 0, "pending": None, "turns": []}
    assert bench.client.put(f"/console/bench/sessions/{sid}/questions/q99", json={}).status_code == 404


def test_ask_all_sends_the_edited_text_in_each_chat_switched_on(bench: Bench) -> None:
    sid = bench.session()
    bench.client.put(f"/console/bench/sessions/{sid}/questions/q02", json={"text": "Et le thème 73 ?"})
    asked = bench.client.post(
        f"/console/bench/sessions/{sid}/ask-all", json={"chats": {"a": {"provider": "local"}}}
    )
    assert asked.status_code == 202 and asked.json() == {"queued": 2, "skipped": []}

    detail = bench.settle(sid)
    assert [t for _, t in bench.turns.started] == ["Combien de retours au thème 72 ?", "Et le thème 73 ?"]
    latest = detail["questions"][0]["chats"]["a"]["latest"]
    assert (latest["status"], latest["refs"], latest["model"]) == ("done", ["TH-72"], "local-configured")
    assert detail["questions"][0]["chats"]["b"]["attempts"] == 0


def test_a_relaunch_adds_a_row_and_the_latest_is_shown(bench: Bench) -> None:
    sid = bench.session()
    body = {
        "question_id": "q01",
        "slot": "b",
        "model": {"provider": "mistral", "model": "mistral-small-test"},
    }
    for _ in range(2):
        assert bench.client.post(f"/console/bench/sessions/{sid}/ask", json=body).status_code == 202
        bench.settle(sid)

    chat = bench.detail(sid)["questions"][0]["chats"]["b"]
    rows = sorted(bench.store.answers_.values(), key=lambda a: a.id)
    assert chat["attempts"] == 2 and chat["latest"]["id"] == rows[-1].id
    assert [r.model for r in rows] == ["mistral-small-test", "mistral-small-test"]


def test_a_question_running_in_a_chat_cannot_be_asked_there_again(tmp_path: Path) -> None:
    for bench in bench_client(tmp_path, FakeTurns(delay=0.3)):
        sid = bench.session()
        body = {"question_id": "q01", "slot": "a", "model": {"provider": "local"}}
        assert bench.client.post(f"/console/bench/sessions/{sid}/ask", json=body).status_code == 202
        again = bench.client.post(f"/console/bench/sessions/{sid}/ask", json=body)
        assert again.status_code == 409 and "already" in again.json()["detail"]
        assert bench.client.delete(f"/console/bench/sessions/{sid}").status_code == 409  # stop first
        assert bench.client.post(f"/console/bench/sessions/{sid}/stop").json() == {"stopped": 1}
        assert bench.settle(sid)["questions"][0]["chats"]["a"]["latest"]["status"] == "stopped"


def test_the_po_s_verdict_and_comment_are_saved_and_cleared(bench: Bench) -> None:
    sid = bench.session()
    bench.client.post(
        f"/console/bench/sessions/{sid}/ask",
        json={"question_id": "q01", "slot": "a", "model": {"provider": "local"}},
    )
    answer = bench.settle(sid)["questions"][0]["chats"]["a"]["latest"]["id"]

    judged = bench.client.put(
        f"/console/bench/sessions/{sid}/answers/{answer}",
        json={"verdict": "partial", "comment": " cite TH-72, pas les comptes "},
    )
    assert (judged.json()["verdict"], judged.json()["comment"]) == ("partial", "cite TH-72, pas les comptes")
    cleared = bench.client.put(
        f"/console/bench/sessions/{sid}/answers/{answer}", json={"verdict": None, "comment": ""}
    )
    assert (cleared.json()["verdict"], cleared.json()["comment"]) == (None, None)
    assert bench.client.put(f"/console/bench/sessions/{sid + 1}/answers/{answer}", json={}).status_code == 404


def test_a_running_answer_no_turn_follows_is_written_failed_when_read(bench: Bench) -> None:
    sid = bench.session()
    asyncio.run(
        bench.store.add_answer(
            NewAnswer(
                session_id=sid, question_id="q01", slot=BenchSlot.A, provider="local", model="m", question="?"
            )
        )
    )
    latest = bench.detail(sid)["questions"][0]["chats"]["a"]["latest"]
    assert (latest["status"], latest["error"]) == ("failed", INTERRUPTED)
    assert latest["error_kind"] == "interrupted"  # not answered (ADR-096): the API stopped, not the model


def test_a_model_that_cannot_answer_is_refused_before_anything_is_queued(bench: Bench) -> None:
    sid = bench.session()
    unconfigured = LLMRouter(ENV, models={"local": Chat().model})  # Mistral has no key in ENV
    app.dependency_overrides[get_llm_router] = lambda: unconfigured
    refused = bench.client.post(
        f"/console/bench/sessions/{sid}/ask-all",
        json={"chats": {"a": {"provider": "local"}, "b": {"provider": "mistral"}}},
    )
    assert refused.status_code == 409 and "mistral" in refused.json()["detail"]
    assert bench.turns.started == [] and bench.store.answers_ == {}


def test_a_session_is_named_by_the_models_its_answers_used_not_its_first_label() -> None:
    def ans(i: int, slot: BenchSlot, model: str) -> AnswerView:
        at = T0 + timedelta(seconds=i)
        return _answer(i, slot, None).model_copy(update={"model": model, "asked_at": at})

    answers = [
        ans(1, BenchSlot.A, "google/gemma-4-26b-a4b-qat"),
        ans(2, BenchSlot.B, "mistral-small-2603"),
        ans(3, BenchSlot.B, "mistral-medium-2604"),  # the PO switched B mid-session
        ans(4, BenchSlot.B, "mistral-small-2603"),  # and back: each model once, in order of first use
    ]
    models = models_of(answers)
    assert models == {
        BenchSlot.A: ["google/gemma-4-26b-a4b-qat"],
        BenchSlot.B: ["mistral-small-2603", "mistral-medium-2604"],
    }
    assert session_name("Mac mini vs mistral-small-2603", models) == (
        "A gemma-4-26b-a4b-qat · B mistral-small-2603 → mistral-medium-2604"
    )
    assert session_name("Mac mini", {BenchSlot.B: ["mistral-medium-2604"]}) == "B mistral-medium-2604"
    assert session_name("Mac mini vs Mistral", {}) == "Mac mini vs Mistral"  # no answer yet: the label


def test_a_session_comparing_tool_sets_names_each_chat_s_model_and_set() -> None:
    """« A gemma · v1 · B gemma · v2.2 »: one model, two tool sets (ADR-073), each by its revision when its
    run records one (ADR-084), else by its name, an old run's `classic` read as `v1` (one name with a new
    run's `v1`); an answer whose run does not say (before ADR-073, or still running) is named by its model
    alone."""

    def ans(i: int, slot: BenchSlot, toolset: str | None, revision: str | None = None) -> AnswerView:
        at = T0 + timedelta(seconds=i)
        update = {"model": "google/gemma-4-26b-a4b-qat", "asked_at": at}
        ran = _answer(i, slot, None, toolset=toolset, toolset_revision=revision)  # validated: old names read
        return ran.model_copy(update=update)

    models = models_of(
        [
            ans(1, BenchSlot.A, "classic"),
            ans(2, BenchSlot.A, "v1"),
            ans(3, BenchSlot.B, "v2", "v2.2"),
            ans(4, BenchSlot.B, "six"),
            ans(5, BenchSlot.B, None),
        ]
    )
    assert models == {
        BenchSlot.A: ["google/gemma-4-26b-a4b-qat · v1"],
        BenchSlot.B: [
            "google/gemma-4-26b-a4b-qat · v2.2",
            "google/gemma-4-26b-a4b-qat · v2",
            "google/gemma-4-26b-a4b-qat",
        ],
    }
    assert session_name("x", {k: v[:1] for k, v in models.items()}) == (
        "A gemma-4-26b-a4b-qat · v1 · B gemma-4-26b-a4b-qat · v2.2"
    )


def test_the_session_list_names_each_session_by_its_answers_models(bench: Bench) -> None:
    sid = bench.session()
    listed = bench.client.get("/console/bench/sessions", params={"set_id": SET_ID}).json()
    assert [s["name"] for s in listed] == ["Gemma vs Mistral"]  # nothing asked yet: the label it was given
    for slot, model in ((BenchSlot.A, "gemma-test"), (BenchSlot.B, "mistral-medium-test")):
        asyncio.run(
            bench.store.add_answer(
                NewAnswer(
                    session_id=sid, question_id="q01", slot=slot, provider="local", model=model, question="?"
                )
            )
        )
    detail = bench.client.get("/console/bench/sessions", params={"set_id": SET_ID}).json()[0]
    assert detail["name"] == "A gemma-test · B mistral-medium-test"
    assert detail["models"] == {"a": ["gemma-test"], "b": ["mistral-medium-test"]}
    assert detail["label"] == "Gemma vs Mistral"  # kept as given


def test_deleting_a_session_takes_its_notes_and_answers_and_nothing_else(bench: Bench) -> None:
    sid, kept = bench.session(), bench.session()
    bench.client.put(f"/console/bench/sessions/{sid}/questions/q01", json={"observation": "lent"})
    bench.client.post(
        f"/console/bench/sessions/{sid}/ask",
        json={"question_id": "q01", "slot": "a", "model": {"provider": "local"}},
    )
    bench.client.post(
        f"/console/bench/sessions/{kept}/ask",
        json={"question_id": "q01", "slot": "a", "model": {"provider": "local"}},
    )
    bench.settle(sid)
    bench.settle(kept)

    assert bench.client.delete(f"/console/bench/sessions/{sid}").status_code == 204
    assert bench.client.get(f"/console/bench/sessions/{sid}").status_code == 404
    assert [a.session_id for a in bench.store.answers_.values()] == [kept]
    assert bench.store.notes_ == {}
    assert [
        s["id"] for s in bench.client.get("/console/bench/sessions", params={"set_id": SET_ID}).json()
    ] == [kept]


def test_the_schema_cascades_a_session_and_keeps_an_answer_whose_run_is_gone() -> None:
    tables = Base.metadata.tables
    for name in ("bench_question", "bench_answer"):
        (fk,) = [f for f in tables[name].foreign_keys if f.column.table.name == "bench_session"]
        assert fk.ondelete == "CASCADE"
    (run_fk,) = [f for f in tables["bench_answer"].foreign_keys if f.column.table.name == "run"]
    assert run_fk.ondelete == "SET NULL"


def test_reset_analysis_never_touches_the_bench() -> None:
    def name(target: Any) -> str:
        return str(target.name if isinstance(target, Table) else target.__tablename__)

    cleared = {name(t) for t in (*DELETED.values(), *READING_ROWS.values())}
    bench = {"bench_session", "bench_question", "bench_answer"}
    assert not cleared & bench
    # Nothing a reset deletes is pointed at by a bench row: the only link out of the bench is to `run`, kept.
    links = {f.column.table.name for t in bench for f in Base.metadata.tables[t].foreign_keys} - bench
    assert links == {"run"} and "runs" in KEPT_ROWS


# ── René's real turn, on a scripted model ───────────────────────────────────────────────────────────


class RunsOf:
    """The run reader over the graph tests' run log."""

    def __init__(self, runs: MemoryRuns) -> None:
        self._runs = runs

    async def run(self, run_id: int) -> RunRecord | None:
        found = self._runs.runs.get(run_id)
        return (
            None
            if found is None
            else RunRecord(provider=found["provider"], model=found["model"], stats=found["stats"])
        )


def test_a_bench_question_is_a_real_turn_of_a_fresh_console_thread(tmp_path: Path) -> None:
    write_set(tmp_path, question_set())
    chat = Chat(
        with_usage(tool_call("search_feedback", query="Gantt"), 1200, 20),
        with_usage(STOP, 1500, 2),
        with_usage(answer_json("Deux retours : [FB-101](FB-101), [FB-102](FB-102)."), 1800, 60),
    )
    threads, store, runner = MemoryThreads(chat.runs.runs), MemoryBench(), BenchRunner()
    for client in connect(chat, threads=threads):
        app.dependency_overrides.update(
            {
                get_sets_dir: lambda: tmp_path,
                get_bench_store: lambda: store,
                get_bench_runner: lambda: runner,
                get_run_reader: lambda: RunsOf(chat.runs),
                get_bench_withdraw: lambda: recorder([]),
            }
        )
        bench = Bench(client, store, FakeTurns(), runner)
        sid = bench.session()
        body = {"question_id": "q01", "slot": "a", "model": {"provider": "local"}}
        assert client.post(f"/console/bench/sessions/{sid}/ask", json=body).status_code == 202
        latest = bench.settle(sid)["questions"][0]["chats"]["a"]["latest"]

    assert latest["status"] == "done" and latest["question"] == "Combien de retours au thème 72 ?"
    assert latest["answer"] == "Deux retours : [FB-101](FB-101), [FB-102](FB-102)."
    assert latest["refs"] == ["FB-101", "FB-102"]
    assert [(t["name"], t.get("auto", False)) for t in latest["tools"]] == [
        ("get_object", True),  # TH-72, named in the question: fetched by code first
        ("search_feedback", False),
    ]
    assert (latest["input_tokens"], latest["output_tokens"]) == (4500, 82)
    assert (latest["provider"], latest["model"], latest["run_id"]) == ("local", "gemma-test", 1)
    assert latest["seconds"] == chat.runs.runs[1]["stats"]["seconds"]
    assert threads.rows[latest["thread_id"]].origin == "console"


# ── The report ──────────────────────────────────────────────────────────────────────────────────────


def _answer(answer_id: int, slot: BenchSlot, run_id: int | None, **more: Any) -> AnswerView:
    """An answer asked alone, unless `more` says otherwise (its question, thread, mode, turn, verdict…)."""
    fields = {
        "question_id": "q01",
        "thread_id": f"chat-{answer_id:032x}",
        "mode": BenchMode.ALONE,
        "turn": 1,
        "verdict": None,
        "comment": None,
        **more,
    }
    return AnswerView(
        id=answer_id,
        session_id=1,
        slot=slot,
        provider="local",
        model="gemma-test",
        question="Combien de retours au thème 72 ?",
        run_id=run_id,
        status=BenchStatus.DONE,
        answer="Le thème TH-72 compte 16 retours.",
        refs=["TH-72"],
        tools=[{"name": "get_themes", "args": {}, "summary": {"count": 1, "ids": {}}, "ms": 9}],
        seconds=3.5,
        input_tokens=900,
        output_tokens=40,
        error=None,
        asked_at=T0 + timedelta(minutes=answer_id),
        **fields,
    )


def _call(seq: int, node: str) -> CallRecord:
    return CallRecord(
        seq=seq,
        node=node,
        model="gemma-test",
        system_sha="abc",
        messages=[{"role": "user", "content": "Combien ?"}],
        response="{}",
        error=None,
        input_tokens=500,
        output_tokens=20,
        seconds=1.25,
    )


@pytest.fixture
def report_inputs() -> dict[str, Any]:
    session = SessionView(id=1, set_id=SET_ID, label="Gemma vs Mistral", created_at=T0, updated_at=T0)
    notes = [
        NoteView(
            question_id="q01", text=None, expected="16 retours, TH-72", observation="trop long", updated_at=T0
        )
    ]
    answers = [
        _answer(1, BenchSlot.A, 11, verdict=BenchVerdict.OK, comment="juste"),
        _answer(2, BenchSlot.A, None),  # its run was deleted since
        _answer(3, BenchSlot.B, 13),  # its thread was deleted: texts erased
    ]
    runs = {
        11: RunCalls(
            run_id=11, erased=False, calls=[_call(1, "agent"), _call(2, "agent"), _call(3, "answer")]
        ),
        13: RunCalls(run_id=13, erased=True, calls=[_call(1, "answer")]),
    }
    return {
        "qs": question_set(
            question("q01", "Combien de retours au thème 72 ?"), question("q02", "Et le 73 ?")
        ),
        "session": session,
        "notes": notes,
        "answers": answers,
        "runs": runs,
        "prompts": {"abc": "Tu es René."},
        "exported_at": T0,
    }


def test_the_json_report_holds_every_attempt_its_calls_and_why_calls_are_missing(
    report_inputs: dict[str, Any],
) -> None:
    data = build(**report_inputs).model_dump(mode="json")

    q01, q02 = data["questions"]
    assert (q01["po_expected"], q01["observation"], q01["expected_tools"]) == (
        "16 retours, TH-72",
        "trop long",
        ["get_themes"],
    )
    assert q01["expected"]["cites"][0]["ids"] == [72]
    first, gone = q01["chats"]["a"]
    assert (first["attempt"], first["answer"]["verdict"], len(first["calls"]), first["calls_note"]) == (
        1,
        "ok",
        3,
        None,
    )
    assert (gone["attempt"], gone["calls"], gone["calls_note"]) == (2, None, RUN_GONE)
    (erased,) = q01["chats"]["b"]
    assert (erased["calls_note"], erased["calls"][0]["input_tokens"]) == (ERASED, 500)
    assert q02["chats"] == {"a": [], "b": []}
    assert data["system_prompts"] == {"abc": "Tu es René."}
    assert data["set"]["state"]["analysis_run"] == 280


def test_a_turn_that_never_started_says_it_has_no_run() -> None:
    session = SessionView(id=1, set_id=SET_ID, label="x", created_at=T0, updated_at=T0)
    refused = _answer(1, BenchSlot.A, None).model_copy(
        update={"thread_id": None, "status": BenchStatus.FAILED}
    )
    report = build(question_set(), session, [], [refused], {}, {}, T0)
    assert report.questions[0].chats[BenchSlot.A][0].calls_note == NO_RUN


def test_the_markdown_report_reads_question_by_question(report_inputs: dict[str, Any]) -> None:
    md = as_markdown(build(**report_inputs))

    assert md.startswith("# René question workbench · Gemma vs Mistral\n")
    assert "## q01 · objects · theme-size" in md and "## q02 · objects · theme-size" in md
    assert "- Expected figure: retours du thème = 16" in md
    assert "- Expected cite: thème « Journal d'audit » (theme:72)" in md
    assert "- PO's expected answer: 16 retours, TH-72" in md and "- PO's observation: trop long" in md
    assert "#### René A · attempt 1 · alone · local · gemma-test" in md
    assert "## Conversations" not in md  # nothing was asked in a conversation
    assert "- Model calls: 3: agent: 2 (2.5 s), answer: 1 (1.2 s)" in md
    assert f"- Model calls: {RUN_GONE}" in md
    assert f"({ERASED})" in md
    assert "- Verdict: ok · juste" in md and "> Le thème TH-72 compte 16 retours." in md
    assert "Not asked yet." in md
    assert "Tu es René." not in md  # the instructions stay in the JSON


def test_the_report_header_names_the_set_by_its_title_and_id_and_the_session_by_its_id(
    report_inputs: dict[str, Any],
) -> None:
    session = report_inputs["session"]
    assert f"- Set: {SET_ID} (written" in as_markdown(build(**report_inputs))  # no title: the id alone
    titled = report_inputs | {"qs": report_inputs["qs"].model_copy(update={"title": "Tailles des thèmes"})}
    md = as_markdown(build(**titled))
    assert f"- Set: Tailles des thèmes · {SET_ID} (written" in md
    assert f"- Session {session.id}, started" in md
    assert build(**titled).set.title == "Tailles des thèmes"


def test_the_export_route_serves_both_formats_as_downloads(bench: Bench) -> None:
    sid = bench.session()
    bench.client.post(
        f"/console/bench/sessions/{sid}/ask",
        json={"question_id": "q01", "slot": "a", "model": {"provider": "local"}},
    )
    bench.settle(sid)

    md = bench.client.get(f"/console/bench/sessions/{sid}/export", params={"format": "md"})
    js = bench.client.get(f"/console/bench/sessions/{sid}/export", params={"format": "json"})
    assert md.headers["content-type"].startswith("text/markdown")
    assert f'filename="bench-{SET_ID}-{sid}.md"' in md.headers["content-disposition"]
    assert f"- Model calls: {RUN_GONE}" in md.text  # the fake run is not in the store's run log
    assert js.json()["questions"][0]["chats"]["a"][0]["answer"]["refs"] == ["TH-72"]
    assert (
        bench.client.get(f"/console/bench/sessions/{sid}/export", params={"format": "pdf"}).status_code == 422
    )


# ── Conversations (TC.17) ───────────────────────────────────────────────────────────────────────────

A, B, CONVERSATION = BenchSlot.A, BenchSlot.B, BenchMode.CONVERSATION


def in_conversation(qid: str, slot: BenchSlot, choice: ModelChoice, conversation: Conversation) -> Job:
    return Job(1, qid, slot, f"question {qid}", None, choice, conversation, set_id=SET_ID)


def rows_of(store: MemoryBench, slot: BenchSlot | None = None) -> list[AnswerView]:
    return sorted((a for a in store.answers_.values() if slot in (None, a.slot)), key=lambda a: a.id)


def test_a_conversation_s_questions_are_turns_1_to_n_of_one_thread_per_chat() -> None:
    a, b = Conversation(), Conversation()
    jobs = [
        in_conversation(q, slot, choice, conversation)
        for q in ("q01", "q02", "q03")
        for slot, choice, conversation in ((A, LOCAL, a), (B, MISTRAL, b))
    ]
    store = asyncio.run(_run_all(jobs, FakeTurns()))

    for slot, conversation in ((A, a), (B, b)):
        rows = rows_of(store, slot)
        assert {r.thread_id for r in rows} == {conversation.thread_id}  # its first turn opened it
        assert [(r.question_id, r.turn, r.mode) for r in rows] == [
            ("q01", 1, CONVERSATION),
            ("q02", 2, CONVERSATION),
            ("q03", 3, CONVERSATION),
        ]
    assert a.thread_id != b.thread_id  # each chat its own thread, the same questions in the same order


def test_asked_alone_each_question_still_opens_a_fresh_thread_at_turn_1() -> None:
    store = asyncio.run(_run_all([job(q, A, LOCAL) for q in ("q01", "q02")], FakeTurns()))
    rows = rows_of(store)
    assert len({r.thread_id for r in rows}) == 2
    assert {(r.mode, r.turn) for r in rows} == {(BenchMode.ALONE, 1)}


def test_a_conversation_never_runs_two_turns_at_once_even_when_its_model_changes() -> None:
    """René A moves from the Mac mini to Mistral while its turns still wait: the later turns wait behind the
    earlier ones in their lane, in order, instead of starting in Mistral's lane at once."""
    a, turns = Conversation(), FakeTurns(delay=0.03)

    async def scenario() -> MemoryBench:
        runner, store = BenchRunner(), MemoryBench()
        runner.enqueue([in_conversation("q01", A, LOCAL, a)], Ports(store, turns))
        runner.enqueue(
            [in_conversation("q02", A, MISTRAL, a), in_conversation("q03", A, LOCAL, a)], Ports(store, turns)
        )
        await runner.idle()
        return store

    store = asyncio.run(scenario())
    assert turns.thread_peak == 1
    assert [t for _, t in turns.started] == ["question q01", "question q02", "question q03"]
    assert [r.turn for r in rows_of(store)] == [1, 2, 3]


def test_each_thread_is_taken_back_once_its_last_turn_in_the_lane_ends() -> None:
    """ADR-100: asked alone, each thread is taken back after its turn; a scenario's thread once, after its
    last step, never between its steps (a later step reads what the « oui » before it applied)."""
    a, withdrawn = Conversation(), []

    async def scenario() -> MemoryBench:
        runner, store = BenchRunner(), MemoryBench()
        steps = [in_conversation(q, A, LOCAL, a) for q in ("w01", "w02", "w03")]
        runner.enqueue(
            [job("q01", B, LOCAL), *steps, job("q02", B, LOCAL)],
            Ports(store, FakeTurns(), recorder(withdrawn)),
        )
        await runner.idle()
        return store

    store = asyncio.run(scenario())
    by_question = {r.question_id: r.thread_id for r in store.answers_.values()}
    assert withdrawn == [by_question["q01"], a.thread_id, by_question["q02"]]


def test_a_stopped_scenario_s_thread_is_taken_back_after_its_running_turn() -> None:
    a, withdrawn = Conversation(), []

    async def scenario() -> None:
        runner, turns = BenchRunner(), FakeTurns(delay=5)
        steps = [in_conversation(q, A, LOCAL, a) for q in ("w01", "w02", "w03")]
        runner.enqueue(steps, Ports(MemoryBench(), turns, recorder(withdrawn)))
        await turns.until_started(1)
        runner.stop(1)
        await runner.idle()

    asyncio.run(scenario())
    assert withdrawn == [a.thread_id]


def test_a_failed_take_back_is_logged_and_the_lane_goes_on() -> None:
    async def broken(thread_id: str) -> None:
        raise RuntimeError("database down")

    store = asyncio.run(
        _run_all_with([job(q, A, LOCAL) for q in ("q01", "q02")], Ports(MemoryBench(), FakeTurns(), broken))
    )
    assert sorted(r.status for r in store.answers_.values()) == [BenchStatus.DONE, BenchStatus.DONE]


async def _run_all_with(jobs: list[Job], ports: Ports) -> MemoryBench:
    runner = BenchRunner()
    runner.enqueue(jobs, ports)
    await runner.idle()
    assert isinstance(ports.store, MemoryBench)
    return ports.store


def test_a_conversation_turn_is_filled_from_its_own_entries_only() -> None:
    entries = answered_entries("Premier.", turn=1) + answered_entries("Second.", turn=2)[:2]  # no answer yet
    second = filled(TurnEnd(reason="answered", entries=entries), 2)

    assert (second.status, second.answer, second.error) == (BenchStatus.FAILED, None, NO_ANSWER)
    assert [t["name"] for t in second.tools] == ["get_themes"]  # turn 2's chip, not turn 1's as well
    assert filled(TurnEnd(reason="answered", entries=entries), 1).answer == "Premier."
    assert (next_turn(entries), next_turn([])) == (3, 1)


def test_a_chat_s_conversations_are_read_back_from_its_answers() -> None:
    answers = [
        _answer(1, A, 11, mode=CONVERSATION, thread_id="t1"),
        _answer(2, A, 12, mode=CONVERSATION, turn=2, thread_id="t1"),
        _answer(3, A, 13),  # alone
        _answer(4, A, 14, mode=CONVERSATION, thread_id="t2"),
        _answer(5, B, 15, mode=CONVERSATION, thread_id="t3"),
        _answer(6, A, None, mode=CONVERSATION, thread_id=None),  # refused before it reached a thread
    ]
    threads = threads_of(answers)

    assert threads == {A: ["t1", "t2"], B: ["t3"]}
    assert conversation_view(threads[A], "t1", answers).model_dump() == {
        "number": 1,
        "thread_id": "t1",
        "turns": 2,
    }
    assert conversation_view(threads[A], None, answers).model_dump() == {
        "number": 3,  # a new one, after the two
        "thread_id": None,
        "turns": 0,
    }


def _ask_all(bench: Bench, sid: int, chats: dict[str, Any], mode: str = "conversation") -> Any:
    return bench.client.post(f"/console/bench/sessions/{sid}/ask-all", json={"chats": chats, "mode": mode})


def _ask(bench: Bench, sid: int, question_id: str, slot: str, mode: str) -> Any:
    body = {"question_id": question_id, "slot": slot, "model": {"provider": "local"}, "mode": mode}
    return bench.client.post(f"/console/bench/sessions/{sid}/ask", json=body)


def test_an_answer_reads_its_tool_set_from_its_run_row_without_a_column() -> None:
    text = str(answers_query(BenchAnswer.session_id == 1).compile(dialect=postgresql.dialect()))
    assert "LEFT OUTER JOIN run ON run.id = bench_answer.run_id" in text and "run.stats ->>" in text
    assert "toolset" not in {c.name for c in BenchAnswer.__table__.columns}  # no migration (ADR-073)


def test_launch_all_with_one_model_and_two_tool_sets_names_the_session_by_both(bench: Bench) -> None:
    """A = medium · v1, B = medium · v2 (ADR-073): each chat's answers say which set answered and its revision
    (ADR-084), and the session is named by both. A body naming a set by its old name (`classic`) is read as
    today's."""
    sid = bench.session()
    medium = {"provider": "mistral", "model": "mistral-medium-test"}
    chats = {"a": {**medium, "tools": "classic"}, "b": {**medium, "tools": "v2"}}
    assert _ask_all(bench, sid, chats, "alone").status_code == 202
    detail = bench.settle(sid)
    latest = {s: detail["questions"][0]["chats"][s]["latest"] for s in "ab"}
    assert {s: (a["toolset"], a["toolset_revision"]) for s, a in latest.items()} == {
        "a": ("v1", "v1.0"),
        "b": ("v2", "v2.6"),
    }
    assert detail["session"]["name"] == "A mistral-medium-test · v1.0 · B mistral-medium-test · v2.6"
    bad = {"a": {**medium, "tools": "nine"}}
    assert _ask_all(bench, sid, bad, "alone").status_code == 422


def test_launch_all_in_conversation_asks_in_order_then_one_question_appends_the_next_turn(
    bench: Bench,
) -> None:
    sid = bench.session()
    chats = {"a": {"provider": "local"}, "b": {"provider": "mistral", "model": "mistral-small-test"}}
    asked = _ask_all(bench, sid, chats)
    assert asked.status_code == 202 and asked.json() == {"queued": 4, "skipped": []}

    conversations = bench.settle(sid)["conversations"]
    assert [conversations[s]["number"] for s in "ab"] == [1, 1]
    assert [conversations[s]["turns"] for s in "ab"] == [2, 2]
    assert conversations["a"]["thread_id"] != conversations["b"]["thread_id"]
    for slot in (A, B):
        assert [(r.question_id, r.turn, r.mode) for r in rows_of(bench.store, slot)] == [
            ("q01", 1, CONVERSATION),
            ("q02", 2, CONVERSATION),
        ]

    assert _ask(bench, sid, "q01", "a", "conversation").status_code == 202  # ↻: the same question again
    bench.settle(sid)
    assert _ask(bench, sid, "q01", "a", "alone").status_code == 202  # then alone, outside the conversation
    detail = bench.settle(sid)
    chat = detail["questions"][0]["chats"]["a"]
    assert chat["latest"]["mode"] == "alone"
    thread = conversations["a"]["thread_id"]
    assert thread == detail["conversations"]["a"]["thread_id"]
    # where the screen scrolls René A for q01: every turn it was asked as, whatever was asked since
    assert chat["turns"] == [{"thread_id": thread, "turn": 1}, {"thread_id": thread, "turn": 3}]


def test_a_new_conversation_starts_at_turn_1_in_a_new_thread_and_the_earlier_one_stays(
    bench: Bench,
) -> None:
    sid = bench.session()
    _ask_all(bench, sid, {"a": {"provider": "local"}})
    first = bench.settle(sid)["conversations"]["a"]["thread_id"]

    started = bench.client.post(f"/console/bench/sessions/{sid}/conversations")
    assert started.status_code == 201
    assert started.json()["a"] == {"number": 2, "thread_id": None, "turns": 0}
    assert _ask(bench, sid, "q02", "a", "conversation").status_code == 202
    detail = bench.settle(sid)

    latest = detail["questions"][1]["chats"]["a"]["latest"]
    assert (latest["turn"], latest["mode"]) == (1, "conversation") and latest["thread_id"] != first
    assert detail["conversations"]["a"] == {"number": 2, "thread_id": latest["thread_id"], "turns": 1}
    assert len(bench.store.answers_) == 3  # the first conversation's two answers stay


def test_one_chat_alone_holds_a_whole_conversation_and_the_empty_one_stays_untouched(bench: Bench) -> None:
    """« No model » in René A: the PO asks René B only, in conversation; A keeps no thread and no turn, and a
    new conversation still starts in both chats (the comparison stays fair once A gets a model)."""
    sid = bench.session()
    assert _ask_all(bench, sid, {"b": {"provider": "mistral"}}).json() == {"queued": 2, "skipped": []}
    detail = bench.settle(sid)

    assert [r.slot for r in rows_of(bench.store)] == [B, B]
    assert detail["conversations"]["a"] == {"number": 1, "thread_id": None, "turns": 0}
    assert detail["conversations"]["b"]["turns"] == 2
    assert all(q["chats"]["a"]["attempts"] == 0 for q in detail["questions"])

    started = bench.client.post(f"/console/bench/sessions/{sid}/conversations").json()
    assert (started["a"]["number"], started["b"]["number"]) == (1, 2)  # A had none to close


def test_the_mode_is_recorded_per_answer_as_the_po_switches_during_a_session(bench: Bench) -> None:
    sid = bench.session()
    for question_id, mode in (("q01", "alone"), ("q01", "conversation"), ("q02", "alone")):
        assert _ask(bench, sid, question_id, "a", mode).status_code == 202
        bench.settle(sid)

    rows = rows_of(bench.store)
    assert [(r.question_id, r.mode, r.turn) for r in rows] == [
        ("q01", BenchMode.ALONE, 1),
        ("q01", CONVERSATION, 1),
        ("q02", BenchMode.ALONE, 1),
    ]
    assert len({r.thread_id for r in rows}) == 3
    assert bench.detail(sid)["conversations"]["a"]["turns"] == 1


def test_a_running_conversation_holds_back_a_new_one_and_a_model_of_another_provider(
    tmp_path: Path,
) -> None:
    for bench in bench_client(tmp_path, FakeTurns(delay=0.3)):
        sid = bench.session()
        assert _ask_all(bench, sid, {"a": {"provider": "local"}}).status_code == 202

        switched = _ask_all(bench, sid, {"a": {"provider": "mistral", "model": "mistral-small-test"}})
        assert switched.status_code == 409 and "conversation" in switched.json()["detail"]
        assert bench.client.post(f"/console/bench/sessions/{sid}/conversations").status_code == 409
        alone = _ask_all(bench, sid, {"b": {"provider": "mistral"}}, mode="alone")
        assert alone.status_code == 202  # asked alone, nothing waits on a conversation

        bench.client.post(f"/console/bench/sessions/{sid}/stop")
        bench.settle(sid)
        assert bench.client.post(f"/console/bench/sessions/{sid}/conversations").status_code == 201


def test_a_conversation_asks_its_questions_as_turns_of_one_real_thread(tmp_path: Path) -> None:
    write_set(
        tmp_path,
        question_set(question("q01", "Combien de retours au thème 72 ?"), question("q02", "Et le 73 ?")),
    )
    # Turn 1: TH-72 prefetched by code, no tool, the answer. Turn 2 names nothing to prefetch: René's agent is
    # reminded once to call a tool (`assistant_nudge`) before its second « no tool » goes to the answer.
    chat = Chat(STOP, answer_json("Seize retours."), STOP, STOP, answer_json("Douze retours."))
    threads, store, runner = MemoryThreads(chat.runs.runs), MemoryBench(), BenchRunner()
    for client in connect(chat, threads=threads):
        app.dependency_overrides.update(
            {
                get_sets_dir: lambda: tmp_path,
                get_bench_store: lambda: store,
                get_bench_runner: lambda: runner,
                get_run_reader: lambda: RunsOf(chat.runs),
                get_bench_withdraw: lambda: recorder([]),
            }
        )
        bench = Bench(client, store, FakeTurns(), runner)
        sid = bench.session()
        assert _ask_all(bench, sid, {"a": {"provider": "local"}}).status_code == 202
        bench.settle(sid)
        thread = client.get(f"/assistant/threads/{rows_of(store)[0].thread_id}").json()

    rows = rows_of(store)
    assert [(r.question_id, r.turn, r.status, r.answer) for r in rows] == [
        ("q01", 1, BenchStatus.DONE, "Seize retours."),
        ("q02", 2, BenchStatus.DONE, "Douze retours."),
    ]
    (thread_id,) = {r.thread_id for r in rows}
    assert thread_id is not None and threads.rows[thread_id].origin == "console"
    assert [e["text"] for e in thread["entries"] if e["kind"] == "user"] == [
        "Combien de retours au thème 72 ?",
        "Et le 73 ?",
    ]  # one thread: René had the first question in view when asked the second


def test_the_report_reads_each_conversation_in_order_and_points_its_questions_to_it(
    report_inputs: dict[str, Any],
) -> None:
    def turn(answer_id: int, slot: BenchSlot, question_id: str, n: int, thread: str) -> AnswerView:
        return _answer(
            answer_id, slot, None, mode=CONVERSATION, turn=n, thread_id=thread, question_id=question_id
        )

    answers = [
        _answer(1, A, None),  # q01, alone
        turn(2, A, "q01", 1, "ta"),
        turn(3, B, "q01", 1, "tb"),
        turn(4, A, "q02", 2, "ta"),
        turn(5, B, "q02", 2, "tb"),
        turn(6, A, "q02", 1, "ta2"),  # after « New conversation »
    ]
    report = build(**{**report_inputs, "answers": answers, "notes": [], "runs": {}})

    assert [
        (c.slot, c.number, c.thread_id, [(t.turn, t.question_id) for t in c.turns])
        for c in report.conversations
    ] == [
        (A, 1, "ta", [(1, "q01"), (2, "q02")]),
        (B, 1, "tb", [(1, "q01"), (2, "q02")]),
        (A, 2, "ta2", [(1, "q02")]),
    ]
    q01, q02 = report.questions
    assert [a.answer.id for a in q01.chats[A]] == [1] and q02.chats == {A: [], B: []}  # alone ones only
    assert report.conversations[0].turns[0].attempt.attempt == 2  # q01's second ask in René A

    md = as_markdown(report)
    order = [
        "## Conversations",
        "### René A · conversation 1 · thread ta",
        "#### Turn 1 · q01 · local · gemma-test",
        "#### Turn 2 · q02 · local · gemma-test",
        "### René B · conversation 1 · thread tb",
        "### René A · conversation 2 · thread ta2",
        "## Questions",
        "## q01 · objects · theme-size",
        "- In conversations: René A · conversation 1, turn 1; René B · conversation 1, turn 1",
        "#### René A · attempt 1 · alone · local · gemma-test",
        "## q02 · objects · theme-size",
    ]
    assert all(line in md for line in order)
    assert [md.index(line) for line in order] == sorted(md.index(line) for line in order)
    assert "Not asked yet." not in md  # q02 was asked, in conversations only
    data = report.model_dump(mode="json")
    assert data["conversations"][0]["turns"][1]["attempt"]["answer"]["mode"] == "conversation"


# ── A fresh question and a screen selection (lane E4, ADR-079) ──────────────────────────────────────


def test_a_fresh_question_opens_a_new_thread_in_a_conversation_run_and_the_others_follow_theirs(
    tmp_path: Path,
) -> None:
    """« Et pour l'autre ? » asked after the lead's turns had a subject: the golden question tested
    nothing."""
    fresh = question("q03", "Et pour l'autre ?").model_copy(update={"fresh": True})
    qs = question_set(question("q01", "Parle-moi du thème 72."), question("q02", "Et ses retours ?"), fresh)
    for bench in bench_client(tmp_path, qs=qs):
        sid = bench.session()
        assert _ask_all(bench, sid, {"a": {"provider": "local"}}).status_code == 202
        bench.settle(sid)
        rows = {r.question_id: r for r in rows_of(bench.store, A)}
        assert (rows["q01"].turn, rows["q02"].turn) == (1, 2)
        assert rows["q01"].thread_id == rows["q02"].thread_id
        assert rows["q03"].thread_id != rows["q01"].thread_id  # never the previous question's thread
        assert (rows["q03"].turn, rows["q03"].mode) == (1, BenchMode.CONVERSATION)  # a new conversation
        # and asked again by hand in conversation mode, it still opens its own thread
        assert _ask(bench, sid, "q03", "a", "conversation").status_code == 202
        bench.settle(sid)
        again = rows_of(bench.store, A)[-1]
        assert again.turn == 1 and again.thread_id not in {r.thread_id for r in rows.values()}


def test_a_scenario_s_steps_stay_in_the_thread_its_fresh_first_step_opened(tmp_path: Path) -> None:
    """Writes W18 to W20 (session 134): `/organiser REQ-35` opened its thread, the next step went back to the
    chat's main conversation and the skill was gone. A question that follows a fresh one continues its
    thread; one that does not is asked where the questions before the fresh one were (ADR-100)."""
    lead = question("q01", "Parle-moi du thème 72.")
    start = question("q02", "/organiser REQ-35").model_copy(update={"fresh": True})
    step = question("q03", "C'est le même besoin que REQ-34").model_copy(update={"follows": "q02"})
    after = question("q04", "Et ses retours ?")
    for bench in bench_client(tmp_path, qs=question_set(lead, start, step, after)):
        sid = bench.session()
        assert _ask_all(bench, sid, {"a": {"provider": "local"}}).status_code == 202
        bench.settle(sid)
        rows = {r.question_id: r for r in rows_of(bench.store, A)}
        assert rows["q03"].thread_id == rows["q02"].thread_id and rows["q03"].turn == 2
        assert rows["q02"].thread_id != rows["q01"].thread_id
        assert rows["q04"].thread_id == rows["q01"].thread_id and rows["q04"].turn == 2


def test_a_writes_launch_on_two_chats_runs_each_scenario_whole_in_one_lane() -> None:
    """ADR-100: René A's scenario runs, and is taken back, before René B's starts on the same rows; the
    questions that write share one lane, so a local turn and a Mistral turn never run at once."""
    w1 = question("w1", "/organiser REQ-35").model_copy(update={"fresh": True, "writes": True})
    w2 = question("w2", "oui").model_copy(update={"follows": "w1", "writes": True})
    w3 = question("w3", "/organiser REQ-36").model_copy(update={"fresh": True, "writes": True})
    w4 = question("w4", "oui").model_copy(update={"follows": "w3", "writes": True})
    turns, withdrawn = FakeTurns(delay=0.01), []

    async def scenario() -> list[Job]:
        runner, store = BenchRunner(), MemoryBench()
        chats = {A: LOCAL, B: MISTRAL}
        session = await store.create_session(SET_ID, "writes")
        jobs = await _jobs(store, runner, session, [w1, w2, w3, w4], chats, CONVERSATION)
        runner.enqueue(jobs, Ports(store, turns, recorder(withdrawn)))
        await runner.idle()
        return jobs

    jobs = asyncio.run(scenario())
    assert [(j.question_id, j.slot) for j in jobs] == [
        ("w1", A), ("w2", A), ("w1", B), ("w2", B), ("w3", A), ("w4", A), ("w3", B), ("w4", B)
    ]  # fmt: skip
    assert {j.lane for j in jobs} == {WRITES_LANE} and turns.peak_total == 1
    assert len(withdrawn) == 4  # each scenario's thread in each chat, as it ends


def test_a_launch_that_does_not_write_keeps_a_lane_per_provider() -> None:
    q1, q2 = question("q01", "Combien ?"), question("q02", "Et le 73 ?")
    session = SessionView(id=1, set_id=SET_ID, label="reads", created_at=T0, updated_at=T0)
    jobs = asyncio.run(
        _jobs(MemoryBench(), BenchRunner(), session, [q1, q2], {A: LOCAL, B: MISTRAL}, CONVERSATION)
    )
    assert [(j.question_id, j.slot, j.lane) for j in jobs] == [
        ("q01", A, None), ("q01", B, None), ("q02", A, None), ("q02", B, None)
    ]  # fmt: skip


def test_a_question_asked_from_a_screen_is_sent_with_its_page_and_selection(tmp_path: Path) -> None:
    """As the app sends a screen to René (`Message.context`): the page, and the object selected on it."""
    on_screen = question("q01", "Ce thème, il monte ?").model_copy(
        update={"page": "insights", "selection": "th", "selected": "TH-72"}
    )
    plain = question("q02", "Combien de thèmes ?")
    for bench in bench_client(tmp_path, qs=question_set(on_screen, plain)):
        sid = bench.session()
        assert _ask_all(bench, sid, {"a": {"provider": "local"}}, "alone").status_code == 202
        bench.settle(sid)
        sent = bench.turns.contexts["Ce thème, il monte ?"]
        assert sent is not None and sent.model_dump() == {
            "page": "insights",
            "selection": {"type": "theme", "id": 72},
        }
        assert bench.turns.contexts["Combien de thèmes ?"] is None  # no page: as from the home screen


def test_a_set_question_s_selection_must_be_a_selectable_key() -> None:
    base = question("q01", "Ce thème ?")
    assert base.model_copy(update={"page": "insights"}).screen() == PageContext(page="insights")
    for wrong in ("ACC-3", "wiki:12", "thème 72"):
        with pytest.raises(ValidationError):
            SetQuestion.model_validate({**base.model_dump(), "page": "insights", "selected": wrong})
    with pytest.raises(ValidationError):
        SetQuestion.model_validate({**base.model_dump(), "page": "analyse"})  # the API names it insights


def test_the_golden_sets_carry_the_screen_and_the_fresh_question() -> None:
    sets = Path(__file__).resolve().parents[2] / "evals" / "assistant" / "sets"
    conversation = read_set(sets, "qs-20261207-235001-6E4C")
    by_angle = {q.angle: q for q in conversation.questions}
    screen = by_angle["g-cnv-selection"].screen()
    assert screen is not None and screen.model_dump() == {
        "page": "insights",
        "selection": {"type": "theme", "id": 125},
    }
    assert by_angle["g-cnv-no-subject"].fresh and not by_angle["g-cnv-lead"].fresh
    for path in sorted(sets.glob("qs-*.yaml")):  # every set file still reads
        read_set(sets, path.stem)
