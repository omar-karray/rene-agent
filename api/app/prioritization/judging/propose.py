"""`propose_moscow` v3 (V2, T9.8): one call per request, a MoSCoW ceiling from code's facts (review D7).

- What the model reads: the OKRs and the principles (system); the request's title and code's facts (`<faits>`:
  Impact and its justification, the OKR it serves, Reach by segment, what the documentation says of the
  needs, the trend). **No customer text**, so no injection path and no citation. The v1 rubric's count-like
  `wont` clause leaves the prompt: the threshold is code's (`capacity.cap_ceiling`). For the same reason the
  facts leave out Confidence and the pressure and weak-signal flags: a model shown « un seul compte » would
  apply the threshold a second time, before code does.
- What code checks: no figure the model was not given.
- What code does after: caps the ceiling at Could on a weak signal (decision 3) and records that it did
  (`ceiling_of`, the one rule the run and the plan's readers share).
"""

from collections import Counter
from collections.abc import Callable, Collection, Sequence
from datetime import datetime
from decimal import Decimal

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage

from app.core.llm import Check, LLMRouter
from app.core.model_io import UNWATCHED, Answers, CallReport, Request, Watch, ask_each, defuse
from app.core.prompts import load_prompt
from app.core.text_checks import fr_number, invented_numbers, numbers_in
from app.domain.trends import WINDOW, trend
from app.domain.vocabulary import Resolution
from app.prioritization.evidence.model import RequestSource
from app.prioritization.evidence.select import showable
from app.prioritization.judging.assess import VERDICT, render_candidate, render_okrs
from app.prioritization.judging.schema import ImpactAnswer, MoscowAnswer
from app.prioritization.rules import capacity
from app.prioritization.rules.capacity import CeilingCap
from app.prioritization.rules.scoring import FeatureScore, Flag, MoSCoW
from app.seed.world import World

PROMPT = load_prompt("propose_moscow")

VERDICT_ORDER: tuple[Resolution | None, ...] = (
    "known_limit",
    "defect",
    "new",
    None,
)  # the documentation line's order: strongest first


def plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n <= 1 else many}"


def system_prompt(world: World) -> str:
    return PROMPT.render_system(
        okrs=render_okrs(world.strategy.okrs),
        principles="\n".join(f"- {p}" for p in world.strategy.principles),
    )


def reach_line(score: FeatureScore, world: World) -> str:
    """« Portée : 4 comptes (TPE / PME 3, Grands comptes 1) », with the lens's weighted Reach when one is
    on."""
    segments = world.company.segments
    by_segment = ", ".join(f"{segments[s].label} {n}" for s, n in score.reach.by_segment.items())
    line = f"Portée : {plural(len(score.reach.accounts), 'compte', 'comptes')} ({by_segment})"
    if score.reach.weights is not None:
        line += f", portée pondérée par la lentille stratégique {fr_number(score.reach.value)}"
    return line


def documentation_line(source: RequestSource) -> str | None:
    """What the documentation says of the needs the factors count, strongest verdict first."""
    counted = Counter(n.evidence.resolution for n in source.needs if showable(n))
    parts = [
        f"{VERDICT[v]} pour {plural(counted[v], 'besoin', 'besoins')}" for v in VERDICT_ORDER if counted[v]
    ]
    return "Documentation : " + ", ".join(parts) if parts else None


def trend_line(source: RequestSource, now: datetime) -> str:
    """The feedback behind the counted needs, in the last two windows of `domain/trends` (each feedback
    once)."""
    dates = {n.evidence.feedback_id: n.received_at for n in source.needs if showable(n) and n.received_at}
    t = trend(dates.values(), now)
    days = WINDOW.days
    line = (
        f"Tendance : {plural(t.recent, 'retour', 'retours')} ces {days} derniers jours, "
        f"{plural(t.previous, 'retour', 'retours')} les {days} jours d'avant"
    )
    return line + " : en forte hausse" if t.spike else line


def facts_block(
    source: RequestSource,
    score: FeatureScore,
    answer: ImpactAnswer,
    world: World,
    *,
    now: datetime | None = None,
) -> str:
    """The `<faits>` block: code's facts in French, numbers formatted by code (`text_checks.fr_number`).
    `now` (the demo clock): the trend line; None leaves it out."""
    scale = {s.level: s.label for s in world.strategy.scoring.impact_scale}
    okrs = {o.id: o for o in world.strategy.okrs}
    okr = okrs.get(answer.okr or "")
    lines = [
        f"Impact : {scale[answer.impact]} : {defuse(answer.justification)}",
        f"OKR servi : {okr.id} « {okr.objective} »" if okr else "OKR servi : aucun",
        reach_line(score, world),
    ]
    if documentation := documentation_line(source):
        lines.append(documentation)
    if now is not None:
        lines.append(trend_line(source, now))
    return "<faits>\n" + "\n".join(lines) + "\n</faits>"


def messages_for(system: str, source: RequestSource, facts: str) -> list[BaseMessage]:
    return [
        SystemMessage(system),
        HumanMessage(PROMPT.render_user(candidat=render_candidate(source), faits=facts)),
    ]


def propose_check(allowed: set[Decimal]) -> Check[MoscowAnswer]:
    def check(answer: MoscowAnswer) -> MoscowAnswer:
        if invented := invented_numbers(answer.justification, allowed):
            raise ValueError(
                f"chiffres absents des faits et des OKR : {', '.join(invented)} ; écris sans chiffre"
            )
        return answer.model_copy(update={"justification": answer.justification.strip()})

    return check


def ceiling_of(
    proposed: MoSCoW | None, flags: Collection[Flag], rule: CeilingCap, po_ceiling: MoSCoW | None = None
) -> tuple[MoSCoW, bool]:
    """The ceiling the capacity rule applies, and whether the weak-signal cap lowered it: the PO's own when
    she set one (never capped: she overrides with her eyes open); else the model's (Must when none), after
    the cap `rule` (`strategy.yaml` `scoring.ceiling_cap`; decision 3: the threshold is code's whatever the
    model said)."""
    if po_ceiling is not None:
        return po_ceiling, False
    return capacity.cap_ceiling(proposed or "must", flags, rule)


async def propose(
    router: LLMRouter,
    items: Sequence[tuple[RequestSource, FeatureScore, ImpactAnswer]],
    world: World,
    on_call: Callable[[CallReport], None] | None = None,
    watch: Watch[str, MoscowAnswer] = UNWATCHED,
    *,
    now: datetime | None = None,
) -> Answers[MoscowAnswer]:
    """Each request in order, one call at a time, keyed by `str(request_id)`."""
    system = system_prompt(world)
    requests: list[Request[MoscowAnswer]] = []
    for source, score, answer in items:
        facts = facts_block(source, score, answer, world, now=now)
        allowed = numbers_in(system) | numbers_in(facts) | numbers_in(f"{source.title} {source.description}")
        requests.append(
            Request(str(source.request_id), messages_for(system, source, facts), propose_check(allowed))
        )
    return await ask_each(router, MoscowAnswer, requests, on_call, watch)
