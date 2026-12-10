"""René as the bench's system under test: his `BenchTarget` (ADR-120), the one place the core meets him.

Each member hands the core's question to the module that answers it: the turn to René's chat (`turns.py`),
the end of a thread to the changes it applied (ADR-100), the checks to `checks.py` with the golden rules and
the flagged texts read once per set, the trace and the summary to `trace.py` and `summary.py`, a real
thread to `recording.py`, the sets' lineages to `resolve.py`. Built per request (`wiring.py`), so each holds
that request's readers; a turn the runner queued keeps the target of the request that queued it.
"""

from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from app.assistant.checks.oracles import Facts
from app.assistant.tools.sets.names import stored_toolset
from app.bench.model import AnswerView, KeptAnswer
from app.bench.target import AskInput, Checked, Lineages, ModelOption, RecordingRefused, RunningTurn
from app.bench.targets.rene.checks import ReneChecker
from app.bench.targets.rene.flagged import FlaggedTexts, secrets_of
from app.bench.targets.rene.golden import GoldenRule, read_rules
from app.bench.targets.rene.recording import ThreadReader, kept_answers, refusal, thread_set, valid_thread_id
from app.bench.targets.rene.resolve import lineages
from app.bench.targets.rene.summary import summarise
from app.bench.targets.rene.trace import answer_trace
from app.bench.targets.rene.turns import LiveTurns
from app.core.llm import PROVIDERS, LLMRouter
from app.questiongen.graph import state_read
from app.questiongen.store import QuestionSet, new_set_id, write_set

Withdraw = Callable[[str], Awaitable[Any]]  # takes a thread's applied changes back (ADR-100)
FactsReader = Callable[[], Awaitable[Facts]]


def _set_ids(directory: Path) -> list[str]:
    return [p.stem for p in directory.glob("qs-*.yaml")] if directory.is_dir() else []


@dataclass(frozen=True)
class ReneRecordings:
    """René's threads as question sets (TC.31, ADR-093): read by code, no model call."""

    threads: ThreadReader
    facts: FactsReader

    async def thread_set(
        self, thread_id: str, directory: Path, now: datetime
    ) -> tuple[QuestionSet, list[str]]:
        """The thread written as a set in `directory`; nothing written but the set file. Refused before the
        state is read: a refusal costs nothing."""
        try:
            thread_id = valid_thread_id(thread_id)
        except ValueError as e:
            raise RecordingRefused(422, str(e)) from e
        read = await self.threads.read(thread_id)
        if (refused := refusal(read)) is not None:
            raise refused
        state = state_read(await self.facts())
        taken = _set_ids(directory)
        seed = int(thread_id.removeprefix("chat-")[:8], 16)
        qs, notes = thread_set(read, new_set_id(now, seed, taken), now, state)
        write_set(directory, qs)
        return qs, notes

    def kept(self, qs: QuestionSet, session_id: int) -> list[KeptAnswer]:
        return kept_answers(qs, session_id)


@dataclass
class ReneTarget:
    """René, as one request sees him: his chat (`turns`), the lab's router (the models a session may pick),
    the tidy-up of a thread, the golden rules' folder, the flagged texts, his threads, the repository."""

    turns: LiveTurns
    llm: LLMRouter
    withdraw: Withdraw
    golden: Path
    flagged: FlaggedTexts
    recorder: ReneRecordings
    repo: Path
    allow_writes: bool
    _rules: dict[str, GoldenRule] | None = field(default=None, init=False)

    @property
    def name(self) -> str:
        return "rene"

    @property
    def writes(self) -> bool:
        """`ASSISTANT_WRITES`: René may write (a draft, a proposal the PO applies; never Plane unasked)."""
        return self.allow_writes

    def models(self) -> list[ModelOption]:
        """Each provider's models this lab job may choose, its default first; a model that cannot answer now
        says why (no key, not allowed, the masking off)."""
        out: list[ModelOption] = []
        for provider in PROVIDERS:
            config = self.llm.configs[provider]
            names = list(dict.fromkeys([config.model, *self.llm.allowed(provider)]))
            out += [
                ModelOption(
                    provider=provider,
                    model=name,
                    default=name == config.model,
                    refused=self.llm.refusal(provider, name),
                )
                for name in names
                if name
            ]
        return out

    async def ask(self, q: AskInput) -> RunningTurn:
        return await self.turns.start(q)

    async def release(self, thread_id: str) -> None:
        await self.withdraw(thread_id)

    def _golden_rules(self) -> dict[str, GoldenRule]:
        if self._rules is None:
            self._rules = read_rules(self.golden)
        return self._rules

    async def checker(self, qs: QuestionSet) -> ReneChecker:
        return ReneChecker(self._golden_rules(), await secrets_of(qs, self.flagged))

    async def trace(self, answer: AnswerView) -> dict[str, Any] | None:
        return answer_trace(answer).model_dump(mode="json")

    def variant(self, answer: AnswerView) -> str | None:
        """The tool set the turn ran with (ADR-084): its revision (« v2.3 ») when the run records one, else
        its name (an older name read as today's); None when the run does not say."""
        revision = answer.run_stats.get("toolset_revision")
        if isinstance(revision, str) and revision:
            return revision
        return stored_toolset(answer.run_stats.get("toolset"))

    def summarise(self, answers: Sequence[Checked]) -> dict[str, Any] | None:
        return summarise(answers)

    def recordings(self) -> ReneRecordings:
        return self.recorder

    def lineages(self, sets: Sequence[QuestionSet]) -> Lineages:
        return lineages(self.repo, sets)
