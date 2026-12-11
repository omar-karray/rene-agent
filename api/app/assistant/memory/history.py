"""Builds the conversation the model sees: earlier exchanges as question and answer, this turn in full.

Both transcripts stay whole in the checkpoint; this module computes the model's view per call. The last
`HISTORY_EXCHANGES` exchanges are sent within the history budget, each question followed by one line per tool
result of its turn (its keys, written by code under `TOOLS_USED`, never in the answer, which the model would
imitate). René's own answer follows as his message. An answer code wrote (a guided step, a question code
asked, a fallback: marked `CODE_AUTHOR` by `graph/events.say`) is never given as his: it goes under the PO's
message as a delimited note (`CODE_SAID`), and that exchange is that one message (rev 2 rule 3, ADR-112).
"""

import json
from collections.abc import Sequence

from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    ToolMessage,
)

from app.assistant.memory.budget import estimate_tokens, fit_newest
from app.assistant.tools.text import defuse
from app.assistant.tools.tool import summary_line

HISTORY_EXCHANGES = 6  # earlier exchanges the model sees, as question and answer
CODE_AUTHOR = "code"  # the `name` of a transcript message code wrote: never René's own words


# What René read for an earlier question, summarised by code to its ids, after that question. Never in the
# answer: a model imitates such lines in its own text as if it had called tools (ADR-075).
TOOLS_USED = "\n\n[lu par René pour cette question, noté par le code]\n"
# What code answered an earlier message itself, under that message: what the PO read, never René's words, so
# the model does not take code's outcomes (« C'est fait : … ») for things it said and did (thread 99da089d).
CODE_SAID = "\n\n[répondu par le code, pas par René ; la PO l'a lu]\n"
INTERRUPTED = "(réponse interrompue)"


def exchanges(messages: Sequence[BaseMessage]) -> list[list[BaseMessage]]:
    """The transcript cut at each PO message: one list per exchange, the PO's message first."""
    out: list[list[BaseMessage]] = []
    for m in messages:
        if isinstance(m, HumanMessage) or not out:
            out.append([])
        out[-1].append(m)
    return out


def _answer_of(exchange: Sequence[BaseMessage]) -> AIMessage | None:
    """The exchange's answer: its last message with text and no tool call, René's or code's; None if it
    stopped."""
    for m in reversed(exchange):
        if isinstance(m, AIMessage) and not m.tool_calls and isinstance(m.content, str) and m.content:
            return m
    return None


def written_by_code(message: BaseMessage) -> bool:
    """Whether a transcript message is a line code wrote (`graph/events.say`), not René's."""
    return isinstance(message, AIMessage) and message.name == CODE_AUTHOR


def tool_results(exchange: Sequence[BaseMessage]) -> list[ToolMessage]:
    """The exchange's tool results, in order."""
    return [m for m in exchange if isinstance(m, ToolMessage)]


def _summary(exchange: Sequence[BaseMessage]) -> str:
    """One line per tool result of the exchange: the tool, its count and its keys (`summary_line`)."""
    lines = []
    for m in tool_results(exchange):
        artifact = m.artifact if isinstance(m.artifact, dict) else {}
        lines.append(summary_line(m.name or "outil", artifact.get("count", 0), artifact.get("refs", {})))
    return "\n".join(lines)


def message_tokens(message: BaseMessage) -> int:
    """A message's estimated tokens: its text, plus its tool calls' arguments."""
    calls = message.tool_calls if isinstance(message, AIMessage) else []
    return estimate_tokens(str(message.content)) + (estimate_tokens(json.dumps(calls)) if calls else 0)


def _as_seen(exchange: Sequence[BaseMessage]) -> list[BaseMessage]:
    """An earlier exchange as the model sees it: the PO's message (with code's answer under it, then a line
    per tool result), then René's answer; code's answer makes it that one message."""
    answer = _answer_of(exchange)
    coded = answer is not None and written_by_code(answer)
    asked = str(exchange[0].content)
    if coded:
        assert answer is not None
        asked += f"{CODE_SAID}{defuse(str(answer.content))}"
    if tools := _summary(exchange):
        asked += f"{TOOLS_USED}{tools}"
    if coded:
        return [HumanMessage(asked)]
    return [HumanMessage(asked), AIMessage(INTERRUPTED if answer is None else str(answer.content))]


def earlier(messages: Sequence[BaseMessage], limit: int) -> tuple[list[BaseMessage], int]:
    """The earlier exchanges in the window (`_as_seen`): the newest that fit `limit` tokens (the history
    budget), and how many were left out."""
    window = [_as_seen(exchange) for exchange in exchanges(messages)[:-1][-(HISTORY_EXCHANGES - 1) :]]
    kept, cut = fit_newest(window, lambda seen: sum(message_tokens(m) for m in seen), limit)
    return [m for seen in kept for m in seen], cut


def current(messages: Sequence[BaseMessage]) -> list[BaseMessage]:
    """This turn's exchange: the PO's last message and everything after it."""
    return exchanges(messages)[-1] if messages else []
