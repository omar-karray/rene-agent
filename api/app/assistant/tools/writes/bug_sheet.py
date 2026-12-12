"""Runs `draft_bug_sheet` (plan LB.2, ADR-123): the sheet of a bug request, drafted by the `bug_sheet` graph
and left waiting for the PO on its card. No tool sends it: the PO's « Valider et envoyer dans Plane » resumes
the graph's own `interrupt()` (hard rule 4); René only tells them where the button is.

Bounded like `draft_story` (ADR-045, ADR-112): at most one draft per turn, on a request the PO named,
selected, or a tool showed before any customer text was read (`ToolEnv.draftable`, rule 11), when their
message asks for a change (`ToolEnv.asks_change`). A feature gets a story (`draft_story`), never a sheet; a
bug already in Plane is the team's there.

`ChatBugSheets` is the port on the graph itself: a draft runs as its own task in a fresh context, so the
sheet graph starts as a root graph with its own thread (never a subgraph of the chat's turn, whose run config
LangGraph would otherwise read, and whose turn the sheet's `interrupt()` would pause); the chat awaits it
through `asyncio.shield`, so a stopped turn leaves the draft running to the PO's review. The context carries
who asked and the conversation (`activity.scope.carried`, as a story's draft): the sheet's `story.drafted` is
the PO's, recorded in this conversation, so its « after » line does not repeat the card's (layer 4b join).
"""

import asyncio
from collections.abc import Coroutine
from typing import Any, Protocol

from pydantic import BaseModel, ConfigDict

from app.activity.scope import carried
from app.assistant.refs import ObjectRef
from app.assistant.tools.args import RequestKey, StrictArgs, request_field
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.result import ToolError, ToolResult, merge_refs
from app.bugs.basis import NotABug
from app.bugs.context import BugsContext
from app.bugs.runner import AlreadySent, SheetNotFound, start_sheet, waiting_sheet
from app.core.llm import LLMOutputError, LLMUnavailable
from app.domain.keys import format_key
from app.domain.vocabulary import Severity
from app.stories.basis.select import NoNeedToShow
from app.stories.store import RequestNotFound, Status

NOT_ASKED = (
    "la PO n'a pas demandé la fiche de ce bug dans son message : n'en rédige pas ; propose-la-lui en une "
    "phrase"
)
IS_A_FEATURE = "la demande {key} est une fonctionnalité : sa user story s'écrit avec draft_story"
SEND_IS_THE_POS = (
    "l'envoi dans Plane se fait par la validation de la PO : elle clique sur « Valider et envoyer dans "
    "Plane » sur la fiche ; tu n'envoies rien et tu ne dis jamais que c'est envoyé"
)


class BugSheetCard(BaseModel):
    """Where a bug's sheet stands, for the model and for the chat's card."""

    model_config = ConfigDict(frozen=True)

    sheet_id: int
    request_id: int
    status: Status
    waiting: bool
    title: str
    severity: Severity  # code's, written on the sheet
    accounts: tuple[str, ...]
    evidence_ids: tuple[int, ...]
    plane_issue_id: str | None = None


class BugSheets(Protocol):
    """The `bug_sheet` graph as `draft_bug_sheet` reaches it."""

    async def draft(self, request_id: int) -> BugSheetCard:
        """The bug's waiting sheet, or a new draft (a model call) that waits for the PO. `AlreadySent` once
        in Plane; `NotABug`, `NoNeedToShow`, `RequestNotFound`, `LLMUnavailable`, `LLMOutputError`."""
        ...

    async def card(self, sheet_id: int) -> BugSheetCard | None:
        """Where the sheet stands (read again at the PO's next message, `graph/story_turn.watch`); None: no
        such sheet, or the PO deleted it."""
        ...


