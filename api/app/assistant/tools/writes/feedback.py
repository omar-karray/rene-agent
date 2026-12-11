"""Runs `propose_feedback_change`: René proposes to take a feedback out of the analysis, or to bring it back,
the PO decides on its card, code applies (ADR-113, plan L4.3, §3c).

- `exclude`: « hors analyse »: no analysis reads it any more; its needs already placed stay where they are
  (`exclude`: the feedback is not to be analysed, what was read in it is not wrong);
- `include`: it comes back, to be analysed again (`include`).

A feedback itself is never edited nor deleted: it is the customer's fixed input (plan §3c, the boundary).
A base proposal (rev 2 layer 5, owner 2026-12-11): bound in every turn that may propose, inside a skill or
outside, like a rename (`WRITE_TOOLS`, ADR-112's base set).
"""

from typing import Literal

from pydantic import Field

from app.assistant.refs import ObjectRef
from app.assistant.tools.args import CompactArgs, FeedbackKey
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.result import ToolResult
from app.assistant.tools.writes.proposal import propose
from app.changes.ops.exclude import ExcludeArgs
from app.changes.ops.include import IncludeArgs

FeedbackChange = Literal["exclude", "include"]


class ProposeFeedbackChangeArgs(CompactArgs):
    op: FeedbackChange = Field(
        description="exclude (le sortir de l'analyse : hors analyse) ou include (le remettre dans l'analyse)"
    )
    feedback: FeedbackKey = Field(description="le retour, FB-<n>")


async def propose_feedback_change(args: ProposeFeedbackChangeArgs, env: ToolEnv) -> ToolResult:
    """A feedback taken out of the analysis, or brought back, when the guards hold."""
    named = [ObjectRef("feedback", args.feedback)]
    if args.op == "exclude":
        return await propose(
            env, ExcludeArgs(feedback=args.feedback), named=named, operation="sortir de l'analyse"
        )
    return await propose(
        env, IncludeArgs(feedback=args.feedback), named=named, operation="remettre dans l'analyse"
    )
