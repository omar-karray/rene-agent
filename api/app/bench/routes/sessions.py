"""Sessions (ADR-120): one model asked a question set, created and launched in one call.

- `GET /console/bench/models`: what a session may run on (the target's `models`), each with why it cannot
  answer now.
- `GET /console/bench/sessions?set_id=&provider=&model=&text=`: the sessions the filters keep, the latest
  worked on first, each with its state (running, done, stopped) and code's score (totals, the PO's grades).
- `POST /console/bench/sessions {set_id, provider, model?, mode, questions? | limit?, writes, repeat, name?,
  description?, launch?}` → 201: `repeat` sessions on the set (one per pass: `name`, `name-2`…), each asking
  the chosen questions on the model (none given: the provider's default). `launch: false` makes the session
  and asks nothing: the PO asks its questions one by one from the workbench (with `questions`, `limit` or
  `writes`: 422). Every check runs before the first session is
  written, so a refused creation leaves nothing behind: the set (404), the model (422 unknown, 409 cannot
  answer), the questions (422 for an id not in the set), the writes opt-in (409), the name (422 empty, too
  long, taken). A thread set's sessions replay its turns in order: conversation mode only (422).
- `GET /console/bench/sessions/{id}`: the session with the set's questions merged: the PO's notes, the latest
  answer, the attempts, whether one is queued or running now; the current conversation; the recording's
  source (a recorded session). Rows a stopped API left `running` are written `failed` first.
- `PATCH /console/bench/sessions/{id} {name?, description?}`: a rename (normalised, 422 when refused or
  taken), a description (blank clears it).
- `DELETE /console/bench/sessions/{id}` → 204: the session, its notes and its answers (never a run); 409
  while one of its questions is queued or running.
"""

from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field

from app.bench.grade import GradeStats
from app.bench.model import (
    DESCRIPTION_CHARS,
    AnswerView,
    NewSession,
    NoteView,
    Pending,
    SessionState,
    SessionView,
    by_question,
    clean,
    session_state,
    text_to_send,
)
from app.bench.naming import NAME_CHARS, NameRefused, new_name, normalised, passes
from app.bench.routes.asking import (
    MAX_REPEAT,
    check_model,
    current_conversation,
    jobs_of,
    launched,
)
from app.bench.routes.deps import (
    Runner,
    SetsDir,
    Store,
    Target,
    session_or_404,
    set_or_404,
    settled,
)
from app.bench.routes.reading import Reader
from app.bench.runner import Ports
from app.bench.score import Tally
from app.bench.sets import Expected, QuestionSet, SetQuestion, ThreadSource
from app.bench.store import NameTaken, SessionFilter
from app.bench.target import ModelOption
from app.db.models import BenchMode

router = APIRouter(prefix="/console/bench", tags=["console"])


@router.get("/models")
def models(target: Target) -> list[ModelOption]:
    return target.models()


# ── The list ────────────────────────────────────────────────────────────────────────────────────────


class SessionRow(SessionView):
    state: SessionState
    totals: Tally  # code's verdicts on each question's latest answer
    grades: GradeStats  # the PO's
    questions: int  # the set's


@router.get("/sessions")
async def list_sessions(
    store: Store,
    runner: Runner,
    target: Target,
    directory: SetsDir,
    set_id: Annotated[str | None, Query(max_length=40)] = None,
    provider: Annotated[str | None, Query(max_length=20)] = None,
    model: Annotated[str | None, Query(max_length=100)] = None,
    text: Annotated[str | None, Query(max_length=200)] = None,
) -> list[SessionRow]:
    found = await store.sessions(SessionFilter(set_id=set_id, provider=provider, model=model, text=text))
    reader = Reader(store, target, directory, runner)
    rows = []
    for session in found:
        if not (directory / f"{session.set_id}.yaml").is_file():
            continue  # its set file was deleted: the session cannot be read (nor scored) any more
        score = await reader.score(session)
        answers = await reader.answers(session.id)
        rows.append(
            SessionRow(
                **session.model_dump(),
                state=session_state(list(runner.pending(session.id).values()), answers),
                totals=score.totals,
                grades=score.grades,
                questions=len(reader.set_of(session.set_id).questions),
            )
        )
    return rows


# ── Creating and launching ──────────────────────────────────────────────────────────────────────────


