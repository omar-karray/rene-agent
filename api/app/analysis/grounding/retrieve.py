"""The sections each need is judged against, found by code (ADR-059): no model decides whether to search.

Each need becomes one query: its statement (René's words name the capability), then its quotes (the customer's
words keep its context), one per line, the same text its own vector is made of (`reading.embed.need_document`)
but embedded here as a **query** (EmbeddingGemma's query prompt; the wiki's sections are documents). The
search is the knowledge service René's `search_wiki` uses (`retrieval/knowledge_search.py`), cosine, over the
**wiki** in French: the product's documentation, never the docs site (that one documents René, not Cadenza).

The constants are named here and measured, not guessed (the retrieval eval, `evals/analysis/grounding.py`):
- `GROUND_K`: sections retrieved per need and shown to the model. Measured (`make eval-grounding`,
  2026-12-07, EmbeddingGemma, 288 wiki sections, 17 documented gold pairs): the documenting section is at
  rank 1 for 76.5 %, within 3 for 100 % (MRR 0.853). 4 keeps one section of margin.
- `GROUND_FLOOR`: below this best similarity, code decides alone (`decide.decided_by_code`). Measured the
  same day: documented pairs score 0.525 to 0.839, undocumented ones 0.612 to 0.653. The ranges overlap, so
  the floor cannot tell « documented » from « not »: the model judges that. The floor only spares a call for
  a need far from every section, set under the lowest documented pair with a margin (0.45 < 0.525): a need
  wrongly skipped would become a request as `new`, a need wrongly judged costs one call.
- `SECTION_CHARS`: a section's text as the model reads it. A wiki section is at most ~350 words (~2 300
  characters); the limits lists that matter are under 1 000. Long enough to keep a list whole.
"""

from collections.abc import Sequence

from app.analysis.grounding.model import FeedbackToGround, NeedToGround, Section
from app.retrieval.chunking import Lang, Source
from app.retrieval.knowledge_search import KnowledgeHit, KnowledgeSearch

GROUND_K = 4
GROUND_FLOOR = 0.45
SECTION_CHARS = 1500
GROUND_SOURCE: Source = "wiki"  # the Cadenza wiki: the product's documentation
GROUND_LANG: Lang = "fr"  # the wiki is French only

QUERY_SEPARATOR = "\n"


class EmptyIndex(Exception):
    """The wiki holds no indexed section: a need cannot be grounded (never decided as `new` for that)."""


def query_text(need: NeedToGround) -> str:
    """What a need is searched by: its statement, then its quotes, one per line."""
    return QUERY_SEPARATOR.join([need.statement, *need.quotes])


def section_of(hit: KnowledgeHit) -> Section:
    return Section(
        id=hit.id,
        page_slug=hit.page_slug,
        anchor=hit.anchor,
        page=hit.page_title,
        heading=hit.heading,
        text=hit.excerpt,
        score=hit.similarity if hit.similarity is not None else 0.0,
        release_note=hit.released_on is not None,
    )


async def sections_for(
    need: NeedToGround, knowledge: KnowledgeSearch, k: int = GROUND_K
) -> tuple[Section, ...]:
    """The `k` wiki sections nearest the need, best first. `EmbeddingError` (the model server off)
    propagates; `EmptyIndex` when the wiki has no section at all."""
    hits = await knowledge.search(
        query_text(need), source=GROUND_SOURCE, lang=GROUND_LANG, limit=k, excerpt_chars=SECTION_CHARS
    )
    if not hits:
        raise EmptyIndex("the wiki holds no indexed section: run `make knowledge-index` before grounding")
    return tuple(section_of(h) for h in hits)


async def retrieve(
    items: Sequence[FeedbackToGround], knowledge: KnowledgeSearch, k: int = GROUND_K
) -> dict[int, tuple[Section, ...]]:
    """Every need's sections, by need id (one search per need, one after another)."""
    return {n.id: await sections_for(n, knowledge, k) for item in items for n in item.needs}
