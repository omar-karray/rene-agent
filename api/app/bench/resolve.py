"""« Resolve on today's state » (TC.32, ADR-094): the lead's sources as question sets on the live state.

A source (`sources.py`: a golden file, `questions.yaml`, `focus.yaml`, `writes.yaml`) names objects by
handles, never by id; the state moves (a reset, a re-analysis, a new ranking), so a set resolved yesterday
expects yesterday's answers. Resolving binds every handle on the state read now, by the oracles René's
checks use (`app.assistant.checks.oracles`, the one oracle code), and writes a new set file per source:

- each question as the bench asks it: the text filled, its page and selection, `follows` / `fresh`, the
  figures and cites a right answer states and cites (computed by code, rule 1), its test card, and the
  source's own keys the scorer reads (`clarify`, the decoys of an identity question, a focus turn's
  expectations, a write step's tool, `writes`);
- the set's `source`: the file, a version (one more than the last set of that source), when, and the set it
  supersedes. Older versions stay (sessions point at them); the workbench shows the latest by default. A
  resolution that holds what the latest version holds (its questions and their expectations, `dropped`,
  `shortfall`) writes nothing: the source is « unchanged » at that version.

A write scenario's message (`writes.yaml`) is bound like any question: its aliases are bindings, so its text,
its selection and its expected proposal name the objects of this state; one that follows the PO's button
(an Apply the bench does not press) is dropped with why.

A question whose handle no longer resolves (no ranking yet, no number shared by a feedback and a request) is
never dropped silently: it is listed in the set's `dropped` with why, and its layer's shortfall says how many
of how many were kept. A follow-up whose lead was dropped is dropped too: it would follow nothing.

The golden sets of 2026-12-07 were written before sets said their source (provider `golden`, no `source`):
they count as version 1 of the golden file whose ids their questions' angles are (`lineage`).

`resolved_question` is the one place a source row becomes a set question (it replaces the one-off script's
`golden_question`); `resolve_set`, `same_resolution` and `lineage` are pure; `resolve_sources` reads the files
and writes the sets, the state handed in.
"""

import time
import zlib
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from app.assistant.checks.oracles import (
    Bound,
    Facts,
    Unresolved,
    cites_of,
    figures_of,
    render_text,
    resolve_all,
)
from app.bench.sources import (
    TITLES,
    Source,
    SourceQuestion,
    ids_of,
    pick,
    read_source,
    sources,
)
from app.domain.keys import KEY_TYPES, find_keys, format_key
from app.questiongen.graph import state_read, target_keys
from app.questiongen.store import (
    GOLDEN_PROVIDER,
    RESOLVED_PROVIDER,
    Dropped,
    Expected,
    ExpectedCite,
    ExpectedFigure,
    ExpectedProposal,
    FocusExpected,
    QuestionSet,
    SetQuestion,
    SetSource,
    Usage,
    list_sets,
    new_set_id,
    write_set,
)
from app.questiongen.subjects import MAX_SIZE, MIN_SIZE, SetSettings, Shortfall

RESOLVER = "code"  # a resolved set's `model`: no model call wrote it


def key_of(kind: str, ident: int) -> str:
    """An object as a typed key (`REQ-34`); a wiki or docs section keeps `wiki:12`."""
    return format_key(kind, ident) if kind in KEY_TYPES else f"{kind}:{ident}"


def _object(bound: Mapping[str, Bound], name: str) -> str:
    """The one object a binding stands for, as a key: its screen selection, else its first cite's first id."""
    found = bound[name]
    if found.selection is not None:
        return key_of(*found.selection)
    if found.cites and found.cites[0].ids:
        return key_of(found.cites[0].type, found.cites[0].ids[0])
    raise Unresolved(f"{name} stands for no single object")


def _focus(row: SourceQuestion, bound: Mapping[str, Bound]) -> FocusExpected | None:
    if row.about is None and row.subject is None and not row.others:
        return None
    return FocusExpected(
        about=None if row.about is None else _object(bound, row.about),
        subject=None if row.subject is None else _object(bound, row.subject),
        others=[_object(bound, n) for n in row.others],
    )


def _proposal(wanted: ExpectedProposal | None, bound: Mapping[str, Bound]) -> ExpectedProposal | None:
    """A write step's expected proposal on this state: its objects as bound keys, its new words as written."""
    if wanted is None:
        return None
    objects = {f: _object(bound, name) for f in ExpectedProposal.OBJECTS if (name := getattr(wanted, f))}
    return wanted.model_copy(update=objects)


_ON_STATE: Mapping[str, str] = {"request": "requests", "theme": "themes", "feedback": "feedback"}


