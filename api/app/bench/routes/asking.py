"""What a launch, an ask and a relaunch share: the checks that run before anything is written or queued, and
the jobs a session's questions make.

- **The model.** A session runs on the model fixed at its creation; a model the target does not offer is
  refused (422), one that cannot answer now (a key missing, not allowed) too (409), with why.
- **A question that writes** (a draft, a proposal; TC.32) is asked only while the target may write: with the
  launch's opt-in (`writes`), or by hand (`ask`); otherwise a launch skips it and says so, and a launch of
  nothing else is refused (409) with why.
- **A recorded session** (a thread set's recording, TC.31) is never asked: 409.
- **In conversation** (TC.17), a question goes to the session's current conversation, but a `fresh` one
  opens its own (lane E4, ADR-079), and one that `follows` a question of the same launch continues the
  conversation that one ran in, so a scenario's steps stay in the thread its first step opened (ADR-100).
"""

from collections.abc import Mapping, Sequence

from fastapi import HTTPException

from app.bench.model import SessionView, text_to_send, threads_of
from app.bench.runner import BenchRunner, Conversation, Job
from app.bench.sets import QuestionSet, SetQuestion
from app.bench.store import BenchStore
from app.bench.target import AskInput, BenchTarget

MAX_REPEAT = 10  # passes of one launch: a session each


def writes_off(target: BenchTarget) -> str:
    """Why a question that writes cannot be asked now, with how the target's writes are turned on."""
    return (
        f"{target.name} cannot write now (writes need {target.writes_switch}): a question that writes waits"
    )


def opt_in(target: BenchTarget) -> str:
    """Why a question that writes was skipped: it needs the launch's opt-in, the target's writes on."""
    return f"it writes (a draft, a proposal): opt in to writes, with {target.writes_switch}"


def check_model(target: BenchTarget, provider: str, model: str) -> None:
    """The session's model is one the target offers and can answer on now."""
    option = next((m for m in target.models() if m.provider == provider and m.model == model), None)
    if option is None:
        raise HTTPException(status_code=422, detail=f"{provider}:{model} is not a model this bench offers")
    if option.refused is not None:
        raise HTTPException(status_code=409, detail=f"{provider}:{model} cannot answer: {option.refused}")


def check_askable(session: SessionView) -> None:
    if session.recorded:
        raise HTTPException(
            status_code=409,
            detail="a recorded session holds a real conversation's answers: never asked again",
        )


def launched(
    questions: Sequence[SetQuestion], limit: int | None, writes: bool, target: BenchTarget
) -> tuple[list[SetQuestion], list[str]]:
    """The questions a launch asks, and those it skips: the first `limit`, then the ones that write only
    with the opt-in while the target may write (409 when opted in and it may not, or when nothing else is
    left)."""
    chosen = list(questions[:limit] if limit else questions)
    writing = [q.id for q in chosen if q.writes]
    if writes and writing and not target.writes:
        raise HTTPException(status_code=409, detail=writes_off(target))
    if writes:
        return chosen, []
    kept = [q for q in chosen if not q.writes]
    if not kept:
        raise HTTPException(status_code=409, detail=f"every question asked here writes: {opt_in(target)}")
    return kept, writing


def _placed(
    q: SetQuestion, current: Conversation | None, opened: Mapping[str, Conversation]
) -> Conversation | None:
    """Where a question goes in a conversation run (see the module's docstring)."""
    if q.fresh:
        return Conversation()
    if q.follows is not None and q.follows in opened:
        return opened[q.follows]
    return current


async def current_conversation(store: BenchStore, runner: BenchRunner, session: SessionView) -> Conversation:
    """The session's conversation now: the one this process holds, else the one its latest answers were asked
    in."""
    threads = threads_of(await store.answers(session.id), session.mode)
    return runner.conversation(session.id, threads[-1] if threads else None)


async def jobs_of(
    store: BenchStore,
    session: SessionView,
    questions: Sequence[SetQuestion],
    conversation: Conversation | None,
    notes_of: int | None = None,
) -> list[Job]:
    """The jobs of these questions, in their order; in conversation (`conversation` given), each placed in
    it, or in the one it opens or follows. `notes_of`: the session whose edited texts are sent (a relaunch
    into a new session reads the old one's)."""
    notes = {n.question_id: n for n in await store.notes(notes_of or session.id)}
    writes = any(q.writes for q in questions)  # the whole launch waits in the writes lane (ADR-100)
    opened: dict[str, Conversation] = {}
    jobs = []
    for q in questions:
        placed = _placed(q, conversation, opened) if conversation is not None else None
        if placed is not None:
            opened[q.id] = placed
        ask = AskInput(
            question=q,
            text=text_to_send(q.text, notes.get(q.id)),
            provider=session.provider,
            model=session.model,
        )
        jobs.append(Job(session.id, session.set_id, ask, placed, writes))
    return jobs


def in_order(qs: QuestionSet, ids: set[str]) -> list[SetQuestion]:
    return [q for q in qs.questions if q.id in ids]
