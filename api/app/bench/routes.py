"""Developer console, the question workbench (TC.15): `/console/bench/*`.

- `POST /console/bench/sessions {set_id, label?}` → 201: a new session over a question set.
- `GET /console/bench/sessions?set_id=`: the set's sessions, the latest worked on first.
- `GET /console/bench/activity`: every session with turns queued or running in this process, by session id,
  each with its set and per chat how many turns are queued and running (`runner.activity`, in memory: the
  console polls it for its dots, and reads the session list again when a session it does not hold appears,
  a launch from `make eval-assistant` included). Empty when the bench is idle.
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
- `GET /console/bench/sessions/{id}/selection?only=&layer=&chat=`: the « Select » menu's presets with the
  cells each holds now, and `only` resolved (TC.34 part 1, `selection.py`: presets, ids, ranges, chats); 422
  with why for a selection that names nothing (« q99 not in this set »).
- `POST /console/bench/sessions/{id}/relaunch {only, layer?, chat?, chats?, mode?, replay?, new_session?,
  label?, writes?}` → 202: that selection asked again (TC.34 parts 2 to 3): in this session or a new one, as a
  launch asks it or, `replay`, each cell with the questions it follows in a new conversation; no `chats`:
  each chat on the model of its latest answers here (`make eval-assistant SESSION=<id>`). Cells queued or
  running, a chat with no model, the recording, a question that writes without the opt-in: skipped with why;
  409 when nothing is left to ask.
- `GET /console/bench/history?set_id=`: the sessions of the set and of every other version of its source,
  newest first, each with its set, version, models, prompt versions (rule 6) and code's totals per chat.
- `GET /console/bench/results?sessions=<id,id,…>`: one bench pass across sets, model against model (ADR-096,
  `results.py`): the sessions given, or by default the latest session of each golden area set of its latest
  version; grouped by the model that answered, per area and layer, why it missed, speed and cost, the gates
  on the whole pass, completeness, and the trend over the golden source's versions. 404 for an unknown
  session, 422 for a list that is not ids. Rows a stopped API left `running` in the sessions read are written
  `failed` (`interrupted`) first.
- `GET /console/bench/results/compare[?sessions=<id,id,…> | ?a=<id>[:a|b]&b=<id>[:a|b]]`: two sides compared
  (TC.34 part 8, `versus.py`): model against model, the first two models over the selection `results` reads
  (the same `sessions`, else the golden pass); else two runs, two sessions of any sets or one session's two
  decks (422 for `sessions` with a side). The totals and their difference, per area (per layer within one
  set) the two sides' tallies, the questions met across the sides with the verdicts that moved, and per side
  the tools called, the intent's routes and code's gates.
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
skips them and says how many (`skipped`), and a set of nothing else is refused (409) with why. What a
thread applied is taken back when it ends (`runner.py`, ADR-100): the next scenario reads the data the first
one read.

The turns run in this API process (`runner.py`): a closed tab never stops a « launch all ».
"""

from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass, field, replace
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
from app.assistant.tools.sets.names import TOOLSET_NAMES
from app.bench.golden import GOLDEN, GoldenRule, read_rules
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
    SessionActivity,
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
from app.bench.resolve import Lineages, lineages, version_of
from app.bench.results import Results, Selection, SessionInput, SessionRef, area_of, results, trend
from app.bench.runner import WRITES_LANE, BenchRunner, Conversation, Job, Ports, Turns, Withdraw, lane_of
from app.bench.score import UNRECORDED_TOOLSET, Comparison, SessionScore, Tally, compare, score_session
from app.bench.selection import (
    PRESET_LABELS,
    PRESETS,
    Cell,
    CellRef,
    CellState,
    Preset,
    Resolved,
    SelectionError,
    Skip,
    resolve,
    states_of,
    with_follows,
)
from app.bench.sources import GOLDEN_PREFIX
from app.bench.store import BenchStore, FlaggedTexts, SqlBenchStore, SqlFlaggedTexts
from app.bench.turns import LiveThreads, LiveTurns, RunReader, SqlRunReader
from app.bench.versus import EMPTY, Versus, deck_side, model_sides, versus
from app.changes.service import Changes
from app.changes.store import SqlChangeStore
from app.core.llm import PROVIDERS, LLMRouter
from app.core.settings import Settings, get_settings
from app.db.models import BenchMode, BenchSlot
from app.db.session import get_sessionmaker
from app.platform.llm import get_lab_router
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
    llm: Annotated[LLMRouter, Depends(get_lab_router)],
    threads: Threads,
    runs: Annotated[RunReader, Depends(get_run_reader)],
) -> Turns:
    # A lab job (TC.30): its turns run on the lab's router, which may also choose the lab's models
    return LiveTurns(hub=hub, ctx=replace(ctx, router=llm), llm=llm, threads=threads, runs=runs)


