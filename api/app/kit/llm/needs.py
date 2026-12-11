"""What each graph needs from a model (ADR-121), and the guard on an assignment.

The host declares its graphs' needs in one call (`declare`, René: `console/catalog.py`): a graph that calls
tools needs a model whose verification passed the tool call and the two-round tool loop; one that reads
structured answers needs the json_schema step. The console refuses to assign a graph a model whose
verification did not pass its needs (`unmet`), and says why; a model never verified is refused too: « verify
it first », except a model of an environment provider (`source="env"`, owner, 2026-12-11): those ran the
product before the catalog existed, so they keep passing, shown « never » verified, until the owner verifies
them; a failed verification refuses them like any other.

A graph may also fit each of its calls in its model's window (`window`, René: the chat, ADR-061): a model
whose window is unknown runs on a fallback that may be too small. That need never refuses an assignment; the
console warns about it (the model's window is read from its provider, `windows.py`).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from app.kit.llm.catalog import ModelEntry, ProbeStep, ProviderEntry


@dataclass(frozen=True)
class GraphNeeds:
    tools: bool = False  # native tool calls, in a loop of two rounds at least
    json: bool = True  # structured answers (json_schema)
    window: bool = False  # fits each call in its model's window: an unknown one is warned about, not refused

    @property
    def steps(self) -> tuple[ProbeStep, ...]:
        """The probe steps a model must have passed."""
        return (*(("tool_call", "tool_loop") if self.tools else ()), *(("json_schema",) if self.json else ()))

    def words(self) -> str:
        return " and ".join(w for w, on in (("tools", self.tools), ("JSON", self.json)) if on) or "nothing"


STEP_WORDS: dict[ProbeStep, str] = {
    "tool_call": "a tool call",
    "tool_loop": "the two-round tool loop",
    "json_schema": "a JSON schema answer",
}

_declared: dict[str, GraphNeeds] = {}


def declare(needs: Mapping[str, GraphNeeds]) -> None:
    """The host's graphs and what each needs: one call at start-up, replacing what was declared before."""
    _declared.clear()
    _declared.update(needs)


def declared() -> dict[str, GraphNeeds]:
    return dict(_declared)


def needs_of(graph: str) -> GraphNeeds | None:
    return _declared.get(graph)


def unmet(
    needs: GraphNeeds, model: ModelEntry | None, catalog_id: str, provider: ProviderEntry | None = None
) -> str | None:
    """Why `model` cannot be assigned a graph that needs `needs`, or None (`model` None: not in the
    catalog). `provider` is the model's provider: an environment provider's model never verified passes."""
    if model is None:
        return f"{catalog_id} is not in the catalog: add it in Models"
    if not model.enabled:
        return f"{catalog_id} is disabled in Models"
    if not needs.steps:
        return None
    if model.verification is None:
        if provider is not None and provider.source == "env":
            return None  # trusted until first verified (owner, 2026-12-11)
        return f"{catalog_id} was never verified: verify it in Models (needs {needs.words()})"
    missing = [s for s in needs.steps if s not in model.verification.passed]
    if missing:
        failed = ", ".join(STEP_WORDS[s] for s in missing)
        return f"{catalog_id} did not pass {failed} at its last verification (needs {needs.words()})"
    return None
