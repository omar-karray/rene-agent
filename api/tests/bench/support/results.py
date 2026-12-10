"""Helpers other test files import, first written for `tests/bench/test_results.py`."""

from collections.abc import Sequence
from datetime import timedelta
from pathlib import Path
from typing import Any

from app.assistant.checks.oracles import Facts
from app.bench.model import AnswerView, SessionView
from app.bench.resolve import resolve_sources
from app.bench.results import Selection, SessionInput
from app.bench.score import score_session
from app.db.models import BenchErrorKind, BenchSlot, BenchStatus
from app.questiongen.store import SetQuestion
from tests.bench.support.launch import launch
from tests.bench.support.runner import T0, Bench
from tests.bench.support.score import answer, q
from tests.support.oracle_facts import REPO, facts

A, B = BenchSlot.A, BenchSlot.B


GEMMA = ("local", "google/gemma-test")


MEDIUM = ("mistral", "mistral-medium-test")


RIGHT = "rang 3 [REQ-3](REQ-3)"  # figures 1/1, cites 1/1


QS = [q(f"q0{i}", figures=[("rang", "3")], cites=[("request", [3], "demande")]) for i in (1, 2, 3)]


SELECTION = Selection(mode="given", line="test", sessions=[])


def row(
    aid: int,
    qid: str,
    slot: BenchSlot,
    who: tuple[str, str],
    text: str = RIGHT,
    *,
    seconds: float = 1.0,
    tokens: tuple[int, int] | None = (100, 10),
    kind: BenchErrorKind | None = None,
    session: int = 1,
    cited: bool = True,
) -> AnswerView:
    status = BenchStatus.DONE if kind is None else BenchStatus.FAILED
    refs = ["REQ-3"] if cited else []
    made = answer(text, answer_id=aid, slot=slot, question_id=qid, refs=refs, status=status, error="e")
    return made.model_copy(
        update={
            "session_id": session,
            "provider": who[0],
            "model": who[1],
            "seconds": seconds,
            "input_tokens": tokens[0] if tokens else None,
            "output_tokens": tokens[1] if tokens else None,
            "error": None if kind is None else "e",
            "error_kind": kind,
        }
    )


def session_input(
    sid: int,
    answers: Sequence[AnswerView],
    *,
    title: str = "Golden · wiki et docs",
    source: str | None = "golden:knowledge",
    version: int | None = 3,
    questions: Sequence[SetQuestion] = QS,
    minutes: int = 0,
) -> SessionInput:
    rows = [a.model_copy(update={"session_id": sid}) for a in answers]
    at = T0 + timedelta(minutes=minutes or sid)
    return SessionInput(
        session=SessionView(id=sid, set_id=f"qs-{sid}", label="s", created_at=at, updated_at=at),
        set_id=f"qs-{sid}",
        title=title,
        source=source,
        version=version,
        questions=[x.id for x in questions],
        answers=rows,
        score=score_session(sid, f"qs-{sid}", questions, rows, {}, {}),
    )


def gemma_a_medium_b(sid: int, base: int, gemma_text: str = RIGHT, **kw: Any) -> SessionInput:
    """A session where René A is Gemma and René B is Mistral medium, every question answered."""
    answers = []
    for i, x in enumerate(QS):
        answers.append(row(base + 2 * i, x.id, A, GEMMA, gemma_text))
        answers.append(row(base + 2 * i + 1, x.id, B, MEDIUM))
    return session_input(sid, answers, **kw)


def medium_a_gemma_b(sid: int, base: int, **kw: Any) -> SessionInput:
    """The other way round: Mistral medium in René A, Gemma in René B; Gemma misses the second question."""
    answers = []
    for i, x in enumerate(QS):
        answers.append(row(base + 2 * i, x.id, A, MEDIUM))
        miss = x.id == "q02"
        answers.append(row(base + 2 * i + 1, x.id, B, GEMMA, "rien" if miss else RIGHT, cited=not miss))
    return session_input(sid, answers, title="Golden · comptages", source="golden:figures", **kw)


GEMMA_KEY, MEDIUM_KEY = "local:google/gemma-test", "mistral:mistral-medium-test"


def resolved(directory: Path, minute: int = 0, state: Facts | None = None) -> dict[str, str]:
    """The golden source resolved once more on `state` (today's facts by default): each area's key → its
    latest set (a resolution that changes nothing keeps the latest version)."""
    resolutions = resolve_sources(REPO, directory, state or facts(), "golden", T0.replace(minute=minute))
    return {r.key: r.qs.set for r in resolutions}


def ran(bench: Bench, set_id: str) -> int:
    made = launch(bench, set_id=set_id, limit=2)
    assert made.status_code == 201, made.text
    sid = int(made.json()["sessions"][0]["id"])
    bench.settle(sid)
    return sid