def get_bench_withdraw() -> Withdraw:
    """Takes a bench thread back when it ends (ADR-100, `runner`): its changes undone, proposals closed."""
    return Changes(SqlChangeStore(get_sessionmaker())).withdraw_thread


def get_bench_ports(
    store: Annotated[BenchStore, Depends(get_bench_store)],
    turns: Annotated[Turns, Depends(get_bench_turns)],
    withdraw: Annotated[Withdraw, Depends(get_bench_withdraw)],
) -> Ports:
    return Ports(store, turns, withdraw)


def get_thread_reader(hub: Hub, ctx: Ctx, threads: Threads) -> ThreadReader:
    return LiveThreads(hub=hub, ctx=ctx, threads=threads, sessions=get_sessionmaker())


Store = Annotated[BenchStore, Depends(get_bench_store)]
Runner = Annotated[BenchRunner, Depends(get_bench_runner)]
DirDep = Annotated[Path, Depends(get_sets_dir)]
LLM = Annotated[LLMRouter, Depends(get_lab_router)]
PortsDep = Annotated[Ports, Depends(get_bench_ports)]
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


@router.get("/activity")
def activity(runner: Runner) -> list[SessionActivity]:
    """What the bench runs now, every session (TC.34 part 4): read from the runner in memory, no database, so
    the console polls it."""
    return runner.activity()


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


def _conversation_of(
    q: SetQuestion, current: Conversation | None, opened: Mapping[str, Conversation]
) -> Conversation | None:
    """Where a question goes in a conversation run. A `fresh` one opens a new conversation, its own thread
    (lane E4, ADR-079: « et pour l'autre ? » asked after four turns on a request had a subject, so it could
    not test that René asks). A question that `follows` one asked in the same launch continues the
    conversation that one ran in (`opened`), so a scenario's steps stay in the thread its first step opened:
    a skill a command starts keeps its next steps (writes W18 to W20 ran outside `/organiser`, session 134,
    ADR-100). Any other goes to the chat's current conversation, so the questions after a fresh one that do
    not follow it are asked where they were before it."""
    if q.fresh:
        return Conversation()
    if q.follows is not None and q.follows in opened:
        return opened[q.follows]
    return current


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
    store: BenchStore,
    runner: BenchRunner,
    session_id: int,
    chats: dict[BenchSlot, ModelChoice],
    shared: bool,
) -> dict[BenchSlot, Conversation]:
    """Each chat's current conversation, for questions asked in it. While its turns wait, its next ones wait
    in their lane (`runner._lane_for`): in another lane (another provider's, or the shared writes lane), they
    would run beside it, two turns of one model server at once. Refused until they end."""
    current = _current(runner, session_id, threads_of(await store.answers(session_id)))
    for slot, choice in chats.items():
        lane = runner.conversation_lane(current[slot])
        if lane is not None and lane != (WRITES_LANE if shared else lane_of(choice)):
            raise HTTPException(
                status_code=409,
                detail=f"René {slot.upper()}'s conversation still has turns waiting on {lane}:"
                " let them end, or stop, before changing its model",
            )
    return {slot: current[slot] for slot in chats}


def _scenarios(questions: list[SetQuestion]) -> list[list[SetQuestion]]:
    """The questions cut where a `fresh` one opens a new conversation: a scenario and its steps each."""
    groups: list[list[SetQuestion]] = []
    for q in questions:
        if q.fresh or not groups:
            groups.append([])
        groups[-1].append(q)
    return groups


