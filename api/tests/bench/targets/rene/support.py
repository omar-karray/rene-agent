"""Helpers for René's adapter tests: an answer scored the way the bench scores it, through René's checker."""

from collections.abc import Sequence
from typing import Any

from app.bench.model import AnswerView
from app.bench.score import AnswerScore, checked, score_answer
from app.bench.target import Checked
from app.bench.targets.rene.checks import ReneChecker
from app.bench.targets.rene.golden import GoldenRule
from app.questiongen.store import SetQuestion


def ran(answered: AnswerView, **stats: Any) -> AnswerView:
    """The answer with its run's stats (`run.stats`, read joined) holding `stats`."""
    return answered.model_copy(update={"run_stats": {**answered.run_stats, **stats}})


def with_(question: SetQuestion, **fields: Any) -> SetQuestion:
    return question.model_copy(update=fields)


def call(name: str, auto: bool = False, **args: Any) -> dict[str, Any]:
    return {"name": name, "args": args, "auto": auto}


def judge(
    q: SetQuestion, answer: AnswerView, rule: GoldenRule | None = None, secrets: Sequence[str] | None = ()
) -> AnswerScore:
    """The core's score of one answer, René's checker weighing it (with `rule` under the question's angle and
    `secrets` as its flagged texts)."""
    checker = ReneChecker(rules={q.angle: rule} if rule else {}, secrets={q.id: secrets})
    return score_answer(q, answer, checker)


def checked_of(pairs: Sequence[tuple[SetQuestion, AnswerView]]) -> list[Checked]:
    """Answers scored, as René's `summarise` reads them."""
    return checked((judge(q, a), a, q) for q, a in pairs)


def answered_entries(text: str = "Le thème TH-72 compte 16 retours.", turn: int = 1) -> list[dict[str, Any]]:
    """One answered turn of a thread as its checkpoint keeps it: the PO's message, a tool chip, the answer."""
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
