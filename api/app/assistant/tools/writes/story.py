"""Runs `draft_story`: a user story for a request, written by the stories graph and left waiting for the PO.

Bounded by provenance, never by the PO's wording (ADR-045, ADR-112): at most one per turn, and the request
must be one the PO named, selected, or a tool showed before any customer text was read (`ToolEnv.draftable`,
rule 11). Whether she asks for one is the intent reader's reading of her message (`ToolEnv.asks_change`).
When she named a request without asking, the refusal tells René to offer a draft and code records the offer
(`NotAsked`): her short « oui » on the next message asks for that request's story, and code holds its key
(`ToolEnv.confirmed_story`): whatever key the model types then, the offered request is drafted (ADR-112 (2),
owner rule C). No tool writes to Plane: a story reaches it only through the stories graph's own `interrupt()`,
resumed by the PO (hard rule 4).
"""

import re
from typing import Any

from app.assistant.refs import ObjectRef
from app.assistant.tools.args import RequestKey, StrictArgs, request_field
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.ports import StoryCard
from app.assistant.tools.readers.objects import story_view
from app.assistant.tools.result import ToolError, ToolResult, merge_refs
from app.core.llm import LLMOutputError, LLMUnavailable
from app.stories.basis.select import NoNeedToShow
from app.stories.store import NotAStory, RequestNotFound

# A short confirmation, the whole message (« oui », « vas-y », « fais-le », « ok go », « oui faites-le ») :
# it asks for a story only when René offered one on the turn before (`ToolEnv.confirmed_story`).
_YES = (
    r"oui|ouais|ok|okay|go|yes|yep|d'accord|daccord|parfait|volontiers|bien\s+s[uû]r|allez(?:[- ]y)?"
    r"|vas[- ]y|fais[- ]le|faites?[- ]le|c'est\s+parti|je\s+confirme|confirm[ée]|stp|svp|merci"
    r"|s'il\s+(?:te|vous)\s+pla[iî]t"
)
CONFIRMATION = re.compile(rf"\A\W*(?:(?:{_YES})\b\W*){{1,4}}\Z", re.IGNORECASE)


def confirms(text: str) -> bool:
    """Whether the PO's whole message is a short confirmation (`CONFIRMATION`): « oui », « vas-y »."""
    return CONFIRMATION.match(text.strip()) is not None


NOT_ASKED = "la PO n'a pas demandé de story dans son message : n'en rédige pas, réponds-lui"
OFFER = "de rédiger un brouillon de story pour {key} (un « oui » de sa part suffira)"


class NotAsked(ToolError):
    """`draft_story` refused because the PO's message did not ask for a story, on a request she may have one
    for: the tools node records it as René's offer (`state.offered_draft`), so her « oui » next turn asks."""

    def __init__(self, message: str, request_id: int) -> None:
        super().__init__(message)
        self.request_id = request_id


class DraftStoryArgs(StrictArgs):
    request: RequestKey = request_field("clé de la demande à formaliser, REQ-<n>")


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


def offered(env: ToolEnv, request_id: int) -> int | None:
    """The request René offers a story for when the PO did not ask: the one the model named if a write may
    name it, else the conversation's subject when it is such a request (the model typed another key, the
    beta's thread 3921ae00); None: nothing to offer on a key a customer text may have chosen."""
    if request_id in env.draftable:
        return request_id
    subject = env.focus.primary
    if subject is not None and subject.type == "request" and subject.id in env.draftable:
        return int(subject.id)
    return None


async def draft_story(args: DraftStoryArgs, env: ToolEnv) -> ToolResult:
    """The request's waiting draft, or a new one from the stories graph, when the bounds hold. After the
    PO's « oui » to René's offer, the offered request, whatever key the model typed."""
    confirmed = env.confirmed_story
    request_id = confirmed if confirmed is not None else args.request
    key = ObjectRef("request", request_id)
    if env.drafted:
        raise ToolError("une seule story par message : réponds avec celle déjà rédigée")
    asked = confirmed is not None or env.asks_change
    if not asked:
        offer = offered(env, request_id)
        if offer is None:  # nothing to offer on a key a customer text chose
            raise ToolError(NOT_ASKED)
        key, request_id = ObjectRef("request", offer), offer
    elif confirmed is None and request_id not in env.draftable:  # an offer was checked when recorded
        raise ToolError(
            f"la demande {key} n'a été ni nommée par la PO ni vue avant la lecture des retours clients : "
            "demande à la PO de quelle demande il s'agit, avec sa clé"
        )
    kind = await env.data.request_kind(request_id)
    if kind is None:
        raise ToolError(f"la demande {key} n'existe pas")
    if kind == "bug":
        raise ToolError(
            f"la demande {key} est un bug : il passe par le triage de sévérité, pas par une story"
        )
    if not asked:  # a request she named, with no ask: René offers, code records the offer
        raise NotAsked(f"{NOT_ASKED} ; propose-lui en une phrase {OFFER.format(key=key)}", request_id)
    existing = next(iter(await env.drafts.waiting(request_id)), None)  # the newest waiting draft
    if existing is not None:
        card = existing
    else:
        try:
            card = await env.drafts.draft(request_id, env.on_step or _no_step)
        except NotAStory as e:
            raise ToolError(f"la demande {key} regroupe surtout des bugs : triage, pas de story") from e
        except NoNeedToShow as e:  # every need flagged, or none: nothing a story may rest on (S1)
            raise ToolError(
                f"la demande {key} n'a aucun besoin sur lequel fonder une story (ses retours sont signalés "
                "ou elle n'en a pas) : n'en rédige pas, dis-le à la PO"
            ) from e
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
