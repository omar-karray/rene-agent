"""A scripted system under test: the core's tests run on it, never on René (ADR-120), so they prove the core
works without him.

- **Its turns** answer after `delay` seconds (or their provider's, `delays`) unless stopped; it records how
  many turns of each provider and of each thread run at once, the order the questions started, the threads
  it was told to release.
- **Its answers** say their verdict: the answer text is the question's script (`script[question id]`, else
  `pass`), and its checker reads it back: `pass`, `partial`, `fail:<check>,<check>` (those checks failed),
  anything else nothing for code to weigh.
- **Its run stats** say what it ran with (`variant`), joined to the answers by the memory store.
"""

import asyncio
import itertools
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from app.bench.model import AnswerView, KeptAnswer
from app.bench.sets import QuestionSet, SetQuestion, ThreadSource, write_set
from app.bench.target import (
    AskInput,
    Checked,
    CheckView,
    CodeCheck,
    Lineages,
    ModelOption,
    RecordingRefused,
    Started,
    TurnRefused,
    TurnResult,
)
from app.db.models import BenchErrorKind, BenchStatus
from tests.bench.support.sets import question, question_set

GEMMA = ModelOption(provider="local", model="gemma-test", default=True)
MEDIUM = ModelOption(provider="mistral", model="mistral-medium-test", default=True)
SMALL = ModelOption(provider="mistral", model="mistral-small-test")
KEYLESS = ModelOption(provider="mistral", model="mistral-large-test", refused="no key in .env")
MODELS = [GEMMA, MEDIUM, SMALL, KEYLESS]
VARIANT = "fake-v1"
GOLDEN = "golden:"


class ScriptedChecker:
    """Code's facts, read back from the answer's text (see the module's docstring)."""

    def check(self, q: SetQuestion, answer: AnswerView) -> CodeCheck | None:
        text = answer.answer or ""
        if text in ("pass", "partial"):
            ok = text == "pass"
            view = CheckView(name="answer", ok=ok, short=text, detail=f"scripted {text}")
            return CodeCheck(verdict=text, checks=[view], reasons=[] if ok else [view.detail])
        if text.startswith("fail:"):
            names = text.removeprefix("fail:").split(",")
            views = [CheckView(name=n, ok=False, short="✗", detail=f"{n} failed") for n in names]
            return CodeCheck(verdict="fail", checks=views, reasons=[v.detail for v in views])
        return None


@dataclass
class FakeTurn:
    target: "FakeTarget"
    begun: Started
    stopping: asyncio.Event = field(default_factory=asyncio.Event)

    @property
    def started(self) -> Started:
        return self.begun

    async def result(self) -> TurnResult:
        t, b = self.target, self.begun
        try:
            await asyncio.wait_for(self.stopping.wait(), t.delays.get(b.provider, t.delay))
            stopped = True
        except TimeoutError:
            stopped = False
        finally:
            t.active[b.provider] -= 1
            t.in_thread[b.thread_id] -= 1
        if t.lose:
            raise RuntimeError("the turn's events were lost")
        tools = [{"name": "get_themes", "args": {"limit": 5}, "summary": {"count": 1}, "ms": 12}]
        if stopped:
            return TurnResult(
                status=BenchStatus.STOPPED,
                error="stopped by the PO",
                error_kind=BenchErrorKind.STOPPED,
                tools=tools,
            )
        return TurnResult(
            status=BenchStatus.DONE,
            provider=b.provider,
            model=b.model,
            answer=t.texts.get(b.run_id or 0, "pass"),
            refs=["TH-72"],
            tools=tools,
            seconds=1.5,
            input_tokens=900,
            output_tokens=40,
        )

    def stop(self) -> None:
        self.target.stopped.append(self.begun.thread_id)
        self.stopping.set()


@dataclass
class FakeRecordings:
    """A thread taken as a set: two turns, answered on Gemma; `refuse`: the status a refusal says."""

    refuse: int | None = None

    async def thread_set(
        self, thread_id: str, directory: Path, now: datetime
    ) -> tuple[QuestionSet, list[str]]:
        if self.refuse is not None:
            raise RecordingRefused(self.refuse, f"refused {thread_id}")
        qs = question_set(
            question("t01", "Combien de retours ?"),
            question("t02", "Et le suivant ?", follows="t01", conversation=True),
            set_id="qs-20261207-090000-BEEF",
            from_thread=ThreadSource(thread_id=thread_id, title="A real talk"),
            provider="thread",
        )
        write_set(directory, qs)
        return qs, ["t01: 1 e-mail address(es) masked"]

    def kept(self, qs: QuestionSet, session_id: int) -> list[KeptAnswer]:
        thread = qs.from_thread.thread_id if qs.from_thread else None
        return [
            KeptAnswer(
                session_id=session_id,
                question_id=q.id,
                provider="local",
                model="gemma-recorded",
                question=q.text,
                thread_id=thread,
                turn=i,
                run_id=500 + i,
                status=BenchStatus.DONE,
                answer="pass",
            )
            for i, q in enumerate(qs.questions, start=1)
        ]