def _order(
    questions: list[SetQuestion], slots: list[BenchSlot], shared: bool, cells: Collection[Cell] | None = None
) -> list[tuple[SetQuestion, BenchSlot]]:
    """The order the jobs run in. By default question by question, René A before René B. In the shared
    writes lane (ADR-100), scenario by scenario, each chat's steps whole: René A's scenario ends, and is
    taken back, before René B's starts on the same rows. `cells`: a selection's (TC.34), the others left."""
    if not shared:
        ordered = [(q, slot) for q in questions for slot in slots]
    else:
        ordered = [(q, slot) for group in _scenarios(questions) for slot in slots for q in group]
    return ordered if cells is None else [(q, slot) for q, slot in ordered if (q.id, slot) in cells]


async def _jobs(
    store: BenchStore,
    runner: BenchRunner,
    session: SessionView,
    questions: list[SetQuestion],
    chats: dict[BenchSlot, ModelChoice],
    mode: BenchMode,
    cells: Collection[Cell] | None = None,
    notes_of: int | None = None,
) -> list[Job]:
    """The jobs in the order they run (`_order`); in conversation, each in its chat's current conversation.
    A launch on two chats with a question that writes runs in one lane (`WRITES_LANE`). `cells`: only those
    (a selection, TC.34); `notes_of`: the session whose edited texts are sent (a relaunch into a new one)."""
    session_id = session.id
    shared = len(chats) > 1 and any(q.writes for q in questions)
    notes = {n.question_id: n for n in await store.notes(notes_of or session_id)}
    conversations = (
        await _conversations(store, runner, session_id, chats, shared)
        if mode == BenchMode.CONVERSATION
        else {}
    )
    opened: dict[BenchSlot, dict[str, Conversation]] = {slot: {} for slot in SLOTS}
    jobs = []
    for q, slot in _order(questions, [s for s in SLOTS if s in chats], shared, cells):
        choice = chats[slot]
        conversation = (
            _conversation_of(q, conversations.get(slot), opened[slot])
            if mode == BenchMode.CONVERSATION
            else None
        )
        if conversation is not None:
            opened[slot][q.id] = conversation
        text = text_to_send(q.text, notes.get(q.id))
        lane = WRITES_LANE if shared else None
        job = Job(
            session_id, q.id, slot, text, _context_of(q), choice, conversation, lane, set_id=session.set_id
        )
        jobs.append(job)
    return jobs


@router.post("/sessions/{session_id}/ask", status_code=202)
async def ask_one(
    session_id: int,
    body: AskOne,
    store: Store,
    runner: Runner,
    directory: DirDep,
    llm: LLM,
    ports: PortsDep,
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
    jobs = await _jobs(store, runner, session, [question], {body.slot: body.model}, body.mode)
    return Queued(queued=runner.enqueue(jobs, ports))


@router.post("/sessions/{session_id}/ask-all", status_code=202)
async def ask_all(
    session_id: int,
    body: AskAll,
    store: Store,
    runner: Runner,
    directory: DirDep,
    llm: LLM,
    ports: PortsDep,
    settings: SettingsDep,
) -> Queued:
    session = await _session(store, session_id)
    qs = _set(directory, session.set_id)
    _check_recording(qs, body.chats, body.mode)
    asked, skipped = _asked(qs.questions, body, settings.assistant_writes)
    _check_models(llm, list(body.chats.values()))
    jobs = await _jobs(store, runner, session, asked, body.chats, body.mode)
    return Queued(queued=runner.enqueue(jobs, ports), skipped=skipped)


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
    ports: PortsDep,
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
        jobs = await _jobs(store, runner, session, asked, body.chats, body.mode)
        queued += runner.enqueue(jobs, ports)
        sessions.append(await _session(store, session.id))
    return Launched(sessions=sessions, queued=queued, skipped=skipped)


# ── Relaunch any selection (TC.34 parts 1 to 3) ────────────────────────────────────────────────────────


async def _states(
    store: BenchStore,
    runner: BenchRunner,
    session: SessionView,
    qs: QuestionSet,
    golden: Path,
    flagged: FlaggedTexts,
) -> dict[Cell, CellState]:
    """Each cell of the session now: code's verdict on its latest answer, and whether it waits or runs."""
    pending = runner.pending(session.id)
    await store.settle_orphans(session.id, pending, INTERRUPTED)
    scored = await _score(store, session, qs, golden, flagged)
    return states_of(scored.answers, pending)


def _resolved(
    only: str, qs: QuestionSet, states: Mapping[Cell, CellState], layer: str | None, chat: BenchSlot | None
) -> Resolved:
    try:
        return resolve(only, qs.questions, states, layer, chat)
    except SelectionError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e


class PresetView(BaseModel):
    """A preset of the « Select » menu: the cells a relaunch would ask now, and how many more it holds that
    are queued or running (skipped)."""

    name: Preset
    label: str
    cells: list[CellRef]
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
    directory: DirDep,
    golden: GoldenDep,
    flagged: FlaggedDep,
    only: Annotated[str | None, Query(max_length=2000)] = None,
    layer: Annotated[str | None, Query(max_length=40)] = None,
    chat: Annotated[BenchSlot | None, Query()] = None,
) -> SelectionView:
    """The « Select » menu's presets with the cells each holds now, and `only` resolved (the syntax field,
    the command's `ONLY=`): one resolution for both, by code (`selection.py`). 422 with why for a selection
    that names nothing."""
    session = await _session(store, session_id)
    qs = _set(directory, session.set_id)
    states = await _states(store, runner, session, qs, golden, flagged)
    presets = []
    for name in PRESETS:
        found = _resolved(name, qs, states, layer, chat)
        presets.append(
            PresetView(name=name, label=PRESET_LABELS[name], cells=found.cells, pending=len(found.skipped))
        )
    return SelectionView(
        presets=presets,
        layers=list(dict.fromkeys(q.layer for q in qs.questions)),
        resolved=_resolved(only, qs, states, layer, chat) if only is not None else None,
    )


