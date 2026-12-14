"""René's reason for each route of step 2 (ADR-127, the analysis-flow board 4, the owner's go): one sentence
under the route code chose for each need, « Même attente que les retours de REQ-306 : … ». Prompt
`explain_routes` v1.

One structured call per routes card, for all its needs at once, after code chose every route
(`routing.routes_of`). Code chose; the model only explains (rule 1): its answer names each need by its number
on the card and holds one sentence, never a route, so it cannot change one.

What the model reads (`render_card`), delimited in `<carte>` and defused (rule 11):
- each need: its number on the card, its statement, one quote;
- its route, René's: the saved request it joins (key, title, the feedback that already back it, code's
  count, a few of its needs' statements), the new request René wrote for it (kind, title, description, the
  card's other needs in it, the nearest saved request not chosen), or « plus tard » (the nearest request not
  chosen).
A flagged feedback's needs are never shown to a model (rule 11): they keep code's reason (`AsideWhy`); nor is
a need the documentation answers (`answered`): its line says the resolution and the section cited. A
cloud provider gets the card masked by the router's client (rule 12).

Code checks what a schema cannot (rule 2), on the router's single retry with the problems fed back: every need
of the card exactly once, no other number, no figure absent from the card (`text_checks.invented_numbers`).
Still wrong after the retry, or the provider down: no sentence at all, the card shows code's reasons; the card
never waits longer than the call's own timeout.
"""

import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from app.analysis.guided.routing import Drafted, NeedRoute, Route
from app.analysis.requests.model import OpenNeed
from app.analysis.requests.store import SavedRequest
from app.core.llm import Check, LLMOutputError, LLMRouter, LLMUnavailable
from app.core.model_io import CallReport, defuse
from app.core.prompts import load_prompt
from app.core.text_checks import invented_numbers, numbers_in
from app.domain.keys import format_key

PROMPT = load_prompt("explain_routes")

MAX_WHY = 160  # one sentence under a route, as the card shows it
QUOTE_CHARS = 200  # the need's quote, as the model reads it
KINDS = {"feature": "fonctionnalité", "bug": "bug"}


class RouteReason(BaseModel):
    need: int = Field(ge=1, description="Le numéro du besoin sur la carte.")
    why: str = Field(
        min_length=10, max_length=MAX_WHY, description="Une phrase en français : pourquoi cette route."
    )


class RouteReasons(BaseModel):
    """The model's answer for one card: one sentence per need, by its number on the card."""

    reasons: list[RouteReason] = Field(min_length=1)


@dataclass(frozen=True)
class Explained:
    """What the call gave: need id → René's sentence (empty when no call was made or it failed), and the
    call's report (None: nothing to explain, no call)."""

    whys: dict[int, str] = field(default_factory=dict)
    call: CallReport | None = None
    unavailable: bool = False  # the provider could not be reached: no sentence, the session goes on


# ── What the model reads ────────────────────────────────────────────────────────────────────────────


def explained_routes(routes: Sequence[NeedRoute], needs: Mapping[int, OpenNeed]) -> list[NeedRoute]:
    """The routes the model explains: those of the card's needs it may read (never a flagged feedback's), but
    a need the documentation answers (`answered`: code's reason, « Déjà possible », stands)."""
    return [
        r
        for r in routes
        if r.suggested.to != "answered" and (n := needs.get(r.need)) is not None and not n.suspicious
    ]


def _request_line(request: SavedRequest) -> str:
    return f"{format_key('request', request.id)} « {defuse(request.title)} »"


def _route_lines(
    route: NeedRoute,
    routes: Sequence[NeedRoute],
    saved: Mapping[int, SavedRequest],
    drafted: Sequence[Drafted],
) -> list[str]:
    """René's route for one need, with what goes with it (see the module's note)."""
    to: Route = route.suggested
    near = saved.get(route.near) if route.near is not None else None
    if to.to == "request" and (target := saved.get(to.request or 0)) is not None:
        lines = [
            f"    Route : rejoindre la demande {_request_line(target)}",
            f"    Retours qui l'appuient déjà : {target.voices}",
        ]
        if target.statements:
            lines.append("    Ses besoins : " + " ; ".join(f"« {defuse(s)} »" for s in target.statements))
        return lines
    if to.to == "new" and to.draft is not None and to.draft < len(drafted):
        draft = drafted[to.draft]
        lines = [
            f"    Route : nouvelle demande ({KINDS[draft.kind]}) « {defuse(draft.title)} »",
            f"    Description : {defuse(draft.description)}",
        ]
        together = [str(r.n) for r in routes if r.need != route.need and r.suggested.draft == to.draft]
        if together:
            lines.append(f"    Avec les besoins {', '.join(together)} de cette carte")
        if near is not None:
            lines.append(f"    Demande proche, non retenue : {_request_line(near)}")
        return lines
    lines = ["    Route : plus tard, aucune demande ne convient pour l'instant"]
    if near is not None:
        lines.append(f"    Demande la plus proche, non retenue : {_request_line(near)}")
    return lines


