"""Why a request sits where it does (V2; review D8, owner decision 5).

- **Code writes the facts** (`why_lines`), four short French blocks the « Pourquoi ce rang ? » panel leads
  with: what sets its place (the plan's rules: the PO's pin, the category decided by code, then the order:
  pinned first, Must then Should then Could, RICE within a category), what carries it (accounts by segment,
  needs, grounding: « limite connue, voir § … »), what holds its score back (Effort, Confidence's criteria,
  pressure), what would move it (the thresholds, worded as hypotheses, never as facts: René once quoted « il
  faudrait 8 comptes » as a count). The place's cause is code's: RUN-2112's rationale put a Should with the
  best RICE « after quicker items because of its effort » when Musts simply come first. No model call; the
  read side calls it too.
- **The model writes 2 or 3 sentences** (`explain_ranks` v5): the customer need in plain words and the
  trade-off, citing the needs shown; no figure of its own (`text_checks.invented_numbers`), sentence count
  checked (`text_checks.sentences`). Written for the requests in the horizon (Must, Should, Could) during a
  run, and for any other on demand (« Expliquer », one call).
"""

import math
from collections.abc import Callable, Sequence
from decimal import Decimal

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, ConfigDict

from app.core.llm import Check, LLMRouter
from app.core.model_io import (
    UNWATCHED,
    Answers,
    CallReport,
    Request,
    Watch,
    ask_each,
    check_citations,
    defuse,
)
from app.core.prompts import load_prompt
from app.core.text_checks import fr_number, invented_numbers, numbers_in, sentences
from app.domain.keys import format_key
from app.prioritization.evidence.model import RequestSource
from app.prioritization.evidence.select import ShownNeed, showable
from app.prioritization.judging.assess import render_needs, render_okrs
from app.prioritization.judging.propose import plural, reach_line
from app.prioritization.judging.schema import RationaleAnswer
from app.prioritization.rules.capacity import MOSCOW_ORDER
from app.prioritization.rules.plan import Plan, PlannedFeature
from app.prioritization.rules.scoring import RANK_DIGITS, ConfidenceLevel, FeatureScore, MoSCoW
from app.seed.world import World

PROMPT = load_prompt("explain_ranks")
MIN_SENTENCES, MAX_SENTENCES = 2, 3
# The facts' block titles: shown above the text in the panel, so a text that repeats one reads as a form
BLOCK_TITLES = ("Ce qui fixe sa place", "Ce qui la porte", "Ce qui la freine", "Ce qui la ferait monter")

CATEGORY_TEXT: dict[MoSCoW, str] = {
    "must": "Must",
    "should": "Should",
    "could": "Could",
    "wont": "Pas cet horizon",
}
CONFIDENCE_TEXT: dict[ConfidenceLevel, str] = {"low": "basse", "medium": "moyenne", "high": "haute"}


class WhyLines(BaseModel):
    """The code-written « why », French, every number formatted by code."""

    model_config = ConfigDict(frozen=True)

    placement: tuple[str, ...]  # « Ce qui fixe sa place »: the plan's rules, the cause of the place
    carries: tuple[str, ...]  # « Ce qui la porte »
    holds_back: tuple[str, ...]  # « Ce qui la freine »
    would_move: tuple[str, ...]  # « Ce qui la ferait monter » (hypotheses)


# ── The facts (code) ────────────────────────────────────────────────────────────────────────────────


def overtake(item: FeatureScore, above: FeatureScore) -> tuple[str, str | None]:
    """What would put `item` above `above` in RICE, one factor at a time, the others unchanged
    (RICE = R x I x C / E): the Reach beyond which it passes (accounts, or a weighted Reach under a lens), and
    the Effort below which it does (None when no positive Effort would). Rounded to `RANK_DIGITS` first, as
    the ranking compares RICE, so float noise never moves a threshold by a step."""
    reach_needed = round(
        above.rice * item.effort.points / (item.impact.value * item.confidence.value), RANK_DIGITS
    )
    if item.reach.weights is None:
        reach = f"au moins {math.floor(reach_needed) + 1} comptes"
    else:
        reach = f"une portée pondérée au-delà de {fr_number(math.ceil(round(reach_needed * 10, 6)) / 10, 1)}"
    effort_below = math.floor(round(item.value / above.rice * 10, 6)) / 10
    effort = f"un effort sous {fr_number(effort_below, 1)} points" if effort_below > 0 else None
    return reach, effort


