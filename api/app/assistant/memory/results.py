"""Holds this turn's tool results to a limit (ADR-072, `budget.fit_levels`): the results budget, or less
when the call's window leaves less (`memory/fit.py`).

The newest result is sent whole; older ones are abridged to their facts (`budget.abridge`), then reduced to
their keys when even that does not fit. Only the model's window shortens the newest (its `ceiling`): abridged,
then a list's first rows that fit (`rows_cut`), then its keys; the turn goes on. A shortened result says so
in its own data, and its artifact keeps the data it now carries, so the answer's figure check reads what was
sent.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from langchain_core.messages import BaseMessage, ToolMessage

from app.assistant.memory.budget import ROWS, Level, abridge, fit_levels
from app.assistant.memory.history import message_tokens
from app.assistant.tools.tool import render_result, summary_line

# What a result the budget did not send whole says of itself (ADR-072): true whatever the call.
ABRIDGED_NOTE = (
    "résultat abrégé : chiffres gardés, citations et descriptions retirées pour tenir le budget de contexte"
)
KEYS_NOTE = (
    "résultat réduit à ses clés pour tenir le budget de contexte : ses chiffres ne sont pas dans ces données"
)
ABRIDGED = "abrege"  # the note's field in an abridged result
# What the newest result says when the model's window holds only its first rows: code counts them.
CUT_NOTE = (
    "résultat coupé pour tenir dans la fenêtre de contexte du modèle : {shown} lignes sur {total} montrées, "
    "chiffres gardés ; les autres ne sont pas dans ces données, relis-les par morceaux ou un objet à la fois"
)
CUT = "coupe"  # the note's field in a cut result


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


def rows_cut(result: ToolMessage, room: int) -> ToolMessage | None:
    """A list result abridged to its first rows that fit `room` tokens, its note saying how many of how many
    it shows. None: not a list, or not even one row fits."""
    facts = abridge(data_of(result))
    rows = facts.get(ROWS)
    if not isinstance(rows, list) or not rows:
        return None

    def first(n: int) -> ToolMessage:
        data = {**facts, ROWS: rows[:n]}
        return _shortened(result, data, {CUT: CUT_NOTE.format(shown=n, total=len(rows)), **data})

    shown, most = 0, len(rows)  # the most rows that fit, by halves: `shown` fits (zero rows: none)
    while shown < most:
        mid = (shown + most + 1) // 2
        shown, most = (mid, most) if message_tokens(first(mid)) <= room else (shown, mid - 1)
    return first(shown) if shown else None


def _newest_room(results: Sequence[ToolMessage], forms: Sequence[Level], ceiling: int) -> int:
    """What the window leaves the newest result once the older ones are sent in their forms."""
    older = zip(results[:-1], forms[:-1], strict=True)
    return ceiling - sum(message_tokens(SHORTEN[form](m)) for m, form in older)


def levels(results: Sequence[ToolMessage], limit: int, ceiling: int | None = None) -> list[Level]:
    """The form each of this turn's results is sent in (`budget.fit_levels`): a newest result the window
    reduced to its keys goes as its first rows instead when it is a list and some fit (`rows_cut`)."""
    sizes = [(message_tokens(m), message_tokens(abridged(m)), message_tokens(keys_only(m))) for m in results]
    forms = fit_levels(sizes, limit, ceiling)
    newest_keys = ceiling is not None and bool(forms) and forms[-1] == "keys"
    if newest_keys and rows_cut(results[-1], _newest_room(results, forms, ceiling or 0)) is not None:
        forms[-1] = "cut"
    return forms


@dataclass(frozen=True)
class Results:
    """This turn's messages after the question as a call sends them: each tool result whole, abridged or
    reduced to its keys (`forms`, oldest first), the calls they answer unchanged."""

    messages: list[BaseMessage]
    forms: list[Level]
    limit: int  # the tokens they were held to
    ceiling: int | None = None  # what the model's window left them (None: no window known)

    @property
    def tokens(self) -> int:
        return sum(message_tokens(m) for m in self.messages)

    @property
    def shortened(self) -> int:
        """How many results were not sent whole."""
        return sum(1 for form in self.forms if form != "whole")

    @property
    def tool_results(self) -> list[ToolMessage]:
        return [m for m in self.messages if isinstance(m, ToolMessage)]

    @property
    def window_cut(self) -> bool:
        """The model's window shortened the newest result (the budget never does)."""
        return bool(self.forms) and self.forms[-1] != "whole"

    def counts(self) -> dict[str, int]:
        """How many results went in each form (the run stats' `kept.results`); `cut` only when one was."""
        counts = {form: self.forms.count(form) for form in ("whole", "abridged", "keys")}
        return counts | ({"cut": 1} if "cut" in self.forms else {})


def fit_results(turn: Sequence[BaseMessage], limit: int, ceiling: int | None = None) -> Results:
    """This turn's messages held to `limit` tokens: the newest tool result whole, the older ones whole,
    abridged or reduced to their keys (`levels`); the newest shortened only past `ceiling`, the window's
    room for them. The calls they answer stay as they are (a provider refuses a call without its answer) and
    count in both: the results get what the calls leave."""
    results = [m for m in turn if isinstance(m, ToolMessage)]
    calls = sum(message_tokens(m) for m in turn if not isinstance(m, ToolMessage))
    room = None if ceiling is None else ceiling - calls
    forms = levels(results, limit - calls, room)
    sent = {id(m): SHORTEN[form](m) for m, form in zip(results, forms, strict=True) if form != "cut"}
    if forms and forms[-1] == "cut" and room is not None:
        newest = results[-1]
        sent[id(newest)] = rows_cut(newest, _newest_room(results, forms, room)) or keys_only(newest)
    fitted = [sent[id(m)] if isinstance(m, ToolMessage) else m for m in turn]
    return Results(fitted, forms, limit, ceiling)