class FakeTarget:
    """See the module's docstring. `script`: per question id, the answer text; `refuse`: every turn refused
    with that reason; `lose`: every turn's end lost; `allow_writes`: the target may write; `source`: what
    its generator writes about (None: it has none); `words`: the layers its sets may use (None: any)."""

    def __init__(
        self,
        stats: dict[int, dict[str, Any]] | None = None,
        delay: float = 0.02,
        delays: dict[str, float] | None = None,
        script: dict[str, str] | None = None,
        refuse: str | None = None,
        allow_writes: bool = False,
        recordings: FakeRecordings | None = None,
        source: Any = None,
        words: Sequence[str] | None = None,
    ) -> None:
        self.stats = stats if stats is not None else {}
        self.delay, self.delays = delay, delays or {}
        self.script = script or {}
        self.refuse = refuse
        self.lose = False
        self.allow_writes = allow_writes
        self.recorder = recordings
        self.source = source
        self.words = words
        self.active: Counter[str] = Counter()
        self.peak: Counter[str] = Counter()
        self.peak_total = 0
        self.started: list[tuple[str, str]] = []  # (provider, text)
        self.asked: list[AskInput] = []
        self.stopped: list[str] = []
        self.released: list[str] = []
        self.turns: Counter[str] = Counter()  # per thread, the turns started in it
        self.in_thread: Counter[str] = Counter()  # per thread, the turns running now
        self.thread_peak = 0
        self.texts: dict[int, str] = {}  # per run, its answer
        self._asked = asyncio.Event()
        self._runs = itertools.count(1)

    @property
    def name(self) -> str:
        return "fake"

    @property
    def writes(self) -> bool:
        return self.allow_writes

    @property
    def writes_switch(self) -> str:
        return "FAKE_WRITES=1"

    def check_set(self, data: Mapping[str, Any]) -> list[str]:
        """Its words: a question's layer one of `words`, when given."""
        if self.words is None:
            return []
        questions = data.get("questions") or []
        return [
            f"questions.{i}.layer: not a layer of the fake target"
            for i, q in enumerate(questions)
            if isinstance(q, dict) and q.get("layer") not in self.words
        ]

    def subjects(self) -> Any:
        return self.source

    def models(self) -> list[ModelOption]:
        return list(MODELS)

    async def ask(self, q: AskInput) -> FakeTurn:
        if self.refuse is not None:
            raise TurnRefused(self.refuse, BenchErrorKind.RENE)
        n = next(self._runs)
        thread = q.thread_id or f"chat-{n:032x}"
        self.turns[thread] += 1
        self.in_thread[thread] += 1
        self.thread_peak = max(self.thread_peak, self.in_thread[thread])
        self.active[q.provider] += 1
        self.peak[q.provider] = max(self.peak[q.provider], self.active[q.provider])
        self.peak_total = max(self.peak_total, sum(self.active.values()))
        self.started.append((q.provider, q.text))
        self.asked.append(q)
        self.stats[n] = {"variant": VARIANT}
        self.texts[n] = self.script.get(q.question.id, "pass")
        self._asked.set()
        begun = Started(
            thread_id=thread, turn=self.turns[thread], run_id=n, provider=q.provider, model=q.model
        )
        return FakeTurn(self, begun)

    async def until_started(self, n: int) -> None:
        while len(self.started) < n:
            self._asked.clear()
            await self._asked.wait()

    async def release(self, thread_id: str) -> None:
        self.released.append(thread_id)

    async def checker(self, qs: QuestionSet) -> ScriptedChecker:
        return ScriptedChecker()

    async def trace(self, answer: AnswerView) -> dict[str, Any] | None:
        return {"calls": [t.get("name") for t in answer.tools]}

    def variant(self, answer: AnswerView) -> str | None:
        found = answer.run_stats.get("variant")
        return found if isinstance(found, str) else None

    def summarise(self, answers: Sequence[Checked]) -> dict[str, Any] | None:
        return {"answers": len(answers)} if answers else None

    def recordings(self) -> FakeRecordings | None:
        return self.recorder

    def lineages(self, sets: Sequence[QuestionSet]) -> Lineages:
        """Sets that name a source are its versions, in version order; the golden ones make the pass."""
        versions: dict[str, list[QuestionSet]] = {}
        for s in sorted(sets, key=lambda s: (s.source.version if s.source else 0, s.created_at)):
            if s.source is not None:
                versions.setdefault(s.source.key, []).append(s)
        keys = tuple(sorted(k for k in versions if k.startswith(GOLDEN)))
        return Lineages(versions=versions, pass_keys=keys, pass_name="golden")
