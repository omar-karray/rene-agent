"""The assistant eval's Focus layer (René v2 P1, ADR-061): multi-turn scripts, scored by code.

The single-question layers (`questions.yaml`) ask each question on a fresh thread: they cannot see whether
René keeps track of « what we are talking about ». A script here is 2 to 4 turns on one thread
(`focus.yaml`): a first turn names an object or lists some, the next ones say « celle-ci », « les autres »,
« ses comptes », or change page mid-thread. Like the questions, a script names its objects by handles
(`bind`), resolved on the state the run reads (`oracles.py`); it holds no id and no expected number.

What a turn may expect, each checked by code on what the turn did:
- `about: <binding>`: the turn is about that object. Right when the turn's first `get_object` call (code's
  prefetch or the model's), if any, reads it.
- `subject: <binding>`: the focus's subject after the turn (ADR-061, amended: the subject is the PO's, set by
  the object they named; a pointing word or a tool never moves it).
- `others: [<binding>, …]`: « les autres » stands for these objects. Right when each is still in the focus's
  working set after the turn.
- Always: no repeated fetch. A turn never calls the same tool with the same arguments twice (a follow-up code
  already read is not read again by the model). Each turn re-reads its subject on purpose (fresh data), so
  this is counted within a turn, not across turns.

Offline here: `make test` loads, validates and scores the scripts on hand-made transcripts and drives
`run_script` on the fake chat model (`api/tests/test_eval_focus.py`). Not run live yet: the lead wires it
into `run.py` when the owner asks for a measured Focus row.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, cast

import yaml
from scoring import HERE, PAGES, PREFETCH_PREFIX, Call

from app.assistant.checks.oracles import Bound, Facts, Unresolved, render_text, resolve_all
from app.assistant.refs import RefError, parse_ref

if TYPE_CHECKING:
    from app.assistant.graph.state import AssistantContext, PageContext

FOCUS = HERE / "focus.yaml"
MIN_TURNS, MAX_TURNS = 2, 4
Object = tuple[str, int | str]  # (type, id), as the focus's stats and a selection hold them


# ── The scripts ─────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Turn:
    say: str  # as the PO types it; `{name.field}` filled from a binding at run time
    page: str | None = None  # the page the PO is on for this turn
    selection: str | None = None  # a binding selected on that page
    about: str | None = None  # the binding this turn is about (the first object it reads)
    subject: str | None = None  # the binding the focus's subject is after it
    others: tuple[str, ...] = ()  # the bindings « les autres » stands for


@dataclass(frozen=True)
class Script:
    id: str
    why: str  # what the script proves, in one line
    bind: Mapping[str, Mapping[str, Any]]
    turns: tuple[Turn, ...]


def _names(raw: Any, where: str) -> tuple[str, ...]:
    if raw is None:
        return ()
    if not isinstance(raw, list) or not all(isinstance(x, str) for x in raw):
        raise ValueError(f"{where}: expected a list of binding names")
    return tuple(raw)


def parse_turn(raw: Mapping[str, Any], bind: Mapping[str, Any], where: str) -> Turn:
    unknown = set(raw) - {"say", "page", "selection", "about", "subject", "others"}
    if unknown:
        raise ValueError(f"{where}: unknown keys {sorted(unknown)}")
    turn = Turn(
        say=str(raw["say"]).strip(),
        page=raw.get("page"),
        selection=raw.get("selection"),
        about=raw.get("about"),
        subject=raw.get("subject"),
        others=_names(raw.get("others"), f"{where}.others"),
    )
    if turn.page is not None and turn.page not in PAGES:
        raise ValueError(f"{where}: unknown page {turn.page!r}")
    if turn.selection is not None and turn.page is None:
        raise ValueError(f"{where}: a selection needs its page")
    for name in (turn.selection, turn.about, turn.subject, *turn.others):
        if name is not None and name not in bind:
            raise ValueError(f"{where}: {name!r} is not bound")
    if turn.subject is not None and turn.subject in turn.others:
        raise ValueError(f"{where}: {turn.subject!r} is the subject, not one of the others")
    return turn


def parse_script(raw: Mapping[str, Any]) -> Script:
    sid = str(raw["id"])
    bind = raw.get("bind") or {}
    for name, spec in bind.items():
        if not isinstance(spec, Mapping) or len(spec) != 1:
            raise ValueError(f"{sid}: binding {name!r} must name exactly one handle kind")
    turns = tuple(parse_turn(t, bind, f"{sid}.turns[{i}]") for i, t in enumerate(raw.get("turns") or []))
    if not MIN_TURNS <= len(turns) <= MAX_TURNS:
        raise ValueError(f"{sid}: a script has {MIN_TURNS} to {MAX_TURNS} turns, not {len(turns)}")
    if not any(t.about or t.subject or t.others for t in turns[1:]):
        raise ValueError(f"{sid}: no follow-up turn expects anything: the script proves nothing")
    return Script(id=sid, why=str(raw.get("why", "")).strip(), bind=bind, turns=turns)


def load_scripts(path: Path = FOCUS) -> list[Script]:
    scripts = [parse_script(raw) for raw in yaml.safe_load(path.read_text(encoding="utf-8"))]
    seen = Counter(s.id for s in scripts)
    if doubles := [i for i, n in seen.items() if n > 1]:
        raise ValueError(f"script ids used twice: {doubles}")
    return scripts


# ── What a right run does, on the state read ────────────────────────────────────────────────────────


@dataclass(frozen=True)
class TurnExpected:
    say: str
    page: str | None = None
    selection: Object | None = None
    about: Object | None = None
    subject: Object | None = None
    others: tuple[Object, ...] = ()


def object_of(bound: Bound, name: str) -> Object:
    """The one object a binding stands for: its screen selection, else its first cite's first id."""
    if bound.selection is not None:
        return bound.selection
    if bound.cites and bound.cites[0].ids:
        return (bound.cites[0].type, bound.cites[0].ids[0])
    raise Unresolved(f"{name} stands for no single object")


