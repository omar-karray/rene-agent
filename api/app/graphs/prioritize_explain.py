"""`explain_ranks` node of the `prioritize` graph (ARCHITECTURE §4.3, T5.2): a ranked item → a 3 to 5 sentence
French rationale for the PO's « Pourquoi ? » drawer.

- The model writes from **facts computed by code** (`facts`): rank, RICE as value over effort, every factor
  with its inputs, the quadrant, the MoSCoW decision and its reason, the neighbours above and below, and
  what would change the rank: the Reach and the Effort at which the item would overtake the one above
  (`overtake`, plain arithmetic here, hard rule 1). The model never derives a figure; it chooses which facts
  matter and says them for a PO.
- It cites customers through short verbatim quotes (extraction's key quote, else the start of the text): the
  items the assess step cited first, then other shown evidence, at most `MAX_QUOTES`, never a flagged one.
- The code check, on the router's single retry: every number of the text appears in the facts or the quotes
  (`invented_numbers`), every citation is a shown quote, and the text has 3 to 5 sentences. An item whose
  rationale fails twice keeps its score and rank, without a rationale.
"""

import math
import re
from collections.abc import Callable, Mapping, Sequence
from decimal import Decimal

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, ConfigDict, Field

from app.core.llm import Check, LLMRouter
from app.core.prompts import load_prompt
from app.domain.scoring import (
    FLAG_ORDER,
    RANK_DIGITS,
    FeatureScore,
    MoSCoW,
    MoscowReason,
    Prioritization,
    Quadrant,
    RankedItem,
)
from app.graphs.analyze_extract import defuse
from app.graphs.prioritize_assess import Assessment
from app.graphs.prioritize_llm import (
    Answers,
    CallReport,
    Request,
    Shown,
    ask_each,
    check_citations,
    fr_number,
    invented_numbers,
    numbers_in,
    render_evidence,
    render_factors,
)
from app.graphs.prioritize_store import CandidateSource
from app.seed.world import World

PROMPT = load_prompt("explain_ranks")
MAX_QUOTES = 4
MAX_QUOTE_CHARS = 400
MIN_SENTENCES, MAX_SENTENCES = 3, 5

# A sentence ends at . ! ? or … followed by a space and a capital (or an opening quote): « p. ex. la » and
# « 1,5 » do not split.
_SENTENCE_END = re.compile(r"(?<=[.!?…])\s+(?=[«\"A-ZÀ-ÖØ-Þ])")

MOSCOW_TEXT: dict[MoSCoW, str] = {"must": "Must", "should": "Should", "could": "Could", "wont": "Won't"}
REASON_TEXT: dict[MoscowReason, str] = {
    "within_budget": "dans le budget de sa catégorie",
    "demoted_over_budget": "rabaissé : le budget de la catégorie proposée était déjà pris",
    "over_capacity": "hors capacité : plus de place dans le sprint",
    "proposed_wont": "proposé Won't",
}
QUADRANT_TEXT: dict[Quadrant, str] = {
    "quick_win": "gain rapide (valeur haute, effort bas)",
    "big_bet": "pari (valeur haute, effort haut)",
    "fill_in": "appoint (valeur basse, effort bas)",
    "time_sink": "gouffre (valeur basse, effort haut)",
}


class Rationale(BaseModel):
    text: str = Field(
        min_length=80, max_length=1200, description="3 à 5 phrases, chiffres des faits seulement."
    )
    citations: list[int] = Field(min_length=1, max_length=3, description="Index des citations (1 à 3).")


class Explanation(BaseModel):
    """A checked rationale, its citations mapped back to feedback ids (hard rule 5)."""

    model_config = ConfigDict(frozen=True)

    text: str
    cited_feedback_ids: tuple[str, ...]


# ── Facts (code) ────────────────────────────────────────────────────────────────────────────────────


def overtake(item: FeatureScore, above: FeatureScore) -> tuple[str, str]:
    """What would put `item` above `above`, one factor at a time, the others unchanged (RICE = R·I·C / E):
    the Reach beyond which it overtakes (an account count, or a weighted Reach under a lens) and the Effort
    below which it does. Thresholds are rounded to 9 digits first, as the ranking compares RICE, so float
    noise never moves one by a step (12.000000001 stays 12)."""
    reach_needed = round(
        above.rice * item.effort.points / (item.impact.value * item.confidence.value), RANK_DIGITS
    )
    if item.reach.weights is None:
        reach = f"au moins {math.floor(reach_needed) + 1} comptes"
    else:
        reach = f"une portée pondérée au-delà de {fr_number(math.ceil(round(reach_needed * 10, 6)) / 10, 1)}"
    effort_below = math.floor(round(item.value / above.rice * 10, 6)) / 10
    return reach, f"un effort inférieur à {fr_number(effort_below, 1)} points"


