"""Holds this turn's tool results to the results budget (ADR-072, `budget.fit_levels`).

The newest result is sent whole; older ones are abridged to their facts (`budget.abridge`), then reduced to
their keys when even that does not fit. A shortened result says so in its own data, and its artifact keeps the
data it now carries, so the answer's figure check reads what was sent.
"""

from collections.abc import Callable, Sequence
from typing import Any

from langchain_core.messages import BaseMessage, ToolMessage

from app.assistant.memory.budget import ContextBudget, Level, abridge, fit_levels
from app.assistant.memory.history import current, message_tokens, tool_results
from app.assistant.tools.tool import render_result, summary_line

# What a result the budget did not send whole says of itself (ADR-072): true whatever the call.
ABRIDGED_NOTE = (
    "résultat abrégé : chiffres gardés, citations et descriptions retirées pour tenir le budget de contexte"
)
KEYS_NOTE = (
    "résultat réduit à ses clés pour tenir le budget de contexte : ses chiffres ne sont pas dans ces données"
)
ABRIDGED = "abrege"  # the note's field in an abridged result


def data_of(result: ToolMessage) -> dict[str, Any]:
    """A tool result's data, as its artifact holds it (empty when it holds none)."""
    artifact = result.artifact if isinstance(result.artifact, dict) else {}
    data = artifact.get("data")
    return data if isinstance(data, dict) else {}


def _shortened(result: ToolMessage, data: dict[str, Any], shown: dict[str, Any]) -> ToolMessage:
    """`result` sent as `shown`; `data`, what its figures are now (the answer's check reads the artifact)."""
    artifact = result.artifact if isinstance(result.artifact, dict) else {}
    return ToolMessage(
        render_result(result.name or "outil", shown),
        tool_call_id=result.tool_call_id,
        name=result.name,
        artifact={**artifact, "data": data},
    )


def abridged(result: ToolMessage) -> ToolMessage:
    """A result of this turn sent with its facts only (`budget.abridge`): its figures stay an
    answer's to write, its quotes and descriptions are gone, and its note says so (ADR-072)."""
    facts = abridge(data_of(result))
    return _shortened(result, facts, {ABRIDGED: ABRIDGED_NOTE, **facts})


def keys_only(result: ToolMessage) -> ToolMessage:
    """A result of this turn reduced to its keys, when even abridged results do not fit: its data is gone, so
    an answer may not write its figures."""
    artifact = result.artifact if isinstance(result.artifact, dict) else {}
    line = summary_line(result.name or "outil", artifact.get("count", 0), artifact.get("refs", {}))
    return _shortened(result, {}, {"resume": line, "note": KEYS_NOTE})


SHORTEN: dict[Level, Callable[[ToolMessage], ToolMessage]] = {
    "whole": lambda m: m,
    "abridged": abridged,
    "keys": keys_only,
}


def levels(results: Sequence[ToolMessage], limit: int) -> list[Level]:
    """The form each of this turn's results is sent in (`budget.fit_levels`)."""
    sizes = [(message_tokens(m), message_tokens(abridged(m)), message_tokens(keys_only(m))) for m in results]
    return fit_levels(sizes, limit)


def fit_results(turn: Sequence[BaseMessage], limit: int) -> tuple[list[BaseMessage], int]:
    """This turn's messages with its tool results held to `limit` tokens: the newest whole, the older ones
    whole, abridged or reduced to their keys (`levels`; the call each answers stays: a provider refuses a
    call without its answer). Returns the messages and how many results were not sent whole."""
    results = [m for m in turn if isinstance(m, ToolMessage)]
    level = dict(zip(map(id, results), levels(results, limit), strict=True))
    fitted = [SHORTEN[level[id(m)]](m) if isinstance(m, ToolMessage) else m for m in turn]
    return fitted, sum(1 for v in level.values() if v != "whole")


def turn_data(messages: Sequence[BaseMessage], budget: ContextBudget) -> tuple[list[ToolMessage], int]:
    """This turn's tool results within the results budget (the oldest summarised), and how many were."""
    fitted, cut = fit_results(tool_results(current(messages)), budget.results)
    return [m for m in fitted if isinstance(m, ToolMessage)], cut