class Relaunch(BaseModel):
    """A relaunch of a selection (TC.34): `only` (presets and cells, `selection.py`), kept to `layer` and one
    `chat` when given; `chats`: each chat's model (none given: each chat on the model of its latest answers
    in this session, the command's default); `replay`: each cell with the questions it follows, in a new
    conversation of its chat (else as a launch asks: alone, or the next turn of the chat's conversation);
    `new_session`: into a new session on the set (`label`), the selection read on this one; `writes`: the
    questions that write are asked too (ASSISTANT_WRITES on)."""

    only: str = Field(default="all", max_length=2000)
    layer: str | None = Field(default=None, max_length=40)
    chat: BenchSlot | None = None
    chats: dict[BenchSlot, ModelChoice] = Field(default_factory=dict)
    mode: BenchMode = BenchMode.ALONE
    replay: bool = False
    new_session: bool = False
    label: str | None = Field(default=None, max_length=LABEL_CHARS)
    writes: bool = False


class Relaunched(BaseModel):
    session: SessionView  # where the turns run: this session, or the new one
    queued: int
    cells: list[CellRef]  # the selection asked
    followed: list[CellRef]  # a replay's: the questions they follow, asked before them
    skipped: list[Skip]  # selected but not asked, with why


def _latest_choice(answers: Iterable[AnswerView], slot: BenchSlot) -> ModelChoice | None:
    """The chat's model as its latest answer in the session ran: provider, model and tool set."""
    mine = [a for a in answers if a.slot == slot and a.provider in PROVIDERS]
    if not mine:
        return None
    last = max(mine, key=lambda a: (a.asked_at, a.id))
    tools = last.toolset if last.toolset in TOOLSET_NAMES else None
    return ModelChoice.model_validate({"provider": last.provider, "model": last.model, "tools": tools})


def _askable(
    cells: list[CellRef],
    qs: QuestionSet,
    chats: Mapping[BenchSlot, ModelChoice],
    writes: bool,
    writes_on: bool,
) -> tuple[list[CellRef], list[Skip]]:
    """The cells a relaunch can ask, and the others with why: the recording, a chat with no model, a
    question that writes without the opt-in (409 when opted in with writes off)."""
    by_id = {q.id: q for q in qs.questions}
    if writes and not writes_on and any(by_id[c.question].writes for c in cells):
        raise HTTPException(status_code=409, detail=WRITES_OFF)
    kept: list[CellRef] = []
    skipped: list[Skip] = []
    for c in cells:
        name = f"René {c.slot.upper()}"
        if is_recording(qs) and c.slot == RECORDED_SLOT:
            why = f"{name} is the recorded conversation: never asked again"
        elif c.slot not in chats:
            why = f"{name} has no model: none given, and no answer in this session to take it from"
        elif by_id[c.question].writes and not writes:
            why = "it writes (a draft, a proposal): opt in to writes, with ASSISTANT_WRITES on"
        else:
            kept.append(c)
            continue
        skipped.append(Skip(question=c.question, slot=c.slot, why=why))
    return kept, skipped


