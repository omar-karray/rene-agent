"""Asking a session's questions, on the session's model (ADR-120). The turns run in this API process
(`runner.py`): a closed tab never stops a launch.

- `POST /console/bench/sessions/{id}/ask {question_id}` → 202: one question asked again (a new attempt):
  alone in a fresh thread, or the next turn of the session's conversation. The body names no model (an extra
  field is refused, 422): the session's is the one. 409 while that question is queued or running, for a
  recorded session, or a question that writes while the target may not.
- `POST /console/bench/sessions/{id}/ask-all {limit?, writes?}` → 202: the set's questions in order (a
  question already queued or running is skipped); in conversation, in a new conversation of the session (a
  pass of the set is one scenario run; 409 while one of its conversations still runs).
- `GET /console/bench/sessions/{id}/selection?only=&layer=`: the « Select » menu's presets with the
  questions each holds now, and `only` resolved (TC.34 part 1, `selection.py`); 422 with why for a selection
  that names nothing.
- `POST /console/bench/sessions/{id}/relaunch {only, layer?, replay?, new_session?, name?, description?,
  writes?}` → 202: that selection asked again, in this session or a new one on the same set and model
  (`name`, `description`), as a launch asks it or, `replay` (conversation sessions only), each question with
  the ones it follows in a new conversation. Questions queued or running, or that write without the opt-in,
  are skipped with why; 409 when nothing is left to ask. Every check runs first: a refused relaunch writes
  nothing.
- `POST /console/bench/sessions/{id}/stop`: drops the session's queued questions and stops its running turn.
"""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from app.bench.model import DESCRIPTION_CHARS, NewSession, SessionView, clean
from app.bench.naming import NAME_CHARS
from app.bench.routes.asking import (
    check_askable,
    check_model,
    current_conversation,
    in_order,
    jobs_of,
    launched,
    opt_in,
    writes_off,
)
from app.bench.routes.deps import Runner, SetsDir, Store, Target, question_or_404, session_or_404, set_or_404
from app.bench.routes.reading import Reader
from app.bench.routes.sessions import names_for
from app.bench.runner import Ports
from app.bench.selection import (
    PRESET_LABELS,
    PRESETS,
    Preset,
    QuestionState,
    Resolved,
    SelectionError,
    Skip,
    resolve,
    states_of,
    with_follows,
)
from app.bench.sets import QuestionSet
from app.bench.store import NameTaken
from app.db.models import BenchMode

router = APIRouter(prefix="/console/bench", tags=["console"])


class Queued(BaseModel):
    queued: int
    skipped: list[str] = Field(default_factory=list)  # questions that write, left out without the opt-in


