"""What a run left behind, and how it differs from the previous run of the same graph (TC.9). Pure code
(hard rule 1): every count, sum and difference is computed here, never by a model.

At the end of an Analysis and of a Prioritize run, the graph stores a compact **outcome** in the run's stats
(`stats["outcome"]`, `runtime/outcome.py` gathers the facts): for Analysis, the state the data is in after the
run (themes, requests by kind, bug requests by severity, feedback read, and feedback with an open need in no
theme: analysis v2, `domain/needs.is_open`); for Prioritize, the run's own ranking (the agent's, before any PO
override: the top ten as titles and RICE). Both add what the run cost: model calls, retries (a first answer
refused and asked again), items that still failed after the retry, seconds.

The console compares the latest run of each graph with the one before (`compare`). Ids change across resets
(a theme or a request rebuilt is a new row), so the ranking is matched by **title text** (`title_key`): two
runs that write the same title for the same need line up; a title written differently reads as one request
leaving and another entering. The console says so next to the diff.

Request titles are René's writing (model text from feedback), not customer words: the stats keep them so a
past run's ranking can still be read after a reset has deleted its rows.
"""

import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, TypeAdapter, ValidationError

TOP = 10  # ranked requests kept in a Prioritize outcome
VERSION = 1  # bumped if the shape changes; an older shape reads as « no summary »


class RunCost(BaseModel):
    model_calls: int  # every call the model was asked, retries included
    retries: int  # calls that re-asked after a refused answer (the single retry of `core/llm.py`)
    failed: int  # items that still failed after their retry
    seconds: float


class AnalysisOutcome(BaseModel):
    graph: Literal["analyze"] = "analyze"
    version: int = VERSION
    themes: int
    requests: dict[str, int]  # by kind: feature, bug
    bugs_by_severity: dict[str, int]  # bug requests by triage severity (S1..S3), at the demo clock
    read: int  # feedback the model has read (`processed_at` set)
    unthemed: int  # feedback with an open need (to build or fix, or not grounded) held by no theme (v2)
    cost: RunCost


class RankedTitle(BaseModel):
    rank: int
    title: str
    rice: float
    moscow: str


class PrioritizeOutcome(BaseModel):
    graph: Literal["prioritize"] = "prioritize"
    version: int = VERSION
    lens: str | None
    candidates: int  # requests the run considered
    ranked: int
    unscored: int  # no scorable evidence, or the assessment failed
    set_aside: int  # excluded from RICE: bug requests (triage) and the like
    top: list[RankedTitle]
    cost: RunCost


Outcome = Annotated[AnalysisOutcome | PrioritizeOutcome, Field(discriminator="graph")]
_OUTCOME: TypeAdapter[AnalysisOutcome | PrioritizeOutcome] = TypeAdapter(Outcome)


def run_cost(steps: Iterable[Mapping[str, Any]], *, retries: int, failed: int, seconds: float) -> RunCost:
    """The model calls of every step (`runtime/recorder.py`), with the run's retries and failures."""
    calls = sum(int(step.get("llm_calls", 0)) for step in steps)
    return RunCost(model_calls=calls, retries=retries, failed=failed, seconds=round(seconds, 2))


def top_ranked(items: Iterable[tuple[int, str, float, str]], n: int = TOP) -> list[RankedTitle]:
    """The first `n` by rank, from `(rank, title, rice, moscow)`; RICE rounded for display only."""
    ordered = sorted(items, key=lambda item: item[0])[:n]
    return [RankedTitle(rank=r, title=t, rice=round(rice, 2), moscow=m) for r, t, rice, m in ordered]


def parse_outcome(stats: Mapping[str, Any]) -> AnalysisOutcome | PrioritizeOutcome | None:
    """A run's outcome, or None: a run older than TC.9, a failed run, or a shape this code no longer reads."""
    raw = stats.get("outcome")
    if not isinstance(raw, Mapping) or raw.get("version") != VERSION:
        return None
    try:
        return _OUTCOME.validate_python(raw)
    except ValidationError:
        return None


