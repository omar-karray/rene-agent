"""A session scored: code's verdict on each question's latest answer, beside the PO's grade. Pure.

The core says what every target shares; the target's checker says what code checks in an answer:

- **No answer to read.** Running: unscored. **Not answered** (ADR-096): the turn never had its chance, through
  no fault of the model nor of the system under test (the model's service failed or refused, it timed out, the
  PO stopped it, the bench lost it): no verdict, a short reason, kept out of every count and rate; it can be
  asked again. The target's own failure (`error_kind` `rene`, a failed row with no kind): ✗, as any wrong
  answer.
- **An answer.** The target's checker reads it (`Checker.check`): pass, partial or fail with its checks and
  reasons; or nothing to weigh (None, or a check with no verdict): `unchecked`, the PO's grade judges it.

Per session: the totals and the totals per layer (`Tally`), the PO's grades over the answered turns
(`grade.grade_stats`), and the target's own figures (`BenchTarget.summarise`) if it has any. Computed on read,
so a change of the rules rescores every past session.
"""

from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.bench.grade import GradeStats, grade_stats
from app.bench.model import AnswerView, latest
from app.bench.target import Checked, Checker, CheckView, CodeCheck, Verdict
from app.db.models import BenchErrorKind, BenchStatus
from app.questiongen.store import SetQuestion

NotAnswered = Literal["provider", "timeout", "stopped", "interrupted"]
NOT_ANSWERED: Mapping[BenchErrorKind, NotAnswered] = {
    BenchErrorKind.PROVIDER: "provider",
    BenchErrorKind.TIMEOUT: "timeout",
    BenchErrorKind.STOPPED: "stopped",
    BenchErrorKind.INTERRUPTED: "interrupted",
}
RANK: dict[Verdict, int] = {"fail": 0, "partial": 1, "pass": 2}
AGAIN = "ask it again"
ERROR_SHOWN = 200  # of a provider's error, in a reason: its status and its first words
UNCHECKED = "not checked by code: nothing to check in this question; your grade judges it"
Summarise = Callable[[Sequence[Checked]], dict[str, Any] | None]


class AnswerScore(BaseModel):
    answer_id: int
    question_id: str
    layer: str
    verdict: Verdict | None  # None: running, not answered, or nothing for code to weigh
    reasons: list[str]  # the failed checks, then the unchecked ones: why it is not ✓
    checks: list[CheckView]
    facts: dict[str, Any] = Field(default_factory=dict)  # the target's own, from its check
    unchecked: bool = False  # code weighed nothing: the PO's grade judges
    not_answered: NotAnswered | None = None  # the turn never got its chance (ADR-096)
    grade: int | None = None  # the PO's, beside code's verdict, never merged
    comment: str | None = None

    @property
    def answered(self) -> bool:
        """The model had its turn: a verdict, or an answer code leaves to the PO."""
        return self.verdict is not None or self.unchecked


class Tally(BaseModel):
    passed: int = 0
    partial: int = 0
    failed: int = 0
    unscored: int = 0  # running
    unchecked: int = 0  # nothing for code to weigh: the PO's grade judges
    not_answered: dict[NotAnswered, int] = Field(default_factory=dict)  # kept out of the three verdicts

    def add(self, score: AnswerScore) -> None:
        if score.verdict == "pass":
            self.passed += 1
        elif score.verdict == "partial":
            self.partial += 1
        elif score.verdict == "fail":
            self.failed += 1
        elif score.unchecked:
            self.unchecked += 1
        elif score.not_answered is not None:
            self.not_answered[score.not_answered] = self.not_answered.get(score.not_answered, 0) + 1
        else:
            self.unscored += 1


class SessionScore(BaseModel):
    session_id: int
    set_id: str
    answers: list[AnswerScore]  # each question's latest answer, in the set's order
    totals: Tally
    layers: dict[str, Tally]  # in the set's order of first appearance
    grades: GradeStats  # the PO's, over the answered turns
    target: dict[str, Any] | None = None  # the target's own figures (`BenchTarget.summarise`)


def error_kind(answer: AnswerView) -> BenchErrorKind:
    """Why a failed or stopped turn has no answer: as recorded when it ended (ADR-096); a stopped row says it
    itself; a failed row with no kind is the target's (never blamed on the model)."""
    if answer.error_kind is not None:
        return answer.error_kind
    return BenchErrorKind.STOPPED if answer.status == BenchStatus.STOPPED else BenchErrorKind.RENE