def facts(
    ranked: RankedItem, plan: Prioritization, titles: Mapping[str, str], world: World, justification: str
) -> str:
    """Every fact of one ranked item, as French lines with numbers formatted by code."""
    s, m = ranked.score, ranked.moscow
    items = plan.items
    effort_source = (
        f"taille {s.effort.tshirt} estimée par le modèle" if s.effort.source == "tshirt" else "story estimée"
    )
    lines = [
        f"Demande : « {defuse(titles[s.candidate_id])} »",
        f"Rang : {ranked.rank} sur {len(items)}",
        f"RICE : {fr_number(s.rice)} (valeur {fr_number(s.value)} = portée x impact x confiance, "
        f"divisée par l'effort de {fr_number(s.effort.points)} points)",
        *render_factors(s, world, justification=justification, flags=FLAG_ORDER),
        f"Effort : {fr_number(s.effort.points)} points ({effort_source})",
        f"Quadrant valeur / effort : {QUADRANT_TEXT[ranked.quadrant]}",
        f"MoSCoW : {MOSCOW_TEXT[m.category]} (proposé {MOSCOW_TEXT[m.proposed]}, {REASON_TEXT[m.reason]}) ; "
        f"capacité engagée après lui : {fr_number(m.committed_after)} sur {fr_number(plan.capacity)} points",
    ]
    if ranked.rank == 1:
        lines.append("En tête du classement.")
    else:
        above = items[ranked.rank - 2].score
        reach, effort = overtake(s, above)
        lines.append(
            f"Juste au-dessus : « {defuse(titles[above.candidate_id])} », RICE {fr_number(above.rice)} ; "
            f"pour le dépasser, à facteurs égaux par ailleurs : {reach}, ou {effort}"
        )
    if ranked.rank < len(items):
        below = items[ranked.rank].score
        lines.append(
            f"Juste en dessous : « {defuse(titles[below.candidate_id])} », RICE {fr_number(below.rice)}"
        )
    return "<faits>\n" + "\n".join(lines) + "\n</faits>"


def quotes(source: CandidateSource, shown: Sequence[Shown], cited: Sequence[str]) -> tuple[Shown, ...]:
    """The cited items first, then the other shown ones, at most `MAX_QUOTES`, each as its key quote (else the
    start of its text), re-indexed from 1."""
    order = sorted(shown, key=lambda s: (s.evidence.feedback_id not in cited, s.index))[:MAX_QUOTES]
    return tuple(
        Shown(
            n,
            s.evidence,
            source.quotes.get(s.evidence.feedback_id)
            or source.texts[s.evidence.feedback_id][:MAX_QUOTE_CHARS],
        )
        for n, s in enumerate(order, start=1)
    )


# ── The call ────────────────────────────────────────────────────────────────────────────────────────


def sentences(text: str) -> int:
    return len([p for p in _SENTENCE_END.split(text.strip()) if p.strip()])


def rationale_check(allowed: set[Decimal], shown: int) -> Check[Rationale]:
    def check(answer: Rationale) -> Rationale:
        errors: list[str] = []
        n = sentences(answer.text)
        if not MIN_SENTENCES <= n <= MAX_SENTENCES:
            errors.append(f"le texte a {n} phrase(s) : il en faut de {MIN_SENTENCES} à {MAX_SENTENCES}")
        if invented := invented_numbers(answer.text, allowed):
            errors.append(
                f"chiffres absents des faits et des citations : {', '.join(invented)} ; "
                "reprends un chiffre des faits tel quel ou écris sans"
            )
        try:
            citations = check_citations(answer.citations, shown)
        except ValueError as e:
            errors.append(str(e))
            citations = answer.citations
        if errors:
            raise ValueError(" ; ".join(errors))
        return answer.model_copy(update={"text": answer.text.strip(), "citations": citations})

    return check


def messages_for(facts_block: str, shown: Sequence[Shown]) -> list[BaseMessage]:
    return [
        SystemMessage(PROMPT.render_system()),
        HumanMessage(PROMPT.render_user(faits=facts_block, retours=render_evidence(shown))),
    ]


def to_explanation(answer: Rationale, shown: Sequence[Shown]) -> Explanation:
    ids = {s.index: s.evidence.feedback_id for s in shown}
    return Explanation(text=answer.text, cited_feedback_ids=tuple(ids[i] for i in answer.citations))


async def explain(
    router: LLMRouter,
    plan: Prioritization,
    sources: Mapping[str, CandidateSource],
    shown: Mapping[str, Sequence[Shown]],
    assessments: Mapping[str, Assessment],
    cited: Mapping[str, Sequence[str]],
    world: World,
    on_call: Callable[[CallReport], None] | None = None,
) -> tuple[dict[str, Explanation], Answers[Rationale]]:
    """A rationale per ranked item, in rank order, one call at a time."""
    titles = {cid: s.title for cid, s in sources.items()}
    requests: list[Request[Rationale]] = []
    quoted: dict[str, tuple[Shown, ...]] = {}
    for ranked in plan.items:
        cid = ranked.score.candidate_id
        quoted[cid] = quotes(sources[cid], shown[cid], cited[cid])
        block = facts(ranked, plan, titles, world, assessments[cid].justification)
        allowed = numbers_in(block) | {n for q in quoted[cid] for n in numbers_in(q.text)}
        requests.append(
            Request(cid, messages_for(block, quoted[cid]), rationale_check(allowed, len(quoted[cid])))
        )
    answers = await ask_each(router, Rationale, requests, on_call)
    return {cid: to_explanation(a, quoted[cid]) for cid, a in answers.values.items()}, answers
