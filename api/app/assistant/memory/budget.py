"""René's context budget (ADR-061): what each model call of the chat may hold, enforced by code and reported
per call in the turn's run stats. Pure: no I/O, no model.

**The rule for tokens** (`estimate_tokens`): characters divided by 4, rounded up. Never a model's count, never
a tokenizer download: a written rule anyone can check. It runs **under** the server's count on French prose
and JSON: Gemma 4 on LM Studio counts 3.28 characters a token on the intent reader's calls (92 calls, 3.27 to
3.31) and 3.24 on the answer's (99 calls, 2.83 at worst), measured on the layer 3 evals of 2026-12-11; the
tool specs run the other way (their JSON, accents escaped, over-counts Gemma's own rendering of them by about
a sixth). The window's margin covers the difference (below); the block limits keep their calibration. The run
stats keep the provider's own count beside it (`usage.context_tokens`), so the console can compare.

**The window** (`Window`, `resolve_window`): a call fits in the window of the model that answers it: the
chosen catalog model's `context` (the console's catalog, per model: one stack runs several), else
`Settings.context_window` (`CONTEXT_WINDOW`), else `DEFAULT_WINDOW`, 8,192 tokens, LM Studio's default loaded
context and the smallest window René meets. Its **room**, what the call's estimate may reach, is the window
less the model's output cap (`ModelLimits.output_cap`: what the call may write) less the **margin**,
`MARGIN_SHARE` of what the output leaves: a quarter, so an estimate within the room stays within the window on
any text the server counts at 3 characters a token or more (the median measured is 3.28).

**The budget per call** (`ContextBudget`, plan §5.3), enforced before every model call in this order
(`memory/fit.py`): the history gives way first, then this turn's tool results, then the focus at its limit;
the instructions and tools, the question and the newest tool result are never cut. A call that does not fit
even so raises `ContextOverflow`, which the turn reports in words.

| Block                    | Limit | What code does when it is over (or the room is short)                   |
|--------------------------|-------|-------------------------------------------------------------------------|
| instructions + tools     | 1,500 | never cut: the prompt and the tool specs are fixed text                 |
| focus                    |   400 | the working set's lines past the limit become « et N autres »           |
| history                  | 1,200 | the newest exchanges that fit; the older ones become one line by code   |
| this turn's tool results | 4,000 | the newest whole; older ones abridged to their facts, then their keys   |
| total                    | 8,000 | reported (the room is what is enforced)                                 |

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
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any, Literal

CHARS_PER_TOKEN = 4
WARN_SHARE = 0.8  # of the room: a call this full is logged as a warning
DEFAULT_WINDOW = 8192  # tokens, when neither the model nor the settings say (LM Studio's default context)
MARGIN_SHARE = 0.25  # of what the output leaves: covers the estimate's undercount (the docstring)

# Every block a call may hold, in the order the call sends them (the volatile ones last: the prompt cache).
BLOCKS = ("instructions", "tools", "history", "question", "results", "screen", "focus", "activity")

WindowSource = Literal["model", "settings", "default"]  # where a call's window was read


def estimate_tokens(text: str) -> int:
    """Characters over `CHARS_PER_TOKEN`, rounded up (the module's docstring says why)."""
    return math.ceil(len(text) / CHARS_PER_TOKEN)


@dataclass(frozen=True)
class Window:
    """The context window a model call fits in: its size, where it was read, and the output it keeps free."""

    size: int
    source: WindowSource
    output: int  # the model's output cap: what the call may write

    @property
    def margin(self) -> int:
        """Tokens kept free for the estimate's undercount: `MARGIN_SHARE` of what the output leaves."""
        return math.ceil(max(self.size - self.output, 0) * MARGIN_SHARE)

    @property
    def room(self) -> int:
        """What a call's estimate may reach: the window less the output and the margin."""
        return max(self.size - self.output - self.margin, 0)


def resolve_window(model: int | None, settings: int | None, output: int) -> Window:
    """A call's window: the chosen model's (its catalog entry), else the settings' (`CONTEXT_WINDOW`), else
    `DEFAULT_WINDOW`; `output`: the model's output cap."""
    if model is not None:
        return Window(model, "model", output)
    if settings is not None:
        return Window(settings, "settings", output)
    return Window(DEFAULT_WINDOW, "default", output)


@dataclass(frozen=True)
class ContextBudget:
    """Tokens per call, by block. `window`: the settings' context length (`CONTEXT_WINDOW`), None when unset;
    `fit`: the window of the turn's model, resolved once that model is known (`for_model`, `run_turn`); None
    only for a view built alone (a test of a view): the block limits apply, no room is enforced."""

    instructions: int = 1500  # the instructions and the tool specs together
    focus: int = 400
    history: int = 1200
    results: int = 4000  # the newest request whole with its quotes, and five abridged objects (ADR-072)
    total: int = 8000
    window: int | None = None
    fit: Window | None = None

    def limits(self) -> dict[str, int]:
        """The limit of each block that has one (`tools` shares the instructions')."""
        return {
            "instructions": self.instructions,
            "history": self.history,
            "results": self.results,
            "focus": self.focus,
        }

    def for_model(self, context: int | None, output: int) -> "ContextBudget":
        """This budget for the turn's model: `context`, its window as its catalog entry declares it (None:
        unknown), `output`, its output cap (`resolve_window`)."""
        return replace(self, fit=resolve_window(context, self.window, output))


class ContextOverflow(Exception):
    """A model call over its room with everything cut that may be (ADR-061): the turn fails, said in words
    (`failure.describe_failure`), before anything is sent. `fresh`: its fixed part alone (instructions,
    tools, question) is over, so no shorter conversation would fit: the model's window is too small."""

    def __init__(self, call: str, total: int, window: Window, *, fresh: bool) -> None:
        self.call, self.total, self.window, self.fresh = call, total, window, fresh
        what = "its instructions, tools and question alone" if fresh else "with everything cut that may be"
        super().__init__(
            f"{call} call: about {total} tokens, {what}, over its room of {window.room} tokens "
            f"(a {window.size}-token window from the {window.source}, {window.output} kept for the output)"
        )


def check_room(call: str, total: int, fixed: int, budget: ContextBudget) -> None:
    """Raises `ContextOverflow` when a call's estimate (`total`) is over its room; `fixed`: the part no cut
    can shorten (instructions, tools, question and its blocks), which says whether a fresh thread would fit.
    No room resolved (`budget.fit` None): nothing to check."""
    window = budget.fit
    if window is not None and total > window.room:
        raise ContextOverflow(call, total, window, fresh=fixed > window.room)


def measure(
    call: str,
    sizes: Mapping[str, int],
    *,
    cut: Mapping[str, int],
    budget: ContextBudget,
    kept: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """One model call's report: tokens per block (every block, 0 when absent), the total (the estimate), the
    blocks over their limit (`total` too), what code cut (counts by block) and what it kept (`kept`: the
    history's exchanges, the results' forms), and the window: its size and where it was read, the output kept
    free, the margin, the room, and the warning when the call fills most of its room."""
    blocks = {b: int(sizes.get(b, 0)) for b in BLOCKS}
    total = sum(blocks.values())
    shared = {**blocks, "instructions": blocks["instructions"] + blocks["tools"]}
    limits = budget.limits()
    over = [b for b in BLOCKS if b in limits and shared[b] > limits[b]]
    if total > budget.total:
        over.append("total")
    window = budget.fit
    return {
        "call": call,
        "blocks": blocks,
        "total": total,
        "over": over,
        "cut": {k: v for k, v in cut.items() if v},
        "kept": dict(kept or {}),
        "window": None if window is None else window.size,
        "window_source": None if window is None else window.source,
        "output": None if window is None else window.output,
        "margin": None if window is None else window.margin,
        "room": None if window is None else window.room,
        "window_warning": window is not None and total >= window.room * WARN_SHARE,
    }


# ── This turn's results: whole, abridged, or their keys (ADR-072) ───────────────────────────────────

Level = Literal["whole", "abridged", "keys", "cut"]  # "cut": the newest's first rows (`results.rows_cut`)


def fit_levels(sizes: Sequence[tuple[int, int, int]], limit: int, ceiling: int | None = None) -> list[Level]:
    """The form each of a turn's results is sent in, given its tokens whole, abridged and as its keys
    (oldest first, like `sizes`). The newest is whole within the results budget (the call is about it). Every
    older one is first abridged, so each keeps its figures; past the limit even so, the oldest fall to their
    keys first. The room left then makes older results whole again, the newest first, so no older result
    falls to its keys while all of them fit abridged (ADR-086).

    `ceiling`: what the model's window leaves the results (None: no window known). The newest gives way to
    it alone, never to the budget: abridged, then its keys, once every older one is down to its keys. A
    result too big for the window is cut, not the turn failed."""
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
    if ceiling is not None and used > ceiling:  # the window: older ones to their keys, then the newest
        for i in range(len(sizes) - 1):
            if used <= ceiling:
                break
            if levels[i] != "keys":
                used += sizes[i][2] - sizes[i][0 if levels[i] == "whole" else 1]
                levels[i] = "keys"
        newest = sizes[-1]
        if used > ceiling:
            used += newest[1] - newest[0]
            levels[-1] = "abridged"
        if used > ceiling:
            levels[-1] = "keys"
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
