"""Defines a tool as the graph binds it (`Tool`), and how its result reads to the model.

`render_result` wraps a result's data in `<donnees_outil>` (rule 11). `summary_line` writes one line per
result, by key, for an earlier exchange and for the fallback answer.
"""

import json
import re
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal, cast

from pydantic import BaseModel

from app.assistant.refs import ObjectRef, RefError, RefType, parse_ref
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.result import ToolResult
from app.assistant.tools.rows import keys_of
from app.assistant.tools.text import defuse
from app.core.llm import ToolSpec


@dataclass(frozen=True)
class Tool:
    """One bound tool: its schema for the model, its runner, and what the graph needs to know of its data."""

    spec: ToolSpec
    # Each runner takes its own arguments model (a `BaseModel` subclass, validated against `spec.args`), so
    # the parameter is `Any`: a `Callable[[BaseModel, …]]` would refuse every runner by contravariance.
    run: Callable[[Any, ToolEnv], Awaitable[ToolResult]]
    # Its data holds customer words (quotes, summaries, justifications): after it, the turn's ids are no
    # longer trusted to pick a request for a story (`ToolEnv.draftable`), nor to move the focus.
    customer_text: bool = False
    # The calls of a `customer_text` tool that read none, by their arguments (`search` over requests or
    # themes: René's own titles, plan L2.5): what they show may still be written to this turn. None: every
    # call of a `customer_text` tool reads customer words.
    words_free: Callable[[Any], bool] | None = None
    # The objects it returns, for the focus (`memory/focus.py`, `after_tool`): its `refs` of this type, in
    # order (not the relations it also shows); "argument": the one object its `ref` argument names, read whole
    # (its data is the object's view: its card); "target": the object its `ref` argument names, acted on (its
    # data is not the object's: no card); "items": the rows of its `items`, by their key, whatever their type
    # (the v2 tools); None: a count, a rule, a catalogue, no object of its own.
    returns: RefType | Literal["argument", "target", "items"] | None = None

    @property
    def name(self) -> str:
        """The name the model calls the tool by."""
        return self.spec.name

    def reads_customer_text(self, args: BaseModel) -> bool:
        """Whether this call's result holds customer words (rule 11): then nothing it or a later call of the
        turn shows may be written to."""
        return self.customer_text and not (self.words_free is not None and self.words_free(args))

    def subjects(self, args: BaseModel, result: ToolResult) -> list[ObjectRef]:
        """The objects this call returned (the focus's « single object » or « list »)."""
        kind = self.returns
        if kind is None:
            return []
        if kind == "argument" or kind == "target":
            ref = getattr(args, "ref", None)
            assert isinstance(ref, str)  # a tool naming its object by argument has a `ref` (already checked)
            return [parse_ref(ref)]
        if kind == "items":
            return row_refs(result.data)
        return [ObjectRef(kind, i) for i in result.refs.get(kind, [])]


def row_refs(data: Mapping[str, Any]) -> list[ObjectRef]:
    """The objects a result's `items` rows are, by their key, in order, each once (a need's row is keyed by
    its feedback: two needs of one feedback are one object)."""
    items = data.get("items")
    found: list[ObjectRef] = []
    for row in items if isinstance(items, list) else []:
        key = row.get("ref") if isinstance(row, Mapping) else None
        try:
            ref = parse_ref(key) if isinstance(key, str) else None
        except RefError:
            ref = None
        if ref is not None and ref not in found:
            found.append(ref)
    return found


SEED_ALIAS = "aussi_nomme"  # a backlog item's seed key (BL-07) beside Plane's CAD key


def without_seed_keys(data: Any) -> Any:
    """`data` with every `aussi_nomme` left out, at any depth. A model shown « BL-07 » beside « CAD-7 »
    links the seed key (Gemma, golden bench 2026-12-09): it reads it only on a turn where the PO wrote one."""
    if isinstance(data, Mapping):
        return {k: without_seed_keys(v) for k, v in data.items() if k != SEED_ALIAS}
    if isinstance(data, list):
        return [without_seed_keys(v) for v in data]
    return data


def render_result(name: str, data: Mapping[str, Any]) -> str:
    """The tool's answer as the model reads it: JSON inside `<donnees_outil>` (rule 11). The name may be one
    the model made up (an unknown tool): only word characters stay; no `<` survives in the data."""
    safe = re.sub(r"[^\w-]", "_", name)[:64]
    return f'<donnees_outil nom="{safe}">\n{defuse(json.dumps(data, ensure_ascii=False))}\n</donnees_outil>'


def summary_line(name: str, count: int, refs: Mapping[str, Sequence[int]]) -> str:
    """One line per tool result, for an older exchange and the code-written fallback answer: what it showed,
    by key (« FB-3, FB-9 ; REQ-12 »)."""
    ids = " ; ".join(
        ", ".join(keys_of(cast(RefType, kind), values[:8])) for kind, values in refs.items() if values
    )
    return f"{name} : {count} résultat{'s' if count != 1 else ''}" + (f" ({ids})" if ids else "")