class ChatBugSheets:
    """`BugSheets` on the graph itself, through its runner (`bugs/runner.py`)."""

    def __init__(self, context: BugsContext) -> None:
        self._context = context

    async def draft(self, request_id: int) -> BugSheetCard:
        outcome = await _detached(start_sheet(self._context, request_id))
        card = await self.card(outcome.sheet_id)
        if card is None:  # pragma: no cover  (the row was just written)
            raise ToolError("la fiche rédigée est introuvable")
        return card

    async def card(self, sheet_id: int) -> BugSheetCard | None:
        try:
            record, waiting = await waiting_sheet(self._context, sheet_id)
        except SheetNotFound:
            return None
        if record.deleted_at is not None or record.request_id is None:
            return None
        sheet = record.sheet
        return BugSheetCard(
            sheet_id=record.id,
            request_id=record.request_id,
            status=record.status,
            waiting=waiting,
            title=str(sheet.get("title", "")),
            severity=sheet["severity"],
            accounts=tuple(sheet.get("accounts", ())),
            evidence_ids=tuple(int(i) for i in sheet.get("evidence_ids", ())),
            plane_issue_id=record.plane_issue_id,
        )


async def _detached[T](work: Coroutine[Any, Any, T]) -> T:
    """Runs `work` in a fresh context carrying who acts and where; a stopped turn does not cancel it."""
    task = asyncio.get_running_loop().create_task(work, context=carried())
    return await asyncio.shield(task)


class DraftBugSheetArgs(StrictArgs):
    request: RequestKey = request_field("clé du bug, REQ-<n>")


def card_data(card: BugSheetCard) -> dict[str, Any]:
    """The sheet as the model reads it: keys and code's facts, never its words (the card shows them)."""
    return {
        "bug_ref": format_key("request", card.request_id),
        "titre": card.title,
        "statut": card.status,
        "attend_la_po": card.waiting,
        "gravite": card.severity,
        "comptes": list(card.accounts),
        "preuves": [format_key("feedback", i) for i in card.evidence_ids],
        "envoi": SEND_IS_THE_POS,
        "carte": "la fiche s'affiche en entier sous ta réponse, telle qu'enregistrée : présente-la en une "
        "phrase par la clé du bug, sans la réécrire ni la résumer",
    }


async def draft_bug_sheet(args: DraftBugSheetArgs, env: ToolEnv) -> ToolResult:
    """The bug's waiting sheet, or a new one, when the bounds hold."""
    key = ObjectRef("request", args.request)
    sheets = env.bug_sheets
    if sheets is None:
        raise ToolError("la fiche d'un bug ne se rédige pas ici : dis-le à la PO")
    if env.drafted:
        raise ToolError("une seule rédaction par message : réponds avec celle déjà faite")
    if not env.asks_change:
        raise ToolError(NOT_ASKED)
    if args.request not in env.draftable:
        raise ToolError(
            f"la demande {key} n'a été ni nommée par la PO ni vue avant la lecture des retours clients : "
            "demande à la PO de quel bug il s'agit, avec sa clé"
        )
    kind = await env.data.request_kind(args.request)
    if kind is None:
        raise ToolError(f"la demande {key} n'existe pas")
    if kind == "feature":
        raise ToolError(IS_A_FEATURE.format(key=key))
    try:
        card = await sheets.draft(args.request)
    except AlreadySent as e:
        raise ToolError(
            f"le bug {key} est déjà dans Plane : c'est là-bas que l'équipe le suit ; ne rédige pas "
            "d'autre fiche"
        ) from e
    except NotABug as e:  # reclassified as a feature since the check above
        raise ToolError(
            f"la demande {key} est une fonctionnalité : sa user story s'écrit avec draft_story"
        ) from e
    except (NoNeedToShow, RequestNotFound) as e:
        raise ToolError(
            f"la demande {key} n'a aucun besoin sur lequel fonder une fiche (ses retours sont signalés ou "
            "elle n'en a pas) : dis-le à la PO"
        ) from e
    except (LLMUnavailable, LLMOutputError) as e:
        raise ToolError("la rédaction de la fiche a échoué (modèle injoignable ou réponse invalide)") from e
    refs = merge_refs({"request": [card.request_id]}, {"feedback": list(card.evidence_ids)})
    return ToolResult(data=card_data(card), refs=refs, count=1, bug_sheet_id=card.sheet_id)
