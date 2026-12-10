"""Reading sessions for a request: each set read once, its checker built once (the target reads its rules
per set), each session's answers and score read once. The session list, the selection, the score and Results
all read through one `Reader`, so they score alike.

An answer is read with what the target says it ran with beyond the model (`AnswerView.variant`, René: the
tool set's revision), the one place the core asks it.
"""

from dataclasses import dataclass, field
from pathlib import Path

from app.bench.model import AnswerView, SessionView
from app.bench.results import SessionInput
from app.bench.routes.deps import set_or_404, settled
from app.bench.runner import BenchRunner
from app.bench.score import Scored, SessionScore, checked, score_latest, session_score
from app.bench.store import BenchStore
from app.bench.target import BenchTarget, Checker, Lineages
from app.questiongen.store import QuestionSet, list_sets


@dataclass
class Reader:
    store: BenchStore
    target: BenchTarget
    directory: Path
    runner: BenchRunner | None = None  # given: rows a stopped API left `running` are settled first
    sets: dict[str, QuestionSet] = field(default_factory=dict)
    _checkers: dict[str, Checker] = field(default_factory=dict)
    _scored_: dict[int, tuple[QuestionSet, list[AnswerView], list[Scored]]] = field(default_factory=dict)
    _inputs: dict[int, SessionInput] = field(default_factory=dict)
    _lineages: Lineages | None = None

    def set_of(self, set_id: str) -> QuestionSet:
        if set_id not in self.sets:
            self.sets[set_id] = set_or_404(self.directory, set_id)
        return self.sets[set_id]

    async def checker(self, qs: QuestionSet) -> Checker:
        if qs.set not in self._checkers:
            self._checkers[qs.set] = await self.target.checker(qs)
        return self._checkers[qs.set]

    def lineages(self) -> Lineages:
        if self._lineages is None:
            every = list_sets(self.directory) if self.directory.is_dir() else []
            self._lineages = self.target.lineages(every)
        return self._lineages

    async def answers(self, session_id: int) -> list[AnswerView]:
        if self.runner is not None:
            await settled(self.store, self.runner, session_id)
        rows = await self.store.answers(session_id)
        return [a.model_copy(update={"variant": self.target.variant(a)}) for a in rows]

    async def _scored(self, session: SessionView) -> tuple[QuestionSet, list[AnswerView], list[Scored]]:
        if session.id not in self._scored_:
            qs = self.set_of(session.set_id)
            answers = await self.answers(session.id)
            self._scored_[session.id] = (
                qs,
                answers,
                score_latest(qs.questions, answers, await self.checker(qs)),
            )
        return self._scored_[session.id]

    async def score(self, session: SessionView) -> SessionScore:
        """Code's score of the session, with the target's figures (no lineage read: the list polls it)."""
        qs, _, triples = await self._scored(session)
        return session_score(session.id, qs.set, triples, self.target.summarise)

    async def input(self, session: SessionView) -> SessionInput:
        """A session read and scored, with its set's lineage: as Results and the comparison take it."""
        if session.id not in self._inputs:
            qs, answers, triples = await self._scored(session)
            found = self.lineages()
            self._inputs[session.id] = SessionInput(
                session=session,
                set_id=qs.set,
                title=qs.title,
                source=found.source_of(qs.set),
                version=found.version_of(qs),
                questions=[q.id for q in qs.questions],
                answers=answers,
                score=session_score(session.id, qs.set, triples, self.target.summarise),
                angles={q.id: q.angle for q in qs.questions},
                checked=checked(triples),
            )
        return self._inputs[session.id]