def _why_not_answered(kind: NotAnswered, error: str | None) -> str:
    said = f": {error[:ERROR_SHOWN]}" if error else ""
    return {
        "provider": f"not answered: the model's service failed or refused{said}; {AGAIN}",
        "timeout": f"not answered: the model did not answer in time; {AGAIN}",
        "stopped": f"not answered: stopped before it answered; {AGAIN}",
        "interrupted": f"not answered: the bench could not run the turn{said}; {AGAIN}",
    }[kind]


def _not_run(q: SetQuestion, answer: AnswerView) -> AnswerScore | None:
    """A turn with no answer to read: running (not scored), not answered (no verdict, with why), or the
    target's own failure (✗, with why)."""
    if answer.status == BenchStatus.DONE:
        return None
    verdict: Verdict | None = None
    missing: NotAnswered | None = None
    short: str = answer.status
    if answer.status == BenchStatus.RUNNING:
        why = "still running: not scored"
    elif (missing := NOT_ANSWERED.get(error_kind(answer))) is not None:
        why, short = _why_not_answered(missing, answer.error), missing
    else:
        why, verdict = f"the turn failed: {answer.error or 'no answer'}", "fail"
    return AnswerScore(
        answer_id=answer.id,
        question_id=q.id,
        layer=q.layer,
        verdict=verdict,
        reasons=[why],
        checks=[CheckView(name="answer", ok=None if verdict is None else False, short=short, detail=why)],
        not_answered=missing,
        grade=answer.grade,
        comment=answer.comment,
    )


def _unchecked(check: CodeCheck | None) -> CodeCheck:
    return CodeCheck(
        verdict=None,
        checks=(check.checks if check else [])
        or [CheckView(name="answer", ok=None, short="—", detail=UNCHECKED)],
        reasons=(check.reasons if check else []) or [UNCHECKED],
        facts=check.facts if check else {},
    )


def score_answer(q: SetQuestion, answer: AnswerView, checker: Checker) -> AnswerScore:
    """One answer against its question: the core's reading of a turn with no answer, else the target's."""
    if (not_run := _not_run(q, answer)) is not None:
        return not_run
    check = checker.check(q, answer)
    if check is None or check.verdict is None:
        check = _unchecked(check)
    return AnswerScore(
        answer_id=answer.id,
        question_id=q.id,
        layer=q.layer,
        verdict=check.verdict,
        reasons=check.reasons,
        checks=check.checks,
        facts=check.facts,
        unchecked=check.verdict is None,
        grade=answer.grade,
        comment=answer.comment,
    )


def checked(triples: Iterable[tuple[AnswerScore, AnswerView, SetQuestion]]) -> list[Checked]:
    """Scored answers as a target's `summarise` reads them."""
    return [
        Checked(
            answer=a,
            question=q,
            layer=s.layer,
            verdict=s.verdict,
            checks=s.checks,
            facts=s.facts,
            answered=s.answered,
        )
        for s, a, q in triples
    ]


Scored = tuple[AnswerScore, AnswerView, SetQuestion]


def score_latest(
    questions: Sequence[SetQuestion], answers: Iterable[AnswerView], checker: Checker
) -> list[Scored]:
    """Each question's latest answer scored, in the set's order, with its row and its question."""
    last = latest(answers)
    return [(score_answer(q, last[q.id], checker), last[q.id], q) for q in questions if q.id in last]


def session_score(
    session_id: int, set_id: str, triples: Sequence[Scored], summarise: Summarise | None = None
) -> SessionScore:
    """The scored answers' totals, per layer, the grades, and the target's own figures over them."""
    scored = [s for s, _, _ in triples]
    totals = Tally()
    layers: dict[str, Tally] = {}
    for s in scored:
        totals.add(s)
        layers.setdefault(s.layer, Tally()).add(s)
    return SessionScore(
        session_id=session_id,
        set_id=set_id,
        answers=scored,
        totals=totals,
        layers=layers,
        grades=grade_stats(s.grade for s in scored if s.answered),
        target=summarise(checked(triples)) if summarise is not None else None,
    )


def score_session(
    session_id: int,
    set_id: str,
    questions: Sequence[SetQuestion],
    answers: Iterable[AnswerView],
    checker: Checker,
    summarise: Summarise | None = None,
) -> SessionScore:
    """A session scored on its set (see the module's docstring)."""
    return session_score(session_id, set_id, score_latest(questions, answers, checker), summarise)
