"""Sessions as Results reads them, on the scripted checker: one model per session (ADR-120).

A pass of two areas and two models is four sessions: Gemma and Mistral medium on « wiki et docs », both
right on every question; Mistral medium and Gemma on « comptages », Gemma missing the second question (its
cites and its figures). The same answers as the two-chat sessions they replace, so the same numbers.
"""

from collections.abc import Mapping, Sequence
from datetime import timedelta
from pathlib import Path
from typing import Any

from app.bench.model import AnswerView, SessionView
from app.bench.results import Selection, SessionInput
from app.bench.score import checked, score_latest, session_score
from app.db.models import BenchErrorKind, BenchMode, BenchStatus
from app.questiongen.store import QuestionSet, SetQuestion, SetSource, write_set
from tests.bench.support.client import Bench
from tests.bench.support.sets import T0, answer, q, question, question_set
from tests.bench.support.target import FakeTarget, ScriptedChecker

Who = tuple[str, str]

GEMMA: Who = ("local", "google/gemma-test")
MEDIUM: Who = ("mistral", "mistral-medium-test")
GEMMA_KEY, MEDIUM_KEY = "local:google/gemma-test", "mistral:mistral-medium-test"
RIGHT = "pass"
MISS = "fail:cites,figures"  # the checks a wrong count fails, as the scripted checker reads them
QS = [q(f"q0{i}") for i in (1, 2, 3)]
SELECTION = Selection(mode="given", line="test", sessions=[])
SUMMARISE = FakeTarget().summarise  # the target's figures: how many answers it was given


def row(
    aid: int,
    qid: str,
    who: Who,
    text: str = RIGHT,
    *,
    seconds: float = 1.0,
    tokens: tuple[int, int] | None = (100, 10),
    kind: BenchErrorKind | None = None,
    session: int = 1,
) -> AnswerView:
    """One answer of `who`: `text` says code's verdict; `kind`, a turn that never got its chance."""
    status = BenchStatus.DONE if kind is None else BenchStatus.FAILED
    made = answer(text, answer_id=aid, session_id=session, question_id=qid, status=status)
    return made.model_copy(
        update={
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
    set_id: str | None = None,
    source: str | None = "golden:knowledge",
    version: int | None = 3,
    questions: Sequence[SetQuestion] = QS,
    minutes: int = 0,
    angles: Mapping[str, str] | None = None,
) -> SessionInput:
    """A session of the model of its first answer (Gemma when none) on `set_id` (else its own set)."""
    rows = [a.model_copy(update={"session_id": sid}) for a in answers]
    provider, model = (rows[0].provider, rows[0].model) if rows else GEMMA
    at = T0 + timedelta(minutes=minutes or sid)
    on = set_id or f"qs-{sid}"
    triples = score_latest(questions, rows, ScriptedChecker())
    session = SessionView(
        id=sid,
        set_id=on,
        name=f"{model.rsplit('/', 1)[-1]}-{sid:04x}",
        description=None,
        provider=provider,
        model=model,
        mode=BenchMode.ALONE,
        recorded=False,
        created_at=at,
        updated_at=at,
    )
    return SessionInput(
        session=session,
        set_id=on,
        title=title,
        source=source,
        version=version,
        questions=[x.id for x in questions],
        answers=rows,
        score=session_score(sid, on, triples, SUMMARISE),
        angles=dict(angles or {}),
        checked=checked(triples),
    )


def one_model(sid: int, base: int, who: Who, miss: str | None = None, **kw: Any) -> SessionInput:
    """`who` asked every question of QS; `miss`: the question it got wrong."""
    rows = [row(base + i, x.id, who, MISS if x.id == miss else RIGHT) for i, x in enumerate(QS)]
    return session_input(sid, rows, **kw)


def wiki(first: int, base: int, gemma_text: str = RIGHT, **kw: Any) -> list[SessionInput]:
    """« wiki et docs »: Gemma, then Mistral medium, every question right (`gemma_text`: Gemma's verdict)."""
    on = kw.pop("set_id", f"qs-wiki-{first}")
    gemma = [row(base + i, x.id, GEMMA, gemma_text) for i, x in enumerate(QS)]
    return [
        session_input(first, gemma, set_id=on, **kw),
        one_model(first + 1, base + 10, MEDIUM, set_id=on, **kw),
    ]


def figures(first: int, base: int, **kw: Any) -> list[SessionInput]:
    """« comptages »: Mistral medium right on every question, then Gemma, wrong on the second."""
    on = kw.pop("set_id", f"qs-figures-{first}")
    more = {"title": "Golden · comptages", "source": "golden:figures", "set_id": on, **kw}
    return [one_model(first, base, MEDIUM, **more), one_model(first + 1, base + 10, GEMMA, "q02", **more)]


# ── Sets on disk, for the routes ────────────────────────────────────────────────────────────────────


def golden(directory: Path, set_id: str, area: str, key: str, version: int = 1) -> QuestionSet:
    """A golden set written to `directory`: version `version` of the source `key`, titled by its area."""
    source = SetSource(key=key, path=f"evals/{key}.yaml", version=version, resolved_at=T0)
    qs = question_set(
        question("q01", "Combien de retours au thème 72 ?"),
        question("q02", "Et le 73 ?"),
        set_id=set_id,
        title=f"Golden · {area}",
        provider="golden",
        source=source,
        created_at=T0 + timedelta(minutes=version),
    )
    write_set(directory, qs)
    return qs


def ran(bench: Bench, set_id: str, provider: str = "local", model: str | None = None) -> int:
    """A session on `set_id` asked every question, settled; its id."""
    body = {"set_id": set_id, "provider": provider} | ({"model": model} if model else {})
    sid = bench.session(**body)
    bench.settle(sid)
    return sid
