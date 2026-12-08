"""Runs `propose_merge`, `propose_move` and `propose_delete`: René proposes one of P6a's operations, the PO
decides on its card, code applies (ADR-065, René v2.3).

Bound only inside the skill « Organiser les demandes » (`skills/organiser/SKILL.md`), which the PO starts
herself (`/organiser`, or a button): the skill is these tools' intent, so a customer text cannot start one.
Each writes a waiting `change_proposal` through the changes service and its graph pauses at the
`interrupt()` (hard rule 4); the operation's rules are the service's (`app/changes/ops/`): a request that
holds a story or the PO's priority never disappears, a request is never merged into itself. The shared
guards are in `writes/proposal.py`.

- `propose_merge(absorbed, into)`: the absorbed request's needs join the kept one, the absorbed one goes;
- `propose_move(request, theme)`: the request joins another theme;
- `propose_delete(request)`: « Pas une demande »: the request goes, its needs are set aside.
"""

from pydantic import Field

from app.assistant.refs import ObjectRef
from app.assistant.tools.args import CompactArgs, RequestKey, ThemeKey, request_field
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.result import ToolError, ToolResult, merge_refs
from app.assistant.tools.writes.proposal import ORGANISE, REFUSED, card_data, check_named, port_for
from app.changes.ops.base import OperationArgs
from app.changes.ops.delete import DeleteArgs
from app.changes.ops.merge import MergeArgs
from app.changes.ops.move import MoveArgs
from app.domain.changes import OperationRefused, TargetNotFound


class ProposeMergeArgs(CompactArgs):
    absorbed: RequestKey = Field(
        description="la demande qui disparaît, REQ-<n> : ses besoins rejoignent l'autre"
    )
    into: RequestKey = Field(description="la demande gardée, REQ-<n>")


class ProposeMoveArgs(CompactArgs):
    request: RequestKey = request_field("la demande à déplacer, REQ-<n>")
    theme: ThemeKey = Field(description="le thème où elle va, TH-<n>")


class ProposeDeleteArgs(CompactArgs):
    request: RequestKey = request_field("la demande qui n'en est pas une, REQ-<n>")


async def _propose(env: ToolEnv, args: OperationArgs, operation: str, named: list[ObjectRef]) -> ToolResult:
    """The shared path: the guards, the proposal through the service, its card; refusals in French."""
    port = port_for(env, intent=False, skill=ORGANISE)
    check_named(env, *named)
    try:
        view = await port.propose(args, env.thread_id)
    except TargetNotFound as e:
        raise ToolError(f"{', '.join(map(str, named))} : l'un d'eux n'existe pas") from e
    except OperationRefused as e:
        raise ToolError(REFUSED[e.reason]) from e
    refs = merge_refs(
        {"request": [int(r.id) for r in named if r.type == "request"]},
        {"theme": [int(r.id) for r in named if r.type == "theme"]},
    )
    return ToolResult(data=card_data(view, operation), refs=refs, count=1, proposal_id=view.id)


async def propose_merge(args: ProposeMergeArgs, env: ToolEnv) -> ToolResult:
    """A merge proposal: `absorbed` into `into`."""
    named = [ObjectRef("request", args.absorbed), ObjectRef("request", args.into)]
    return await _propose(env, MergeArgs(absorbed=args.absorbed, into=args.into), "fusionner", named)


async def propose_move(args: ProposeMoveArgs, env: ToolEnv) -> ToolResult:
    """A move proposal: `request` to `theme`."""
    named = [ObjectRef("request", args.request), ObjectRef("theme", args.theme)]
    return await _propose(env, MoveArgs(request=args.request, theme=args.theme), "déplacer", named)


async def propose_delete(args: ProposeDeleteArgs, env: ToolEnv) -> ToolResult:
    """A « Pas une demande » proposal on `request`."""
    named = [ObjectRef("request", args.request)]
    return await _propose(env, DeleteArgs(request=args.request), "pas une demande", named)
