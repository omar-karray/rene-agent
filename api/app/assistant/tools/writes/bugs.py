"""Runs `propose_bug_change`: René proposes one of the PO's decisions on a bug, the PO decides on its card,
code applies (ADR-119, plan LB.1). One tool, three kinds:

- `status`: « à trier » (`to_triage`), « à corriger » (`to_fix`: it takes its place in the sprint's bug
  reserve), « ne sera pas corrigé » (`wont_fix`, with the PO's reason) (`bug_status`);
- `severity`: the PO's severity beside code's, with a note; none: code's stands again (`bug_severity`);
- `reclassify`: « ce n'est pas un bug » (a feature, ranked from then on) or the reverse; its needs' kind
  follows (`reclassify`).

Code's triage (S1 to S3, counted in accounts) is never the model's: the PO's override sits beside it. A bug is
never sent to Plane from here: its sheet goes on the PO's own click (hard rule 4). Bound in « Organiser les
demandes ».
"""

from typing import Literal

from pydantic import Field

from app.assistant.refs import ObjectRef
from app.assistant.tools.args import CompactArgs, RequestKey, request_field
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.result import ToolError, ToolResult
from app.assistant.tools.writes.proposal import body, propose
from app.changes.ops.base import OperationArgs
from app.changes.ops.bug_severity import BugSeverityArgs
from app.changes.ops.bug_status import BugStatusArgs
from app.changes.ops.reclassify import ReclassifyArgs
from app.domain.vocabulary import BugStatus, NeedKind, Severity

BugChange = Literal["status", "severity", "reclassify"]

WORDS: dict[BugChange, str] = {
    "status": "changer le statut du bug",
    "severity": "changer la sévérité du bug",
    "reclassify": "changer le type de la demande",
}


class ProposeBugChangeArgs(CompactArgs):
    op: BugChange = Field(
        description="status (à trier, à corriger, ne sera pas corrigé), severity (la sévérité de la PO), "
        "reclassify (ce n'est pas un bug, ou l'inverse)"
    )
    request: RequestKey = request_field("la demande, REQ-<n>")
    status: BugStatus | None = Field(
        None, description="status : to_triage (à trier), to_fix (à corriger), wont_fix (ne sera pas corrigé)"
    )
    severity: Severity | None = Field(None, description="severity : S1, S2 ou S3 ; absent : celle du code")
    kind: NeedKind | None = Field(None, description="reclassify : feature (pas un bug) ou bug")
    note: str | None = Field(
        None, max_length=1000, description="la raison de la PO, en français (obligatoire pour wont_fix)"
    )


async def propose_bug_change(args: ProposeBugChangeArgs, env: ToolEnv) -> ToolResult:
    """A bug's status, severity or kind, proposed when the guards hold."""
    named = [ObjectRef("request", args.request)]
    return await propose(env, _operation(args), named=named, operation=WORDS[args.op])


def _operation(args: ProposeBugChangeArgs) -> OperationArgs:
    """The operation's body; a French `ToolError` for a field the kind needs and the call left out."""
    match args.op:
        case "status":
            if args.status is None:
                raise ToolError("status : donne le statut (to_triage, to_fix ou wont_fix)")
            if args.status == "wont_fix" and not args.note:
                raise ToolError("wont_fix : donne la raison de la PO (note)")
            return body(BugStatusArgs, request=args.request, status=args.status, note=args.note)
        case "severity":
            return body(BugSeverityArgs, request=args.request, severity=args.severity, note=args.note)
        case "reclassify":
            if args.kind is None:
                raise ToolError("reclassify : donne le type (feature ou bug)")
            return body(ReclassifyArgs, request=args.request, kind=args.kind)
