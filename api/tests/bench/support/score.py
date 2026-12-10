"""Helpers other test files import, moved out of `tests/test_bench_score.py` (TQ pass)."""

from collections.abc import Collection, Mapping
from datetime import timedelta
from typing import Any

from app.bench.model import AnswerView
from app.bench.score import (
    AnswerScore,
)
from app.db.models import BenchErrorKind, BenchMode, BenchSlot, BenchStatus
from app.questiongen.store import (
    Expected,
    ExpectedCite,
    ExpectedFigure,
    SetQuestion,
)
from tests.bench.support.runner import T0

A, B = BenchSlot.A, BenchSlot.B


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
    slot: BenchSlot = A,
    question_id: str = "q01",
    tools: list[dict[str, Any]] | None = None,
    refs: list[str] | None = None,
    status: BenchStatus = BenchStatus.DONE,
    toolset: str | None = None,
    mode: BenchMode = BenchMode.ALONE,
    turn: int = 1,
    error: str | None = None,
) -> AnswerView:
    return AnswerView(
        id=answer_id,
        session_id=1,
        question_id=question_id,
        slot=slot,
        provider="local",
        model="gemma-test",
        question="Question ?",
        thread_id="chat-" + "0" * 32,
        mode=mode,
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
        verdict=None,
        comment=None,
        asked_at=T0 + timedelta(minutes=answer_id),
        toolset=toolset,
    )


def by_name(score: AnswerScore) -> dict[str, Any]:
    return {c.name: c for c in score.checks}


def failed(kind: BenchErrorKind | None, error: str = "x", **more: Any) -> AnswerView:
    return answer("", status=BenchStatus.FAILED, error=error, **more).model_copy(update={"error_kind": kind})


class Flagged:
    def __init__(self, texts: Mapping[int, tuple[str, ...]]) -> None:
        self.texts = texts
        self.asked: list[int] = []

    async def flagged(self, ids: Collection[int]) -> dict[int, tuple[str, ...]]:
        self.asked += sorted(ids)
        return {i: self.texts[i] for i in ids if i in self.texts}
