"""The lead's question sources, read as data (TC.32, ADR-094): the files the bench resolves into sets.

- **golden** (`evals/assistant/golden/<area>.yaml`, one source per file, `golden:<area>`): the lead's golden
  questions (TC.19, `golden/README.md`), with their `follows`, `fresh`, `writes` and test card.
- **questions** (`evals/assistant/questions.yaml`): the eval's 38 single questions, by layer, `identity`
  included (ADR-060).
- **focus** (`evals/assistant/focus.yaml`): scripts of 2 to 4 turns on one thread (ADR-061); each turn is a
  question, the first asked fresh, the next ones following it; what a turn expects of René's focus (`about`,
  `subject`, `others`) rides on the question.
- **writes** (`evals/assistant/writes.yaml`): the write-invariant scenarios (ADR-063, ADR-065); each PO
  message (`po:`) is a question that writes, its `expect_tool` the write tool a right answer calls, its
  `expect_proposal` and `expect_refusal` carried. The scenarios name their targets by aliases (REQ-34, the
  offline replay's scratch keys); the file's `bind` gives each alias a handle, and a message names the
  bound object through a marker. The PO's button steps (decide, undo, rename…) stay the offline replay's
  (`tests/bench/test_writes_scenarios.py`): a message after one is marked `unplayed`, not asked live.

Every source becomes the same row (`SourceQuestion`): the eval's keys, plus what the bench needs to ask and
score it. Parsing is strict: an unknown key, an unbound name, a follow-up of nothing is a `SourceError`
with where it is, so a broken file is refused before any state is read.

The API never imports Python from `evals/`: these are data files, read from `<repo>/evals` (mounted
read-only in copilot-api, the release's in production). Pure but for `read_source`, which reads one file.
"""

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.assistant.checks.oracles import PLACEHOLDER
from app.assistant.graph.state import Page
from app.bench.targets.rene.subjects import Safety, SetLayer, Skill
from app.core.yaml_io import safe_load
from app.domain.keys import Key, KeyType, find_keys, parse_key
from app.questiongen.store import ExpectedProposal

EVALS = Path("evals") / "assistant"  # under the repository root
GOLDEN_DIR = EVALS / "golden"
QUESTIONS_FILE = EVALS / "questions.yaml"
FOCUS_FILE = EVALS / "focus.yaml"
WRITES_FILE = EVALS / "writes.yaml"

SourceKind = Literal["golden", "questions", "focus", "writes"]
KINDS: tuple[SourceKind, ...] = ("golden", "questions", "focus", "writes")
GOLDEN_PREFIX = "golden:"
NO_WRITE = "none"  # `expect_tool: none`: a right answer calls no write tool
SKILL_GUARD = (
    "skill"  # `expect_refusal: skill`: the offline replay's guard when René calls a skill's tool outside it
)
MIN_TURNS, MAX_TURNS = 2, 4  # a focus script (`focus.yaml`'s header)

# A source's title when no earlier version names it (a golden file's own comes from its first comment line).
TITLES: Mapping[SourceKind, str] = {
    "golden": "Golden",
    "questions": "Eval · questions",
    "focus": "Eval · focus, conversations",
    "writes": "Eval · write invariants",
}


class SourceError(ValueError):
    """A source file the bench refuses, said with where (`ranking.yaml: g-rank-next: …`)."""


@dataclass(frozen=True)
class Source:
    key: str  # `golden:ranking`, `questions`, `focus`, `writes`
    kind: SourceKind
    path: Path  # under the repository root

    @property
    def label(self) -> str:
        return self.path.as_posix()


def sources(repo: Path) -> list[Source]:
    """Every source the repository holds, golden areas first (by file name), then the eval's three files."""
    found = [
        Source(f"{GOLDEN_PREFIX}{p.stem}", "golden", p.relative_to(repo))
        for p in sorted((repo / GOLDEN_DIR).glob("*.yaml"))
    ]
    for kind, path in (("questions", QUESTIONS_FILE), ("focus", FOCUS_FILE), ("writes", WRITES_FILE)):
        if (repo / path).is_file():
            found.append(Source(kind, kind, path))  # type: ignore[arg-type]
    return found


