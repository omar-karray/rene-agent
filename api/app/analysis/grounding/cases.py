"""The grounding's evals, scored by code (ADR-059). Pure: no model, no I/O beyond reading the YAML. Used by
`evals/run.py` only; it sits in the app beside what it scores, as `reading/cases.py` does.

- **Retrieval** (`evals/analysis/grounding.yaml`, `make eval-grounding`, no model call): gold pairs need →
  wiki sections. Each need is searched as the stage searches it; the figures are recall@k and MRR (the
  knowledge eval's, `retrieval/recall.py`) and the best similarity of every pair, documented or not, from
  which code suggests the floor (`floor_suggestion`): the lead sets `GROUND_FLOOR` from it.
- **Verdicts** (`evals/analysis/cases.yaml`, `make eval CASES=1`): an expected need may carry the
  `resolution` a correct grounding gives (`|` for two defensible ones) and the sections it should `cite`;
  `score_verdicts` checks the reading's need that matched it.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.analysis.grounding.model import Grounding, NeedToGround
from app.analysis.reading.cases import Case, parse_resolutions
from app.core.yaml_io import safe_load
from app.domain.vocabulary import NeedKind, Resolution
from app.retrieval.recall import Section, matches, mrr, parse_section, recall_at

KS = (1, 2, 3, 4, 5, 6, 8)  # recall@k reported for these k: GROUND_K is chosen among them


# ── Retrieval ───────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class GoldPair:
    id: str
    feedback: str  # where the need comes from (a live id, a gold id)
    statement: str
    quotes: tuple[str, ...]
    resolutions: tuple[Resolution, ...]
    expect: tuple[Section, ...]  # empty: nothing in the wiki answers the need

    @property
    def documented(self) -> bool:
        return bool(self.expect)

    def need(self, need_id: int) -> NeedToGround:
        """The pair as the stage's input (the kind matters only below the floor)."""
        read_kind: NeedKind = "bug" if "defect" in self.resolutions else "feature"
        return NeedToGround(need_id, 0, read_kind, self.statement, self.quotes, None)


def load_pairs(path: Path) -> list[GoldPair]:
    body = safe_load(path.read_text(encoding="utf-8"))
    pairs = [
        GoldPair(
            id=raw["id"],
            feedback=str(raw["feedback"]),
            statement=raw["statement"],
            quotes=tuple(raw["quotes"]),
            resolutions=parse_resolutions(raw["resolution"]),
            expect=tuple(parse_section(e) for e in raw["expect"]),
        )
        for raw in body["pairs"]
    ]
    if len({p.id for p in pairs}) != len(pairs):
        raise ValueError("two gold pairs share an id")
    return pairs


@dataclass(frozen=True)
class PairResult:
    id: str
    documented: bool
    rank: int | None  # of the first expected section among the hits; None: absent (always for undocumented)
    best: float  # the best similarity among the hits: what the floor is compared with
    hits: tuple[str, ...]  # `page#anchor`, best first


def pair_result(pair: GoldPair, hits: Sequence[tuple[Section, float]]) -> PairResult:
    """One pair's hits (section, similarity), best first."""
    sections = [s for s, _ in hits]
    rank = next(
        (n for n, (p, a) in enumerate(sections, 1) if any(matches(p, a, e) for e in pair.expect)), None
    )
    return PairResult(
        pair.id,
        pair.documented,
        rank,
        max((score for _, score in hits), default=0.0),
        tuple(f"{p}#{a}" for p, a in sections),
    )


def floor_suggestion(results: Sequence[PairResult]) -> dict[str, Any]:
    """Where the floor could sit: just under the weakest documented pair's best similarity, so no need the
    wiki answers is decided by code; and what that floor would do to the undocumented ones (each below it is a
    call saved, rightly `new`). A suggestion, counted by code: the lead sets `GROUND_FLOOR`."""
    documented = sorted(r.best for r in results if r.documented)
    undocumented = sorted(r.best for r in results if not r.documented)
    if not documented:
        return {"floor": None, "undocumented_below": [0, len(undocumented)]}
    floor = int(documented[0] * 100) / 100  # rounded down to the hundredth
    spread = [round(undocumented[0], 3), round(undocumented[-1], 3)] if undocumented else None
    return {
        "floor": floor,
        "documented_best": [round(documented[0], 3), round(documented[-1], 3)],
        "undocumented_best": spread,
        "undocumented_below": [sum(b < floor for b in undocumented), len(undocumented)],
    }


def retrieval_summary(results: Sequence[PairResult]) -> dict[str, Any]:
    ranks = [r.rank for r in results if r.documented]
    return {
        "pairs": len(results),
        "documented": len(ranks),
        "recall_at": {str(k): round(recall_at(ranks, k), 3) for k in KS},
        "mrr": round(mrr(ranks), 3),
        "floor": floor_suggestion(results),
    }


# ── Verdicts on the cases ───────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class VerdictScore:
    id: str
    passed: bool
    resolutions: dict[str, Resolution | None]  # expected need → the verdict on the need that matched it
    problems: tuple[str, ...]


def score_verdicts(
    case: Case,
    found: Mapping[str, Sequence[int]],
    groundings: Mapping[int, Grounding],
    sections: Mapping[int, Section],
) -> VerdictScore:
    """`found`: expected need → positions of the reading's needs that matched it (`reading.cases.score_case`);
    `groundings`: by position; `sections`: the index's sections by id. An expected need with no `resolution`
    is not scored; one not found is the reading's failure, already counted there."""
    resolutions: dict[str, Resolution | None] = {}
    problems: list[str] = []
    for expected in case.needs:
        if not expected.resolutions or not found.get(expected.name):
            continue
        grounding = groundings.get(found[expected.name][0])
        resolutions[expected.name] = None if grounding is None else grounding.resolution
        if grounding is None:
            problems.append(f"« {expected.name} » not grounded")
            continue
        if grounding.resolution not in expected.resolutions:
            problems.append(
                f"« {expected.name} » {grounding.resolution}, expected {'|'.join(expected.resolutions)}"
            )
        cited = [sections[i] for i in grounding.cited if i in sections]
        if expected.cites and not any(matches(p, a, e) for p, a in cited for e in expected.cites):
            problems.append(f"« {expected.name} » cites none of the expected sections")
    return VerdictScore(case.id, not problems, resolutions, tuple(problems))


def verdicts_summary(
    scores: Sequence[VerdictScore], groundings: Sequence[Grounding], judge_seconds: float
) -> dict[str, Any]:
    """The figures the report shows for the grounding of the cases, counted by code."""
    scored = [r for s in scores for r in s.resolutions.values()]
    right = sum(not any(f"« {name} »" in p for p in s.problems) for s in scores for name in s.resolutions)
    return {
        "verdicts_right": [right, len(scored)],
        "resolutions": dict(Counter(g.resolution for g in groundings)),
        "needs_grounded": len(groundings),
        "skipped": sum(g.skipped for g in groundings),
        "seconds_per_need": round(judge_seconds / len(groundings), 2) if groundings else None,
    }
