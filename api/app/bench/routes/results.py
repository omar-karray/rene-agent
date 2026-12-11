"""Results and the comparison (ADR-096, ADR-120), and a real conversation taken as a set (TC.31).

- `GET /console/bench/results?sessions=<id,id,…>`: one bench pass across sets, model against model
  (`results.py`): the sessions given, or by default the target's pass (René: each golden area's latest set),
  each area read on its latest session of each model; grouped by the model that answered, per area and
  layer, why it missed, speed and cost, the PO's grades, the target's figures, completeness, and the trend
  over the pass's versions. 404 for an unknown session, 422 for a list that is not ids.
- `GET /console/bench/results/compare[?sessions=<id,id,…> | ?a=<id>&b=<id>]`: two sides (`versus.py`): model
  against model, the first two models over the selection `results` reads; or two runs, `a` and `b` each a
  session (plain ids: `138:a` is refused, 422). 422 for one side alone, or `sessions` with a side.
- `POST /console/bench/thread-sets/preview {thread_id}`: the set one of the target's threads makes, read
  by code and not written (« From a conversation » shows its questions before the PO creates it).
- `POST /console/bench/thread-sets {thread_id, title?, folder?}` → 201: that set written (named by the PO,
  else by the thread's title; in the folder picked), then its recorded session: the thread's own model, its
  answers kept, no run (the target's `recordings`). Both: 404 for an unknown thread, 409 while a turn of it
  runs, 422 for a thread with nothing to ask or an id that is not a thread's; 404 when the target records
  nothing; 422 or 404 for a title or a folder refused.
"""

from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, field_validator

from app.bench.model import NewSession, SessionView
from app.bench.naming import new_name
from app.bench.results import Results, Selection, SessionInput, SessionRef, area_of, results, trend
from app.bench.routes.deps import Runner, SetsDir, Store, Target, session_or_404
from app.bench.routes.reading import Reader
from app.bench.sets import (
    TITLE_CHARS,
    FolderRefused,
    QuestionSet,
    SetSummary,
    ThreadSource,
    clean_title,
    summary,
    write_set,
)
from app.bench.store import SessionFilter
from app.bench.target import BenchTarget, RecordingRefused
from app.bench.versus import EMPTY, Versus, model_sides, session_side, versus
from app.db.models import BenchMode

router = APIRouter(prefix="/console/bench", tags=["console"])


def session_ids(raw: str | None) -> list[int] | None:
    """`sessions=12,14,15` → the ids in order, each once; None (absent or blank): the default selection."""
    if raw is None or not raw.strip():
        return None
    try:
        return list(dict.fromkeys(int(part) for part in raw.split(",") if part.strip()))
    except ValueError as e:
        raise HTTPException(status_code=422, detail=f"sessions: a list of session ids, got {raw!r}") from e


def _ref(item: SessionInput) -> SessionRef:
    return SessionRef(
        session_id=item.session.id,
        set_id=item.set_id,
        name=item.session.name,
        description=item.session.description,
        model=f"{item.session.provider}:{item.session.model}",
        area=area_of(item.title, item.set_id),
        source=item.source,
        version=item.version,
        created_at=item.session.created_at,
    )


def _newest_per_model(sessions: list[SessionView]) -> list[SessionView]:
    """Each model's newest session by when it was opened (a note or a grade moves `updated_at`, not this)."""
    newest: dict[tuple[str, str], SessionView] = {}
    for s in sorted(sessions, key=lambda s: (s.created_at, s.id)):
        newest[(s.provider, s.model)] = s
    return sorted(newest.values(), key=lambda s: (s.provider, s.model))


