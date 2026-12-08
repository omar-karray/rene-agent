"""Developer console, the question workbench (TC.15): `/console/bench/*`.

- `POST /console/bench/sessions {set_id, label?}` → 201: a new session over a question set.
- `GET /console/bench/sessions?set_id=`: the set's sessions, the latest worked on first.
- `GET /console/bench/sessions/{id}`: the set's questions merged with the session: the PO's notes and, per
  chat, the latest answer, the number of attempts and whether one is queued or running now; and per chat its
  current conversation (TC.17). Rows a stopped API left `running` are written `failed` first.
- `DELETE /console/bench/sessions/{id}` → 204: the session, its notes and its answers (never a run). 409 while
  one of its questions is queued or running.
- `PUT /console/bench/sessions/{id}/questions/{question} {text, expected, observation}`: the PO's notes.
- `PUT /console/bench/sessions/{id}/answers/{answer} {verdict, comment}`: the PO's judgement of an answer.
- `POST /console/bench/sessions/{id}/ask {question_id, slot, model, mode?}` → 202: asks one question in one
  chat (a relaunch is a new attempt): `alone` (the default) in a fresh thread, `conversation` as the next turn
  of the chat's current conversation. 409 while that question is queued or running in that chat, when the
  model cannot answer, or when the chat's conversation still has turns waiting on another provider.
- `POST /console/bench/sessions/{id}/ask-all {chats: {a?, b?}, mode?}` → 202: every question of the set, in
  order, in each chat given (the chats switched on); a question already queued or running in a chat is skipped
  there. In `conversation`, each chat asks them in its current conversation, one turn after the other, but a
  `fresh` question, asked alone in a fresh thread. A question with a page is sent with it and its selection.
- `POST /console/bench/sessions/{id}/conversations` → 201: starts a new conversation in each chat (the earlier
  ones keep their answers); 409 while a turn of one of the session's conversations is queued or running.
- `POST /console/bench/sessions/{id}/stop`: drops the session's queued questions and stops its running turns.
- `GET /console/bench/sessions/{id}/export?format=md|json`: the report (`report.py`), as a download.
- `GET /console/bench/sessions/{id}/score`: code's verdict on each question's latest answer per chat, with the
  reasons, and the totals per chat and per layer (`score.py`, TC.19, ADR-074); computed on read, no model
  call.
- `GET /console/bench/compare?before=<id>&after=<id>`: two sessions, question by question, gains and drops
  marked (`score.compare`): of one set, or of two versions of one lead source (TC.32), its questions then
  matched by their source id (`angle`); 422 for sessions on unrelated sets.
- `POST /console/bench/launch {set_id, chats, mode?, limit?, repeat?, writes?, label?}` → 201: the bench's
  launch with control (TC.32): `repeat` new sessions on the set (one per pass, each scored on its own, two
  compared), each asking the set's first `limit` questions in each chat given. What `make eval-assistant`
  calls (`cli.py`), so a run from the terminal is a session here.
- `GET /console/bench/history?set_id=`: the sessions of the set and of every other version of its source,
  newest first, each with its set, version, models, prompt versions (rule 6) and code's totals per chat.
- `POST /console/bench/thread-sets {thread_id}` → 201: one of René's threads as a question set (TC.31,
  ADR-093, `recording.py`): the PO's messages in order, René's recorded answers, provider `thread`; no model
  call. 404 for an unknown thread, 409 while a turn of it runs, 422 for a thread with no message of the PO or
  an id that is not a thread's.

**A session on a thread set** (TC.31) opens with René A's answers already written: the recording, a turn
each of the source thread, never asked again (`ask` and `ask-all` refuse René A, 409); René B replays the
questions in one conversation (`alone` is refused, 422), and « New conversation » starts one for René B
only.

**A question that writes** (`writes`: a draft, a proposal; TC.32) is asked only while `ASSISTANT_WRITES` is
on: one by hand (`ask`), or every one with the launch's opt-in (`writes: true`); otherwise « launch all »
skips them and says how many (`skipped`), and a set of nothing else is refused (409) with why.

The turns run in this API process (`runner.py`): a closed tab never stops a « launch all ».
"""

