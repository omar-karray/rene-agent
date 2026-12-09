"""The checks code runs on a model's French text (hard rule 1: numbers are code's), and the one formatter
that writes code's numbers the way those texts read them. Analysis, prioritization, stories, the question
generator and René's answer check import them from here (TV.1 W0: moved out of v1's prioritize
files, unchanged; v1 is gone since W3).

- `numbers_in` reads every figure of a text as a value; `invented_numbers` lists the figures of a model's text
  that appear nowhere in what it was given. A step's check refuses such a text on the router's single retry,
  so a text can quote a figure code computed, never one of its own (a count, a difference, a percentage).
  Known limit: a number written in words (« trois comptes ») is not caught.
- `fr_number` writes a number as a French text shows it.
- `sentences` counts a text's sentences, for checks that bound a text's length in sentences.
"""

import re
from decimal import Decimal

_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")

# A sentence ends at . ! ? or … followed by a space and a capital (or an opening quote): « p. ex. la » and
# « 1,5 » do not split.
_SENTENCE_END = re.compile(r"(?<=[.!?…])\s+(?=[«\"A-ZÀ-ÖØ-Þ])")


def numbers_in(text: str) -> set[Decimal]:
    """Every figure in a text, as a value: « 1,5 % », "1.50" and "1.5" are one number."""
    return {Decimal(m.replace(",", ".")) for m in _NUMBER.findall(text)}


def invented_numbers(text: str, allowed: set[Decimal]) -> list[str]:
    """The figures of `text` that are not among `allowed`, as written, in order, once each."""
    seen: list[str] = []
    for m in _NUMBER.findall(text):
        if Decimal(m.replace(",", ".")) not in allowed and m not in seen:
            seen.append(m)
    return seen


def fr_number(x: float, digits: int = 2) -> str:
    """A number as a French text shows it: rounded, no trailing zeros, decimal comma (2.50 → « 2,5 »)."""
    text = f"{round(x, digits):.{digits}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text.replace(".", ",")


def sentences(text: str) -> int:
    """How many sentences a text has."""
    return len([p for p in _SENTENCE_END.split(text.strip()) if p.strip()])