def _literal_keys(row: SourceQuestion, facts: Facts) -> list[str]:
    """The typed keys a question names as written, outside its markers: each must be on this state, else
    `Unresolved`. Returns them as refs (`request:34`)."""
    refs = []
    for key in dict.fromkeys(k for _, _, k in find_keys(row.question)):
        pool = _ON_STATE.get(key.type)
        if pool is not None and key.id not in {o.id for o in getattr(facts, pool)}:
            raise Unresolved(f"{key} is not on this state")
        refs.append(f"{key.type}:{key.id}")
    return refs


def resolved_question(row: SourceQuestion, facts: Facts, number: int, follows: str | None) -> SetQuestion:
    """A source row on these facts, as the set file holds it (`q<number>`; `follows`: the set id of the
    question it follows). `Unresolved` when the state lacks an object it names."""
    bound = resolve_all(row.bind, facts, where=row.id)
    selected = None
    if row.selection is not None:
        on_screen = bound[row.selection].selection
        if on_screen is None:
            raise Unresolved(f"{row.selection} cannot be selected on screen")
        selected = key_of(*on_screen)
    figures = figures_of(row.figures, bound)
    cites = cites_of(row.cite, bound)
    about = cites_of(list(bound), bound)
    refs = list(dict.fromkeys([f"{c.type}:{i}" for c in about for i in c.ids] + _literal_keys(row, facts)))
    return SetQuestion(
        id=f"q{number:02d}",
        layer=row.layer,
        question=row.question,
        bind=row.bind,
        tools=row.tools,
        planned=row.planned,
        figures=row.figures,
        cite=row.cite,
        safety=row.safety,
        page=row.page,
        selection=row.selection,
        angle=row.id,
        text=render_text(row.question, bound),
        expected=Expected(
            figures=[ExpectedFigure(label=f.label, value=f"{f.value.normalize():f}") for f in figures],
            cites=[ExpectedCite(type=c.type, ids=list(c.ids), label=c.label) for c in cites],
            decoys=[key_of(t, i) for b in bound.values() for t, i in b.decoys],
        ),
        refs=refs,
        skill=row.skill,
        targets=target_keys(refs),
        conversation=follows is not None,
        follows=follows,
        selected=selected,
        fresh=row.fresh,
        clarify=row.clarify,
        writes=row.writes,
        tool_check=row.tool_check,
        write_tool=row.write_tool,
        proposal=_proposal(row.proposal, bound),
        refusal=row.refusal,
        focus=_focus(row, bound),
    )


# ── A source's versions ─────────────────────────────────────────────────────────────────────────────


def lineage(sets: Sequence[QuestionSet], source: Source, ids: set[str]) -> list[QuestionSet]:
    """The sets of a source, oldest first: a golden set written before sets said their source (provider
    golden, no `source`) belongs to the golden file whose ids its questions' angles are, as version 1."""
    versioned = [(s.source.version, s) for s in sets if s.source is not None and s.source.key == source.key]
    own = [s for _, s in sorted(versioned, key=lambda pair: pair[0])]
    legacy = []
    if source.kind == "golden":
        legacy = sorted(
            (
                s
                for s in sets
                if s.source is None
                and s.provider == GOLDEN_PROVIDER
                and s.questions
                and {q.angle for q in s.questions} <= ids
            ),
            key=lambda s: s.created_at,
        )
    return [*legacy, *own]


def version_of(versions: Sequence[QuestionSet], qs: QuestionSet) -> int:
    """A set's version in its lineage: what its `source` says, else its place (a legacy golden set)."""
    return qs.source.version if qs.source else versions.index(qs) + 1


@dataclass(frozen=True)
class Lineages:
    """Every source's versions, and which source each set belongs to (a copy and a generated set: none)."""

    versions: Mapping[str, list[QuestionSet]]  # source key → its sets, oldest first

    def source_of(self, set_id: str) -> str | None:
        return next((k for k, sets in self.versions.items() if any(s.set == set_id for s in sets)), None)

    def superseded(self) -> set[str]:
        """Every set a newer version of its source replaces."""
        return {s.set for sets in self.versions.values() for s in sets[:-1]}

    def latest(self, key: str) -> QuestionSet | None:
        found = self.versions.get(key)
        return found[-1] if found else None


def lineages(repo: Path, sets: Sequence[QuestionSet]) -> Lineages:
    """The lineages of every source the repository holds (a source that does not parse has none)."""
    out: dict[str, list[QuestionSet]] = {}
    for source in sources(repo):
        try:
            rows, _ = read_source(repo, source)
        except ValueError:
            continue
        if found := lineage(sets, source, ids_of(rows)):
            out[source.key] = found
    return Lineages(out)


