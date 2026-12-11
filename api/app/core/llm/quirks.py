"""A model's quirks (ADR-121): what a catalog model does that its protocol does not expect, undone in code.

`strip_thought`: Gemma behind Google AI Studio's OpenAI-compatible endpoint writes its thinking as plain text,
`<thought>…</thought>`, before the answer (probed 2026-12-10). Left in, it breaks a JSON answer and shows in
the chat. `ThoughtFilter` removes every such block from a text that arrives whole or in streamed pieces (a tag
may be cut across two pieces).

`recover_tool_calls`: Gemma 4 behind LM Studio sometimes answers a tool turn with no tool call and, as its
text, the call in its own syntax, which the server's parser missed (`draft_story{request:<|"|>REQ-263<|"|>}
<tool_call|>`; measured 2026-12-08 to 12-11: 6 of 116 golden tool turns, 13 of 37 write-heavy ones, reads
too). The tool never ran, and René said so. `leaked_calls` reads that syntax with a small parser (never a
regex over nested values): optional `<|tool_call>` and `call:`, then `name{args}`, closed by `<tool_call|>`;
keys unquoted, strings between `<|"|>` marks (any character inside), numbers, `true`/`false`/`null`, arrays,
objects. `recover_tool_calls` turns such a message into one with those tool calls when its text is nothing
but calls to tools bound in that request; anything else (a name not bound, text around a call, a syntax it
cannot read) leaves the message exactly as it was. The client applies it to a tool turn's whole answer
(`LLMClient.tool_turn`), so a streamed and a whole answer are recovered alike.

`known_quirks`: the quirks a model is given when it enters the catalog, by its family and its provider's
privacy class; the console edits them afterwards.
"""

from __future__ import annotations

import re
from collections.abc import Collection
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

from langchain_core.messages import AIMessage
from langchain_core.messages.tool import tool_call

from app.core.llm.config import Privacy, Quirk

OPEN = "<thought>"
CLOSE = "</thought>"


def _held(text: str, tag: str) -> int:
    """How many characters at the end of `text` could start `tag` (kept back until the next piece)."""
    for n in range(min(len(tag) - 1, len(text)), 0, -1):
        if tag.startswith(text[-n:]):
            return n
    return 0


class ThoughtFilter:
    """Feed the pieces of one answer in order; each call returns the visible text so far, thoughts removed.

    The whitespace right after a thought is dropped too (the answer starts where the thought ends). An
    unclosed thought hides the rest of the answer: a truncated thought is still a thought.
    """

    def __init__(self) -> None:
        self._inside = False
        self._pending = ""
        self._trim = False  # drop whitespace until the first visible character after a thought

    def feed(self, piece: str) -> str:
        text, out = self._pending + piece, []
        self._pending = ""
        while text:
            if self._inside:
                end = text.find(CLOSE)
                if end < 0:
                    keep = _held(text, CLOSE)
                    self._pending = text[len(text) - keep :] if keep else ""
                    break
                text, self._inside, self._trim = text[end + len(CLOSE) :], False, True
                continue
            start = text.find(OPEN)
            visible = text if start < 0 else text[:start]
            if start < 0:
                keep = _held(text, OPEN)
                visible, self._pending = (
                    (text[: len(text) - keep], text[len(text) - keep :]) if keep else (text, "")
                )
            if self._trim:
                visible = visible.lstrip()
                self._trim = not visible
            out.append(visible)
            if start < 0:
                break
            text, self._inside = text[start + len(OPEN) :], True
        return "".join(out)

    def flush(self) -> str:
        """The end of the answer: a held-back piece that never became a tag is text after all."""
        rest, self._pending = ("" if self._inside else self._pending), ""
        return rest.lstrip() if self._trim else rest


def strip_thought(text: str) -> str:
    """A whole answer with its thoughts removed."""
    f = ThoughtFilter()
    return f.feed(text) + f.flush()


# ── recover_tool_calls ──────────────────────────────────────────────────────────────────────────────

CALL_OPEN = "<|tool_call>"
CALL_PREFIX = "call:"
CALL_CLOSE = "<tool_call|>"
QUOTE = '<|"|>'  # opens and closes a string: nothing inside is escaped
MAX_DEPTH = 16  # objects and arrays inside one another: deeper is not a tool call
_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_NUMBER = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?")  # one scalar token
_LITERALS: dict[str, bool | None] = {"true": True, "false": False, "null": None}


@dataclass(frozen=True)
class LeakedCall:
    """A tool call the model wrote as text: the tool's name and its arguments as JSON values."""

    name: str
    args: dict[str, Any]


class _Unreadable(ValueError):
    """The text is not Gemma's call syntax where the reader stands."""