class AskOne(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_id: str = Field(max_length=40)


class AskAll(BaseModel):
    model_config = ConfigDict(extra="forbid")

    limit: int | None = Field(default=None, ge=1)  # the set's first questions only (TC.32)
    writes: bool = False  # the opt-in: the questions that write are asked too


@router.post("/sessions/{session_id}/ask", status_code=202)
async def ask_one(
    session_id: int, body: AskOne, store: Store, runner: Runner, target: Target, directory: SetsDir
) -> Queued:
    session = await session_or_404(store, session_id)
    check_askable(session)
    question = question_or_404(set_or_404(directory, session.set_id), body.question_id)
    if question.writes and not target.writes:
        raise HTTPException(status_code=409, detail=f"{question.id} writes: {writes_off(target)}")
    check_model(target, session.provider, session.model)
    if (state := runner.state((session_id, question.id))) is not None:
        raise HTTPException(status_code=409, detail=f"{question.id} is already {state}")
    conversation = (
        await current_conversation(store, runner, session) if session.mode == BenchMode.CONVERSATION else None
    )
    jobs = await jobs_of(store, session, [question], conversation)
    return Queued(queued=runner.enqueue(jobs, Ports(store, target)))


def _new_conversation(runner: Runner, session: SessionView) -> None:
    if session.mode == BenchMode.CONVERSATION and not runner.new_conversation(session.id):
        raise HTTPException(
            status_code=409, detail="a conversation of this session has turns queued or running: stop first"
        )


@router.post("/sessions/{session_id}/ask-all", status_code=202)
async def ask_all(
    session_id: int, body: AskAll, store: Store, runner: Runner, target: Target, directory: SetsDir
) -> Queued:
    session = await session_or_404(store, session_id)
    check_askable(session)
    qs = set_or_404(directory, session.set_id)
    asked, skipped = launched(qs.questions, body.limit, body.writes, target)
    check_model(target, session.provider, session.model)
    _new_conversation(runner, session)
    conversation = runner.conversation(session.id, None) if session.mode == BenchMode.CONVERSATION else None
    jobs = await jobs_of(store, session, asked, conversation)
    return Queued(queued=runner.enqueue(jobs, Ports(store, target)), skipped=skipped)


# ── A selection (TC.34) ─────────────────────────────────────────────────────────────────────────────


async def _states(
    store: Store, runner: Runner, target: Target, directory: SetsDir, session: SessionView
) -> tuple[QuestionSet, dict[str, QuestionState]]:
    """Each question of the session now: code's verdict on its latest answer, and whether it waits or runs."""
    reader = Reader(store, target, directory, runner)
    qs = reader.set_of(session.set_id)
    scored = await reader.score(session)
    return qs, states_of(scored.answers, runner.pending(session.id))


def _resolved(only: str, qs: QuestionSet, states: dict[str, QuestionState], layer: str | None) -> Resolved:
    try:
        return resolve(only, qs.questions, states, layer)
    except SelectionError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e


class PresetView(BaseModel):
    """A preset of the « Select » menu: the questions a relaunch would ask now, and how many it holds that
    are queued or running (skipped)."""

    name: Preset
    label: str
    questions: list[str]
    pending: int


class SelectionView(BaseModel):
    presets: list[PresetView]
    layers: list[str]  # the set's, in the order they first appear
    resolved: Resolved | None = None  # `only`'s, when given


@router.get("/sessions/{session_id}/selection")
async def selection(
    session_id: int,
    store: Store,
    runner: Runner,
    target: Target,
    directory: SetsDir,
    only: Annotated[str | None, Query(max_length=2000)] = None,
    layer: Annotated[str | None, Query(max_length=40)] = None,
) -> SelectionView:
    session = await session_or_404(store, session_id)
    qs, states = await _states(store, runner, target, directory, session)
    presets = []
    for name in PRESETS:
        found = _resolved(name, qs, states, layer)
        presets.append(
            PresetView(
                name=name, label=PRESET_LABELS[name], questions=found.questions, pending=len(found.skipped)
            )
        )
    return SelectionView(
        presets=presets,
        layers=list(dict.fromkeys(q.layer for q in qs.questions)),
        resolved=_resolved(only, qs, states, layer) if only is not None else None,
    )


class Relaunch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    only: str = Field(default="all", max_length=2000)
    layer: str | None = Field(default=None, max_length=40)
    replay: bool = False
    new_session: bool = False
    name: str | None = Field(default=None, max_length=NAME_CHARS * 2)
    description: str | None = Field(default=None, max_length=DESCRIPTION_CHARS)
    writes: bool = False


class Relaunched(BaseModel):
    session: SessionView  # where the turns run: this session, or the new one
    queued: int
    questions: list[str]  # the selection asked
    followed: list[str]  # a replay's: the questions they follow, asked before them
    skipped: list[Skip]  # selected but not asked, with why


def _writable(
    chosen: list[str], qs: QuestionSet, writes: bool, target: Target
) -> tuple[list[str], list[Skip]]:
    """The questions a relaunch can ask, and those that write without the opt-in, with why (409 when opted
    in while the target may not write)."""
    writing = {q.id for q in qs.questions if q.writes}
    if writes and not target.writes and writing & set(chosen):
        raise HTTPException(status_code=409, detail=writes_off(target))
    if writes:
        return chosen, []
    return [q for q in chosen if q not in writing], [
        Skip(question=q, why=opt_in(target)) for q in chosen if q in writing
    ]


def _nothing(skipped: list[Skip]) -> HTTPException:
    said = "; ".join(f"{s.question} {s.why}" for s in skipped[:5])
    more = f" (and {len(skipped) - 5} more)" if len(skipped) > 5 else ""
    return HTTPException(status_code=409, detail=f"nothing to ask{': ' + said + more if said else ''}")


@router.post("/sessions/{session_id}/relaunch", status_code=202)
async def relaunch(
    session_id: int, body: Relaunch, store: Store, runner: Runner, target: Target, directory: SetsDir
) -> Relaunched:
    session = await session_or_404(store, session_id)
    if not body.new_session:
        check_askable(session)
    if body.replay and session.mode != BenchMode.CONVERSATION:
        raise HTTPException(
            status_code=422, detail="a replay asks in a new conversation: a conversation session"
        )
    qs, states = await _states(store, runner, target, directory, session)
    resolved = _resolved(body.only, qs, states, body.layer)
    chosen, refused = _writable(resolved.questions, qs, body.writes, target)
    skipped = resolved.skipped + refused
    if not chosen:
        raise _nothing(skipped)
    followed = with_follows(chosen, qs.questions) if body.replay else []
    check_model(target, session.provider, session.model)
    if body.new_session:
        name = (await names_for(store, session.model, body.name, 1))[0]
        new = NewSession(
            set_id=qs.set,
            name=name,
            description=clean(body.description),
            provider=session.provider,
            model=session.model,
            mode=session.mode,
        )
        try:
            into = await store.create_session(new)
        except NameTaken as e:
            raise HTTPException(status_code=422, detail=str(e)) from e
    else:
        into = session
        if body.replay:
            _new_conversation(runner, session)
    conversation = None
    if into.mode == BenchMode.CONVERSATION:
        fresh = body.replay or body.new_session
        conversation = (
            runner.conversation(into.id, None) if fresh else await current_conversation(store, runner, into)
        )
    questions = in_order(qs, {*chosen, *followed})
    jobs = await jobs_of(store, into, questions, conversation, notes_of=session.id)
    return Relaunched(
        session=await session_or_404(store, into.id),
        queued=runner.enqueue(jobs, Ports(store, target)),
        questions=chosen,
        followed=followed,
        skipped=skipped,
    )


class Stopped(BaseModel):
    stopped: int


@router.post("/sessions/{session_id}/stop")
async def stop(session_id: int, store: Store, runner: Runner) -> Stopped:
    await session_or_404(store, session_id)
    return Stopped(stopped=runner.stop(session_id))