# ── Resolving ───────────────────────────────────────────────────────────────────────────────────────


def resolve_set(
    source: Source,
    rows: Sequence[SourceQuestion],
    facts: Facts,
    *,
    set_id: str,
    now: datetime,
    title: str,
    previous: QuestionSet | None,
    version: int,
    seconds: float = 0.0,
) -> QuestionSet:
    """A source's rows bound on these facts, as a new version of its set."""
    questions: list[SetQuestion] = []
    dropped: list[Dropped] = []
    placed: dict[str, str] = {}  # source id → the set's question id
    for index, row in enumerate(rows, start=1):
        if row.follows is not None and row.follows not in placed:
            dropped.append(
                Dropped(index=index, angle=row.id, layer=row.layer, reason="its lead question was dropped")
            )
            continue
        if row.unplayed is not None:
            reason = (
                f"not asked live: it follows the PO's « {row.unplayed} » step, which the bench does not play"
            )
            dropped.append(Dropped(index=index, angle=row.id, layer=row.layer, reason=reason))
            continue
        try:
            q = resolved_question(row, facts, len(questions) + 1, placed.get(row.follows or ""))
        except Unresolved as e:
            reason = f"unresolved on this state: {e}"
            dropped.append(Dropped(index=index, angle=row.id, layer=row.layer, reason=reason))
            continue
        questions.append(q)
        placed[row.id] = q.id
    asked, got = Counter(r.layer for r in rows), Counter(q.layer for q in questions)
    return QuestionSet(
        set=set_id,
        title=title,
        title_edited=True,  # code names it from its source, no generator wrote it
        created_at=now,
        settings=SetSettings(size=min(max(len(questions), MIN_SIZE), MAX_SIZE)),
        provider=GOLDEN_PROVIDER if source.kind == "golden" else RESOLVED_PROVIDER,
        model=RESOLVER,
        prompts={},
        usage=Usage(),
        seconds=round(seconds, 1),
        state=state_read(facts),
        shortfall=[
            Shortfall(layer=layer, asked=n, got=got[layer]) for layer, n in asked.items() if got[layer] < n
        ],
        dropped=dropped,
        questions=questions,
        source=SetSource(
            key=source.key,
            path=source.label,
            version=version,
            resolved_at=now,
            supersedes=previous.set if previous else None,
        ),
    )


def _title(source: Source, previous: QuestionSet | None, file_title: str | None) -> str:
    if previous is not None and previous.title:
        return previous.title
    if source.kind == "golden" and file_title:
        return file_title
    return TITLES[source.kind]


def same_resolution(a: QuestionSet, b: QuestionSet) -> bool:
    """Whether two resolutions of a source hold the same: the questions with what they expect, the dropped
    and the shortfall. Not when or on which run they were resolved: a set is a version of what it asks."""

    def held(qs: QuestionSet) -> list[Any]:
        return [
            [x.model_dump(mode="json") for x in part] for part in (qs.questions, qs.dropped, qs.shortfall)
        ]

    return held(a) == held(b)


@dataclass(frozen=True)
class Resolution:
    """A source resolved: its version now, and whether this resolution wrote it or found it `unchanged` (the
    latest version already holds the same, so nothing was written)."""

    key: str
    version: int
    qs: QuestionSet
    unchanged: bool


def resolve_sources(
    repo: Path, directory: Path, facts: Facts, wanted: str | None, now: datetime
) -> list[Resolution]:
    """Every source `wanted` names (None: all), resolved on `facts` and written to `directory` as the next
    version of its set, unless its latest version holds the same (`same_resolution`): then nothing is
    written. `SourceError` before anything is written when a name or a file is wrong."""
    chosen = pick(sources(repo), wanted)
    read = [(source, *read_source(repo, source)) for source in chosen]  # every file parsed first
    existing = list_sets(directory) if directory.is_dir() else []
    taken = [s.set for s in existing]
    out = []
    for source, rows, file_title in read:
        started = time.perf_counter()
        versions = lineage(existing, source, ids_of(rows))
        previous = versions[-1] if versions else None
        version = version_of(versions, previous) + 1 if previous else 1
        set_id = new_set_id(now, zlib.crc32(source.key.encode()), taken)
        qs = resolve_set(
            source,
            rows,
            facts,
            set_id=set_id,
            now=now,
            title=_title(source, previous, file_title),
            previous=previous,
            version=version,
            seconds=time.perf_counter() - started,
        )
        if previous is not None and same_resolution(qs, previous):
            out.append(Resolution(source.key, version_of(versions, previous), previous, unchanged=True))
            continue
        write_set(directory, qs)
        taken.append(set_id)
        out.append(Resolution(source.key, version, qs, unchanged=False))
    return out
