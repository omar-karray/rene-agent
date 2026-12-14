"""Fits one model call of the chat in its room (ADR-061): what code cuts, and in which order, before the call.

1. **The history** gives way first: the newest earlier exchanges that fit, the older ones replaced by one line
   written by code (`history.fit_history`, `history.omitted_line`);
2. **this turn's tool results**, with the room left: the newest whole, the older ones abridged, then reduced
   to their keys (`results.fit_results`, ADR-072, ADR-086); a newest result the window cannot hold even
   then is shortened too (abridged, its first rows, its keys), its note saying so;
3. **the focus** is held to its own limit when `prepare` renders it: here it is part of the fixed blocks.

Never cut: the instructions and the tools, the question; the newest tool result only when the window cannot
hold it (a result too big is cut, the turn goes on). The results first claim what they need within their own
budget, the history gets what is left within its own, then the results get all the history did not take.
Whether the call then fits is checked on the view as rendered (`budget.check_room`): a call still over its
room (its fixed blocks and tool calls alone are) fails the turn, in words, before anything is sent. The tool
rounds of a turn accumulate results: the fit runs before every call. Pure: no I/O, no model.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from langchain_core.messages import BaseMessage, HumanMessage, ToolMessage

from app.assistant.memory.budget import ContextBudget
from app.assistant.memory.history import History, current, fit_history
from app.assistant.memory.results import Results, fit_results


@dataclass(frozen=True)
class Fitted:
    """What one call sends of the conversation: its earlier exchanges and this turn's tool results."""

    history: History
    results: Results

    def cut(self) -> dict[str, int]:
        """What code cut, by block (the run stats' `cut`): exchanges left out, results not sent whole."""
        return {"history": self.history.omitted, "results": self.results.shortened}

    def kept(self) -> dict[str, object]:
        """What the call kept (the run stats' `kept`): the exchanges sent, how many results went in each form,
        the tokens the results were held to (`results_limit`), and the window's room for them when it
        shortened the newest (`results_ceiling`)."""
        ceiling = self.results.ceiling if self.results.window_cut else None
        return {
            "history": self.history.kept,
            "results": self.results.counts(),
            "results_limit": self.results.limit,
            **({} if ceiling is None else {"results_ceiling": ceiling}),
        }


def fit_call(
    messages: Sequence[BaseMessage], fixed: int, budget: ContextBudget, *, results_only: bool = False
) -> Fitted:
    """The history and this turn's results one call sends, for a call whose other blocks weigh `fixed` tokens
    (the instructions, the tools, the question and its blocks). `results_only`: the call reads the tool
    results alone, not the calls they answer (the answer, which binds no tool)."""
    turn = current(messages)[1:]
    if results_only:
        turn = [m for m in turn if isinstance(m, ToolMessage)]
    left = None if budget.fit is None else max(budget.fit.room - fixed, 0)
    need = fit_results(turn, budget.results, left).tokens
    history = fit_history(messages, budget.history, None if left is None else max(left - need, 0))
    ceiling = None if left is None else max(left - history.tokens, 0)
    limit = budget.results if ceiling is None else min(budget.results, ceiling)
    return Fitted(history, fit_results(turn, limit, ceiling))


def with_line(line: str | None, messages: Sequence[BaseMessage]) -> list[BaseMessage]:
    """`messages` with code's line for the left-out exchanges (if any) at the head of the first of the PO's
    messages: the oldest one the call sends, or her question when it sends none (no two user messages in a
    row: some chat templates refuse them)."""
    out = list(messages)
    if line is None:
        return out
    at = next(i for i, m in enumerate(out) if isinstance(m, HumanMessage))
    out[at] = HumanMessage(f"{line}\n\n{out[at].content}")
    return out