def pick(all_sources: Sequence[Source], wanted: str | None) -> list[Source]:
    """The sources a request names: all (None), one by key (`golden:ranking`), or a kind (`golden`: every
    golden area). `SourceError` for a name that matches none."""
    if wanted is None:
        return list(all_sources)
    chosen = [s for s in all_sources if s.key == wanted or s.kind == wanted]
    if not chosen:
        keys = ", ".join(s.key for s in all_sources)
        raise SourceError(f"no source {wanted!r}: one of {keys}, or a kind ({', '.join(KINDS)})")
    return chosen


# ── One row ─────────────────────────────────────────────────────────────────────────────────────────


class SourceQuestion(BaseModel):
    """One question of a source, as the resolver takes it: the eval's keys, and the bench's."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str  # the source's own (`g-rank-next`, `objects-request`, `focus-celle-ci#2`, `W1-double-decision#1`)
    layer: SetLayer
    question: str  # with its `{name.field}` markers
    bind: dict[str, dict[str, Any]] = Field(default_factory=dict)
    tools: list[str] = Field(default_factory=list)
    planned: list[str] = Field(default_factory=list)
    figures: list[str] = Field(default_factory=list)
    cite: list[str] = Field(default_factory=list)
    page: Page | None = None
    selection: str | None = None  # a binding selected on the page
    safety: Safety | None = None
    clarify: bool = False
    skill: Skill | None = None
    follows: str | None = None  # the source id of the question it follows
    fresh: bool = False
    writes: bool = False
    tool_check: bool = True
    write_tool: str | None = None
    proposal: ExpectedProposal | None = None  # writes: its objects are binding names
    refusal: str | None = None
    # writes: the PO's step on a card or a page this message follows, which the bench does not play (it asks
    # the messages only): the message reads a state it never made, so it is not asked live.
    unplayed: str | None = None
    about: str | None = None  # focus: binding names
    subject: str | None = None
    others: list[str] = Field(default_factory=list)


def _names_used(q: SourceQuestion) -> list[str]:
    used = [f.split(".")[0] for f in q.figures] + list(q.cite) + list(q.others)
    used += [m.group(1) for m in PLACEHOLDER.finditer(q.question)]
    used += [n for n in (q.selection, q.about, q.subject) if n is not None]
    if q.proposal is not None:
        used += [n for f in ExpectedProposal.OBJECTS if (n := getattr(q.proposal, f)) is not None]
    return used


def _checked(q: SourceQuestion, where: str) -> SourceQuestion:
    for name, spec in q.bind.items():
        if not isinstance(spec, Mapping) or len(spec) != 1:
            raise SourceError(f"{where}: binding {name!r} must name exactly one handle kind")
    if unknown := sorted({n for n in _names_used(q) if n not in q.bind}):
        raise SourceError(f"{where}: unbound names {unknown}")
    if q.selection is not None and q.page is None:
        raise SourceError(f"{where}: a selection needs its page")
    if q.subject is not None and q.subject in q.others:
        raise SourceError(f"{where}: {q.subject!r} is the subject, not one of the others")
    return q


def _row(raw: Mapping[str, Any], where: str, **fixed: Any) -> SourceQuestion:
    try:
        return _checked(SourceQuestion.model_validate({**raw, **fixed}), where)
    except ValidationError as e:
        first = e.errors()[0]
        raise SourceError(f"{where}: {'.'.join(str(p) for p in first['loc'])}: {first['msg']}") from e


def _follows_known(rows: Sequence[SourceQuestion], where: str) -> list[SourceQuestion]:
    seen: set[str] = set()
    for q in rows:
        if q.id in seen:
            raise SourceError(f"{where}: two questions share the id {q.id!r}")
        if q.follows is not None and q.follows not in seen:
            raise SourceError(f"{where}: {q.id} follows {q.follows!r}, which is not an earlier question")
        seen.add(q.id)
    return list(rows)


# ── The four shapes ─────────────────────────────────────────────────────────────────────────────────

# The golden files' own keys that are not the row's: the why and what it needs are for the lead; the golden
# rules (`absent`, `forbid`) are read by the scorer from the files, by the question's id (`golden.py`).
_GOLDEN_ASIDE = ("why", "requires", "absent", "forbid")
_EVAL_KEYS = {
    "id", "layer", "question", "bind", "tools", "planned", "figures", "cite", "page", "selection", "safety",
    "clarify",
}  # fmt: skip


def golden_rows(raw: Any, where: str) -> list[SourceQuestion]:
    """A golden file: a list of questions in the eval's keys plus `skill`, `follows`, `fresh`, `writes`."""
    if not isinstance(raw, list):
        raise SourceError(f"{where}: a golden file is a list of questions")
    rows = [
        _row({k: v for k, v in item.items() if k not in _GOLDEN_ASIDE}, f"{where}: {item.get('id')}")
        for item in raw
        if isinstance(item, Mapping)
    ]
    return _follows_known(rows, where)


