"""Grounding as trusted context (S1; review D3, a « should »). Pure.

For the needs grounding resolved `known_limit` (a documented gap) or `defect` (a confirmed fault), the
headings of the wiki sections the verdict cites go into the prompt's system part: our own documentation, so
the story does not describe as new what already exists, and its out of scope and dependencies name the real
limit. A need resolved otherwise (`new` above all) cites nothing worth showing: its sections were only close.
"""

from collections.abc import Mapping, Sequence

from app.domain.vocabulary import Resolution
from app.stories.basis.model import NeedCandidate

MAX_HEADINGS = 4
GROUNDED: frozenset[Resolution] = frozenset({"known_limit", "defect"})


def cited_headings(
    needs: Sequence[NeedCandidate], sections: Mapping[int, str], limit: int = MAX_HEADINGS
) -> tuple[str, ...]:
    """The distinct headings cited by the shown `known_limit` / `defect` needs, in need order, at most
    `limit`."""
    headings: list[str] = []
    for candidate in needs:
        if candidate.need.resolution not in GROUNDED:
            continue
        for section_id in candidate.section_ids:
            heading = " ".join(sections.get(section_id, "").split())
            if heading and heading not in headings:
                headings.append(heading)
                if len(headings) == limit:
                    return tuple(headings)
    return tuple(headings)


def section_label(page_title: str, heading: str) -> str:
    """How a cited section is named: its page and its heading (« Vue Gantt · Limites »), the page alone when
    the section is the page's top (the same rule as the section's indexed text, `retrieval/chunking.py`)."""
    return page_title if heading == page_title else f"{page_title} · {heading}"
