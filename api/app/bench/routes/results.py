"""Results and the comparison (ADR-096, ADR-120), and a real conversation taken as a set (TC.31).

- `GET /console/bench/results?sessions=<id,id,…>`: one bench pass across sets, model against model
  (`results.py`): the sessions given, or by default the target's pass (René: each golden area's latest set),
  each area read on its latest session of each model; grouped by the model that answered, per area and
  layer, why it missed, speed and cost, the PO's grades, the target's figures, completeness, and the trend
  over the pass's versions. 404 for an unknown session, 422 for a list that is not ids.
- `GET /console/bench/results/compare[?sessions=<id,id,…> | ?sides=<id,id,…> | ?a=<id>&b=<id>]`: two to
  four sides in slots A to D, A the baseline (`versus.py`): model against model, the first four models over
  the selection `results` reads (one model alone keeps an empty B); or runs, `sides` two to four sessions in
  slot order, of any sets (plain ids: `138:a` is refused), `a` and `b` its two-side form. 422 for fewer than
  two sides or more than four, a session given twice, an id that is not one, `sides` with `a`/`b`, or
  `sessions` with either; 404 for an unknown session, before anything is read.
- `POST /console/bench/thread-sets/{set}/session` → 201: a saved conversation set's recorded session (the
  thread's own model, its answers kept, no run; the target's `recordings`), when the PO asks for it: a
  conversation is first a draft (`/console/question-sets/drafts/conversation`), never a session by itself.
  404 for an unknown set or a target that records nothing, 422 for a set not taken from a conversation or
  with no answer kept, 409 when it has its recorded session already.
"""

from collections import Counter
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.bench.model import NewSession, SessionView
from app.bench.naming import new_name
from app.bench.results import Results, Selection, SessionInput, SessionRef, area_of, results, trend
from app.bench.routes.deps import Runner, SetsDir, Store, Target, session_or_404, set_or_404
from app.bench.routes.reading import Reader
from app.bench.sets import SetSummary, folder_of, summary
from app.bench.store import SessionFilter
from app.bench.versus import MAX_SIDES, MIN_SIDES, Versus, against_line, compare, pass_sides, session_side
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


def _side_ids(ids: list[int]) -> list[int]:
    """Two to four sessions, each in one slot."""
    if not MIN_SIDES <= len(ids) <= MAX_SIDES:
        raise HTTPException(
            status_code=422,
            detail=f"compare two to four sessions, got {len(ids)} side{'s' * (len(ids) != 1)}",
        )
    if (twice := next((i for i in ids if ids.count(i) > 1), None)) is not None:
        raise HTTPException(status_code=422, detail=f"a session sits in one slot: {twice} given twice")
    return ids


def _compared_sessions(
    sides: str | None, a: str | None, b: str | None, selection: str | None
) -> list[int] | None:
    """The sessions compared, in slot order: `sides`, or its two-side form `a` and `b`; None: model against
    model over `selection` (the `sessions` query). 422 for a mix of the forms or sides that are not two to
    four distinct session ids."""
    selected = selection is not None and bool(selection.strip())
    if sides is not None:
        if a is not None or b is not None:
            raise HTTPException(
                status_code=422, detail="sides lists every side; a and b are its two-side form: not both"
            )
        if selected:
            raise HTTPException(
                status_code=422,
                detail="sessions reads a selection model against model; sides compares sessions: not both",
            )
        return _side_ids([_side_id(part) for part in sides.split(",")])
    if a is None and b is None:
        return None
    if selected:
        raise HTTPException(
            status_code=422,
            detail="sessions reads a selection model against model; a and b compare two sessions: not both",
        )
    if a is None or b is None:
        raise HTTPException(status_code=422, detail="give both sides, a and b, or neither (the default pass)")
    return _side_ids([_side_id(a), _side_id(b)])


@router.get("/results/compare")
async def results_compare(
    store: Store,
    runner: Runner,
    target: Target,
    directory: SetsDir,
    sessions: Annotated[str | None, Query(max_length=2000)] = None,
    sides: Annotated[str | None, Query(max_length=100)] = None,
    a: Annotated[str | None, Query(max_length=20)] = None,
    b: Annotated[str | None, Query(max_length=20)] = None,
) -> Versus:
    reader = Reader(store, target, directory, runner)
    ids = _compared_sessions(sides, a, b, sessions)
    if ids is None:
        items, selection = await _selected(reader, session_ids(sessions))
        line = f"{selection.line} · model against model"
        return compare("pass", line, pass_sides(items), target.summarise)
    found = [await session_or_404(store, i) for i in ids]  # 404 for an unknown one, before anything is read
    picked = [session_side(await reader.input(s)) for s in found]
    return compare("sessions", against_line(picked), picked, target.summarise)


# ── A saved conversation set's recorded session (TC.31) ───────────────────────────────────────────────


class RecordedMade(BaseModel):
    set: SetSummary
    session: SessionView  # the recorded session: the thread's own answers, on its model


@router.post("/thread-sets/{set_id}/session", status_code=201)
async def record_session(set_id: str, store: Store, target: Target, directory: SetsDir) -> RecordedMade:
    """A saved conversation set's answers kept as a session (its rows are the thread's turns, never asked
    again): the PO asks for it, once the set is saved (round 6: a paste never starts a session by itself)."""
    qs = set_or_404(directory, set_id)
    recordings = target.recordings()
    if recordings is None:
        raise HTTPException(status_code=404, detail=f"{target.name} records no conversation")
    if qs.from_thread is None:
        raise HTTPException(status_code=422, detail=f"{set_id} was not taken from a conversation")
    if any(s.recorded for s in await store.sessions(SessionFilter(set_id=set_id))):
        raise HTTPException(status_code=409, detail=f"{set_id} has its recorded session already")
    models = Counter((k.provider, k.model) for k in recordings.kept(qs, 0))
    if not models:
        raise HTTPException(status_code=422, detail=f"{set_id} keeps no answer of its conversation")
    (provider, model), _ = models.most_common(1)[0]  # the model that answered most of the thread
    taken = {s.name for s in await store.sessions(SessionFilter())}
    title = qs.from_thread.title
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
    return RecordedMade(
        set=summary(qs, folder=folder_of(directory, qs.set)), session=await session_or_404(store, session.id)
    )
