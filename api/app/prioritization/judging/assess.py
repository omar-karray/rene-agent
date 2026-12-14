"""`assess_impact` v3 (V2): one call per request, from the needs shown (review D3).

- What the model reads: the OKRs, the Impact rubric, the reference stories and their points, the T-shirt map
  (system, trusted canon; no module catalogue: v2 moved product knowledge into grounding); the request
  (`<candidat>`, model text, defused) and its shown needs, each a `<besoin index="n">` block with René's
  statement, the verified quotes, the channel, the segment and the module (data, defused); and what the
  documentation says of each shown need (`<documentation>`: the grounding verdict and the cited sections'
  titles, written by code from our own wiki: trusted facts, kept apart from the customer's words).
- What code checks (`assess_check`): citations among the shown indices (`model_io.check_citations`); `okr`
  None or an OKR id of the canon; no figure the model was not given (`text_checks.invented_numbers`).
- What code sets: the cited needs and their feedback ids (rule 5); the Effort's points (`factors`).
"""

from collections.abc import Callable, Collection, Sequence
from decimal import Decimal

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage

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
from app.core.text_checks import fr_number, invented_numbers, numbers_in
from app.domain.vocabulary import Resolution
from app.prioritization.evidence.model import RequestSource
from app.prioritization.evidence.select import ShownNeed
from app.prioritization.judging.schema import ImpactAnswer
from app.prioritization.rules.scoring import IMPACT_LEVELS, TSHIRTS
from app.seed.world import Okr, World

PROMPT = load_prompt("assess_impact")

RELAYED = ' relaye_par="equipe_commerciale"'
# What the documentation says of a need, as the prompt words it (`assess_impact` « Ce que dit la
# documentation »). `exists` and `shipped` are answered needs: never shown, worded for completeness.
VERDICT: dict[Resolution | None, str] = {
    "known_limit": "limite connue",
    "defect": "défaut signalé",
    "new": "nouveau",
    "exists": "déjà disponible",
    "shipped": "déjà livré",
    None: "non vérifié",
}


def render_okrs(okrs: Sequence[Okr]) -> str:
    """The semester's OKRs, one line per objective with its key results (the canon, trusted)."""
    return "\n".join(
        f"- {o.id} « {o.objective} » : " + " ; ".join(f"{kr.id} {kr.text}" for kr in o.key_results)
        for o in okrs
    )


def system_prompt(world: World) -> str:
    """The trusted context of every assess call of a run, rendered from the canon."""
    rules = world.strategy.scoring
    scale = {s.level: s for s in rules.impact_scale}
    references = [b for b in world.backlog if b.reference and b.points is not None]
    return PROMPT.render_system(
        okrs=render_okrs(world.strategy.okrs),
        impact_scale="\n".join(
            f"- `{level}` ({scale[level].label}) : {scale[level].rubric.strip()}"
            for level in reversed(IMPACT_LEVELS)
        ),
        references="\n".join(f"- « {b.title} » : {b.points} points" for b in references),
        tshirts=", ".join(f"{t} = {fr_number(rules.effort_tshirt_points[t])}" for t in TSHIRTS),
    )


def render_candidate(source: RequestSource) -> str:
    """The request itself: its title and description were written by a model from customer text (data)."""
    description = f"\nDescription : {defuse(source.description)}" if source.description else ""
    return f"<candidat>\nTitre : {defuse(source.title)}{description}\n</candidat>"


def render_needs(shown: Sequence[ShownNeed]) -> str:
    """Each shown need delimited as data: René's statement, then the customer's verified quotes."""
    blocks = []
    for s in shown:
        e = s.need.evidence
        attributes = f'index="{s.index}" canal="{e.channel}" segment="{e.segment}"'
        attributes += RELAYED if e.internal_author else ""
        attributes += f' module="{defuse(s.need.module)}"' if s.need.module else ""
        lines = [f"Énoncé : {defuse(s.need.statement)}", *(f"Citation : « {defuse(q)} »" for q in s.quotes)]
        blocks.append(f"<besoin {attributes}>\n" + "\n".join(lines) + "\n</besoin>")
    return "\n\n".join(blocks)


def render_documentation(shown: Sequence[ShownNeed]) -> str:
    """What the documentation says of each shown need: the verdict and the cited sections' titles (code's)."""
    lines = []
    for s in shown:
        line = f"Besoin {s.index} : {VERDICT[s.need.evidence.resolution]}"
        if s.need.cited_sections:
            line += " ; sections citées : " + ", ".join(f"« {defuse(t)} »" for t in s.need.cited_sections)
        lines.append(line + ".")
    return "\n".join(lines)


def messages_for(system: str, source: RequestSource, shown: Sequence[ShownNeed]) -> list[BaseMessage]:
    """The request and its shown needs, delimited and defused (rule 11)."""
    return [
        SystemMessage(system),
        HumanMessage(
            PROMPT.render_user(
                candidat=render_candidate(source),
                documentation=render_documentation(shown),
                besoins=render_needs(shown),
            )
        ),
    ]


def shown_text(source: RequestSource, shown: Sequence[ShownNeed]) -> str:
    """The words the model read about this request, without the markup: an index is a citation, not a figure
    it may write."""
    parts = [source.title, source.description]
    for s in shown:
        parts += [s.need.statement, *s.quotes, *s.need.cited_sections]
    return "\n".join(parts)


def assess_check(allowed: set[Decimal], shown: int, okr_ids: Collection[str]) -> Check[ImpactAnswer]:
    """Citations among the shown needs, a known OKR or none, no invented figure; `ValueError` in French for
    the retry."""

    def check(answer: ImpactAnswer) -> ImpactAnswer:
        errors: list[str] = []
        try:
            citations = check_citations(answer.citations, shown)
        except ValueError as e:
            errors.append(str(e).replace("retours", "besoins"))
            citations = answer.citations
        okr = (answer.okr or "").strip().upper() or None
        if okr is not None and okr not in okr_ids:
            errors.append(
                f"okr « {answer.okr} » : ce n'est pas un objectif du semestre ; "
                f"choisis parmi {', '.join(sorted(okr_ids))}, ou null"
            )
        invented = invented_numbers(f"{answer.justification}\n{answer.effort_rationale}", allowed)
        if invented:
            errors.append(
                "chiffres absents de la demande, des besoins, des OKR et des stories : "
                f"{', '.join(invented)} ; "
                "écris sans chiffre (le code compte)"
            )
        if errors:
            raise ValueError(" ; ".join(errors))
        return answer.model_copy(update={"citations": citations, "okr": okr})

    return check


async def assess(
    router: LLMRouter,
    items: Sequence[tuple[RequestSource, Sequence[ShownNeed]]],
    world: World,
    on_call: Callable[[CallReport], None] | None = None,
    watch: Watch[str, ImpactAnswer] = UNWATCHED,
) -> Answers[ImpactAnswer]:
    """Each `(request, shown needs)` in order, one call at a time (`model_io.ask_each`), keyed by
    `str(request_id)`."""
    system = system_prompt(world)
    okr_ids = {o.id for o in world.strategy.okrs}
    requests: list[Request[ImpactAnswer]] = []
    for source, shown in items:
        if not shown:
            raise ValueError(f"request {source.request_id}: no need to show the model")
        allowed = numbers_in(system) | numbers_in(shown_text(source, shown))
        requests.append(
            Request(
                str(source.request_id),
                messages_for(system, source, shown),
                assess_check(allowed, len(shown), okr_ids),
            )
        )
    return await ask_each(router, ImpactAnswer, requests, on_call, watch)