def _nothing(skipped: list[Skip]) -> HTTPException:
    said = "; ".join(f"{s.question}:{s.slot.value} {s.why}" for s in skipped[:5])
    more = f" (and {len(skipped) - 5} more)" if len(skipped) > 5 else ""
    return HTTPException(status_code=409, detail=f"nothing to ask{': ' + said + more if said else ''}")


@router.post("/sessions/{session_id}/relaunch", status_code=202)
async def relaunch(
    session_id: int,
    body: Relaunch,
    store: Store,
    runner: Runner,
    directory: DirDep,
    golden: GoldenDep,
    flagged: FlaggedDep,
    llm: LLM,
    ports: PortsDep,
    settings: SettingsDep,
) -> Relaunched:
    """The selection resolved on this session (`selection.py`), then asked as a launch asks it: every check
    runs before anything is queued or a session written, so a refused relaunch leaves nothing behind."""
    session = await _session(store, session_id)
    qs = _set(directory, session.set_id)
    mode = BenchMode.CONVERSATION if body.replay else body.mode
    states = await _states(store, runner, session, qs, golden, flagged)
    resolved = _resolved(body.only, qs, states, body.layer, body.chat)
    answers = await store.answers(session_id)
    chats = dict(body.chats) or {
        slot: choice
        for slot in SLOTS
        if body.chat in (None, slot) and (choice := _latest_choice(answers, slot)) is not None
    }
    cells, refused = _askable(resolved.cells, qs, chats, body.writes, settings.assistant_writes)
    skipped = resolved.skipped + refused
    if not cells:
        raise _nothing(skipped)
    followed = with_follows(cells, qs.questions) if body.replay else []
    asked = {(c.question, c.slot) for c in [*cells, *followed]}
    used = {slot: chats[slot] for slot in SLOTS if any(slot == s for _, s in asked)}
    _check_recording(qs, used, mode)
    _check_models(llm, list(used.values()))
    if body.new_session:
        label = clean(body.label) or f"Relaunch of #{session.id} · {datetime.now(UTC):%Y-%m-%d %H:%M}"
        target = await store.create_session(qs.set, label)
        await store.keep_answers(kept_answers(qs, target.id))  # a thread set's René A (TC.31)
    else:
        target = session
        if body.replay and not runner.new_conversations(session_id, list(used)):
            raise HTTPException(
                status_code=409,
                detail="a conversation of this session has turns queued or running: stop first to replay",
            )
    questions = [q for q in qs.questions if any((q.id, slot) in asked for slot in SLOTS)]
    jobs = await _jobs(store, runner, target, questions, used, mode, asked, notes_of=session.id)
    return Relaunched(
        session=await _session(store, target.id),
        queued=runner.enqueue(jobs, ports),
        cells=cells,
        followed=followed,
        skipped=skipped,
    )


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
    rules: Mapping[str, GoldenRule] | None = None,
    answers: list[AnswerView] | None = None,
) -> SessionScore:
    """A session scored on its set, the golden rules of this release and the flagged texts of its leak
    questions; a turn whose run does not name its tool set is scored as `UNRECORDED_TOOLSET` (v1, classic).
    `rules`, `answers`: already read by a caller that scores many sessions (« Results »)."""
    return score_session(
        session.id,
        qs.set,
        qs.questions,
        answers if answers is not None else await store.answers(session.id),
        rules if rules is not None else read_rules(golden),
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


# ── Results: one pass across sets, model against model (ADR-096) ────────────────────────────────────


def _session_ids(raw: str | None) -> list[int] | None:
    """`sessions=12,14,15` → the ids in order, each once; None (absent or blank): the default selection."""
    if raw is None or not raw.strip():
        return None
    try:
        return list(dict.fromkeys(int(part) for part in raw.split(",") if part.strip()))
    except ValueError as e:
        raise HTTPException(status_code=422, detail=f"sessions: a list of session ids, got {raw!r}") from e


@dataclass
class _Reader:
    """Reads and scores sessions for « Results », each once: the golden rules once, a set and its flagged
    texts once per set."""

    store: BenchStore
    directory: Path
    golden: Path
    flagged: FlaggedTexts
    found: Lineages
    rules: Mapping[str, GoldenRule]
    sets: dict[str, QuestionSet] = field(default_factory=dict)
    read: dict[int, SessionInput] = field(default_factory=dict)

    def set_of(self, set_id: str) -> QuestionSet:
        if set_id not in self.sets:
            self.sets[set_id] = _set(self.directory, set_id)
        return self.sets[set_id]

    async def input(self, session: SessionView) -> SessionInput:
        if session.id not in self.read:
            qs = self.set_of(session.set_id)
            source = self.found.source_of(qs.set)
            answers = await self.store.answers(session.id)
            self.read[session.id] = SessionInput(
                session=session,
                set_id=qs.set,
                title=qs.title,
                source=source,
                version=version_of(self.found.versions[source], qs) if source else None,
                questions=[q.id for q in qs.questions],
                answers=answers,
                score=await _score(self.store, session, qs, self.golden, self.flagged, self.rules, answers),
                angles={q.id: q.angle for q in qs.questions},
            )
        return self.read[session.id]


def _golden_keys(found: Lineages) -> list[str]:
    return sorted(k for k in found.versions if k.startswith(GOLDEN_PREFIX))


def _ref(item: SessionInput) -> SessionRef:
    return SessionRef(
        session_id=item.session.id,
        set_id=item.set_id,
        name=item.session.name,
        area=area_of(item.title, item.set_id),
        source=item.source,
        version=item.version,
        created_at=item.session.created_at,
    )


def _latest(sessions: list[SessionView]) -> SessionView | None:
    """A set's newest session by when it was opened (a note or a verdict moves `updated_at`, not this)."""
    return max(sessions, key=lambda s: (s.created_at, s.id), default=None)


async def _default(reader: _Reader) -> tuple[list[SessionView], Selection]:
    """The latest session of each golden area set, on the latest version of that area's source."""
    chosen: list[SessionView] = []
    versions: set[int] = set()
    missing: list[str] = []
    for key in _golden_keys(reader.found):
        latest = reader.found.versions[key][-1]
        session = _latest(await reader.store.sessions(latest.set))
        if session is None:
            missing.append(area_of(latest.title, latest.set))
            continue
        chosen.append(session)
        versions.add(version_of(reader.found.versions[key], latest))
    if not versions:
        line = (
            "no session on a golden set yet" if _golden_keys(reader.found) else "no golden set resolved yet"
        )
    elif len(versions) == 1:
        line = f"golden v{versions.pop()} · latest session of each area"
    else:
        span = f"v{min(versions)} to v{max(versions)}"
        line = f"golden, latest version of each area ({span}) · latest session of each area"
    return chosen, Selection(mode="default", line=line, sessions=[], missing=missing)


def _given_line(items: list[SessionInput]) -> str:
    """« 10 sessions chosen · golden v3 » when every one is on that golden version, else the count."""
    said = f"{len(items)} session{'s' * (len(items) != 1)} chosen"
    golden = all((i.source or "").startswith(GOLDEN_PREFIX) for i in items)
    versions = {i.version for i in items}
    if items and golden and len(versions) == 1 and (version := versions.pop()) is not None:
        return f"{said} · golden v{version}"
    return said


async def _trend_inputs(reader: _Reader) -> tuple[list[SessionInput], dict[str, str]]:
    """Every session on every version of each golden area, read once, and each area's short name."""
    areas: dict[str, str] = {}
    out: list[SessionInput] = []
    for key in _golden_keys(reader.found):
        versions = reader.found.versions[key]
        areas[key] = area_of(versions[-1].title, versions[-1].set)
        for qs in versions:
            reader.sets.setdefault(qs.set, qs)
            for session in await reader.store.sessions(qs.set):
                out.append(await reader.input(session))
    return out, areas


async def _selected(
    reader: _Reader, runner: BenchRunner, ids: list[int] | None
) -> tuple[list[SessionInput], Selection]:
    """The selection « Results » reads, its cards and its comparison alike: the sessions given (`ids`), else
    the golden pass (`_default`); each read once, rows a stopped API left `running` settled first."""
    if ids is None:
        chosen, selection = await _default(reader)
    else:
        chosen = [await _session(reader.store, i) for i in ids]  # 404 for an unknown one, before any read
        selection = Selection(mode="given", line="", sessions=[])
    for session in chosen:
        await reader.store.settle_orphans(session.id, runner.pending(session.id), INTERRUPTED)
    items = [await reader.input(session) for session in chosen]
    selection.sessions = [_ref(i) for i in items]
    if selection.mode == "given":
        selection.line = _given_line(items)
    return items, selection


@router.get("/results")
async def bench_results(
    store: Store,
    runner: Runner,
    directory: DirDep,
    golden: GoldenDep,
    flagged: FlaggedDep,
    settings: SettingsDep,
    sessions: Annotated[str | None, Query(max_length=2000)] = None,
) -> Results:
    """One bench pass across sets: the sessions given, else the golden pass (`_default`), scored by code."""
    reader = _Reader(store, directory, golden, flagged, _lineages(settings, directory), read_rules(golden))
    items, selection = await _selected(reader, runner, _session_ids(sessions))
    found = results(items, selection)
    trend_items, areas = await _trend_inputs(reader)
    series = trend(trend_items, areas)
    note = (
        "per version of the golden source: each area's latest session where the model answered every question"
        if series
        else "no trend yet: no golden version has a session where a model answered every question"
    )
    return found.model_copy(update={"trend": series, "trend_note": note})


# ── Results, the comparison: two sides (TC.34 part 8) ───────────────────────────────────────────────


def _side_spec(raw: str) -> tuple[int, BenchSlot | None]:
    """`138` (every answer of the session) or `138:a` (its deck René A)."""
    session, _, deck = raw.strip().partition(":")
    try:
        return int(session), BenchSlot(deck.lower()) if deck else None
    except ValueError as e:
        raise HTTPException(
            status_code=422,
            detail=f"a side is a session id, with its deck if any (138 or 138:a), got {raw!r}",
        ) from e


@router.get("/results/compare")
async def results_compare(
    store: Store,
    runner: Runner,
    directory: DirDep,
    golden: GoldenDep,
    flagged: FlaggedDep,
    settings: SettingsDep,
    sessions: Annotated[str | None, Query(max_length=2000)] = None,
    a: Annotated[str | None, Query(max_length=20)] = None,
    b: Annotated[str | None, Query(max_length=20)] = None,
) -> Versus:
    """Two sides compared (`versus.py`). Model against model: the first two models over the selection
    « Results » reads (`_selected`: the `sessions` given, else the golden pass), with its line. Two runs:
    `a` and `b` each a session, or one session's deck (`138:a`), on any set. 404 for an unknown session,
    422 for a side that is not one, one side given alone, or `sessions` with a side."""
    reader = _Reader(store, directory, golden, flagged, _lineages(settings, directory), read_rules(golden))
    if a is None and b is None:
        items, selection = await _selected(reader, runner, _session_ids(sessions))
        first, second = [*model_sides(items), EMPTY, EMPTY][:2]
        return versus("pass", f"{selection.line} · model against model", first, second)
    if sessions is not None and sessions.strip():
        raise HTTPException(
            status_code=422,
            detail="sessions reads a selection model against model; a and b compare two runs: give one or the"
            " other",
        )
    if a is None or b is None:
        raise HTTPException(status_code=422, detail="give both sides, a and b, or neither (the golden pass)")
    specs = [_side_spec(a), _side_spec(b)]
    found = [
        await _session(store, sid) for sid, _ in specs
    ]  # 404 for an unknown one, before anything is read
    for session in found:
        await store.settle_orphans(session.id, runner.pending(session.id), INTERRUPTED)
    left, right = [
        deck_side(await reader.input(session), deck) for session, (_, deck) in zip(found, specs, strict=True)
    ]
    return versus("sessions", f"{left.label} against {right.label}", left, right)
