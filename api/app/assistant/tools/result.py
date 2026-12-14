"""Defines what a tool returns (`ToolResult`) or refuses (`ToolError`), and what code reads off a result.

- `data`: compact JSON the model reads inside `<donnees_outil>`, numbers rounded as the screens show them,
  every object named by its typed key (rule 5, ADR-060);
- `refs`: the ids the result showed, by type: what the answer may cite;
- `figures`: the numbers of every non-id field (hard rule 1): what the answer may write; fields that name
  objects are `ref`, `…_ref`, `…_refs` (and `id`, `…_id`, `…_ids`), so the check knows them by name;
- `links`: the pages the PO's chips open, never in what the model reads;
- `labels_of`: the words the chips show beside a key, read by code from the rows' `label`.

A refusal the model should read (an unknown lens, a bug sent to `draft_story`, an object that does not exist)
is a `ToolError` in French naming the tool that would help; the graph hands it back as the tool's answer. So
is a search by meaning whose query cannot be embedded (`search_unavailable`, ADR-055).
"""

import logging
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from app.assistant.refs import (
    ObjectRef,
    RefError,
    Refs,
    RefType,
    parse_ref,
)
from app.core.embeddings import EmbeddingError, EmbeddingUnavailable
from app.core.text_checks import numbers_in

log = logging.getLogger(__name__)


class ToolError(Exception):
    """A refusal the model reads as the tool's answer (French), e.g. an unknown lens."""


SEARCH_DOWN = "la recherche par le sens est indisponible : le serveur de modèles ne répond pas"
SEARCH_MISCONFIGURED = "la recherche par le sens est indisponible : le modèle de vecteurs est mal configuré"


def search_unavailable(error: EmbeddingError, fallback: str) -> ToolError:
    """A search by meaning that cannot embed its query (ADR-055): what the model reads instead of hits, with
    what it can do without (`fallback`), never a failed turn. The cause stays in the API's log."""
    log.warning("search by meaning unavailable: %s", error)
    cause = SEARCH_DOWN if isinstance(error, EmbeddingUnavailable) else SEARCH_MISCONFIGURED
    return ToolError(f"{cause} ; {fallback}, et dis-le à la PO")


@dataclass(frozen=True)
class ToolResult:
    """One tool call's answer: the data the model reads and what code keeps beside it (the module's docstring
    lists the fields)."""

    data: dict[str, Any]
    refs: Refs = field(default_factory=dict)
    count: int = 0  # the chip's number: « 8 retours »
    story_id: int | None = None  # a draft the PO can decide on from the chat (approval card)
    proposal_id: int | None = None  # a proposal the PO decides on from the chat (its card, ADR-063)
    links: dict[str, str] = field(default_factory=dict)  # `backlog:17` → its page in Plane, for the chip
    # The filters a count or a list ran with, by name (`days`, `channel`, `theme`…; ADR-076): the PO's tool
    # row shows them, so a period carried over from the turn before is seen. None: no filters.
    filters: dict[str, Any] | None = None
    # A priority proposal's what-if, computed by code when proposed (`PreviewView` as JSON: the cut line
    # before and after, the features that move): the chat's card shows it under the proposal (TV.1).
    preview: dict[str, Any] | None = None
    # Rev 2 layer 4b (L5): the line code writes under a story card, by its code (`writes/story.py`'s
    # `StoryLine`: drafted, waiting, another), and a card René proposes on a story (edit, set aside, delete,
    # `writes/story_cards.py`), which the chat shows and the PO decides on with the story's own routes.
    story_line: dict[str, Any] | None = None
    story_proposal: dict[str, Any] | None = None
    bug_sheet_id: int | None = None  # a bug's sheet the PO decides on from the chat (its card, LB.2)

    def figures(self) -> set[Decimal]:
        """The numbers this result lets an answer write (`figures`)."""
        return figures(self.data)


def labels_of(data: object, refs: Refs) -> dict[str, str]:
    """The label of each object `refs` names, by `type:id`, from the first row of `data` that carries its key
    and a label (`keyed`), at any depth: what the chat's chips show beside a key (ADR-061, amended)."""
    wanted = {ObjectRef(kind, i) for kind, ids in refs.items() for i in ids}
    found: dict[str, str] = {}

    def walk(value: object) -> None:
        if isinstance(value, Mapping):
            key, label = value.get("ref"), value.get("label")
            if isinstance(key, str) and isinstance(label, str) and label:
                ref = _ref_or_none(key)
                if ref is not None and ref in wanted:
                    found.setdefault(f"{ref.type}:{ref.id}", label)
            for inner in value.values():
                walk(inner)
        elif isinstance(value, list):
            for inner in value:
                walk(inner)

    walk(data)
    return found


def _ref_or_none(key: str) -> ObjectRef | None:
    """The key parsed, or None for a `ref` field that holds no key."""
    try:
        return parse_ref(key)
    except RefError:  # a field named `ref` that is not a key
        return None


def _is_id_key(key: str) -> bool:
    """A field that names objects, not a figure: `ref`, `…_ref`, `…_refs` (keys), and the ids that remain."""
    return key in ("id", "ref") or key.endswith(("_id", "_ids", "_ref", "_refs"))


def figures(data: object, key: str = "") -> set[Decimal]:
    """Every number a tool result shows outside its id fields, including those inside its texts (a date, a
    rationale's « 12 comptes »): what an answer may write."""
    if _is_id_key(key):
        return set()
    if isinstance(data, bool) or data is None:
        return set()
    if isinstance(data, int | float):
        return {Decimal(str(data))}
    if isinstance(data, str):
        return numbers_in(data)
    if isinstance(data, Mapping):
        return set().union(*(figures(v, str(k)) for k, v in data.items())) if data else set()
    if isinstance(data, list | tuple):
        return set().union(*(figures(v, key) for v in data)) if data else set()
    return set()


def merge_refs(*parts: Mapping[RefType, Iterable[int]]) -> Refs:
    """The refs of several results as one, by type, each id once in first-seen order; empty types dropped."""
    out: Refs = {}
    for part in parts:
        for kind, ids in part.items():
            known = out.setdefault(kind, [])
            known.extend(i for i in ids if i not in known)
    return {k: v for k, v in out.items() if v}