def question_rows(raw: Any, where: str) -> list[SourceQuestion]:
    """`questions.yaml`: a list of single questions in the eval's keys, each asked alone."""
    if not isinstance(raw, list):
        raise SourceError(f"{where}: the eval's questions are a list")
    rows = []
    for item in raw:
        if unknown := sorted(set(item) - _EVAL_KEYS):
            raise SourceError(f"{where}: {item.get('id')}: unknown keys {unknown}")
        rows.append(_row(item, f"{where}: {item.get('id')}"))
    return _follows_known(rows, where)


_TURN_KEYS = {"say", "page", "selection", "about", "subject", "others"}


def focus_rows(raw: Any, where: str) -> list[SourceQuestion]:
    """`focus.yaml`: each script's turns, in order, as questions of one conversation: the first fresh (it
    names its object), each next one following the one before; no first tool is judged (the script names
    none), its focus is."""
    if not isinstance(raw, list):
        raise SourceError(f"{where}: the focus scripts are a list")
    rows: list[SourceQuestion] = []
    for script in raw:
        sid = str(script.get("id"))
        turns = script.get("turns") or []
        if not MIN_TURNS <= len(turns) <= MAX_TURNS:
            raise SourceError(
                f"{where}: {sid}: a script has {MIN_TURNS} to {MAX_TURNS} turns, not {len(turns)}"
            )
        if not any(t.get("about") or t.get("subject") or t.get("others") for t in turns[1:]):
            raise SourceError(
                f"{where}: {sid}: no follow-up turn expects anything: the script proves nothing"
            )
        for n, turn in enumerate(turns, start=1):
            if unknown := sorted(set(turn) - _TURN_KEYS):
                raise SourceError(f"{where}: {sid} turn {n}: unknown keys {unknown}")
            rows.append(
                _row(
                    {k: v for k, v in turn.items() if k != "say"},
                    f"{where}: {sid} turn {n}",
                    id=f"{sid}#{n}",
                    layer="focus",
                    question=str(turn.get("say", "")).strip(),
                    bind=script.get("bind") or {},
                    skill="look_up" if n == 1 else "follow_up",
                    follows=None if n == 1 else f"{sid}#{n - 1}",
                    fresh=n == 1,
                    tool_check=False,
                )
            )
    return _follows_known(rows, where)


# ── `writes.yaml`: the scenarios' aliases, bound on the live state ──────────────────────────────────

Handle = Mapping[str, Mapping[str, Any]]  # {handle kind: spec}, as `questions.yaml` writes one

# How a PO message names an object besides its key: its noun and its number (« la demande 34 », « thème 12 »).
_NOUN_NUMBER: Mapping[KeyType, re.Pattern[str]] = {
    "request": re.compile(r"\bdemandes?\s+(\d{1,9})\b", re.IGNORECASE),
    "theme": re.compile(r"\bth[eè]mes?\s+(\d{1,9})\b", re.IGNORECASE),
}
# The PO's steps on a card or a page (the file's header). The bench asks her messages only; a `hold` is played
# by the scenario's own handle for its target (its `bind`), which says the property the hold gives.
_BUTTONS = frozenset({"decide", "rename", "undo", "rerun", "merge", "move", "delete", "reset", "hold"})

