"""A model's quirks (ADR-121): what a catalog model does that its protocol does not expect, undone in code.

`strip_thought`: Gemma behind Google AI Studio's OpenAI-compatible endpoint writes its thinking as plain text,
`<thought>…</thought>`, before the answer (probed 2026-12-10). Left in, it breaks a JSON answer and shows in
the chat. `ThoughtFilter` removes every such block from a text that arrives whole or in streamed pieces (a tag
may be cut across two pieces).
"""

from __future__ import annotations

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
