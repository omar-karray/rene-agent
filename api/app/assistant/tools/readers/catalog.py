"""Runs the v1 tools that read the screens' three lists: the themes (`get_themes`), the RICE ranking
(`get_ranking`) and the bug triage by severity (`get_bug_triage`).
"""

from typing import Any, Literal

from pydantic import Field, field_validator

from app.assistant.tools.args import StrictArgs, clamp
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.readers.objects import (
    cut_line_refs,
    plan_head,
    plan_or_refusal,
    plan_row,
    theme_refs,
    theme_row,
    triage_refs,
    triage_row,
)
from app.assistant.tools.result import ToolResult, merge_refs
from app.assistant.tools.rows import keyed
from app.assistant.tools.text import model_text


class GetThemesArgs(StrictArgs):
    spikes_only: bool = Field(False, description="seulement les thèmes en hausse (pic)")
    limit: int = Field(8, description="nombre de thèmes, 10 au plus, les plus gros d'abord")

    _cap = field_validator("limit")(clamp)


class GetRankingArgs(StrictArgs):
    lens: str | None = Field(None, description="lentille stratégique : croissance_enterprise, retention_smb")
    top: int = Field(5, description="nombre de demandes, 10 au plus, dans l'ordre du classement")

    _cap = field_validator("top")(clamp)


class GetBugTriageArgs(StrictArgs):
    severity: Literal["S1", "S2", "S3"] | None = Field(None, description="seulement cette sévérité")


async def get_themes(args: GetThemesArgs, env: ToolEnv) -> ToolResult:
    """The largest themes first (spiking ones only, when asked), with the total beside the part shown."""
    themes = [t for t in await env.data.themes() if t.trend.spike or not args.spikes_only]
    shown = themes[: args.limit]
    items = [theme_row(t) for t in shown]
    return ToolResult(
        data={"total": len(themes), "count": len(items), "items": items},
        refs=theme_refs(shown),
        count=len(items),
    )


async def get_ranking(args: GetRankingArgs, env: ToolEnv) -> ToolResult:
    """The plan's first features under a lens (TV.1: plan order, the cut line, the horizon), and its bug lane;
    a note when none is computed."""
    plan = await plan_or_refusal(env, args.lens)
    shown = plan.features[: args.top]
    data: dict[str, Any] = {
        **plan_head(plan),
        "total": len(plan.features),
        "count": len(shown),  # « le top 5 »: the rows shown, the plan's first
        "items": [plan_row(i) for i in shown],
        "bugs_set_aside": [
            {**keyed("request", b.request_id, model_text(b.title, 120)), "severity": b.severity}
            for b in plan.bugs
        ],
    }
    if plan.run is None:
        data["note"] = "aucune priorisation calculée : la PO lance « Calculer » sur l'écran Priorisation"
    refs = merge_refs(
        {"request": [i.request_id for i in shown]},
        {"request": [b.request_id for b in plan.bugs]},
        cut_line_refs(plan),  # the two features beside the cut line, which the head names
    )
    return ToolResult(data=data, refs=refs, count=len(shown))


async def get_bug_triage(args: GetBugTriageArgs, env: ToolEnv) -> ToolResult:
    """The triaged bugs, of one severity when asked."""
    views = [v for v in await env.data.triage() if args.severity is None or v.severity == args.severity]
    data = {"count": len(views), "items": [triage_row(v) for v in views]}
    return ToolResult(data=data, refs=triage_refs(views), count=len(views))