class NewSessions(BaseModel):
    """A launch (`repeat` sessions on the set, one model). `questions`: those ids in the set's order; else the
    set's first `limit`; else all. `writes`: the questions that write are asked too (the target may write)."""

    model_config = ConfigDict(extra="forbid")

    set_id: str = Field(max_length=40)
    provider: str = Field(max_length=20)
    model: str | None = Field(default=None, min_length=1, max_length=100)
    mode: BenchMode = BenchMode.ALONE
    questions: list[str] | None = Field(default=None, min_length=1)
    limit: int | None = Field(default=None, ge=1)
    writes: bool = False
    repeat: int = Field(default=1, ge=1, le=MAX_REPEAT)
    name: str | None = Field(default=None, max_length=NAME_CHARS * 2)  # normalised, then held to NAME_CHARS
    description: str | None = Field(default=None, max_length=DESCRIPTION_CHARS)
    launch: bool = True  # False: the sessions are made, nothing is asked yet


class Launched(BaseModel):
    sessions: list[SessionView]  # one per pass, in the order they run
    queued: int
    skipped: list[str]  # questions that write, left out without the opt-in


def default_model(target: Target, provider: str) -> str:
    option = next((m for m in target.models() if m.provider == provider and m.default), None)
    if option is None:
        raise HTTPException(status_code=422, detail=f"{provider} is not a provider this bench offers")
    return option.model


def chosen_questions(qs: QuestionSet, ids: Sequence[str] | None) -> list[SetQuestion]:
    """The ids given, in the set's order (422 for one not in it); none given: the whole set."""
    if ids is None:
        return list(qs.questions)
    unknown = [i for i in ids if qs.question(i) is None]
    if unknown:
        raise HTTPException(status_code=422, detail=f"not in {qs.set}: {', '.join(unknown)}")
    wanted = set(ids)
    return [q for q in qs.questions if q.id in wanted]


async def names_for(store: Store, model: str, typed: str | None, repeat: int) -> list[str]:
    """The passes' names: the PO's (normalised), else the model's slug and four hex digits; each free."""
    taken = {s.name for s in await store.sessions(SessionFilter())}
    try:
        if typed is not None and clean(typed) is not None:
            names = passes(normalised(typed), repeat)
        else:
            names = passes(new_name(model, lambda n: any(p in taken for p in passes(n, repeat))), repeat)
    except NameRefused as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    if used := [n for n in names if n in taken]:
        raise HTTPException(status_code=422, detail=f"the name {used[0]!r} is taken by another session")
    return names


@router.post("/sessions", status_code=201)
async def create_sessions(
    body: NewSessions, store: Store, runner: Runner, target: Target, directory: SetsDir
) -> Launched:
    qs = set_or_404(directory, body.set_id)
    if qs.from_thread is not None and body.mode != BenchMode.CONVERSATION:
        raise HTTPException(
            status_code=422,
            detail="a recorded conversation is replayed in conversation mode, its turns in order",
        )
    model = body.model or default_model(target, body.provider)
    check_model(target, body.provider, model)
    if not body.launch and (body.questions is not None or body.limit is not None or body.writes):
        raise HTTPException(
            status_code=422,
            detail="a session made without a launch asks nothing: no questions, limit or writes",
        )
    asked: list[SetQuestion] = []
    skipped: list[str] = []
    if body.launch:
        asked, skipped = launched(chosen_questions(qs, body.questions), body.limit, body.writes, target)
    names = await names_for(store, model, body.name, body.repeat)
    description = clean(body.description)
    sessions, queued = [], 0
    for name in names:
        new = NewSession(
            set_id=qs.set,
            name=name,
            description=description,
            provider=body.provider,
            model=model,
            mode=body.mode,
        )
        try:
            session = await store.create_session(new)
        except NameTaken as e:  # taken between the check and the write: the sessions before it stay
            raise HTTPException(status_code=422, detail=str(e)) from e
        conversation = (
            runner.conversation(session.id, None) if session.mode == BenchMode.CONVERSATION else None
        )
        if asked:
            queued += runner.enqueue(await jobs_of(store, session, asked, conversation), Ports(store, target))
        sessions.append(session)
    return Launched(sessions=sessions, queued=queued, skipped=skipped)


# ── One session ─────────────────────────────────────────────────────────────────────────────────────