def _carries(item: PlannedFeature, source: RequestSource, world: World) -> list[str]:
    scale = {s.level: s.label for s in world.strategy.scoring.impact_scale}
    needs = [n for n in source.needs if showable(n)]
    lines = [
        reach_line(item.score, world),
        f"{plural(len(needs), 'besoin exprimé', 'besoins exprimés')}, "
        f"Impact {scale[item.score.impact.level]}",
    ]
    sections = list(
        dict.fromkeys(t for n in needs if n.evidence.resolution == "known_limit" for t in n.cited_sections)
    )
    if sections:
        lines.append(
            "Limite connue de la documentation : voir " + ", ".join(f"« {t} »" for t in sections[:3])
        )
    elif any(n.evidence.resolution == "known_limit" for n in needs):
        lines.append("Limite connue de la documentation")
    if any(n.evidence.resolution == "defect" for n in needs):
        lines.append("Défaut signalé")
    return lines


def _holds_back(item: PlannedFeature) -> list[str]:
    """What weighs on its score: Effort, Confidence's missing criteria, the pressure cap."""
    s = item.score
    effort = f"Effort : {fr_number(s.effort.points)} points"
    lines = [effort + (f" (taille {s.effort.tshirt} estimée par René)" if s.effort.tshirt else "")]
    c = s.confidence
    if c.pressure_cap:
        lines.append("Portée par un seul compte, ou seulement relayée par l'équipe commerciale")
    elif c.level != "high":
        missing = [
            text
            for ok, text in (
                (c.volume_ok, "peu de comptes"),
                (c.channels_ok, "peu de canaux"),
                (c.agreement_ok, "des avis partagés"),
            )
            if not ok
        ]
        lines.append(
            f"Confiance {CONFIDENCE_TEXT[c.level]}" + (f" : {', '.join(missing)}" if missing else "")
        )
    return lines


def _placement(item: PlannedFeature, plan: Plan) -> list[str]:
    """What sets the place, by the plan's own rules (`rules.plan.build_plan`): the PO's pin, the category code
    decided (cap, budget, capacity), then what stands above it and why: pinned features first, then a higher
    category, then a better RICE in its own."""
    m = item.moscow
    lines = []
    if item.sprint_pin == "in":
        pinned = "Mise dans le prochain sprint par la PO"
        if m.category == "wont":  # said plainly, never refused: her choice against the capacity
            pinned += ", bien que la capacité la place hors de cet horizon"
        lines.append(pinned)
    elif item.sprint_pin == "out":
        lines.append("Pas ce sprint : choix de la PO")
    if item.ceiling_capped:
        lines.append("Plafond ramené à Could par le code : signal faible")
    if m.reason == "demoted_over_budget":
        lines.append(
            f"Placée en {CATEGORY_TEXT[m.category]} au lieu de {CATEGORY_TEXT[m.proposed]} : "
            f"le budget des {CATEGORY_TEXT[m.proposed]} était pris sur l'horizon"
        )
    elif m.reason == "over_capacity":
        lines.append(
            f"Pas cet horizon : plus de place dans les {fr_number(plan.horizon.feature_points)} points des "
            "fonctionnalités"
        )
    elif m.reason == "proposed_wont":
        lines.append("René la propose hors de cet horizon")
    if item.sprint_pin == "in" or m.category == "wont":
        return lines  # the pin, or the horizon, is the whole cause
    above = [f for f in plan.features if f.position < item.position]
    if pinned_above := sum(f.sprint_pin == "in" for f in above):
        lines.append(
            "Derrière "
            + plural(pinned_above, "demande mise", "demandes mises")
            + " dans le prochain sprint par la PO"
        )
    rank = MOSCOW_ORDER.index(m.category)
    higher = [
        plural(n, f"demande {CATEGORY_TEXT[c]}", f"demandes {CATEGORY_TEXT[c]}")
        for c in MOSCOW_ORDER[:rank]
        if (n := sum(f.sprint_pin != "in" and f.moscow.category == c for f in above))
    ]
    if higher:
        lines.append(
            f"Placée après {' et '.join(higher)} : "
            "le plan range les Must d'abord, puis les Should, puis les Could"
        )
    if better := sum(
        f.sprint_pin != "in" and f.moscow.category == m.category and f.rice_rank < item.rice_rank
        for f in above
    ):
        cat = CATEGORY_TEXT[m.category]
        lines.append("Derrière " + plural(better, f"autre {cat}", f"autres {cat}") + " au RICE plus haut")
    if not above:
        lines.append("En tête du plan")
    return lines


def _would_move(item: PlannedFeature, plan: Plan) -> list[str]:
    lines = []
    above = next((f for f in plan.features if f.position == item.position - 1), None)
    if (
        above is not None
        and above.moscow.category == item.moscow.category
        and above.score.rice > item.score.rice
        and above.sprint_pin is None
        and item.sprint_pin is None  # a pin places by the PO's choice: RICE would not pass it
    ):
        reach, effort = overtake(item.score, above.score)
        key = format_key("request", above.request_id)
        lines.append(
            f"Hypothèse : à facteurs égaux par ailleurs, il passerait devant {key} avec {reach}"
            + (f", ou avec {effort}" if effort else "")
        )
    if item.moscow.reason == "over_capacity":
        lines.append(
            "Hypothèse : un horizon plus long, ou un effort plus petit, le ferait entrer dans le plan"
        )
    if item.ceiling_capped:
        lines.append("Hypothèse : le même besoin exprimé par d'autres comptes lèverait le plafond Could")
    elif item.score.confidence.level != "high" and not item.score.confidence.pressure_cap:
        lines.append("Hypothèse : des retours d'autres comptes ou d'autres canaux relèveraient la confiance")
    return lines