async def _default(reader: Reader) -> tuple[list[SessionView], Selection]:
    """The target's pass: on each area's latest set, the latest session of each model."""
    found = reader.lineages()
    chosen: list[SessionView] = []
    versions: set[int] = set()
    missing: list[str] = []
    for key in found.pass_keys:
        latest = found.latest(key)
        if latest is None:
            continue
        mine = _newest_per_model(await reader.store.sessions(SessionFilter(set_id=latest.set)))
        if not mine:
            missing.append(area_of(latest.title, latest.set))
            continue
        chosen += mine
        if (version := found.version_of(latest)) is not None:
            versions.add(version)
    name = found.pass_name
    if not versions:
        line = f"no session on a {name} set yet" if found.pass_keys else f"no {name} set yet"
    elif len(versions) == 1:
        line = f"{name} v{versions.pop()} · latest session of each model on each area"
    else:
        line = f"{name}, latest version of each area (v{min(versions)} to v{max(versions)})"
        line += " · latest session of each model on each area"
    return chosen, Selection(mode="default", line=line, sessions=[], missing=missing)


def _given_line(items: list[SessionInput], pass_name: str, pass_keys: tuple[str, ...]) -> str:
    """« 10 sessions chosen · golden v3 » when every one is on that version of the pass, else the count."""
    said = f"{len(items)} session{'s' * (len(items) != 1)} chosen"
    on_pass = all(i.source in pass_keys for i in items)
    versions = {i.version for i in items}
    if items and on_pass and len(versions) == 1 and (version := versions.pop()) is not None:
        return f"{said} · {pass_name} v{version}"
    return said


async def _selected(reader: Reader, ids: list[int] | None) -> tuple[list[SessionInput], Selection]:
    """The selection Results reads, its cards and its comparison alike: the sessions given, else the pass;
    each read once (404 for an unknown one, before any read)."""
    if ids is None:
        chosen, selection = await _default(reader)
    else:
        chosen = [await session_or_404(reader.store, i) for i in ids]
        selection = Selection(mode="given", line="", sessions=[])
    items = [await reader.input(session) for session in chosen]
    selection.sessions = [_ref(i) for i in items]
    if selection.mode == "given":
        found = reader.lineages()
        selection.line = _given_line(items, found.pass_name, found.pass_keys)
    return items, selection


async def _trend_inputs(reader: Reader) -> tuple[list[SessionInput], dict[str, str]]:
    """Every session on every version of each area of the pass, read once, and each area's short name."""
    found = reader.lineages()
    areas: dict[str, str] = {}
    out: list[SessionInput] = []
    for key in found.pass_keys:
        versions = found.versions[key]
        areas[key] = area_of(versions[-1].title, versions[-1].set)
        for qs in versions:
            reader.sets.setdefault(qs.set, qs)
            for session in await reader.store.sessions(SessionFilter(set_id=qs.set)):
                out.append(await reader.input(session))
    return out, areas


@router.get("/results")
async def bench_results(
    store: Store,
    runner: Runner,
    target: Target,
    directory: SetsDir,
    sessions: Annotated[str | None, Query(max_length=2000)] = None,
) -> Results:
    reader = Reader(store, target, directory, runner)
    items, selection = await _selected(reader, session_ids(sessions))
    found = results(items, selection, target.summarise)
    trend_items, areas = await _trend_inputs(reader)
    series = trend(trend_items, areas)
    name = reader.lineages().pass_name
    note = (
        f"per version of the {name} sets: each area's latest session where the model answered every question"
        if series
        else f"no trend yet: no {name} version has a session where a model answered every question"
    )
    return found.model_copy(update={"trend": series, "trend_note": note})


def _side_id(raw: str) -> int:
    try:
        return int(raw.strip())
    except ValueError as e:
        raise HTTPException(status_code=422, detail=f"a side is a session id (138), got {raw!r}") from e


@router.get("/results/compare")
async def results_compare(
    store: Store,
    runner: Runner,
    target: Target,
    directory: SetsDir,
    sessions: Annotated[str | None, Query(max_length=2000)] = None,
    a: Annotated[str | None, Query(max_length=20)] = None,
    b: Annotated[str | None, Query(max_length=20)] = None,
) -> Versus:
    reader = Reader(store, target, directory, runner)
    if a is None and b is None:
        items, selection = await _selected(reader, session_ids(sessions))
        first, second = [*model_sides(items), EMPTY, EMPTY][:2]
        return versus("pass", f"{selection.line} · model against model", first, second, target.summarise)
    if sessions is not None and sessions.strip():
        raise HTTPException(
            status_code=422,
            detail="sessions reads a selection model against model; a and b compare two sessions: not both",
        )
    if a is None or b is None:
        raise HTTPException(status_code=422, detail="give both sides, a and b, or neither (the default pass)")
    ids = [_side_id(a), _side_id(b)]
    found = [await session_or_404(store, i) for i in ids]  # 404 for an unknown one, before anything is read
    left, right = [session_side(await reader.input(s)) for s in found]
    return versus("sessions", f"{left.label} against {right.label}", left, right, target.summarise)


