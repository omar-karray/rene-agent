"""Builds the conversation the model sees: earlier exchanges as question and answer, this turn in full.

Both transcripts stay whole in the checkpoint; this module computes the model's view per call. The last
`HISTORY_EXCHANGES` exchanges are sent as question and answer within the history budget, each question
followed by one line per tool result of its turn (its keys, written by code under `TOOLS_USED`, never in the
answer, which the model would imitate).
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
from app.assistant.tools.tool import summary_line

HISTORY_EXCHANGES = 6  # earlier exchanges the model sees, as question and answer


# What René read for an earlier question, summarised by code to its ids, after that question. Never in the
# answer: a model imitates such lines in its own text as if it had called tools (ADR-075).
TOOLS_USED = "\n\n[lu par René pour cette question, noté par le code]\n"


def exchanges(messages: Sequence[BaseMessage]) -> list[list[BaseMessage]]:
    """The transcript cut at each PO message: one list per exchange, the PO's message first."""
    out: list[list[BaseMessage]] = []
    for m in messages:
        if isinstance(m, HumanMessage) or not out:
            out.append([])
        out[-1].append(m)
    return out


def _answer_of(exchange: Sequence[BaseMessage]) -> str | None:
    """The exchange's answer: its last model message with text and no tool call; None if it stopped."""
    for m in reversed(exchange):
        if isinstance(m, AIMessage) and not m.tool_calls and isinstance(m.content, str) and m.content:
            return m.content
    return None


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


def earlier(messages: Sequence[BaseMessage], limit: int) -> tuple[list[BaseMessage], int]:
    """The earlier exchanges in the window, as question and answer, each question followed by a line per tool
    result of its turn (its ids, written by code: never in the answer, which the model would imitate); the
    newest that fit `limit` tokens (the history budget), and how many were left out. A stopped exchange with
    no answer says so."""
    pairs: list[tuple[BaseMessage, BaseMessage]] = []
    for exchange in exchanges(messages)[:-1][-(HISTORY_EXCHANGES - 1) :]:
        question = exchange[0]
        answer = _answer_of(exchange) or "(réponse interrompue)"
        tools = _summary(exchange)
        asked = f"{question.content}{TOOLS_USED}{tools}" if tools else str(question.content)
        pairs.append((HumanMessage(asked), AIMessage(answer)))
    kept, cut = fit_newest(pairs, lambda pair: message_tokens(pair[0]) + message_tokens(pair[1]), limit)
    return [m for pair in kept for m in pair], cut


def current(messages: Sequence[BaseMessage]) -> list[BaseMessage]:
    """This turn's exchange: the PO's last message and everything after it."""
    return exchanges(messages)[-1] if messages else []
