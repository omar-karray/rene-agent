"""Builds the conversation the model sees: earlier exchanges as question and answer, this turn in full.

Both transcripts stay whole in the checkpoint; this module computes the model's view per call. The newest
of the last `HISTORY_EXCHANGES` exchanges are sent within the history budget and the room the call's window
leaves them (`fit_history`); the older ones are one line written by code, never by a model (`omitted_line`:
how many, and the keys they named or cited, ADR-061). Each question sent is followed by one line per tool
result of its turn (its keys, written by code under `TOOLS_USED`, never in the answer, which the model would
imitate). René's own answer follows as his message. An answer code wrote (a guided step, a question code
asked, a fallback: marked `CODE_AUTHOR` by `graph/events.say`) is never given as his: it goes under the PO's
message as a delimited note (`CODE_SAID`), and that exchange is that one message (rev 2 rule 3, ADR-112).
"""

import json
from collections.abc import Sequence
from dataclasses import dataclass

from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    ToolMessage,
)

from app.assistant.memory.budget import estimate_tokens
from app.assistant.tools.text import defuse
from app.assistant.tools.tool import summary_line
from app.domain.keys import find_keys

HISTORY_EXCHANGES = 6  # earlier exchanges the model sees, as question and answer
MAX_OMITTED_KEYS = 8  # the keys the line for the left-out exchanges lists, the newest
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


def omitted_line(left_out: Sequence[Sequence[BaseMessage]]) -> str:
    """The one line, written by code, that stands for the earlier exchanges the call leaves out (ADR-061): how
    many, and the keys they named or cited (the PO's messages, the answers), the newest `MAX_OMITTED_KEYS`
    in the conversation's order. « (6 échanges plus anciens omis ; ils portaient sur REQ-12, FB-40) »."""
    written = [text for exchange in left_out for text in _written(exchange)]
    keys = list(dict.fromkeys(str(key) for text in written for _, _, key in find_keys(text)))
    keys = keys[-MAX_OMITTED_KEYS:]
    n = len(left_out)
    said = f"{n} échange plus ancien omis" if n == 1 else f"{n} échanges plus anciens omis"
    if keys:
        said += f" ; {'il portait' if n == 1 else 'ils portaient'} sur {', '.join(keys)}"
    return f"({said})"


def _written(exchange: Sequence[BaseMessage]) -> list[str]:
    """What the PO and the answer wrote in an exchange (not the tools' data): its first message, its
    answer."""
    answer = _answer_of(exchange)
    return [str(exchange[0].content), *([str(answer.content)] if answer is not None else [])]


@dataclass(frozen=True)
class History:
    """The earlier exchanges a call sends: the newest that fit, as the model sees them (`_as_seen`), and the
    line code wrote for the older ones (None when none was left out)."""

    messages: list[BaseMessage]
    line: str | None
    kept: int  # the exchanges sent
    omitted: int  # the exchanges the line stands for

    @property
    def tokens(self) -> int:
        """Its estimate: the exchanges sent and the line."""
        line = estimate_tokens(self.line) if self.line else 0
        return sum(message_tokens(m) for m in self.messages) + line


def fit_history(messages: Sequence[BaseMessage], limit: int, room: int | None = None) -> History:
    """The earlier exchanges of the transcript (all but this turn's), at most `HISTORY_EXCHANGES` - 1 of them,
    the newest that fit `limit` tokens (the history budget) with the line for the older ones. The newest
    exchange stays even over `limit`, as long as it fits `room` (what the call's window leaves the history,
    None: no window): the window, not the budget, is what drops it."""
    earlier = exchanges(messages)[:-1]
    seen = [_as_seen(exchange) for exchange in earlier]

    def history(k: int) -> History:
        kept = seen[len(seen) - k :] if k else []
        left_out = earlier[: len(earlier) - k]
        line = omitted_line(left_out) if left_out else None
        return History([m for s in kept for m in s], line, k, len(left_out))

    candidates = [history(k) for k in range(min(len(seen), HISTORY_EXCHANGES - 1), -1, -1)]
    cap = limit if room is None else min(limit, room)
    fitting = next((h for h in candidates if h.tokens <= cap), candidates[-1])
    if fitting.kept == 0 and len(candidates) > 1 and (room is None or candidates[-2].tokens <= room):
        return candidates[-2]  # the newest exchange, over the budget but within the window
    return fitting


def current(messages: Sequence[BaseMessage]) -> list[BaseMessage]:
    """This turn's exchange: the PO's last message and everything after it."""
    return exchanges(messages)[-1] if messages else []
