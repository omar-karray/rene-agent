"""What backlog matching reads (T4.4): a need, rendered by code from its evidence (`match.need_of`,
`evals/match.py`). Moved from v1's `graphs/request_llm.py` when the v1 analysis was deleted (TC.39), with
`label_key` from its naming step; v1's request writer read the same brief.

The brief holds:
- the theme's name, when the request comes from a theme (written by the naming model from customer text:
  data, delimited like the rest);
- the needs extraction listed on the evidence (`feedback.feature_requests`), each phrasing once, the most
  frequent first: many customers' words, condensed by a model already, cheap to read;
- a few verbatim key quotes, from the items closest to the request's centroid, for the context a short phrase
  loses (and the only words a bug cluster has: bugs list no capability).

Never an item flagged `suspicious_instruction` (hard rule 11): `Draft.shown` leaves them out before anything
is rendered, and every line goes through extraction's shared `defuse`, so customer text can neither close
its block nor open another.
"""

import unicodedata
from collections import Counter
from collections.abc import Sequence

from app.core.model_io import defuse
from app.domain.clustering import representatives
from app.domain.requests import Draft, KnownRequest, Voice

MAX_NEEDS = 10  # distinct phrasings: past ten they repeat each other in other words
MAX_QUOTES = 4  # verbatim quotes, each at most QUOTE_MAX (300) characters: the brief stays under ~2K tokens


def label_key(label: str) -> str:
    """Case, accents, punctuation and spacing ignored: « Export PDF du Gantt » = « export pdf du gantt. »"""
    letters = unicodedata.normalize("NFKD", label.casefold())
    kept = "".join(c if c.isalnum() else " " for c in letters if not unicodedata.combining(c))
    return " ".join(kept.split())


def needs_of(voices: Sequence[Voice], limit: int = MAX_NEEDS) -> list[str]:
    """Distinct needs (case, accents and punctuation ignored), most frequent first, then first seen."""
    counts: Counter[str] = Counter()
    first: dict[str, str] = {}
    for v in voices:
        for need in v.needs:
            key = label_key(need)
            if key:
                counts[key] += 1
                first.setdefault(key, need.strip())
    order = {key: n for n, key in enumerate(first)}
    ranked = sorted(first, key=lambda k: (-counts[k], order[k]))
    return [first[k] for k in ranked[:limit]]


def quotes_of(draft: Draft, limit: int = MAX_QUOTES) -> list[str]:
    """The key quotes of the shown items closest to the request's centroid (ties: feedback id)."""
    shown = draft.shown
    picked = representatives([v.feedback_id for v in shown], [v.vector for v in shown], draft.centroid, limit)
    by_id = {v.feedback_id: v for v in shown}
    return [by_id[i].quote for i in picked]


def render_need(draft: Draft) -> str:
    """The brief of a request to create: its theme, its needs and a few quotes, as delimited data."""
    lines = [f"Type : {'bug' if draft.kind == 'bug' else 'demande de fonctionnalité'}"]
    if draft.theme is not None:
        lines += [
            f"Thème : {defuse(draft.theme.label)}",
            f"Résumé : {defuse(draft.theme.summary)}",
            f"Problème des utilisateurs : {defuse(draft.theme.user_problem)}",
        ]
    needs = needs_of(draft.shown)
    if needs:
        lines.append("Besoins exprimés :")
        lines += [f"- {defuse(n)}" for n in needs]
    quotes = quotes_of(draft)
    if quotes:
        lines.append("Extraits de retours clients :")
        lines += [f"- « {defuse(q)} »" for q in quotes]
    return "<besoin>\n" + "\n".join(lines) + "\n</besoin>"


def render_known(request: KnownRequest) -> str:
    """The brief of a request already saved (its backlog check is retried): its own title and description."""
    return (
        f"<besoin>\nTitre : {defuse(request.title)}\nDescription : {defuse(request.description)}\n</besoin>"
    )