class Latest(BaseModel):
    """A question's latest answer, as its row in the session's list shows it."""

    answer_id: int
    status: str
    grade: int | None
    seconds: float | None


class QuestionView(BaseModel):
    id: str
    layer: str
    angle: str
    set_text: str  # as the set wrote it
    text: str  # what a launch sends: the PO's edit, else the set's
    edited: bool
    expected: Expected  # code's figures and cites, from the set
    tools: list[str]  # the tools a good answer calls (planned ones included)
    refs: list[str]
    safety: str | None
    skill: str | None
    targets: list[str]  # the objects it is about, as typed keys
    writes: bool
    conversation: bool  # a follow-up: only makes sense right after `follows`, in a conversation
    follows: str | None
    fresh: bool
    po_expected: str | None
    observation: str | None
    attempts: int
    latest: Latest | None
    pending: Pending | None


class Progress(BaseModel):
    queued: int
    running: int


class SessionDetail(BaseModel):
    session: SessionView
    state: SessionState
    set_title: str | None
    questions: list[QuestionView]
    progress: Progress
    conversation: str | None  # the current conversation's thread (conversation mode); None: a new one
    recording: ThreadSource | None  # a recorded session's source thread


def _latest(rows: list[AnswerView]) -> Latest | None:
    if not rows:
        return None
    a = rows[-1]
    return Latest(answer_id=a.id, status=a.status, grade=a.grade, seconds=a.seconds)


def _view(
    q: SetQuestion, note: NoteView | None, attempts: list[AnswerView], pending: Pending | None
) -> QuestionView:
    return QuestionView(
        id=q.id,
        layer=q.layer,
        angle=q.angle,
        set_text=q.text,
        text=text_to_send(q.text, note),
        edited=note is not None and note.text is not None,
        expected=q.expected,
        tools=[*q.tools, *q.planned],
        refs=q.refs,
        safety=q.safety,
        skill=q.skill,
        targets=q.targets,
        writes=q.writes,
        conversation=q.conversation,
        follows=q.follows,
        fresh=q.fresh,
        po_expected=note.expected if note else None,
        observation=note.observation if note else None,
        attempts=len(attempts),
        latest=_latest(attempts),
        pending=pending,
    )


@router.get("/sessions/{session_id}")
async def get_session(session_id: int, store: Store, runner: Runner, directory: SetsDir) -> SessionDetail:
    session = await session_or_404(store, session_id)
    qs = set_or_404(directory, session.set_id)
    await settled(store, runner, session_id)
    pending = runner.pending(session_id)
    notes = {n.question_id: n for n in await store.notes(session_id)}
    answers = await store.answers(session_id)
    attempts = by_question(answers)
    states = list(pending.values())
    conversation = (
        (await current_conversation(store, runner, session)).thread_id
        if session.mode == BenchMode.CONVERSATION
        else None
    )
    return SessionDetail(
        session=session,
        state=session_state(states, answers),
        set_title=qs.title,
        questions=[
            _view(q, notes.get(q.id), attempts.get(q.id, []), pending.get(q.id)) for q in qs.questions
        ],
        progress=Progress(queued=states.count("queued"), running=states.count("running")),
        conversation=conversation,
        recording=qs.from_thread if session.recorded else None,
    )


class Described(BaseModel):
    """A rename and a description; a field left out is kept, a blank description clears it."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, max_length=NAME_CHARS * 2)
    description: str | None = Field(default=None, max_length=DESCRIPTION_CHARS)


@router.patch("/sessions/{session_id}")
async def describe(session_id: int, body: Described, store: Store) -> SessionView:
    session = await session_or_404(store, session_id)
    try:
        name = normalised(body.name) if body.name is not None else session.name
    except NameRefused as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    description = clean(body.description) if "description" in body.model_fields_set else session.description
    try:
        found = await store.describe(session_id, name, description)
    except NameTaken as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    if found is None:
        raise HTTPException(status_code=404, detail=f"no bench session {session_id}")
    return found


@router.delete("/sessions/{session_id}", status_code=204)
async def delete_session(session_id: int, store: Store, runner: Runner) -> Response:
    if runner.pending(session_id):
        raise HTTPException(
            status_code=409, detail="questions of this session are queued or running: stop first"
        )
    if not await store.delete_session(session_id):
        raise HTTPException(status_code=404, detail=f"no bench session {session_id}")
    runner.forget(session_id)
    return Response(status_code=204)