class _Reader:
    """Gemma's call syntax read left to right, by recursive descent; `_Unreadable` at the first character that
    does not fit. Whitespace is allowed between tokens, never needed."""

    def __init__(self, text: str) -> None:
        self._text, self._at = text, 0

    def calls(self) -> tuple[LeakedCall, ...]:
        found: list[LeakedCall] = []
        self._space()
        while self._at < len(self._text):
            found.append(self._call())
            self._space()
        if not found:
            raise _Unreadable("no call")
        return tuple(found)

    def _call(self) -> LeakedCall:
        self._skip(CALL_OPEN)
        self._skip(CALL_PREFIX)
        name = self._word(_NAME)
        args = self._object(0)
        self._expect(CALL_CLOSE)
        return LeakedCall(name, args)

    def _object(self, depth: int) -> dict[str, Any]:
        self._expect("{", depth)
        out: dict[str, Any] = {}
        if self._next("}"):
            return out
        while True:
            self._space()
            key = self._key()
            if key in out:
                raise _Unreadable(f"{key!r} twice")
            self._expect(":")
            out[key] = self._value(depth + 1)
            if self._next("}"):
                return out
            self._expect(",")

    def _key(self) -> str:
        """An unquoted name; between quote marks too, or after one opening mark alone (`<|"|>moscow:`, a
        Gemma answer of 2026-12-08)."""
        self._skip(QUOTE)
        key = self._word(_NAME)
        self._skip(QUOTE)
        return key

    def _array(self, depth: int) -> list[Any]:
        self._expect("[", depth)
        out: list[Any] = []
        if self._next("]"):
            return out
        while True:
            out.append(self._value(depth + 1))
            if self._next("]"):
                return out
            self._expect(",")

    def _value(self, depth: int) -> Any:
        self._space()
        text = self._text
        if text.startswith(QUOTE, self._at):
            start = self._at + len(QUOTE)
            end = text.find(QUOTE, start)
            if end < 0:
                raise _Unreadable("a string never closed")
            self._at = end + len(QUOTE)
            return text[start:end]
        if text.startswith("{", self._at):
            return self._object(depth)
        if text.startswith("[", self._at):
            return self._array(depth)
        word = _NAME.match(text, self._at)
        if word is not None and word.group() in _LITERALS:
            self._at = word.end()
            return _LITERALS[word.group()]
        number = self._word(_NUMBER)
        return float(number) if any(c in number for c in ".eE") else int(number)

    # ── characters ──

    def _space(self) -> None:
        while self._at < len(self._text) and self._text[self._at].isspace():
            self._at += 1

    def _skip(self, token: str) -> None:
        """`token` if it stands here, else nothing."""
        if self._text.startswith(token, self._at):
            self._at += len(token)

    def _next(self, token: str) -> bool:
        """Past `token` (and the whitespace before it) if it stands next; False and unmoved otherwise."""
        at = self._at
        self._space()
        if self._text.startswith(token, self._at):
            self._at += len(token)
            return True
        self._at = at
        return False

    def _expect(self, token: str, depth: int = 0) -> None:
        if depth >= MAX_DEPTH:
            raise _Unreadable("nested too deep")
        if not self._next(token):
            raise _Unreadable(f"{token!r} expected at {self._at}")

    def _word(self, pattern: re.Pattern[str]) -> str:
        found = pattern.match(self._text, self._at)
        if found is None:
            raise _Unreadable(f"{pattern.pattern!r} expected at {self._at}")
        self._at = found.end()
        return found.group()


def leaked_calls(text: str, bound: Collection[str]) -> tuple[LeakedCall, ...]:
    """The tool calls `text` is made of, when it is nothing else and each names a tool in `bound`; else ()."""
    try:
        calls = _Reader(text).calls()
    except _Unreadable:
        return ()
    return calls if all(c.name in bound for c in calls) else ()


def recover_tool_calls(message: AIMessage, bound: Collection[str]) -> AIMessage | None:
    """`message` with the calls its text holds as tool calls (ids generated) and no text; None when it stays
    as it was: it has tool calls already (or ones the server could not read), or its text is not wholly calls
    to `bound` tools."""
    if message.tool_calls or message.invalid_tool_calls or not isinstance(message.content, str):
        return None
    calls = leaked_calls(message.content, bound)
    if not calls:
        return None
    recovered = [tool_call(name=c.name, args=c.args, id=f"call-{uuid4().hex[:12]}") for c in calls]
    return message.model_copy(update={"content": "", "tool_calls": recovered})


# ── which model has which quirk ─────────────────────────────────────────────────────────────────────

# A family's quirks: the served id's start, the provider's privacy class, the quirks. Given to a model when it
# enters the catalog (the environment's import, « Add from provider »); the console edits them afterwards.
KNOWN_QUIRKS: tuple[tuple[str, Privacy, tuple[Quirk, ...]], ...] = (
    ("google/gemma-4-", "self_hosted", ("recover_tool_calls",)),  # Gemma 4 as LM Studio serves it
)


def known_quirks(served_id: str, privacy: Privacy) -> tuple[Quirk, ...]:
    """The quirks a model of this family is known to need on this kind of provider; () when none is known."""
    return next(
        (quirks for start, where, quirks in KNOWN_QUIRKS if served_id.startswith(start) and where == privacy),
        (),
    )
