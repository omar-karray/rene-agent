"""Runs `propose_priority`: René proposes to change a request's priority, the PO decides, code applies (TV.1
decision 7, ADR-063's pattern).

`propose_priority(request, impact_level?, effort_points?, moscow?, sprint?, note)` writes a `reprioritize`
proposal through the changes service and nothing else: its graph pauses at the `interrupt()`, and only the
PO's card (or her typed « oui ») applies it, through V3's override service and the change log, undoable. The
proposal holds the request's whole override state as the PO would have it (what she set before, with this
change laid over it), the shape V3 pinned: `{"operation": "reprioritize", "request": <id>, "override":
Override}`. `sprint` pins the request in (`in`) or out (`out`) of the next sprint (ADR-092); taking a pin away
is the screen's « Retirer l'épingle ». A proposal whose every field is already the request's is refused
before it is written (`same_priority`): only the note would change.

What the change would move is code's: the plan's what-if (`prioritization.ranking.preview`) is computed
before the proposal is written, and both the model and the PO's card read it (`ToolResult.preview`).

Bound only when `ASSISTANT_WRITES` is on, bounded like `propose_rename` (`writes/proposal.py`): the PO's own
message asks to change a priority (`asks_to_reprioritize`), the request is one she named, had on screen or saw
before this turn read customer words (rule 11), one proposal per turn. A bug is refused: its lane is severity.
"""

import re

from pydantic import Field

from app.assistant.refs import ObjectRef
from app.assistant.tools.args import CompactArgs, RequestKey, request_field
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.readers.objects import CATEGORY_LABEL, plan_or_refusal
from app.assistant.tools.readers.simulate import preview_data
from app.assistant.tools.result import ToolError, ToolResult, merge_refs
from app.assistant.tools.writes.proposal import card_data, check_named, port_for
from app.domain.changes import OperationRefused, TargetNotFound
from app.prioritization.overrides.model import Override
from app.prioritization.rules.plan import SprintPin
from app.prioritization.rules.scoring import ImpactLevel, MoSCoW
from app.prioritization.views import ChangeInput, PreviewRequest

# The PO asks to change a priority in her own message: a verb that moves or sets (« passe REQ-<n> en Must »,
# « remonte cette demande », « mets l'effort à 5 points », « repriorise », « mets REQ-<n> dans le prochain
# sprint », « sors-la du sprint ») a few words from what it moves; or a pin (« épingle REQ-<n> », « pas ce
# sprint »). Not « pourquoi REQ-<n> est en Must ? » nor « quelle est la priorité de… ».
PRIORITY_INTENT = re.compile(
    r"\b(?:r?e?priori[sz]\w*|rétrograd\w*|retrograd\w*|[ée]pingl\w*|d[ée]s[ée]pingl\w*)\b"
    r"|\bpas\s+ce\s+sprint\b"
    r"|\b(?:pass\w*|mets|mettre|mettez|met|place\w*|monte\w*|remonte\w*|descend\w*|baisse\w*|"
    r"chang\w*|modifi\w*|ajust\w*|fix\w*|relev\w*|rabaiss\w*|abaiss\w*|sor[st]\w*|retir\w*|enl[eè]v\w*)\b"
    r"(?:\W+\w+){0,6}?\W+"
    r"(?:must|should|could|won'?t|priorit\w*|impact|effort|cat[ée]gorie|moscow|points?|sprint)\b"
    # « remonte cette demande », « descends REQ-<n> »: a move up or down, said of a request
    r"|\b(?:remonte\w*|descend\w*|baisse\w*)\b(?:\W+\w+){0,2}?\W+(?:demande|req)\b",
    re.IGNORECASE,
)


def asks_to_reprioritize(text: str) -> bool:
    """Whether the PO's message asks to change a request's priority (`PRIORITY_INTENT`)."""
    return PRIORITY_INTENT.search(text) is not None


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
    port = port_for(env, intent=env.priority_intent)
    key = ObjectRef("request", args.request)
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
        raise ToolError(f"{key} est un bug : il passe par le tri de sévérité, pas par une priorité RICE")
    item = next((f for f in plan.features if f.request_id == args.request), None)
    if item is None:
        raise ToolError(f"{key} n'est pas dans le plan : il n'a pas de priorité à changer")
    current = item.override or Override()
    if all(getattr(current, k) == v for k, v in given.items()):
        raise ToolError(f"{key} a déjà ces valeurs : rien ne change, aucune proposition (same_priority)")
    override = current.model_copy(update={**given, "note": args.note})
    change = ChangeInput.model_validate({"request_id": args.request, **given})
    preview = await env.data.preview(PreviewRequest(changes=[change]))
    try:
        view = await port.propose_priority(args.request, override, env.thread_id)
    except TargetNotFound as e:
        raise ToolError(f"{key} n'existe pas") from e
    except OperationRefused as e:
        raise ToolError(f"{key} : proposition refusée ({e.reason})") from e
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
    refs = merge_refs({"request": [args.request]}, {"request": [m.request_id for m in preview.moves]})
    return ToolResult(
        data=card_data(view, "reprioriser", **shown),
        refs=refs,
        count=1,
        proposal_id=view.id,
        preview=preview.model_dump(mode="json"),
    )
