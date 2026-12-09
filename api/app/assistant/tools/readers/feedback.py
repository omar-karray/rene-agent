"""Runs `search_feedback`: the feedback nearest a phrase by meaning (pgvector cosine), with their key quotes.

The hits are an excerpt, capped by `limit`, never a total: the data carries no excerpt size and gives the
real size of each theme the hits belong to, so a total the answer writes comes from code.
"""

from pydantic import Field, field_validator

from app.assistant.tools.args import StrictArgs, ThemeKey, clamp
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.result import ToolResult, merge_refs, search_unavailable
from app.assistant.tools.rows import day, keyed, keys_of
from app.assistant.tools.text import customer_text, model_text
from app.core.embeddings import EmbeddingError
from app.domain.vocabulary import Segment


class SearchFeedbackArgs(StrictArgs):
    query: str = Field(min_length=1, max_length=200, description="mots ou phrase à chercher, en français")
    theme: ThemeKey | None = Field(None, description="limiter à un thème : sa clé TH-<n> (un thème déjà vu)")
    segment: Segment | None = Field(None, description="limiter à un segment de clients")
    limit: int = Field(8, description="nombre de retours, 10 au plus")

    _cap = field_validator("limit")(clamp)


SEARCH_EXCERPT = (
    "les retours les plus proches de la recherche, pas tous : cet extrait n'est pas un total ; le nombre "
    "de retours d'un thème est son `size`"
)


async def search_feedback(args: SearchFeedbackArgs, env: ToolEnv) -> ToolResult:
    """The hits as keyed rows with their key quote, and the real size of each theme they belong to."""
    try:
        hits = await env.data.search(args.query, theme_id=args.theme, segment=args.segment, limit=args.limit)
    except EmbeddingError as e:
        raise search_unavailable(e, "get_themes et count_feedback lisent les retours sans elle") from e
    items = [
        {
            # A feedback has no title: its label is its account, the name the PO knows it by.
            **keyed("feedback", h.feedback_id, model_text(h.account_name, 120)),
            "canal": h.channel,
            "segment": h.segment,
            "date": day(h.received_at),
            "kind": h.kind,
            "urgence": h.urgency,
            "relaye_par_equipe": h.internal_author,
            "theme_refs": keys_of("theme", h.theme_ids),
            **customer_text(h.key_quote, h.suspicious),
        }
        for h in hits
    ]
    # The hits are an excerpt, capped by `limit`. Models read « count: 8 » as « we have 8 feedback on the
    # Gantt » (the theme holds 32), even beside a note saying otherwise. So the data carries no excerpt size
    # at all (an « 8 retours » is then refused by the number check) and gives the real size of each theme the
    # hits belong to: a total the answer writes comes from code.
    hit_themes = {t for h in hits for t in h.theme_ids}
    of_hits = [t for t in (await env.data.themes() if hit_themes else []) if t.id in hit_themes]
    themes = [{**keyed("theme", t.id, model_text(t.label, 120)), "size": t.size} for t in of_hits]
    refs = merge_refs({"feedback": [h.feedback_id for h in hits]}, {"theme": [t.id for t in of_hits]})
    return ToolResult(
        data={
            "extrait": SEARCH_EXCERPT,
            "items": items,
            "themes": themes,
        },
        refs=refs,
        count=len(items),
    )
