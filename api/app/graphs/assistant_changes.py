"""René proposes, the PO decides, code applies (René v2 P3, ADR-063): the chat's one write tool, and its live
adapter.

`propose_rename(ref, title)` writes a proposal and nothing else: the proposal row (`Changes.propose_rename`)
and its graph, paused at its `interrupt()` (`graphs/changes.py`). It returns the card's data; the PO's
buttons (`POST /proposals/{id}/decision`) or her typed « oui » apply it. There is no model-visible tool that
applies, decides or undoes anything.

It is bound only when `ASSISTANT_WRITES` is on (D7: writes stay behind a flag until the scenario eval is
green), and it is bounded three ways, like `draft_story` (ADR-045):
- the PO's own message asks to rename (`asks_to_rename`): a customer text read in a tool result cannot;
- the target is one the PO named (her message, the screen's selection) or one the conversation showed before
  this turn read customer words (`ToolEnv.writable`): a quote cannot pick it (rule 11);
- the title is checked by code (`domain/changes.clean_title`): trimmed, non-empty, at most the column's
  length, different from what is shown.

The target is a typed key, `REQ-34` or `TH-12` (D1); until the typed keys land everywhere (P0), today's
`request:34` and `theme:12` are read too.
"""

import asyncio
import contextvars
import re
from collections.abc import Coroutine
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.changes.service import Changes, Decision, ProposalView, TargetNotFound
from app.domain.changes import MAX_CHARS, Target, TargetKeyError, TitleRefused
from app.graphs.assistant_base import ToolEnv, ToolError, ToolResult, model_text
from app.graphs.assistant_refs import RefError, parse_ref
from app.graphs.changes import ChangesContext, open_review, resume_review

# The PO asks to rename in her own message: « renomme la demande 34 en … », « rebaptise ce thème »,
# « change le titre de REQ-34 », « rename TH-12 ». Not « quel est le titre de… ».
RENAME_INTENT = re.compile(
    r"\b(?:renomm\w*|rebaptis\w*|renam\w*|retitr\w*)\b"
    r"|\b(?:chang\w*|modifi\w*|corrig\w*|remplac\w*)\b(?:\W+\w+){0,3}?\W+(?:titre|nom|libell[ée]\w*)\b",
    re.IGNORECASE,
)


def asks_to_rename(text: str) -> bool:
    return RENAME_INTENT.search(text) is not None


def target_of(ref: str) -> Target:
    """`REQ-34` / `TH-12`, or today's `request:34` / `theme:12`. A `ValueError` (the retry's message) else."""
    try:
        return Target.parse(ref)
    except TargetKeyError:
        pass
    try:
        parsed = parse_ref(ref, ("request", "theme"))
    except RefError as e:
        raise ValueError(f"référence invalide {ref[:40]!r} : REQ-<n> (demande) ou TH-<n> (thème)") from e
    return Target("request" if parsed.type == "request" else "theme", int(parsed.id))


class ProposeRenameArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ref: str = Field(
        min_length=3, max_length=40, description="la demande ou le thème à renommer : REQ-<n> ou TH-<n>"
    )
    title: str = Field(
        min_length=1, max_length=MAX_CHARS["request"], description="le nouveau titre, en français"
    )

    @field_validator("ref")
    @classmethod
    def _target(cls, value: str) -> str:
        return target_of(value).key

    def target(self) -> Target:
        return Target.parse(self.ref)


REFUSED_TITLE = {
    "empty": "le titre proposé est vide",
    "too_long": "le titre proposé est trop long",
    "unchanged": "c'est déjà le titre affiché : rien à proposer",
}


def proposal_data(view: ProposalView) -> dict[str, Any]:
    """The card as the model reads it: what is proposed, and that the PO decides."""
    target = view.target
    return {
        "proposal_id": view.id,
        "cible": target.key,
        "operation": "renommer",
        "titre_actuel": model_text(view.before, 300),  # generated from customer words: defused
        "titre_propose": model_text(view.after, 300),
        "statut": view.status,
        "next": "la PO applique, modifie ou ignore la proposition avec les boutons de sa carte ; rien ne "
        "change sans sa décision",
    }


async def propose_rename(args: ProposeRenameArgs, env: ToolEnv) -> ToolResult:
    if env.changes is None:
        raise ToolError("les modifications ne sont pas activées : réponds sans rien proposer")
    if not env.rename_intent:
        raise ToolError("la PO n'a pas demandé de renommer dans son message : ne propose rien, réponds-lui")
    target = args.target()
    if target.id not in env.writable.get(target.type, frozenset()):
        raise ToolError(
            f"{target.key} n'a été ni nommé par la PO, ni sélectionné à l'écran, ni vu dans la conversation "
            "avant la lecture de textes clients : demande à la PO lequel renommer"
        )
    try:
        view = await env.changes.propose_rename(target, args.title, env.thread_id)
    except TargetNotFound as e:
        raise ToolError(f"{target.key} n'existe pas") from e
    except TitleRefused as e:
        raise ToolError(REFUSED_TITLE[e.problem]) from e
    return ToolResult(data=proposal_data(view), refs={target.type: [target.id]}, count=1, proposal_id=view.id)


# ── The live adapter ────────────────────────────────────────────────────────────────────────────────


class ChatProposals:
    """`Proposals` on the service and the `changes` graph. The graph runs as its own task in an empty
    context: it starts as a root graph with its own thread (`proposal-<id>`), never as a subgraph of the
    chat's turn, whose run config LangGraph would otherwise read from the context (and whose turn the
    proposal's `interrupt()` would pause). The same reason as `StoriesDrafts`."""

    def __init__(self, context: ChangesContext) -> None:
        self._context = context

    @property
    def _changes(self) -> Changes:
        return self._context.changes

    async def propose_rename(self, target: Target, title: str, thread_id: str | None) -> ProposalView:
        view = await self._changes.propose_rename(target, title, thread_id=thread_id)
        return await _detached(open_review(self._context, view.id))

    async def in_thread(self, thread_id: str, limit: int) -> list[ProposalView]:
        return await self._changes.in_thread(thread_id, limit)

    async def decide(self, proposal_id: int, decision: Decision) -> ProposalView:
        return await _detached(resume_review(self._context, proposal_id, decision))


async def _detached[T](work: Coroutine[Any, Any, T]) -> T:
    """Runs `work` in an empty context; a stopped chat turn does not cancel it (`shield`)."""
    task = asyncio.get_running_loop().create_task(work, context=contextvars.Context())
    return await asyncio.shield(task)
