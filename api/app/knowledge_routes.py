"""`GET /knowledge/chunks/{id}` (TU.4 lane B2): one section of the knowledge index, for René's chips.

When René cites a section of the Cadenza wiki (`wiki:123`) or of its docs (`doc:456`), the chat's chip names
it by its page and heading and opens its public page in a new tab. This endpoint gives both from the
section's id, the same view `get_object` reads (`KnowledgeSearch.section`): page, heading, text, the public
URL (built in `retrieval/knowledge_search.public_url` from the two sites' configured addresses, never a
private host: rule 14), a release note's date from the demo clock (rule 13), and the other sections of its
page. Only
published text: the index holds the two public sites and nothing else (ADR-052). Read-only, no model.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.core.clock import now
from app.core.embeddings import get_embedder
from app.core.settings import Settings, get_settings
from app.db.session import get_sessionmaker
from app.retrieval.knowledge_search import KnowledgeSearch, KnowledgeSection, SqlChunkQueries

router = APIRouter(tags=["knowledge"])


def get_knowledge(settings: Annotated[Settings, Depends(get_settings)]) -> KnowledgeSearch:
    """The index's reader (the tests override it). Reading a section embeds nothing: no model is loaded."""
    return KnowledgeSearch(SqlChunkQueries(get_sessionmaker()), get_embedder, settings, now)


@router.get("/knowledge/chunks/{chunk_id}")
async def knowledge_chunk(
    chunk_id: int, knowledge: Annotated[KnowledgeSearch, Depends(get_knowledge)]
) -> KnowledgeSection:
    """One section, whole, with its public link and its page's other sections; 404 when no section has it."""
    section = await knowledge.section(chunk_id)
    if section is None:
        raise HTTPException(status_code=404, detail=f"knowledge section {chunk_id} not found")
    return section
