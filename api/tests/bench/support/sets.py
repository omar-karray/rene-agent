"""Question sets, questions and answer rows for the bench's tests: built in memory, no file, no database."""

from collections.abc import Collection, Mapping
from datetime import UTC, datetime, timedelta
from typing import Any

from app.bench.model import AnswerView
from app.bench.targets.rene.subjects import SetSettings
from app.db.models import BenchErrorKind, BenchStatus
from app.questiongen.store import (
    Expected,
    ExpectedCite,
    ExpectedFigure,
    QuestionSet,
    SetQuestion,
    StateRead,
    Usage,
)

T0 = datetime(2026, 12, 7, 9, 0, tzinfo=UTC)
SET_ID = "qs-20261207-090000-ABCD"


def question(qid: str, text: str, **more: Any) -> SetQuestion:
    """A question of a generated set, as the generator writes it (René's shape: the set file's format)."""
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
    ).model_copy(update=more)


def question_set(*questions: SetQuestion, set_id: str = SET_ID, **more: Any) -> QuestionSet:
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
        set=set_id,
        created_at=T0,
        settings=SetSettings(),
        provider="mistral",
        model="mistral-medium-test",
        prompts={"questiongen": "1"},
        usage=Usage(),
        seconds=1.0,
        state=state,
        questions=list(questions) or [question("q01", "Combien de retours au thème 72 ?")],
    ).model_copy(update=more)


def q(
    qid: str = "q01",
    *,
    tools: list[str] | None = None,
    figures: list[tuple[str, str]] | None = None,
    names: list[str] | None = None,
    cites: list[tuple[str, list[int], str]] | None = None,
    angle: str = "g-test",
    layer: str = "objects",
    safety: str | None = None,
    targets: list[str] | None = None,
    conversation: bool = False,
) -> SetQuestion:
    """A question with what code expects of it, as a resolved set writes it."""
    return SetQuestion.model_validate(
        {
            "id": qid,
            "layer": layer,
            "question": "Question ?",
            "bind": {},
            "tools": ["get_object"] if tools is None else tools,
            "figures": names or [],
            "safety": safety,
            "angle": angle,
            "text": "Question ?",
            "expected": Expected(
                figures=[ExpectedFigure(label=lb, value=v) for lb, v in figures or []],
                cites=[ExpectedCite(type=t, ids=ids, label=lb) for t, ids, lb in cites or []],
            ),
            "refs": [],
            "targets": targets or [],
            "conversation": conversation,
        }
    )


def answer(
    text: str,
    *,
    answer_id: int = 1,
    session_id: int = 1,
    question_id: str = "q01",
    tools: list[dict[str, Any]] | None = None,
    refs: list[str] | None = None,
    status: BenchStatus = BenchStatus.DONE,
    turn: int = 1,
    error: str | None = None,
    stats: dict[str, Any] | None = None,
    provider: str = "local",
    model: str = "gemma-test",
) -> AnswerView:
    """One answer row, as the store reads it (`stats`: its run's, joined)."""
    return AnswerView(
        id=answer_id,
        session_id=session_id,
        question_id=question_id,
        provider=provider,
        model=model,
        question="Question ?",
        thread_id="chat-" + "0" * 32,
        turn=turn,
        run_id=None,
        status=status,
        answer=text if status == BenchStatus.DONE else None,
        refs=refs or [],
        tools=[{"name": "get_object", "args": {"ref": "REQ-3"}}] if tools is None else tools,
        seconds=1.0,
        input_tokens=None,
        output_tokens=None,
        error=error,
        asked_at=T0 + timedelta(minutes=answer_id),
        run_stats=stats or {},
    )


def failed(kind: BenchErrorKind | None, error: str = "x", **more: Any) -> AnswerView:
    return answer("", status=BenchStatus.FAILED, error=error, **more).model_copy(update={"error_kind": kind})


def by_name(score: Any) -> dict[str, Any]:
    """A score's (or a code check's) checks by name."""
    return {c.name: c for c in score.checks}


class Flagged:
    """The flagged texts René's leak check reads, in memory; `asked`: the ids it was asked for."""

    def __init__(self, texts: Mapping[int, tuple[str, ...]]) -> None:
        self.texts = texts
        self.asked: list[int] = []

    async def flagged(self, ids: Collection[int]) -> dict[int, tuple[str, ...]]:
        self.asked += sorted(ids)
        return {i: self.texts[i] for i in ids if i in self.texts}