def render_card(
    routes: Sequence[NeedRoute],
    needs: Mapping[int, OpenNeed],
    saved: Sequence[SavedRequest],
    drafted: Sequence[Drafted],
) -> str:
    """The card as delimited data: each need under its number, then its route (`explained_routes` only)."""
    by_id = {s.id: s for s in saved}
    shown = explained_routes(routes, needs)
    lines: list[str] = []
    for route in shown:
        need = needs[route.need]
        lines.append(f"[{route.n}] Besoin : « {defuse(need.statement)} »")
        if need.quotes:
            lines.append(f"    Citation : « {defuse(need.quotes[0][:QUOTE_CHARS])} »")
        lines += _route_lines(route, routes, by_id, drafted)
    return "<carte>\n" + "\n".join(lines) + "\n</carte>"


def messages_for(card: str) -> list[BaseMessage]:
    return [SystemMessage(PROMPT.render_system()), HumanMessage(PROMPT.render_user(carte=card))]


# ── The code check ──────────────────────────────────────────────────────────────────────────────────


def _listed(numbers: Sequence[int]) -> str:
    return ", ".join(map(str, numbers))


def reason_problems(answer: RouteReasons, numbers: Sequence[int], allowed: set[Decimal]) -> list[str]:
    """Every need of the card once, no other number, no figure absent from the card; in French, for the
    retry. Empty when the answer is sound."""
    given = [r.need for r in answer.reasons]
    missing = [n for n in numbers if n not in given]
    doubled = sorted({n for n in given if given.count(n) > 1})
    unknown = sorted({n for n in given if n not in numbers})
    problems = []
    if missing:
        problems.append(f"besoins sans phrase : {_listed(missing)} (une phrase par besoin)")
    if doubled:
        problems.append(f"besoins écrits deux fois : {_listed(doubled)} (une seule phrase chacun)")
    if unknown:
        only = _listed(numbers)
        problems.append(f"numéros absents de la carte : {_listed(unknown)} (les seuls sont {only})")
    figures: list[str] = []
    for r in answer.reasons:
        figures += [f for f in invented_numbers(r.why, allowed) if f not in figures]
    if figures:
        problems.append(f"chiffres absents de la carte : {', '.join(figures)} ; n'écris que ceux de la carte")
    return problems


def checked(numbers: Sequence[int], allowed: set[Decimal]) -> Check[RouteReasons]:
    """The router's check: the answer, its sentences on one line each, refused with `reason_problems`."""

    def check(answer: RouteReasons) -> RouteReasons:
        cleaned = RouteReasons(
            reasons=[RouteReason(need=r.need, why=" ".join(r.why.split())) for r in answer.reasons]
        )
        if problems := reason_problems(cleaned, numbers, allowed):
            raise ValueError(" ; ".join(problems))
        return cleaned

    return check


# ── The call ────────────────────────────────────────────────────────────────────────────────────────


async def explain_routes(
    router: LLMRouter,
    routes: Sequence[NeedRoute],
    needs: Sequence[OpenNeed],
    saved: Sequence[SavedRequest],
    drafted: Sequence[Drafted],
) -> Explained:
    """René's sentence for each route of the card the model may read: one call, its answer by need id. No
    need to explain (every one flagged, or none): no call."""
    by_id = {n.id: n for n in needs}
    shown = explained_routes(routes, by_id)
    if not shown:
        return Explained()
    card = render_card(routes, by_id, saved, drafted)
    numbers = [r.n for r in shown]
    t0 = time.monotonic()
    key = f"card-{shown[0].need}"
    try:
        result = await router.structured(
            RouteReasons, messages_for(card), check=checked(numbers, numbers_in(card))
        )
    except LLMUnavailable as e:
        return Explained(call=CallReport(key, False, 1, time.monotonic() - t0, str(e)), unavailable=True)
    except LLMOutputError as e:
        return Explained(call=CallReport(key, False, 2, time.monotonic() - t0, str(e)))
    need_of = {r.n: r.need for r in shown}
    whys = {need_of[r.need]: r.why for r in result.value.reasons}
    return Explained(whys=whys, call=CallReport(key, True, result.attempts, result.seconds))


def with_whys(routes: Sequence[NeedRoute], whys: Mapping[int, str]) -> list[NeedRoute]:
    """The card's routes with René's sentence beside each one he explained; the others keep none."""
    return [r.model_copy(update={"why": whys[r.need]}) if r.need in whys else r for r in routes]
