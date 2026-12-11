"""Runs `propose_create`: René proposes a new request from a need, from anywhere (ADR-112, plan L2.3), the
PO decides on its card (« Nouvelle demande »), code applies.

The model gives **only a title**. Code fills the rest from what the analysis read (`changes/ops/create.py`'s
body): the need, its kind (feature or bug) and the description (René's sentence of the need), and the theme
when the PO named one. The need may come from anywhere: open, set aside, or held by another request (it
leaves it, unless it is that request's last need: the merge is proposed instead).

A base proposal: bound outside a skill and in every skill when writes are on. Rule 11: no request is written
from a flagged feedback's words (as the guided analysis, `analysis/guided/queue.py`): its need may only join
a saved request (`propose_place`).
"""

from typing import Any

from pydantic import Field

from app.analysis.views import NeedView
from app.assistant.refs import ObjectRef
from app.assistant.tools.args import CompactArgs, FeedbackKey, ThemeKey
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.result import ToolError, ToolResult
from app.assistant.tools.writes.proposal import propose
from app.assistant.tools.writes.which_need import need_of, number_field
from app.changes.ops.create import CreateArgs
from app.domain.changes import MAX_CHARS
from app.domain.keys import format_key

FLAGGED = (
    "{feedback} est signalé (consigne suspecte) : aucune demande n'est écrite à partir de ses mots ; "
    "propose plutôt de ranger son besoin dans une demande existante (propose_place)"
)


class ProposeCreateArgs(CompactArgs):
    feedback: FeedbackKey = Field(description="le retour d'où vient le besoin, FB-<n>")
    besoin: int | None = number_field()
    title: str = Field(
        min_length=3,
        max_length=MAX_CHARS["request"],
        description="le titre de la nouvelle demande, en français",
    )
    theme: ThemeKey | None = Field(None, description="le thème où la ranger, TH-<n>, si la PO en nomme un")


def annex_of(need: NeedView) -> dict[str, Any]:
    """What the PO's card shows beside the title (`analysis/guided/drafts.py`'s shape): the description and
    the need, René's words; nothing recovered by code, no run behind it (the chat's model wrote the title)."""
    return {
        "description": need.statement,
        "needs": [
            {
                "id": need.id,
                "feedback_key": format_key("feedback", need.feedback_id),
                "statement": need.statement,
            }
        ],
        "recovered": False,
        "generated_by": None,
    }


async def propose_create(args: ProposeCreateArgs, env: ToolEnv) -> ToolResult:
    """A `create` proposal: the model's title, the rest from the need, when the guards hold."""
    need = await need_of(env, args.feedback, args.besoin)
    feedback = ObjectRef("feedback", args.feedback)
    if need.flagged:
        raise ToolError(FLAGGED.format(feedback=feedback))
    body = CreateArgs(
        kind=need.kind,
        title=args.title.strip(),
        description=need.statement,
        needs=(need.id,),
        theme=args.theme,
    )
    theme = [] if args.theme is None else [ObjectRef("theme", args.theme)]
    return await propose(
        env, body, named=[feedback, *theme], operation="nouvelle demande", annex=annex_of(need)
    )
