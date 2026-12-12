"""Runs `propose_priority`: René proposes to change a request's priority, the PO decides, code applies (TV.1
decision 7, ADR-063's pattern, ADR-112).

`propose_priority(request, impact_level?, effort_points?, moscow?, sprint?, note)` writes a `reprioritize`
proposal through the one proposal path (`writes/proposal.py`) and nothing else: only the PO's card (or her
typed « oui ») applies it, through V3's override service and the change log, undoable. The proposal holds the
request's whole override state as the PO would have it (what she set before, with this change laid over it),
the shape V3 pinned: `{"operation": "reprioritize", "request": <id>, "override": Override}`. `sprint` pins
the request in (`in`) or out (`out`) of the next sprint (ADR-092); taking a pin away is the screen's « Retirer
l'épingle ». A proposal whose every field is already the request's is refused before it is written
(`same_priority`): only the note would change. A bug is refused: its lane is severity (`propose_bug_change`).

What the change would move is code's: the plan's what-if (`prioritization.ranking.preview`) is computed
before the proposal is written, and both the model and the PO's card read it (`ToolResult.preview`).

A base proposal: bound outside a skill and in every skill when writes are on, bounded by provenance (the
request is one the PO named, had on screen or saw before this turn read customer words, rule 11), one
proposal per turn.
"""

from dataclasses import replace

from pydantic import Field

from app.assistant.refs import ObjectRef
from app.assistant.tools.args import CompactArgs, RequestKey, request_field
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.readers.objects import CATEGORY_LABEL, plan_or_refusal
from app.assistant.tools.readers.simulate import preview_data
from app.assistant.tools.result import ToolError, ToolResult, merge_refs
from app.assistant.tools.writes.proposal import applied_by, check_named, port_for, propose
from app.changes.ops.reprioritize import ReprioritizeArgs
from app.prioritization.overrides.model import Override
from app.prioritization.rules.plan import SprintPin
from app.prioritization.rules.scoring import ImpactLevel, MoSCoW
from app.prioritization.views import ChangeInput, PreviewRequest


class ProposePriorityArgs(CompactArgs):
    request: RequestKey = request_field("la demande, REQ-<n>")
    impact_level: ImpactLevel | None = Field(None, description="le niveau d'Impact proposé")
    effort_points: float | None = Field(None, gt=0, le=100, description="l'Effort proposé, en points")
    moscow: MoSCoW | None = Field(None, description="le plafond MoSCoW proposé")
    sprint: SprintPin | None = Field(
        None, description="in : la mettre dans le prochain sprint ; out : pas ce sprint"
    )
    note: str = Field(min_length=3, max_length=300, description="pourquoi, en une phrase, en français")


async def propose_priority(args: ProposePriorityArgs, env: ToolEnv) -> ToolResult:
    """Writes a waiting `reprioritize` proposal with its code-computed moves, when the guards hold."""
    key = ObjectRef("request", args.request)
    port_for(env)  # the guards first: no plan is read for a proposal that cannot be written
    check_named(env, key)
    proposed = {
        "impact_level": args.impact_level,
        "effort_points": args.effort_points,
        "moscow": args.moscow,
        "sprint": args.sprint,
    }
    given = {k: v for k, v in proposed.items() if v is not None}
    if not given:
        raise ToolError("dis ce qui change : impact_level, effort_points, moscow ou sprint")
    plan = await plan_or_refusal(env, None)
    if (
        any(b.request_id == args.request for b in plan.bugs)
        or await env.data.request_kind(args.request) == "bug"
    ):
        raise ToolError(
            f"{key} est un bug : il passe par sa sévérité (propose_bug_change), pas par une priorité RICE"
        )
    item = next((f for f in plan.features if f.request_id == args.request), None)
    if item is None:
        raise ToolError(f"{key} n'est pas dans le plan : il n'a pas de priorité à changer")
    current = item.override or Override()
    if all(getattr(current, k) == v for k, v in given.items()):
        why = await applied_by(env, key)
        raise ToolError(f"{key} a déjà ces valeurs{why} : rien ne change, aucune proposition (same_priority)")
    override = current.model_copy(update={**given, "note": args.note})
    change = ChangeInput.model_validate({"request_id": args.request, **given})
    preview = await env.data.preview(PreviewRequest(changes=[change]))
    shown = {
        "avant": {
            "impact_level": item.impact.level,
            "effort_points": round(item.effort.points, 1),
            "moscow": item.moscow.proposed,
            "categorie": CATEGORY_LABEL[item.moscow.category],
            "position": item.position,
        },
        "propose": given,
        "simulation": preview_data(preview),
    }
    result = await propose(
        env,
        ReprioritizeArgs(request=args.request, override=override),
        named=[key],
        operation="reprioriser",
        shown=shown,
        preview=preview.model_dump(mode="json"),
    )
    return replace(result, refs=merge_refs(result.refs, {"request": [m.request_id for m in preview.moves]}))