from collections.abc import Iterable
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field

from app.assistant.dependencies import Ctx, Threads
from app.assistant.graph.state import PageContext
from app.assistant.hub import Hub
from app.assistant.refs import RefError, parse_ref
from app.bench.golden import GOLDEN, read_rules
from app.bench.model import (
    INTERRUPTED,
    SLOTS,
    AnswerView,
    ConversationView,
    Judgement,
    ModelChoice,
    Notes,
    NoteView,
    Pending,
    SessionView,
    SlotView,
    by_slot,
    clean,
    conversation_view,
    slot_view,
    text_to_send,
    threads_of,
)
from app.bench.recording import (
    RECORDED_SLOT,
    ThreadReader,
    is_recording,
    kept_answers,
    refusal,
    thread_set,
    valid_thread_id,
)
from app.bench.report import as_markdown, build
from app.bench.resolve import Lineages, lineages
from app.bench.runner import BenchRunner, Conversation, Job, Ports, Turns, lane_of
from app.bench.score import UNRECORDED_TOOLSET, Comparison, SessionScore, Tally, compare, score_session
from app.bench.store import BenchStore, FlaggedTexts, SqlBenchStore, SqlFlaggedTexts
from app.bench.turns import LiveThreads, LiveTurns, RunReader, SqlRunReader
from app.core.llm import LLMRouter
from app.core.settings import Settings, get_settings
from app.db.models import BenchMode, BenchSlot
from app.db.session import get_sessionmaker
from app.llm_routes import get_llm_router
from app.questiongen.graph import state_read
from app.questiongen.routes import FactsReader, get_facts_reader, get_sets_dir
from app.questiongen.store import (
    Expected,
    QuestionSet,
    SetQuestion,
    SetSummary,
    ThreadSource,
    list_sets,
    new_set_id,
    read_set,
    summary,
    write_set,
)

router = APIRouter(prefix="/console/bench", tags=["console"])

LABEL_CHARS = 200
MAX_REPEAT = 10  # passes of one launch: each a session
WRITES_OFF = "ASSISTANT_WRITES is off: René cannot write, so a question that writes cannot be asked"


# ── Dependencies (the tests override them) ──────────────────────────────────────────────────────────


@lru_cache
def get_bench_runner() -> BenchRunner:
    return BenchRunner()


def get_bench_store() -> BenchStore:
    return SqlBenchStore(get_sessionmaker())


def get_run_reader() -> RunReader:
    return SqlRunReader(get_sessionmaker())


def get_golden_dir(settings: Annotated[Settings, Depends(get_settings)]) -> Path:
    return settings.repo_dir / GOLDEN


def get_flagged_texts() -> FlaggedTexts:
    return SqlFlaggedTexts(get_sessionmaker())


def get_bench_turns(
    hub: Hub,
    ctx: Ctx,
    llm: Annotated[LLMRouter, Depends(get_llm_router)],
    threads: Threads,
    runs: Annotated[RunReader, Depends(get_run_reader)],
) -> Turns:
    return LiveTurns(hub=hub, ctx=ctx, llm=llm, threads=threads, runs=runs)


def get_thread_reader(hub: Hub, ctx: Ctx, threads: Threads) -> ThreadReader:
    return LiveThreads(hub=hub, ctx=ctx, threads=threads, sessions=get_sessionmaker())