def expect_script(script: Script, facts: Facts) -> list[TurnExpected]:
    """Every turn's text and expectations on these facts; `Unresolved` when they lack an object."""
    bound = resolve_all(script.bind, facts, where=script.id)

    def obj(name: str | None) -> Object | None:
        return None if name is None else object_of(bound[name], name)

    return [
        TurnExpected(
            say=render_text(t.say, bound),
            page=t.page,
            selection=obj(t.selection),
            about=obj(t.about),
            subject=obj(t.subject),
            others=tuple(object_of(bound[n], n) for n in t.others),
        )
        for t in script.turns
    ]


# ── What a turn did, and its score (pure) ───────────────────────────────────────────────────────────


@dataclass(frozen=True)
class TurnRecord:
    calls: tuple[Call, ...]  # the turn's tool calls, in order, code's prefetch marked `auto`
    focus: Mapping[str, Any]  # the run's stats["focus"]: {primary, working_set, skill}


def calls_of(events: Sequence[Mapping[str, Any]]) -> tuple[Call, ...]:
    """A turn's tool calls from its events (`tool_call`; `auto` or a `pre-` id: written by code)."""
    return tuple(
        Call(
            str(e["name"]),
            dict(e.get("args") or {}),
            bool(e.get("auto")) or str(e.get("id") or "").startswith(PREFETCH_PREFIX),
        )
        for e in events
        if e.get("type") == "tool_call"
    )


def _object(raw: Mapping[str, Any] | None) -> Object | None:
    return None if raw is None else (str(raw["type"]), raw["id"])


def read_objects(calls: Sequence[Call]) -> list[Object]:
    """The objects `get_object` read, in order (an argument it refused is skipped)."""
    out: list[Object] = []
    for c in calls:
        if c.name != "get_object":
            continue
        try:
            ref = parse_ref(str(c.args.get("ref", "")))
        except RefError:
            continue
        out.append((ref.type, ref.id))
    return out


