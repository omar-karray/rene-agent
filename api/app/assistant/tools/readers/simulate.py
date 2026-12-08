"""Runs `simulate_ranking`: a what-if over the plan, computed by code and never saved (TV.1 decision 6).

« Et si REQ-<n> passait en Must ? », « si l'effort de REQ-<n> tombait à 3 points ? », « sur 2 sprints ? »:
the model names up to five hypothetical changes (an Impact level, an Effort in points, a MoSCoW ceiling) and
optionally a lens or a horizon; code lays them over the PO's overrides and rebuilds the plan
(`prioritization.ranking.preview`, the screen's « Simuler » reads the same). The answer is code's: the cut
line before and after, and only the features whose place moves, each with its position and category before and
after and whether it crossed the line « prochain sprint ». Every number is the preview's (rule 1).

Read-only: nothing is written, no proposal is made; `propose_priority` is the tool that asks the PO.
"""

from typing import Any

from pydantic import Field

from app.assistant.refs import ObjectRef
from app.assistant.tools.args import CompactArgs, RequestKey, request_field
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.readers.objects import CATEGORY_LABEL, plan_or_refusal, unknown_lens
from app.assistant.tools.result import ToolError, ToolResult, merge_refs
from app.assistant.tools.rows import keyed
from app.assistant.tools.text import model_text
from app.prioritization.rules.scoring import ImpactLevel, MoSCoW
from app.prioritization.views import ChangeInput, MoveView, PreviewRequest, PreviewView

MAX_CHANGES = 5
CROSSED: dict[str, str] = {
    "into_next_sprint": "entre dans le prochain sprint",
    "out_of_next_sprint": "sort du prochain sprint",
}
NOTE = (
    "simulation calculée par le code, rien n'est enregistré ; seules les demandes qui changent de place sont "
    "listées ; pour changer vraiment une priorité, la PO décide (propose_priority ou l'écran Priorisation)"
)
NOTHING_MOVES = "ce changement ne déplace aucune demande dans le plan"


class HypotheticalChange(CompactArgs):
    request: RequestKey = request_field("la demande, REQ-<n>")
    impact_level: ImpactLevel | None = Field(None, description="un autre niveau d'Impact")
    effort_points: float | None = Field(None, gt=0, le=100, description="un autre Effort, en points")
    moscow: MoSCoW | None = Field(None, description="un autre plafond MoSCoW")


class SimulateRankingArgs(CompactArgs):
    changes: list[HypotheticalChange] = Field(
        default_factory=list, max_length=MAX_CHANGES, description="les changements supposés, 5 au plus"
    )
    lens: str | None = Field(None, description="une lentille : croissance_enterprise ou retention_smb")
    horizon_sprints: int | None = Field(None, ge=1, le=12, description="un autre horizon, en sprints")


def move_row(move: MoveView) -> dict[str, Any]:
    """One feature whose place changes, as the model reads it: before and after, by code."""
    row: dict[str, Any] = {
        **keyed("request", move.request_id, model_text(move.title, 120)),
        "position_avant": move.before_position,
        "position_apres": move.after_position,
        "categorie_avant": None if move.before_category is None else CATEGORY_LABEL[move.before_category],
        "categorie_apres": None if move.after_category is None else CATEGORY_LABEL[move.after_category],
    }
    if move.crossed is not None:
        row["ligne_de_coupe"] = CROSSED[move.crossed]
    return row


def preview_data(view: PreviewView) -> dict[str, Any]:
    """A what-if as the model reads it: the horizon, the cut line before and after, the moves, and the
    points pinned in the next sprint after it when the PO pinned any (ADR-092)."""
    h = view.horizon
    data: dict[str, Any] = {
        "lens": view.lens,
        "horizon": {"sprints": h.sprints, "points": round(h.total_points, 1)},
        "ligne_de_coupe_avant": view.cut_line_before,
        "ligne_de_coupe_apres": view.cut_line_after,
        "count": len(view.moves),
        "moves": [move_row(m) for m in view.moves],
        "note": NOTE if view.moves else NOTHING_MOVES,
    }
    if view.pinned_points > 0:
        data["epingles_apres"] = {
            "points": round(view.pinned_points, 1),
            "prochain_sprint_points": round(h.next_sprint_points, 1),
            "depassent_le_prochain_sprint": view.pinned_over_capacity,
        }
    return data


async def simulate_ranking(args: SimulateRankingArgs, env: ToolEnv) -> ToolResult:
    """The moves the hypothetical changes would make; a refusal for a bug, a request not in the plan, a
    change that changes nothing, or an unknown lens."""
    plan = await plan_or_refusal(env, args.lens)
    planned = {f.request_id for f in plan.features}
    bugs = {b.request_id for b in plan.bugs}
    for change in args.changes:
        key = ObjectRef("request", change.request)
        if change.request in bugs:
            raise ToolError(f"{key} est un bug : il a sa voie (sévérité), hors du classement RICE")
        if change.request not in planned:
            raise ToolError(f"{key} n'est pas dans le plan : list_items(type=request, sort=rank) le montre")
        if change.impact_level is None and change.effort_points is None and change.moscow is None:
            raise ToolError(f"{key} : dis ce qui change (impact_level, effort_points ou moscow)")
    request = PreviewRequest(
        lens=args.lens,
        horizon_sprints=args.horizon_sprints,
        changes=[
            ChangeInput(request_id=c.request, **c.model_dump(exclude={"request"})) for c in args.changes
        ],
    )
    try:
        view = await env.data.preview(request)
    except ValueError as e:
        raise ToolError(unknown_lens(args.lens)) from e
    refs = merge_refs(
        {"request": [c.request for c in args.changes]}, {"request": [m.request_id for m in view.moves]}
    )
    # the chat shows the moves under the chip, as a priority proposal's card does (computed by code)
    return ToolResult(
        data=preview_data(view), refs=refs, count=len(view.moves), preview=view.model_dump(mode="json")
    )