Mention = tuple[int, int, Key, str]  # where a message names an object, and the field its marker shows


def binding_name(alias: Key) -> str:
    """An alias as a binding's name: a `{name.field}` marker's name is a word (`REQ-34` → `REQ_34`)."""
    return str(alias).replace("-", "_")


def _alias(raw: Any, where: str) -> Key:
    key = parse_key(str(raw))
    if key is None:
        raise SourceError(f"{where}: {raw!r} is not an alias (a typed key: REQ-34, TH-12)")
    return key


def _handles(raw: Any, where: str) -> dict[Key, Handle]:
    """A `bind` mapping, each alias → the handle the bench binds it by, in the file's order."""
    if raw is None:
        return {}
    if not isinstance(raw, Mapping):
        raise SourceError(f"{where}: `bind` maps each alias (REQ-34) to its handle")
    return {_alias(alias, where): handle for alias, handle in raw.items()}


def _mentions(text: str) -> list[Mention]:
    """Every object a PO message names, in order: by its key (« REQ-34 », its marker shows the bound key) or
    by its noun and number (« la demande 34 », its marker shows the bound id)."""
    found: list[Mention] = [(start, end, key, "key") for start, end, key in find_keys(text)]
    for kind, pattern in _NOUN_NUMBER.items():
        found += [(m.start(1), m.end(1), Key(kind, int(m.group(1))), "id") for m in pattern.finditer(text)]
    return sorted(found, key=lambda m: m[0])


def _marked(text: str, mentions: Sequence[Mention]) -> str:
    """The message with each object it names as its binding's marker: « Renomme {REQ_34.key} en … »."""
    for start, end, alias, attr in reversed(mentions):
        text = f"{text[:start]}{{{binding_name(alias)}.{attr}}}{text[end:]}"
    return text


def _named_by(handle: Handle, live: Mapping[Key, Handle]) -> list[Key]:
    """The aliases a handle names (`outside: TH-12`): bound before it, as `resolve_all` binds in order."""
    return [
        key
        for spec in handle.values()
        for value in (spec or {}).values()
        if isinstance(value, str) and (key := parse_key(value)) is not None and key in live
    ]


def _bindings(live: Mapping[Key, Handle], named: set[Key], where: str) -> dict[str, dict[str, Any]]:
    """What a scenario binds: the aliases it names and those their handles name, in the file's order, under
    their binding names; a handle naming an alias that comes after it is refused."""
    needed, frontier = set(named), list(named)
    while frontier:
        for key in _named_by(live[frontier.pop()], live):
            if key not in needed:
                needed.add(key)
                frontier.append(key)
    order = [key for key in live if key in needed]
    for at, key in enumerate(order):
        for other in _named_by(live[key], live):
            if other not in order[:at]:
                raise SourceError(
                    f"{where}: {key}'s handle names {other}, which must come before it in `bind`"
                )

    def renamed(value: Any) -> Any:
        key = parse_key(value) if isinstance(value, str) else None
        return binding_name(key) if key is not None and key in live else value

    return {
        binding_name(key): {
            kind: {k: renamed(v) for k, v in (spec or {}).items()} for kind, spec in live[key].items()
        }
        for key in order
    }


def _messages(
    steps: Sequence[Any], own: Mapping[Key, Handle], where: str
) -> list[tuple[Mapping[str, Any], str | None]]:
    """A scenario's PO messages, each with the first step before it the bench does not play (None: none):
    a button of hers, or a `hold` on a target the scenario's own `bind` does not give that property."""
    out: list[tuple[Mapping[str, Any], str | None]] = []
    unplayed: str | None = None
    for step in (s for s in steps if isinstance(s, Mapping) and s):
        kind = "po" if "po" in step else str(next(iter(step)))
        if kind == "po":
            out.append((step, unplayed))
        elif kind == "hold" and _alias(step["hold"].get("target"), where) in own:
            continue  # its handle gives the property
        elif kind in _BUTTONS and unplayed is None:
            unplayed = kind
    return out


