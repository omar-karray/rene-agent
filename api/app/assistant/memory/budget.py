"""René's context budget (ADR-061): what each model call of the chat may hold, enforced by code and reported
per call in the turn's run stats. Pure: no I/O, no model.

**The rule for tokens** (`estimate_tokens`): characters divided by 4, rounded up. Never a model's count, never
a tokenizer download: a written rule anyone can check. French prose and JSON run at about 4.8 characters a
token on the local model (measured on the assistant baseline), so four overestimates by about a fifth, on
purpose: a budget that passes on the estimate also passes on the server. The run stats keep the provider's own
count beside it (`usage.context_tokens`), so the console can compare.

**The budget per call** (`ContextBudget`, plan §5.3):

| Block                    | Limit | What code does when it is over                                          |
|--------------------------|-------|-------------------------------------------------------------------------|
| instructions + tools     | 1,500 | reported only: the prompt and the tool specs are fixed text             |
| focus                    |   400 | the working set's lines past the limit become « et N autres »           |
| history                  | 1,200 | the oldest exchanges are left out, the newest always kept               |
| this turn's tool results | 4,000 | the newest whole; older ones abridged to their facts, then their keys   |
| total                    | 8,000 | reported                                                                |

The page notes, the question and the activity digest (at most five lines written by code, ADR-064) have no
limit of their own: they count in the total.

**This turn's results** (`fit_levels`, `abridge`, ADR-072, ADR-086): the newest result is sent whole; every
older one is first **abridged** (`abridge`: its figures, flags, short strings and names at every depth, the
keys of its nested rows; no quote, description, rationale or long note), and the oldest are reduced to their
keys only when even that does not fit; the room left then makes older results whole again, the newest first.
Abridging every older result before any goes whole keeps each one's figures, so a comparison of two requests
never loses the first one's counts, and a model never borrows the other's. A request weighs about 1,200 to
1,750 tokens whole on the live data (its needs 600 to 1,000) and about 300 abridged; a theme 200 to 375 whole,
about 120 abridged. 4,000 holds the newest request whole with its quotes (about 2,200) and five abridged
objects beside it, so a comparison of two or three objects keeps every figure.

**The window** (`Settings.context_window`, the model server's context length, unknown when null): at 80 % of
it a call is flagged and logged as a warning, before the server would cut the prompt itself.
"""

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

CHARS_PER_TOKEN = 4
WARN_SHARE = 0.8  # of the window: warn before the server cuts

# Every block a call may hold, in the order the call sends them (the volatile ones last: the prompt cache).
BLOCKS = ("instructions", "tools", "history", "question", "results", "screen", "focus", "activity")


def estimate_tokens(text: str) -> int:
    """Characters over `CHARS_PER_TOKEN`, rounded up (the module's docstring says why)."""
    return math.ceil(len(text) / CHARS_PER_TOKEN)


@dataclass(frozen=True)
class ContextBudget:
    """Tokens per call, by block; `window`: the model's context length, None when unknown."""

    instructions: int = 1500  # the instructions and the tool specs together
    focus: int = 400
    history: int = 1200
    results: int = 4000  # the newest request whole with its quotes, and five abridged objects (ADR-072)
    total: int = 8000
    window: int | None = None

    def limits(self) -> dict[str, int]:
        """The limit of each block that has one (`tools` shares the instructions')."""
        return {
            "instructions": self.instructions,
            "history": self.history,
            "results": self.results,
            "focus": self.focus,
        }


def fit_newest[T](items: Sequence[T], size: Callable[[T], int], limit: int) -> tuple[list[T], int]:
    """The newest items whose sizes add up to `limit` at most, in their order, and how many older ones
    were left out. The newest item is always kept, alone over the limit if need be: the call is about it."""
    kept: list[T] = []
    used = 0
    for item in reversed(items):
        cost = size(item)
        if kept and used + cost > limit:
            break
        kept.append(item)
        used += cost
    kept.reverse()
    return kept, len(items) - len(kept)


def measure(
    call: str, sizes: Mapping[str, int], *, cut: Mapping[str, int], budget: ContextBudget
) -> dict[str, Any]:
    """One model call's report: tokens per block (every block, 0 when absent), the total, the blocks over
    their limit (`total` too), what code cut, and the window's warning."""
    blocks = {b: int(sizes.get(b, 0)) for b in BLOCKS}
    total = sum(blocks.values())
    shared = {**blocks, "instructions": blocks["instructions"] + blocks["tools"]}
    limits = budget.limits()
    over = [b for b in BLOCKS if b in limits and shared[b] > limits[b]]
    if total > budget.total:
        over.append("total")
    window = budget.window
    return {
        "call": call,
        "blocks": blocks,
        "total": total,
        "over": over,
        "cut": {k: v for k, v in cut.items() if v},
        "window": window,
        "window_warning": window is not None and total >= window * WARN_SHARE,
    }