# ── A real conversation as a set, and its recorded session (TC.31) ──────────────────────────────────


class ThreadAsk(BaseModel):
    thread_id: str = Field(
        max_length=100, description="A thread of the system under test, as its chat shows it"
    )


class NewThreadSet(ThreadAsk):
    title: str | None = Field(default=None, description="The set's title; null: the thread's")
    folder: str | None = Field(default=None, description="The folder it lands in; null: none")

    @field_validator("title")
    @classmethod
    def _title(cls, value: str | None) -> str | None:
        value = clean_title(value)
        if value is not None and len(value) > TITLE_CHARS:
            raise ValueError(f"a set's title holds at most {TITLE_CHARS} characters")
        return value


class ThreadSetPreview(BaseModel):
    set: QuestionSet  # not written
    notes: list[str]


async def _thread_set(target: BenchTarget, thread_id: str, directory: Path) -> tuple[QuestionSet, list[str]]:
    recordings = target.recordings()
    if recordings is None:
        raise HTTPException(status_code=404, detail=f"{target.name} records no conversation")
    try:
        return await recordings.thread_set(thread_id, directory, datetime.now(UTC))
    except RecordingRefused as e:
        raise HTTPException(status_code=e.status, detail=e.detail) from e


@router.post("/thread-sets/preview")
async def preview_thread_set(body: ThreadAsk, target: Target, directory: SetsDir) -> ThreadSetPreview:
    """The set the thread makes, read by code (no model call), nothing written."""
    qs, notes = await _thread_set(target, body.thread_id, directory)
    return ThreadSetPreview(set=qs, notes=notes)


class ThreadSetMade(BaseModel):
    set: SetSummary
    source: ThreadSource
    notes: list[str]  # what was changed on the way (an e-mail masked, a screen unread, a run not found)
    session: SessionView  # the recorded session: the thread's own answers, on its model


@router.post("/thread-sets", status_code=201)
async def make_thread_set(
    body: NewThreadSet, store: Store, target: Target, directory: SetsDir
) -> ThreadSetMade:
    """The thread read by code and written as a set (no model call), then its recorded session: its rows
    are the thread's turns, never asked again."""
    qs, notes = await _thread_set(target, body.thread_id, directory)
    recordings = target.recordings()
    assert recordings is not None  # `_thread_set` refused otherwise
    models = Counter((k.provider, k.model) for k in recordings.kept(qs, 0))
    if not models:
        raise HTTPException(status_code=422, detail=f"{body.thread_id} holds no answer to keep")
    if body.title is not None:
        qs.title, qs.title_edited = body.title, True
    try:
        write_set(directory, qs, body.folder)
    except FolderRefused as e:
        raise HTTPException(status_code=e.status, detail=e.detail) from e
    (provider, model), _ = models.most_common(1)[0]  # the model that answered most of the thread
    taken = {s.name for s in await store.sessions(SessionFilter())}
    title = qs.from_thread.title if qs.from_thread is not None else None
    session = await store.create_session(
        NewSession(
            set_id=qs.set,
            name=new_name(model, taken.__contains__),
            description=f"Recorded: {title}" if title else "Recorded conversation",
            provider=provider,
            model=model,
            mode=BenchMode.CONVERSATION,
            recorded=True,
        )
    )
    await store.keep_answers(recordings.kept(qs, session.id))
    return ThreadSetMade(
        set=summary(qs, folder=body.folder),
        source=qs.from_thread or ThreadSource(thread_id=body.thread_id.strip()),
        notes=notes,
        session=await session_or_404(store, session.id),
    )
