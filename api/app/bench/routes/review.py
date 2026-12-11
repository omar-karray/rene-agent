"""What the PO writes about a session, and what code says of it (ADR-120).

- `PUT /console/bench/sessions/{id}/questions/{question} {text, expected, observation}`: the PO's notes on a
  question (its text as edited, the answer they expect, an observation).
- `PUT /console/bench/sessions/{id}/answers/{answer} {grade, comment}`: the PO's grade of an answer, 1 to 5
  (0 or 6: 422; null clears it), and why.
- `GET /console/bench/grades`: the scale, its emoji and labels (`grade.py`): the console never redeclares it.
- `GET /console/bench/sessions/{id}/score`: code's verdict on each question's latest answer with its checks,
  beside the PO's grade, the totals and per layer, the grades' figures, and the target's own (`score.py`).
  Computed on read, no model call.
- `GET /console/bench/sessions/{id}/export?format=md|json`: the report (`report.py`), as a download.
"""

from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, Response

from app.bench.grade import GRADES, Grade
from app.bench.model import AnswerView, Grading, Notes, NoteView, clean
from app.bench.report import as_markdown, build
from app.bench.routes.deps import Runner, SetsDir, Store, Target, question_or_404, session_or_404, set_or_404
from app.bench.routes.reading import Reader
from app.bench.score import SessionScore

router = APIRouter(prefix="/console/bench", tags=["console"])


@router.put("/sessions/{session_id}/questions/{question_id}")
async def save_notes(
    session_id: int, question_id: str, body: Notes, store: Store, directory: SetsDir
) -> NoteView:
    session = await session_or_404(store, session_id)
    question = question_or_404(set_or_404(directory, session.set_id), question_id)
    notes = Notes(text=clean(body.text), expected=clean(body.expected), observation=clean(body.observation))
    return await store.save_notes(session_id, question_id, question.text, notes)


@router.put("/sessions/{session_id}/answers/{answer_id}")
async def grade(session_id: int, answer_id: int, body: Grading, store: Store) -> AnswerView:
    graded = await store.grade(session_id, answer_id, Grading(grade=body.grade, comment=clean(body.comment)))
    if graded is None:
        raise HTTPException(status_code=404, detail=f"no answer {answer_id} in session {session_id}")
    return graded


@router.get("/grades")
def grades() -> list[Grade]:
    return list(GRADES)


@router.get("/sessions/{session_id}/score")
async def score(
    session_id: int, store: Store, runner: Runner, target: Target, directory: SetsDir
) -> SessionScore:
    session = await session_or_404(store, session_id)
    return await Reader(store, target, directory, runner).score(session)


@router.get("/sessions/{session_id}/export")
async def export(
    session_id: int,
    store: Store,
    runner: Runner,
    target: Target,
    directory: SetsDir,
    format: Annotated[Literal["md", "json"], Query()] = "md",
) -> Response:
    session = await session_or_404(store, session_id)
    qs = set_or_404(directory, session.set_id)
    answers = await Reader(store, target, directory, runner).answers(session_id)
    runs, prompts = await store.calls(a.run_id for a in answers if a.run_id is not None)
    report = build(qs, session, await store.notes(session_id), answers, runs, prompts, datetime.now(UTC))
    name = f"bench-{session.name}.{format}"
    headers = {"Content-Disposition": f'attachment; filename="{name}"'}
    if format == "json":
        return Response(
            content=report.model_dump_json(indent=2), media_type="application/json", headers=headers
        )
    return Response(content=as_markdown(report), media_type="text/markdown; charset=utf-8", headers=headers)
