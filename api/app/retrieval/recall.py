"""How a search is scored against gold sections, by code (hard rule 1): shared by the knowledge index's eval
(`evals/knowledge/run.py`, ADR-052) and the grounding's retrieval eval (`make eval-grounding`, ADR-059).

A gold item names its expected sections as `<page_slug>#<anchor>`; a hit is right when it is one of them, or
one of its parts (`the-formulas~2`: a long section cut in two by the chunker). Pure.
"""

from collections.abc import Sequence

Section = tuple[str, str]  # (page_slug, anchor)


def parse_section(text: str) -> Section:
    page, _, anchor = text.partition("#")
    if not page or not anchor:
        raise ValueError(f"expected section {text!r} is not <page_slug>#<anchor>")
    return page, anchor


def matches(page: str, anchor: str, expected: Section) -> bool:
    """The expected section, or one of its parts (`the-formulas~2`)."""
    return page == expected[0] and (anchor == expected[1] or anchor.startswith(expected[1] + "~"))


def first_rank(hits: Sequence[Section], expect: Sequence[Section]) -> int | None:
    """Rank (from 1) of the first hit that is an expected section; None when none is there."""
    return next((rank for rank, (p, a) in enumerate(hits, 1) if any(matches(p, a, e) for e in expect)), None)


def recall_at(ranks: Sequence[int | None], k: int) -> float:
    return sum(r is not None and r <= k for r in ranks) / len(ranks) if ranks else 0.0


def mrr(ranks: Sequence[int | None]) -> float:
    return sum(1 / r for r in ranks if r is not None) / len(ranks) if ranks else 0.0