# ── This turn's results: whole, abridged, or their keys (ADR-072) ───────────────────────────────────

Level = Literal["whole", "abridged", "keys"]


def fit_levels(sizes: Sequence[tuple[int, int, int]], limit: int) -> list[Level]:
    """The form each of a turn's results is sent in, given its tokens whole, abridged and as its keys
    (oldest first, like `sizes`). The newest is always whole (the call is about it). Every older one is first
    abridged, so each keeps its figures; past the limit even so, the oldest fall to their keys first. The room
    left then makes older results whole again, the newest first, so no older result falls to its keys while
    all of them fit abridged (ADR-086)."""
    if not sizes:
        return []
    abridged: Level = "abridged"
    whole: Level = "whole"
    levels: list[Level] = [abridged] * (len(sizes) - 1) + [whole]
    used = sizes[-1][0] + sum(s[1] for s in sizes[:-1])
    for i in range(len(sizes) - 1):  # over the limit abridged: the oldest to their keys first
        if used <= limit:
            break
        used += sizes[i][2] - sizes[i][1]
        levels[i] = "keys"
    for i in reversed(range(len(sizes) - 1)):  # room left: whole again, the newest older ones first
        if levels[i] == "abridged" and used - sizes[i][1] + sizes[i][0] <= limit:
            used += sizes[i][0] - sizes[i][1]
            levels[i] = "whole"
    return levels


FACT_CHARS = 80  # a longer string is prose (a description, a quote, a rationale, a note), not a fact
# Strings kept whatever their length: a name, a page, what failed, and `taille`, code's own size line (« 48
# retours de 24 comptes ; 52 besoins lus dans ces retours »): it tells feedback from needs (ADR-086).
KEPT_TEXT = ("label", "page", "erreur", "taille")
KEY_FIELDS = ("ref", "feedback_ref", "request_ref", "story_ref", "theme_ref")  # a row's own key, by field
ROWS = "items"  # the list a list tool returns: its rows are the objects, each keeps its facts


def _scalar(value: object) -> bool:
    """A JSON scalar: null, a string, a number or a flag."""
    return value is None or isinstance(value, str | int | float | bool)


def _short(value: object) -> bool:
    """A scalar that is a fact, not prose: any scalar but a string longer than `FACT_CHARS`."""
    return _scalar(value) and not (isinstance(value, str) and len(value) > FACT_CHARS)


def _key_of(row: Mapping[str, Any]) -> str | None:
    """A row's own key, from the first of `KEY_FIELDS` it writes."""
    return next((v for k in KEY_FIELDS if isinstance(v := row.get(k), str) and v), None)


def _listed(values: Sequence[object]) -> list[object]:
    """A list inside an object: the keys of its rows (needs, quotes, stories, a theme's requests), or its
    short values (keys, flags, segments)."""
    rows = [v for v in values if isinstance(v, Mapping)]
    if rows:
        return list(dict.fromkeys(k for r in rows if (k := _key_of(r)) is not None))
    return [v for v in values if _short(v)]


def _facts(value: Mapping[str, Any]) -> dict[str, Any]:
    """An object's facts at every depth: numbers, flags, short strings, names; prose dropped."""
    out: dict[str, Any] = {}
    for key, inner in value.items():
        if _short(inner) or (isinstance(inner, str) and key in KEPT_TEXT):
            out[key] = inner
        elif isinstance(inner, Mapping):
            if facts := _facts(inner):
                out[key] = facts
        elif isinstance(inner, list | tuple) and (kept := _listed(inner)):
            out[key] = kept
    return out


def abridge(data: Mapping[str, Any]) -> dict[str, Any]:
    """A tool result held to its facts, for a turn whose results do not fit the budget whole: what an answer
    compares (`accounts`, `evidence_count`, `rank`, `rice`, `status`, `state`, `kind`, `label`, `ref`…) stays;
    the customer's quotes, descriptions, rationales and long notes go. The rows of a list tool (`items`) keep
    their own facts; a list nested in an object keeps its rows' keys. The keys the result showed stay
    citable either way (they are its `refs`, not its text)."""
    out = _facts({k: v for k, v in data.items() if k != ROWS})
    rows = data.get(ROWS)
    if isinstance(rows, list):
        out[ROWS] = [
            _facts(r) if isinstance(r, Mapping) else r for r in rows if _short(r) or isinstance(r, Mapping)
        ]
    return out