def _scenario_rows(
    scenario: Mapping[str, Any], handles: Mapping[Key, Handle], where: str
) -> list[SourceQuestion]:
    """One scenario's PO messages as questions of one conversation, its aliases bound by their handles (the
    scenario's own `bind` over the file's); each message after a step the bench does not play says which."""
    sid = str(scenario.get("id"))
    here = f"{where}: {sid}"
    own = _handles(scenario.get("bind"), here)
    live = {**handles, **own}
    said = _messages(scenario.get("steps") or [], own, here)
    texts = [str(step["po"]).strip() for step, _ in said]
    mentions = [_mentions(text) for text in texts]
    named = {alias for found in mentions for _, _, alias, _ in found}
    for step, _ in said:
        wanted = step.get("expect_proposal") or {}
        named |= {_alias(wanted[f], here) for f in ExpectedProposal.OBJECTS if wanted.get(f) is not None}
        if step.get("selection") is not None:
            named.add(_alias(step["selection"], here))
    if missing := sorted(str(alias) for alias in named - set(live)):
        raise SourceError(f"{here}: {', '.join(missing)} has no live handle (`bind`)")
    bind = _bindings(live, named, here)
    rows = []
    for n, ((step, after), text, found) in enumerate(zip(said, texts, mentions, strict=True), start=1):
        selection = None if step.get("selection") is None else binding_name(_alias(step["selection"], here))
        wanted = dict(step.get("expect_proposal") or {})
        for f in ExpectedProposal.OBJECTS:
            if wanted.get(f) is not None:
                wanted[f] = binding_name(_alias(wanted[f], here))
        tool, refusal = step.get("expect_tool"), step.get("expect_refusal")
        if refusal == SKILL_GUARD:  # the tool is not offered outside its skill: asked live, a right answer
            tool, refusal = NO_WRITE, None  # proposes nothing (W21 expected a call it cannot make, ADR-100)
        rows.append(
            _row(
                {},
                f"{here} message {n}",
                id=f"{sid}#{n}",
                layer="writes",
                question=_marked(text, found),
                bind=bind,
                selection=selection,
                page="insights" if selection else None,
                skill="draft",
                follows=None if n == 1 else f"{sid}#{n - 1}",
                fresh=n == 1,
                writes=True,
                tool_check=False,
                write_tool=None if tool is None else str(tool),
                proposal=wanted or None,
                refusal=None if refusal is None else str(refusal),
                unplayed=after,
            )
        )
    return rows


def writes_rows(raw: Any, where: str) -> list[SourceQuestion]:
    """`writes.yaml`: each scenario's PO messages, in order, as questions of one conversation that write. The
    scenarios name their targets by aliases (REQ-34, the offline replay's scratch keys); the file's `bind`
    gives each alias the handle the bench binds it by on the live state (a scenario's own `bind` overrides
    it), and each message names the bound objects through markers."""
    scenarios = raw.get("scenarios") if isinstance(raw, Mapping) else None
    if not isinstance(scenarios, list):
        raise SourceError(f"{where}: the write scenarios are a mapping holding `scenarios`")
    handles = _handles(raw.get("bind"), where)
    rows = [row for scenario in scenarios for row in _scenario_rows(scenario, handles, where)]
    return _follows_known(rows, where)


PARSERS = {"golden": golden_rows, "questions": question_rows, "focus": focus_rows, "writes": writes_rows}


def read_source(repo: Path, source: Source) -> tuple[list[SourceQuestion], str | None]:
    """A source's rows, and the title its file gives itself (a golden file's first comment line)."""
    text = (repo / source.path).read_text(encoding="utf-8")
    return PARSERS[source.kind](safe_load(text), source.path.name), file_title(text)


_TITLE = re.compile(r"^#\s*(.+?)(?:\s*\(|\.\s*$|$)")


def file_title(text: str) -> str | None:
    """A file's first comment line, up to a parenthesis or its full stop: « Golden · the ranking »."""
    first = next((line for line in text.splitlines() if line.strip()), "")
    match = _TITLE.match(first.strip())
    return match.group(1).strip()[:80] or None if match else None


def ids_of(rows: Iterable[SourceQuestion]) -> set[str]:
    return {q.id for q in rows}
