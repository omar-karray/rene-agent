"""Helpers other test files import, first written for `tests/bench/test_bench.py`."""

import asyncio
import itertools
import time
from collections import Counter
from collections.abc import Collection, Iterable, Iterator, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from app.assistant.graph.state import PageContext
from app.assistant.tools.sets.names import ToolSetName
from app.assistant.tools.sets.registry import TOOLSETS
from app.bench.model import (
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
    edited_text,
    models_of,
)
from app.bench.routes import (
    get_bench_runner,
    get_bench_store,
    get_bench_turns,
    get_bench_withdraw,
)
from app.bench.runner import (
    Asked,
    BenchRunner,
    Job,
    Ports,
    TurnRefused,
    Withdraw,
)
from app.bench.store import RunCalls
from app.core.llm import LLMRouter
from app.db.models import BenchErrorKind, BenchSlot, BenchStatus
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
    write_set,
)
from app.questiongen.subjects import SetSettings
from tests.assistant.support.chat import ENV, Chat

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
        self.toolsets[n] = choice.tools or "v2"  # the global setting when the chat names none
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