# ── The diff ────────────────────────────────────────────────────────────────────────────────────────


class Change(BaseModel):
    name: str
    before: float | None  # None: the key did not exist in that run
    after: float | None
    delta: float | None  # after - before, when both exist


class Move(BaseModel):
    title: str  # as the latest run wrote it (the previous run's for a request that left)
    status: Literal["new", "left", "moved", "same"]
    rank_before: int | None
    rank_after: int | None
    rice_before: float | None
    rice_after: float | None


class Comparison(BaseModel):
    changes: list[Change]
    ranking: list[Move]  # Prioritize only: the latest top ten in order, then what left it
    lens_changed: bool = False  # Prioritize only: the two runs ranked under different lenses


def title_key(title: str) -> str:
    """What two titles must share to be the same request across runs: Unicode NFC, case folded, spaces
    collapsed. Nothing fuzzier: a near match would pair two different needs without saying so."""
    return " ".join(unicodedata.normalize("NFC", title).casefold().split())


def _change(name: str, before: float | None, after: float | None) -> Change:
    delta = None if before is None or after is None else round(after - before, 2)
    return Change(name=name, before=before, after=after, delta=delta)


def _by_key(prefix: str, before: Mapping[str, int], after: Mapping[str, int]) -> list[Change]:
    return [
        _change(f"{prefix} · {k}", before.get(k), after.get(k)) for k in sorted(before.keys() | after.keys())
    ]


def _cost(before: RunCost, after: RunCost) -> list[Change]:
    return [
        _change("model calls", before.model_calls, after.model_calls),
        _change("retries", before.retries, after.retries),
        _change("failed items", before.failed, after.failed),
        _change("seconds", before.seconds, after.seconds),
    ]


def _moves(before: Sequence[RankedTitle], after: Sequence[RankedTitle]) -> list[Move]:
    previous = {title_key(r.title): r for r in before}
    moves: list[Move] = []
    for item in after:
        old = previous.pop(title_key(item.title), None)
        status: Literal["new", "moved", "same"] = (
            "new" if old is None else "same" if old.rank == item.rank else "moved"
        )
        moves.append(
            Move(
                title=item.title,
                status=status,
                rank_before=old.rank if old else None,
                rank_after=item.rank,
                rice_before=old.rice if old else None,
                rice_after=item.rice,
            )
        )
    moves.extend(
        Move(
            title=r.title,
            status="left",
            rank_before=r.rank,
            rank_after=None,
            rice_before=r.rice,
            rice_after=None,
        )
        for r in previous.values()
    )
    return moves


def compare(
    before: AnalysisOutcome | PrioritizeOutcome, after: AnalysisOutcome | PrioritizeOutcome
) -> Comparison:
    """`after` against `before`, two outcomes of the same graph."""
    if isinstance(before, AnalysisOutcome) and isinstance(after, AnalysisOutcome):
        return Comparison(
            changes=[
                _change("themes", before.themes, after.themes),
                *_by_key("requests", before.requests, after.requests),
                *_by_key("bugs", before.bugs_by_severity, after.bugs_by_severity),
                _change("feedback read", before.read, after.read),
                _change("feedback in no theme", before.unthemed, after.unthemed),
                *_cost(before.cost, after.cost),
            ],
            ranking=[],
        )
    if isinstance(before, PrioritizeOutcome) and isinstance(after, PrioritizeOutcome):
        return Comparison(
            changes=[
                _change("candidates", before.candidates, after.candidates),
                _change("ranked", before.ranked, after.ranked),
                _change("unscored", before.unscored, after.unscored),
                _change("set aside", before.set_aside, after.set_aside),
                *_cost(before.cost, after.cost),
            ],
            ranking=_moves(before.top, after.top),
            lens_changed=before.lens != after.lens,
        )
    raise ValueError(f"cannot compare a {before.graph} run with a {after.graph} run")