def why_lines(item: PlannedFeature, source: RequestSource, plan: Plan, world: World) -> WhyLines:
    """The three blocks for one planned feature. Pure."""
    return WhyLines(
        placement=tuple(_placement(item, plan)),
        carries=tuple(_carries(item, source, world)),
        holds_back=tuple(_holds_back(item)),
        would_move=tuple(_would_move(item, plan)),
    )


def facts_block(source: RequestSource, item: PlannedFeature, why: WhyLines, world: World) -> str:
    """The `<faits>` the rationale is written from: the request, its place and what sets it, then the why
    lines."""
    scale = {s.level: s.label for s in world.strategy.scoring.impact_scale}
    place = f"Place dans le plan : {item.position}, catégorie {CATEGORY_TEXT[item.moscow.category]}"
    lines = [
        f"Demande : « {defuse(source.title)} »",
        place + (", dans le prochain sprint" if item.next_sprint else ""),
        f"{BLOCK_TITLES[0]} : " + " ; ".join(why.placement),
        f"Rang RICE : {item.rice_rank}",
        f"Impact : {scale[item.score.impact.level]}",
        f"{BLOCK_TITLES[1]} : " + " ; ".join(why.carries),
        f"{BLOCK_TITLES[2]} : " + " ; ".join(why.holds_back),
    ]
    if why.would_move:
        lines.append(f"{BLOCK_TITLES[3]} (hypothèses du code) : " + " ; ".join(why.would_move))
    return "<faits>\n" + "\n".join(lines) + "\n</faits>"


# ── The call ────────────────────────────────────────────────────────────────────────────────────────


def system_prompt(world: World) -> str:
    return PROMPT.render_system(okrs=render_okrs(world.strategy.okrs))


def rationale_check(allowed: set[Decimal], shown: int) -> Check[RationaleAnswer]:
    """2 or 3 sentences, citations among the shown needs, no invented figure, no block title quoted."""

    def check(answer: RationaleAnswer) -> RationaleAnswer:
        errors: list[str] = []
        n = sentences(answer.text)
        if not MIN_SENTENCES <= n <= MAX_SENTENCES:
            errors.append(f"le texte a {n} phrase(s) : il en faut {MIN_SENTENCES} ou {MAX_SENTENCES}")
        if invented := invented_numbers(answer.text, allowed):
            errors.append(
                f"chiffres absents des faits et des besoins : {', '.join(invented)} ; écris sans chiffre"
            )
        if quoted := [t for t in BLOCK_TITLES if t.casefold() in answer.text.casefold()]:
            errors.append(f"titre d'un bloc des faits : « {quoted[0]} » ; dis la cause en mots simples")
        try:
            citations = check_citations(answer.citations, shown)
        except ValueError as e:
            errors.append(str(e).replace("retours", "besoins"))
            citations = answer.citations
        if errors:
            raise ValueError(" ; ".join(errors))
        return answer.model_copy(update={"text": answer.text.strip(), "citations": citations})

    return check


def messages_for(system: str, facts: str, shown: Sequence[ShownNeed]) -> list[BaseMessage]:
    return [
        SystemMessage(system),
        HumanMessage(PROMPT.render_user(faits=facts, besoins=render_needs(shown))),
    ]


async def explain(
    router: LLMRouter,
    items: Sequence[tuple[RequestSource, PlannedFeature, WhyLines, Sequence[ShownNeed]]],
    world: World,
    on_call: Callable[[CallReport], None] | None = None,
    watch: Watch[str, RationaleAnswer] = UNWATCHED,
) -> Answers[RationaleAnswer]:
    """Each request in order, one call at a time, keyed by `str(request_id)`."""
    system = system_prompt(world)
    requests: list[Request[RationaleAnswer]] = []
    for source, item, why, shown in items:
        if not shown:
            raise ValueError(f"request {source.request_id}: no need to show the model")
        facts = facts_block(source, item, why, world)
        said = "\n".join(t for s in shown for t in (s.need.statement, *s.quotes))
        allowed = numbers_in(system) | numbers_in(facts) | numbers_in(said)
        requests.append(
            Request(
                str(source.request_id),
                messages_for(system, facts, shown),
                rationale_check(allowed, len(shown)),
            )
        )
    return await ask_each(router, RationaleAnswer, requests, on_call, watch)