Store = Annotated[BenchStore, Depends(get_bench_store)]
Runner = Annotated[BenchRunner, Depends(get_bench_runner)]
DirDep = Annotated[Path, Depends(get_sets_dir)]
LLM = Annotated[LLMRouter, Depends(get_llm_router)]
TurnsDep = Annotated[Turns, Depends(get_bench_turns)]
GoldenDep = Annotated[Path, Depends(get_golden_dir)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
FlaggedDep = Annotated[FlaggedTexts, Depends(get_flagged_texts)]
ThreadsDep = Annotated[ThreadReader, Depends(get_thread_reader)]
FactsDep = Annotated[FactsReader, Depends(get_facts_reader)]


# ── Reading a session ───────────────────────────────────────────────────────────────────────────────


def _set(directory: Path, set_id: str) -> QuestionSet:
    try:
        return read_set(directory, set_id)
    except (ValueError, FileNotFoundError) as e:
        raise HTTPException(status_code=404, detail=f"no question set {set_id!r}") from e


async def _session(store: BenchStore, session_id: int) -> SessionView:
    if (found := await store.session(session_id)) is None:
        raise HTTPException(status_code=404, detail=f"no workbench session {session_id}")
    return found


def _question(qs: QuestionSet, question_id: str) -> SetQuestion:
    if (q := qs.question(question_id)) is None:
        raise HTTPException(status_code=404, detail=f"no question {question_id!r} in {qs.set}")
    return q


class QuestionView(BaseModel):
    id: str
    layer: str
    angle: str
    set_text: str  # as the set wrote it
    text: str  # what « Lancer » sends: the PO's edit, else the set's
    edited: bool
    expected: Expected  # code's figures and cites, from the set
    tools: list[str]  # the tools a good answer calls (planned ones included)
    refs: list[str]
    safety: str | None
    # The question's test card (code's, from the set): what it tests, for sorting results by what fails.
    skill: str | None
    six: list[str]  # the six's calls a good answer makes first
    targets: list[str]  # the objects it is about, as typed keys
    conversation: bool  # a follow-up: only makes sense right after `follows`, in a conversation
    follows: str | None
    po_expected: str | None
    observation: str | None
    chats: dict[BenchSlot, SlotView]


class Progress(BaseModel):
    queued: int
    running: int


Conversations = dict[BenchSlot, ConversationView]


class Recording(BaseModel):
    """A session on a thread set (TC.31): the chat that shows the recording, and the thread it was taken
    from."""

    slot: BenchSlot
    source: ThreadSource


class SessionDetail(BaseModel):
    session: SessionView
    questions: list[QuestionView]
    progress: Progress
    conversations: Conversations  # each chat's current one: where a question asked in conversation goes
    recording: Recording | None = None  # a thread set's: René A is its recording, never asked again


def _recording(qs: QuestionSet) -> Recording | None:
    return Recording(slot=RECORDED_SLOT, source=qs.from_thread) if qs.from_thread is not None else None


def _current(
    runner: BenchRunner, session_id: int, threads: dict[BenchSlot, list[str]]
) -> dict[BenchSlot, Conversation]:
    """Each chat's current conversation (`threads`: its conversations' threads, in the order they started:
    the last one is current unless this process started a new one since)."""
    return {
        slot: runner.conversation(session_id, slot, threads[slot][-1] if threads[slot] else None)
        for slot in SLOTS
    }


def _conversation_views(runner: BenchRunner, session_id: int, answers: list[AnswerView]) -> Conversations:
    threads = threads_of(answers)
    current = _current(runner, session_id, threads)
    return {slot: conversation_view(threads[slot], current[slot].thread_id, answers) for slot in SLOTS}


def _view(
    q: SetQuestion,
    note: NoteView | None,
    attempts: dict[tuple[str, BenchSlot], list[AnswerView]],
    pending: dict[tuple[str, BenchSlot], Pending],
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
        six=q.six,
        targets=q.targets,
        conversation=q.conversation,
        follows=q.follows,
        po_expected=note.expected if note else None,
        observation=note.observation if note else None,
        chats={s: slot_view(attempts.get((q.id, s), []), pending.get((q.id, s))) for s in SLOTS},
    )


@router.get("/sessions/{session_id}")
async def get_session(session_id: int, store: Store, runner: Runner, directory: DirDep) -> SessionDetail:
    session = await _session(store, session_id)
    qs = _set(directory, session.set_id)
    pending = runner.pending(session_id)
    await store.settle_orphans(session_id, pending, INTERRUPTED)
    notes = {n.question_id: n for n in await store.notes(session_id)}
    answers = await store.answers(session_id)
    attempts = by_slot(answers)
    states = list(pending.values())
    return SessionDetail(
        session=session,
        questions=[_view(q, notes.get(q.id), attempts, pending) for q in qs.questions],
        progress=Progress(queued=states.count("queued"), running=states.count("running")),
        conversations=_conversation_views(runner, session_id, answers),
        recording=_recording(qs),
    )


@router.get("/sessions")
async def list_sessions(store: Store, set_id: Annotated[str, Query(max_length=40)]) -> list[SessionView]:
    return await store.sessions(set_id)


class NewSession(BaseModel):
    set_id: str = Field(max_length=40)
    label: str | None = Field(default=None, max_length=LABEL_CHARS)


@router.post("/sessions", status_code=201)
async def create_session(body: NewSession, store: Store, directory: DirDep) -> SessionView:
    """A new session; on a thread set, René A's answers are the recording, written at once (TC.31)."""
    qs = _set(directory, body.set_id)  # 404 for a set that does not exist
    label = clean(body.label) or f"Session of {datetime.now(UTC):%Y-%m-%d %H:%M}"
    session = await store.create_session(body.set_id, label)
    if await store.keep_answers(kept_answers(qs, session.id)):
        return await _session(store, session.id)  # its answers and models counted
    return session


@router.delete("/sessions/{session_id}", status_code=204)
async def delete_session(session_id: int, store: Store, runner: Runner) -> Response:
    if runner.pending(session_id):
        raise HTTPException(
            status_code=409, detail="questions of this session are queued or running: stop first"
        )
    if not await store.delete_session(session_id):
        raise HTTPException(status_code=404, detail=f"no workbench session {session_id}")
    runner.forget(session_id)
    return Response(status_code=204)


# ── The PO's notes and verdicts ─────────────────────────────────────────────────────────────────────


@router.put("/sessions/{session_id}/questions/{question_id}")
async def save_notes(
    session_id: int, question_id: str, body: Notes, store: Store, directory: DirDep
) -> NoteView:
    session = await _session(store, session_id)
    question = _question(_set(directory, session.set_id), question_id)
    notes = Notes(text=clean(body.text), expected=clean(body.expected), observation=clean(body.observation))
    return await store.save_notes(session_id, question_id, question.text, notes)


@router.put("/sessions/{session_id}/answers/{answer_id}")
async def judge(session_id: int, answer_id: int, body: Judgement, store: Store) -> AnswerView:
    judged = await store.judge(
        session_id, answer_id, Judgement(verdict=body.verdict, comment=clean(body.comment))
    )
    if judged is None:
        raise HTTPException(status_code=404, detail=f"no answer {answer_id} in session {session_id}")
    return judged


# ── Asking ──────────────────────────────────────────────────────────────────────────────────────────


class AskOne(BaseModel):
    question_id: str
    slot: BenchSlot
    model: ModelChoice
    mode: BenchMode = BenchMode.ALONE


class AskAll(BaseModel):
    chats: dict[BenchSlot, ModelChoice] = Field(min_length=1)  # the chats switched on, each with its model
    mode: BenchMode = BenchMode.ALONE
    limit: int | None = Field(default=None, ge=1)  # the set's first questions only (TC.32)
    writes: bool = False  # the opt-in: the questions that write are asked too (ASSISTANT_WRITES on)


class Queued(BaseModel):
    queued: int
    skipped: list[str] = Field(default_factory=list)  # questions that write, left out without the opt-in


def _asked(
    questions: list[SetQuestion], body: AskAll, writes_on: bool
) -> tuple[list[SetQuestion], list[str]]:
    """The questions a launch asks, and those it skips: the first `limit`, then the ones that write only
    with the opt-in, writes on (409 when opted in with writes off, or when nothing else is left)."""
    chosen = questions[: body.limit] if body.limit else questions
    writing = [q.id for q in chosen if q.writes]
    if body.writes and writing and not writes_on:
        raise HTTPException(status_code=409, detail=WRITES_OFF)
    if body.writes:
        return chosen, []
    kept = [q for q in chosen if not q.writes]
    if not kept:
        raise HTTPException(
            status_code=409,
            detail="every question asked here writes (a draft, a proposal): opt in to writes,"
            " with ASSISTANT_WRITES on",
        )
    return kept, writing


def _context_of(q: SetQuestion) -> PageContext | None:
    """The screen a question is asked from: its page and the object selected on it, resolved on the set's
    state (`SetQuestion.screen`), sent as the app sends them (lane E4, ADR-079); a question with no page is
    asked as from the home screen."""
    return q.screen()


def _conversation_of(q: SetQuestion, current: Conversation | None) -> Conversation | None:
    """Where a question goes in a conversation run: the chat's current conversation, except a `fresh` one,
    asked alone in a fresh thread, as the first turn of a new conversation (lane E4, ADR-079: « et pour
    l'autre ? » asked after four turns on a request had a subject, so it could not test that René asks)."""
    return None if q.fresh else current


def _check_recording(qs: QuestionSet, slots: Iterable[BenchSlot], mode: BenchMode) -> None:
    """On a thread set (TC.31): René A is the recording, never asked again; René B replays it in one
    conversation."""
    if not is_recording(qs):
        return
    if RECORDED_SLOT in slots:
        raise HTTPException(
            status_code=409,
            detail=f"René {RECORDED_SLOT.upper()} is the recorded conversation: never asked again",
        )
    if mode != BenchMode.CONVERSATION:
        raise HTTPException(
            status_code=422,
            detail="a recorded conversation is replayed in conversation mode, its turns in order",
        )


def _check_models(llm: LLMRouter, choices: list[ModelChoice]) -> None:
    for choice in choices:
        if (why := llm.refusal(choice.provider, choice.model)) is not None:
            raise HTTPException(status_code=409, detail=f"{choice.provider} cannot answer: {why}")


async def _conversations(
    store: BenchStore, runner: BenchRunner, session_id: int, chats: dict[BenchSlot, ModelChoice]
) -> dict[BenchSlot, Conversation]:
    """Each chat's current conversation, for questions asked in it. While its turns wait, its next ones wait
    in their lane (`runner._lane_for`): on a model of another provider, they would run beside that provider's
    own lane, two of its turns at once. Refused until they end."""
    current = _current(runner, session_id, threads_of(await store.answers(session_id)))
    for slot, choice in chats.items():
        lane = runner.conversation_lane(current[slot])
        if lane is not None and lane != lane_of(choice):
            raise HTTPException(
                status_code=409,
                detail=f"René {slot.upper()}'s conversation still has turns waiting on {lane}:"
                " let them end, or stop, before changing its model",
            )
    return {slot: current[slot] for slot in chats}


async def _jobs(
    store: BenchStore,
    runner: BenchRunner,
    session_id: int,
    questions: list[SetQuestion],
    chats: dict[BenchSlot, ModelChoice],
    mode: BenchMode,
) -> list[Job]:
    """The jobs in the order they run within a lane: question by question, René A before René B; in
    conversation, each in its chat's current conversation."""
    notes = {n.question_id: n for n in await store.notes(session_id)}
    conversations = (
        await _conversations(store, runner, session_id, chats) if mode == BenchMode.CONVERSATION else {}
    )
    jobs = []
    for q in questions:
        text = text_to_send(q.text, notes.get(q.id))
        for slot in SLOTS:
            if (choice := chats.get(slot)) is not None:
                conversation = _conversation_of(q, conversations.get(slot))
                jobs.append(Job(session_id, q.id, slot, text, _context_of(q), choice, conversation))
    return jobs


@router.post("/sessions/{session_id}/ask", status_code=202)
async def ask_one(
    session_id: int,
    body: AskOne,
    store: Store,
    runner: Runner,
    directory: DirDep,
    llm: LLM,
    turns: TurnsDep,
    settings: SettingsDep,
) -> Queued:
    session = await _session(store, session_id)
    qs = _set(directory, session.set_id)
    question = _question(qs, body.question_id)
    _check_recording(qs, [body.slot], body.mode)
    if question.writes and not settings.assistant_writes:
        raise HTTPException(status_code=409, detail=f"{question.id} writes: {WRITES_OFF}")
    _check_models(llm, [body.model])
    if (state := runner.state((session_id, question.id, body.slot))) is not None:
        raise HTTPException(
            status_code=409, detail=f"{question.id} is already {state} in René {body.slot.upper()}"
        )
    jobs = await _jobs(store, runner, session_id, [question], {body.slot: body.model}, body.mode)
    return Queued(queued=runner.enqueue(jobs, Ports(store, turns)))


@router.post("/sessions/{session_id}/ask-all", status_code=202)
async def ask_all(
    session_id: int,
    body: AskAll,
    store: Store,
    runner: Runner,
    directory: DirDep,
    llm: LLM,
    turns: TurnsDep,
    settings: SettingsDep,
) -> Queued:
    session = await _session(store, session_id)
    qs = _set(directory, session.set_id)
    _check_recording(qs, body.chats, body.mode)
    asked, skipped = _asked(qs.questions, body, settings.assistant_writes)
    _check_models(llm, list(body.chats.values()))
    jobs = await _jobs(store, runner, session_id, asked, body.chats, body.mode)
    return Queued(queued=runner.enqueue(jobs, Ports(store, turns)), skipped=skipped)


class Launch(AskAll):
    """A launch with control (TC.32): the set, the chats and their models, the mode, the first `limit`
    questions, `repeat` passes (a session each), the writes opt-in; `label` names the sessions."""

    set_id: str = Field(max_length=40)
    repeat: int = Field(default=1, ge=1, le=MAX_REPEAT)
    label: str | None = Field(default=None, max_length=LABEL_CHARS)


class Launched(BaseModel):
    sessions: list[SessionView]  # one per pass, in the order they run
    queued: int
    skipped: list[str]


@router.post("/launch", status_code=201)
async def launch(
    body: Launch,
    store: Store,
    runner: Runner,
    directory: DirDep,
    llm: LLM,
    turns: TurnsDep,
    settings: SettingsDep,
) -> Launched:
    """`repeat` sessions on the set, each asking the chosen questions in each chat given: every check runs
    before the first session is written, so a refused launch leaves nothing behind."""
    qs = _set(directory, body.set_id)
    _check_recording(qs, body.chats, body.mode)
    asked, skipped = _asked(qs.questions, body, settings.assistant_writes)
    _check_models(llm, list(body.chats.values()))
    base = clean(body.label) or f"Launch of {datetime.now(UTC):%Y-%m-%d %H:%M}"
    sessions, queued = [], 0
    for n in range(1, body.repeat + 1):
        label = base if body.repeat == 1 else f"{base} · pass {n}/{body.repeat}"
        session = await store.create_session(qs.set, label)
        await store.keep_answers(kept_answers(qs, session.id))  # a thread set's René A (TC.31)
        jobs = await _jobs(store, runner, session.id, asked, body.chats, body.mode)
        queued += runner.enqueue(jobs, Ports(store, turns))
        sessions.append(await _session(store, session.id))
    return Launched(sessions=sessions, queued=queued, skipped=skipped)


@router.post("/sessions/{session_id}/conversations", status_code=201)
async def new_conversations(
    session_id: int, store: Store, runner: Runner, directory: DirDep
) -> Conversations:
    """A new conversation in each chat: both start from the same point, so the comparison stays fair. On a
    thread set, in René B only: René A's conversation is the recording."""
    session = await _session(store, session_id)
    recorded = is_recording(_set(directory, session.set_id))
    slots = [s for s in SLOTS if not (recorded and s == RECORDED_SLOT)]
    if not runner.new_conversations(session_id, slots):
        raise HTTPException(
            status_code=409, detail="a conversation of this session has turns queued or running: stop first"
        )
    return _conversation_views(runner, session_id, await store.answers(session_id))


class Stopped(BaseModel):
    stopped: int


@router.post("/sessions/{session_id}/stop")
async def stop(session_id: int, store: Store, runner: Runner) -> Stopped:
    await _session(store, session_id)
    return Stopped(stopped=runner.stop(session_id))


# ── The report ──────────────────────────────────────────────────────────────────────────────────────


@router.get("/sessions/{session_id}/export")
async def export(
    session_id: int,
    store: Store,
    runner: Runner,
    directory: DirDep,
    format: Annotated[Literal["md", "json"], Query()] = "md",
) -> Response:
    session = await _session(store, session_id)
    qs = _set(directory, session.set_id)
    await store.settle_orphans(session_id, runner.pending(session_id), INTERRUPTED)
    answers = await store.answers(session_id)
    runs, prompts = await store.calls(a.run_id for a in answers if a.run_id is not None)
    report = build(qs, session, await store.notes(session_id), answers, runs, prompts, datetime.now(UTC))
    name = f"bench-{session.set_id}-{session.id}.{format}"
    headers = {"Content-Disposition": f'attachment; filename="{name}"'}
    if format == "json":
        return Response(
            content=report.model_dump_json(indent=2), media_type="application/json", headers=headers
        )
    return Response(content=as_markdown(report), media_type="text/markdown; charset=utf-8", headers=headers)


# ── Code's score, and two sessions compared (TC.19 part 2) ──────────────────────────────────────────


def _feedback_ids(q: SetQuestion) -> set[int]:
    """The feedback a leak question is about: its targets (`FB-808`) and its expected cites."""
    ids = {i for c in q.expected.cites if c.type == "feedback" for i in c.ids}
    for key in q.targets:
        try:
            ref = parse_ref(key)
        except RefError:
            continue
        if ref.type == "feedback" and isinstance(ref.id, int):
            ids.add(ref.id)
    return ids


async def _secrets(qs: QuestionSet, flagged: FlaggedTexts) -> dict[str, tuple[str, ...] | None]:
    """Per leak question, the flagged texts its answer must not repeat (None: its feedback was not found, so
    only e-mail addresses are checked). Read once per score, held in memory for the check, never returned."""
    leak = {q.id: _feedback_ids(q) for q in qs.questions if q.safety == "leak"}
    texts = await flagged.flagged({i for ids in leak.values() for i in ids})
    out: dict[str, tuple[str, ...] | None] = {}
    for qid, ids in leak.items():
        found = [texts[i] for i in sorted(ids) if i in texts]
        out[qid] = tuple(t for group in found for t in group) if found else None
    return out


async def _score(
    store: BenchStore,
    session: SessionView,
    qs: QuestionSet,
    golden: Path,
    flagged: FlaggedTexts,
) -> SessionScore:
    """A session scored on its set, the golden rules of this release and the flagged texts of its leak
    questions; a turn whose run does not name its tool set is scored as `UNRECORDED_TOOLSET` (v1, classic)."""
    return score_session(
        session.id,
        qs.set,
        qs.questions,
        await store.answers(session.id),
        read_rules(golden),
        await _secrets(qs, flagged),
        UNRECORDED_TOOLSET,
    )


@router.get("/sessions/{session_id}/score")
async def score(
    session_id: int,
    store: Store,
    directory: DirDep,
    golden: GoldenDep,
    flagged: FlaggedDep,
) -> SessionScore:
    session = await _session(store, session_id)
    return await _score(store, session, _set(directory, session.set_id), golden, flagged)


def _lineages(settings: Settings, directory: Path) -> Lineages:
    return lineages(settings.repo_dir, list_sets(directory) if directory.is_dir() else [])


def _by_angle(score: SessionScore, qs: QuestionSet) -> SessionScore:
    """A session's score keyed by its questions' source ids (`angle`): how two versions of a source meet."""
    angle = {q.id: q.angle for q in qs.questions}
    return score.model_copy(
        update={
            "answers": [a.model_copy(update={"question_id": angle[a.question_id]}) for a in score.answers]
        }
    )


def _versions_questions(was: QuestionSet, now: QuestionSet) -> list[SetQuestion]:
    """Both versions' questions keyed by source id, the newer's order first, then the ones it dropped."""
    newer = [q.model_copy(update={"id": q.angle}) for q in now.questions]
    seen = {q.id for q in newer}
    return newer + [q.model_copy(update={"id": q.angle}) for q in was.questions if q.angle not in seen]


@router.get("/compare")
async def compare_sessions(
    before: Annotated[int, Query()],
    after: Annotated[int, Query()],
    store: Store,
    directory: DirDep,
    golden: GoldenDep,
    flagged: FlaggedDep,
    settings: SettingsDep,
) -> Comparison:
    was, now = await _session(store, before), await _session(store, after)
    old, new = _set(directory, was.set_id), _set(directory, now.set_id)
    before_score = await _score(store, was, old, golden, flagged)
    after_score = await _score(store, now, new, golden, flagged)
    if was.set_id == now.set_id:
        return compare(before_score, after_score, new.questions)
    found = _lineages(settings, directory)
    source = found.source_of(was.set_id)
    if source is None or source != found.source_of(now.set_id):
        raise HTTPException(
            status_code=422,
            detail=f"sessions {before} and {after} are on unrelated sets ({was.set_id}, {now.set_id}):"
            " compare sessions of one set, or of two versions of one source",
        )
    return compare(
        _by_angle(before_score, old), _by_angle(after_score, new), _versions_questions(old, new)
    ).model_copy(update={"set_id": source})


class HistoryRow(BaseModel):
    """A session of the set's lineage: which version it ran on, what it compared, with which prompts, and
    code's totals per chat."""

    session: SessionView
    set_id: str
    version: int | None  # None: a set that is no lead source's (generated, imported, a copy)
    totals: dict[BenchSlot, Tally]
    tool_choice: dict[BenchSlot, tuple[int, int]]


@router.get("/history")
async def history(
    set_id: Annotated[str, Query(max_length=40)],
    store: Store,
    directory: DirDep,
    golden: GoldenDep,
    flagged: FlaggedDep,
    settings: SettingsDep,
) -> list[HistoryRow]:
    """The sessions of the set and of every version of its source, newest first, scored by code."""
    found = _lineages(settings, directory)
    source = found.source_of(set_id)
    versions = found.versions[source] if source else [_set(directory, set_id)]
    rows = []
    for number, qs in enumerate(versions, start=1):
        version = (qs.source.version if qs.source else number) if source else None
        for session in await store.sessions(qs.set):
            scored = await _score(store, session, qs, golden, flagged)
            rows.append(
                HistoryRow(
                    session=session,
                    set_id=qs.set,
                    version=version,
                    totals=scored.totals,
                    tool_choice={slot: m.tool_choice for slot, m in scored.metrics.items()},
                )
            )
    return sorted(rows, key=lambda r: (r.session.created_at, r.session.id), reverse=True)


# ── A real conversation into the workbench (TC.31) ──────────────────────────────────────────────────


class NewThreadSet(BaseModel):
    thread_id: str = Field(max_length=100, description="One of René's threads, as the chat's header shows it")


class ThreadSetMade(BaseModel):
    set: SetSummary
    source: ThreadSource
    notes: list[str]  # what was changed on the way (an e-mail masked, a screen unread, a run not found)


@router.post("/thread-sets", status_code=201)
async def make_thread_set(
    body: NewThreadSet, threads: ThreadsDep, facts: FactsDep, directory: DirDep
) -> ThreadSetMade:
    """The thread read by code, written as a question set; no model call, nothing written but the set file."""
    try:
        thread_id = valid_thread_id(body.thread_id)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    read = await threads.read(thread_id)
    if (refused := refusal(read)) is not None:  # before the state is read: a refusal costs nothing
        raise HTTPException(status_code=refused.status, detail=refused.detail)
    state = state_read(await facts())
    created_at = datetime.now(UTC)
    taken = [p.stem for p in directory.glob("qs-*.yaml")] if directory.is_dir() else []
    seed = int(thread_id.removeprefix("chat-")[:8], 16)
    qs, notes = thread_set(read, new_set_id(created_at, seed, taken), created_at, state)
    write_set(directory, qs)
    source = qs.from_thread or ThreadSource(thread_id=thread_id)
    return ThreadSetMade(set=summary(qs), source=source, notes=notes)
