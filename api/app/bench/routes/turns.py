"""The chat view's data: a session's turns as they ran, one turn followed, and what runs now (ADR-120).

- `GET /console/bench/sessions/{id}/turns`: every answer in the order it was asked (each attempt its own
  turn), with its thread and place there, status, refs, seconds, tokens, tool count, the PO's grade and
  comment, what it ran with beyond the model, and code's verdict on it. Rows a stopped API left `running` are
  written `failed` first. The page polls it while the session runs.
- `GET /console/bench/answers/{id}/trace`: one turn followed: the answer, code's checks on it, the target's
  own trace (René: tool calls with args and results, refused attempts, the intent read first; drawn by its
  renderer), and the run's model calls with the instructions they sent.
- `GET /console/bench/activity`: every session with turns queued or running in this process (`runner`, in
  memory: cheap to poll); empty when the bench is idle.
"""

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.bench.model import AnswerView, SessionActivity, SessionView
from app.bench.routes.deps import Runner, SetsDir, Store, Target, session_or_404
from app.bench.routes.reading import Reader
from app.bench.score import AnswerScore, score_answer
from app.bench.store import RunCalls

router = APIRouter(prefix="/console/bench", tags=["console"])


class TurnView(AnswerView):
    """An answer as the chat view draws it: its row, and code's verdict on it."""

    score: AnswerScore | None  # None: its question left the set


class Turns(BaseModel):
    session: SessionView
    turns: list[TurnView]


@router.get("/sessions/{session_id}/turns")
async def turns(session_id: int, store: Store, runner: Runner, target: Target, directory: SetsDir) -> Turns:
    session = await session_or_404(store, session_id)
    reader = Reader(store, target, directory, runner)
    qs = reader.set_of(session.set_id)
    checker = await reader.checker(qs)
    out = []
    for a in await reader.answers(session_id):
        q = qs.question(a.question_id)
        score = score_answer(q, a, checker) if q is not None else None
        out.append(TurnView(**a.model_dump(exclude={"tool_count"}), score=score))
    return Turns(session=session, turns=out)


class Followed(BaseModel):
    answer: AnswerView
    score: AnswerScore | None
    trace: dict[str, Any] | None  # the target's own shape, drawn by its renderer
    run: RunCalls | None  # None: no run (never started), or gone
    prompts: dict[str, str]  # the instructions texts the calls sent, by sha


@router.get("/answers/{answer_id}/trace")
async def trace(answer_id: int, store: Store, runner: Runner, target: Target, directory: SetsDir) -> Followed:
    found = await store.answer(answer_id)
    if found is None:
        raise HTTPException(status_code=404, detail=f"no bench answer {answer_id}")
    session = await session_or_404(store, found.session_id)
    reader = Reader(store, target, directory, runner)
    answer = next((a for a in await reader.answers(session.id) if a.id == answer_id), found)
    qs = reader.set_of(session.set_id)
    q = qs.question(answer.question_id)
    score = score_answer(q, answer, await reader.checker(qs)) if q is not None else None
    runs, prompts = await store.calls([answer.run_id] if answer.run_id is not None else [])
    return Followed(
        answer=answer,
        score=score,
        trace=await target.trace(answer),
        run=runs.get(answer.run_id) if answer.run_id is not None else None,
        prompts=prompts,
    )


@router.get("/activity")
def activity(runner: Runner) -> list[SessionActivity]:
    return runner.activity()
