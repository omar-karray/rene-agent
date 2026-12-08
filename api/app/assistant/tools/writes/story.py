"""Runs `draft_story`: a user story for a request, written by the stories graph and left waiting for the PO.

Bounded three ways (ADR-045): the PO's own message must ask for a story (`asks_for_story`: an injected text
in a tool result cannot start one), at most one per turn, and the request must be one the PO named or a tool
showed before any customer text was read. No tool writes to Plane: a story reaches it only through the
stories graph's own `interrupt()`, resumed by the PO (hard rule 4).
"""

import re
from typing import Any

from pydantic import Field

from app.assistant.refs import ObjectRef
from app.assistant.tools.args import RequestKey, StrictArgs
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.ports import StoryCard
from app.assistant.tools.readers.objects import story_view
from app.assistant.tools.result import ToolError, ToolResult, merge_refs
from app.core.llm import LLMOutputError, LLMUnavailable
from app.graphs.stories import NotAStory
from app.graphs.stories_store import RequestNotFound

# The PO asks for a story in their own message: a draft is never started on a text read in a tool result.
# An explicit ask: a write verb, then « story » / « user story » within four words (« Rédige la story de… »,
# « Peux-tu rédiger une user story pour… »); neither « Rédige un résumé » nor « Quelles stories attendent ».
STORY_INTENT = re.compile(
    r"\b(?:r[ée]dig\w*|[ée]cri(?:s|re|vez)|draft\w*|formalis\w*)\b"
    r"(?:\W+\w+){0,4}?\W+(?:user\W+)?stor(?:y|ies)\b",
    re.IGNORECASE,
)


def asks_for_story(text: str) -> bool:
    """Whether the PO's message asks for a story (`STORY_INTENT`)."""
    return STORY_INTENT.search(text) is not None


class DraftStoryArgs(StrictArgs):
    request: RequestKey = Field(description="clé de la demande à formaliser, REQ-<n>")


def _card_data(card: StoryCard, existing: bool) -> dict[str, Any]:
    """The draft as the model reads it: the story's view, whether it was already waiting, and what follows."""
    return {
        **story_view(card),
        "existing_draft": existing,
        "next": "la PO valide, modifie ou rejette ; rien ne part dans Plane sans sa validation",
        # The chat shows the stored draft whole, by code: told so, the model introduces it rather than
        # rewriting it in its own words.
        "carte": "la story s'affiche en entier sous ta réponse, telle qu'enregistrée : présente-la en une ou "
        "deux phrases par sa clé, sans la réécrire",
    }


async def draft_story(args: DraftStoryArgs, env: ToolEnv) -> ToolResult:
    """The request's waiting draft, or a new one from the stories graph, when the three bounds hold."""
    request_id = args.request
    key = ObjectRef("request", request_id)
    if not env.story_intent:
        raise ToolError("la PO n'a pas demandé de story dans son message : n'en rédige pas, réponds-lui")
    if env.drafted:
        raise ToolError("une seule story par message : réponds avec celle déjà rédigée")
    if request_id not in env.draftable:
        raise ToolError(
            f"la demande {key} n'a été ni nommée par la PO ni vue avant la lecture des retours clients : "
            "trouve sa clé avec get_ranking, ou demande à la PO laquelle"
        )
    kind = await env.data.request_kind(request_id)
    if kind is None:
        raise ToolError(f"la demande {key} n'existe pas")
    if kind == "bug":
        raise ToolError(
            f"la demande {key} est un bug : il passe par le triage de sévérité, pas par une story"
        )
    existing = await env.drafts.waiting_for(request_id)
    if existing is not None:
        card = existing
    else:
        try:
            card = await env.drafts.draft(request_id, env.on_step or _no_step)
        except NotAStory as e:
            raise ToolError(f"la demande {key} regroupe surtout des bugs : triage, pas de story") from e
        except RequestNotFound as e:
            raise ToolError(f"la demande {key} n'existe pas") from e
        except (LLMUnavailable, LLMOutputError) as e:
            raise ToolError(
                "la rédaction de la story a échoué (modèle injoignable ou réponse invalide)"
            ) from e
    refs = merge_refs(
        {"story": [card.story_id]}, {"request": [request_id]}, {"feedback": list(card.evidence_ids)}
    )
    return ToolResult(data=_card_data(card, existing is not None), refs=refs, count=1, story_id=card.story_id)


async def _no_step(_: str) -> None:
    """The step callback when the turn follows none (a tool test)."""
    return None