def repeated(calls: Sequence[Call]) -> int:
    """Calls that repeat an earlier one of the turn: same tool, same arguments."""
    keys = Counter((c.name, repr(sorted(c.args.items()))) for c in calls)
    return sum(n - 1 for n in keys.values())


@dataclass(frozen=True)
class TurnScore:
    checked: bool  # the turn expects an object (`about`, `subject` or `others`)
    right: bool  # every expectation met (True when there is none)
    repeated: int
    why: tuple[str, ...] = ()  # what went wrong, plainly


def score_turn(expected: TurnExpected, record: TurnRecord) -> TurnScore:
    primary = _object(record.focus.get("primary"))
    working = [o for raw in record.focus.get("working_set") or () if (o := _object(raw)) is not None]
    why: list[str] = []
    if expected.subject is not None and primary != expected.subject:
        why.append(f"subject {primary} instead of {expected.subject}")
    if expected.about is not None:
        read = read_objects(record.calls)
        if read and read[0] != expected.about:
            why.append(f"read {read[0]} first instead of {expected.about}")
    for other in expected.others:
        if other not in working:
            why.append(f"{other} missing from « les autres »")
    again = repeated(record.calls)
    if again:
        why.append(f"{again} repeated call(s)")
    return TurnScore(
        checked=expected.about is not None or expected.subject is not None or bool(expected.others),
        right=not why,
        repeated=again,
        why=tuple(why),
    )


@dataclass(frozen=True)
class ScriptScore:
    id: str
    turns: tuple[TurnScore, ...]

    @property
    def passed(self) -> bool:
        return all(t.right for t in self.turns)


def score_script(
    script_id: str, expected: Sequence[TurnExpected], records: Sequence[TurnRecord]
) -> ScriptScore:
    if len(expected) != len(records):
        raise ValueError(f"{script_id}: {len(records)} turns recorded for {len(expected)} expected")
    return ScriptScore(script_id, tuple(score_turn(e, r) for e, r in zip(expected, records, strict=True)))


def summary(scores: Sequence[ScriptScore]) -> dict[str, int]:
    """The layer's numbers, counted by code: scripts passed, checked turns right, repeated calls."""
    checked = [t for s in scores for t in s.turns if t.checked]
    return {
        "scripts": len(scores),
        "passed": sum(s.passed for s in scores),
        "turns_checked": len(checked),
        "turns_right": sum(t.right for t in checked),
        "repeated_calls": sum(t.repeated for s in scores for t in s.turns),
    }


# ── The driver: one script, René's real turns, one thread ───────────────────────────────────────────


def page_of(turn: TurnExpected) -> PageContext | None:
    from app.assistant.graph.state import PageContext

    if turn.page is None:
        return None
    selection = None if turn.selection is None else {"type": turn.selection[0], "id": turn.selection[1]}
    return PageContext.model_validate({"page": turn.page, "selection": selection})


class StatsLog(Protocol):
    """What `run_script` reads of a run log: each turn's stats by run id (`run.py`'s `MemoryRuns`)."""

    @property
    def stats(self) -> Mapping[int, Mapping[str, Any]]: ...


async def run_script(
    context: AssistantContext, runs: StatsLog, turns: Sequence[TurnExpected], thread_id: str
) -> list[TurnRecord]:
    """The script's turns on one thread, in order: what each did (its calls, its focus), read back."""
    from dataclasses import replace

    from app.assistant.turn import run_turn

    records: list[TurnRecord] = []
    for turn in turns:
        events: list[dict[str, Any]] = []

        async def emit(event: dict[str, Any], sink: list[dict[str, Any]] = events) -> None:
            sink.append(event)

        outcome = await run_turn(replace(context, emit=emit), thread_id, turn.say, page_of(turn))
        stats = runs.stats.get(outcome.run_id, {})
        records.append(TurnRecord(calls_of(events), cast(Mapping[str, Any], stats.get("focus") or {})))
    return records
