"""Reads from the turn's state what an answer may cite and write.

- `citable`: every object the thread showed, but a wiki or docs section only once a tool of this turn rendered
  it (ADR-072);
- `section_names`: each rendered section's heading and page, which a link to it must name;
- `allowed_figures`: the numbers an answer may write (rule 1), from the data it reads;
- `key_labels`: the label beside each key, so code can turn « Nom (ACC-05) » into the link it means.
"""

from collections.abc import Iterator, Mapping
from datetime import datetime
from decimal import Decimal
from typing import Any

from app.assistant.graph.state import AssistantState
from app.assistant.memory.fit import Fitted
from app.assistant.memory.focus import focus_of
from app.assistant.memory.history import TOOLS_USED, current, tool_results
from app.assistant.memory.results import data_of
from app.assistant.refs import SECTION_TYPES, ObjectRef, RefError, parse_ref
from app.assistant.tools.result import figures
from app.assistant.views import date_text, notes_text
from app.core.text_checks import numbers_in
from app.domain.keys import KEY_TYPES, Key


def allowed_figures(state: AssistantState, demo_now: datetime, sent: Fitted) -> set[Decimal]:
    """The numbers an answer may write: this turn's tool data as the answer call sends it (`sent`: whole or
    abridged, non-id fields), the earlier answers it sends, the question, the screen notes, the focus's labels
    and facts (never its keys), what happened since the last message (its counts, a run's key), the date.
    Never code's line for the left-out exchanges, nor the tools' lines under an earlier question: ids."""
    allowed: set[Decimal] = set()
    for result in sent.results.tool_results:
        artifact = result.artifact if isinstance(result.artifact, dict) else {}
        allowed |= figures(artifact.get("data", {}))
    for said in sent.history.messages:  # what was said and asked, not the summary's ids
        allowed |= numbers_in(str(said.content).split(TOOLS_USED)[0])
    allowed |= numbers_in(state.get("question", ""))
    allowed |= numbers_in(notes_text(state.get("notes", [])))
    allowed |= numbers_in(state.get("activity_block", ""))
    allowed |= figures([{"label": c.label, **dict(c.facts)} for c in focus_of(state).cards])
    allowed |= numbers_in(date_text(demo_now))
    return allowed


def citable(state: AssistantState) -> dict[str, list[int]]:
    """What an answer may cite (ADR-072): every object the thread showed (`seen`: the tools, the screen, the
    focus, the activity lines), but a wiki or docs section only when a tool of this turn rendered it. A
    section read in an earlier turn, or held by the focus, says nothing about this question, and a model
    allowed to cite it would give it as the source of an unrelated rule."""
    out = {k: list(v) for k, v in state.get("seen", {}).items() if k not in SECTION_TYPES}
    for result in tool_results(current(state.get("messages", []))):
        artifact = result.artifact if isinstance(result.artifact, dict) else {}
        for kind in SECTION_TYPES:
            if ids := artifact.get("refs", {}).get(kind):
                known = out.setdefault(kind, [])
                known.extend(i for i in ids if i not in known)
    return out


def _section_rows(data: object) -> Iterator[Mapping[str, Any]]:
    """Every row in a tool's data, at any depth, that carries a written `ref`."""
    if isinstance(data, Mapping):
        if isinstance(data.get("ref"), str):
            yield data
        for inner in data.values():
            yield from _section_rows(inner)
    elif isinstance(data, list):
        for inner in data:
            yield from _section_rows(inner)


def section_names(state: AssistantState) -> dict[ObjectRef, list[str]]:
    """The heading and the page of each section this turn's tools rendered, read by code from their rows
    (`ref`, `label`, `page`): what a link to a section must name (`wording_error`)."""
    names: dict[ObjectRef, list[str]] = {}
    for result in tool_results(current(state.get("messages", []))):
        for row in _section_rows(data_of(result)):
            try:
                ref = parse_ref(row["ref"], SECTION_TYPES)
            except RefError:
                continue
            said = [v for k in ("label", "page") if isinstance(v := row.get(k), str) and v]
            known = names.setdefault(ref, [])
            known.extend(v for v in said if v not in known)
    return {ref: said for ref, said in names.items() if said}


def key_labels(state: AssistantState) -> dict[Key, str]:
    """The label of each keyed object the focus holds and the thread's tools showed (their chips' words,
    `labels_of`): the names `linked_names` knows beside a key (ADR-075). The newest word wins: the focus's
    card first (read again when the object changed since the PO's last message, René logic 1), then the
    chips from the latest back, so a title the PO just changed never names its object."""
    found: dict[Key, str] = {}
    chips = [e for e in state.get("entries", []) if e.get("kind") == "tool"]
    said = [(k, v) for c in reversed(chips) for k, v in (c.get("summary", {}).get("labels") or {}).items()]
    cards = [(f"{c.ref.type}:{c.ref.id}", c.label) for c in focus_of(state).cards if c.label]
    for written, label in [*cards, *said]:
        try:
            ref = parse_ref(written)
        except RefError:
            continue
        if ref.type in KEY_TYPES and isinstance(ref.id, int):
            found.setdefault(Key(ref.type, ref.id), label)
    return found
