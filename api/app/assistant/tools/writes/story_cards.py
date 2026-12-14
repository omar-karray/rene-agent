"""René's cards on a story (rev 2 layer 4b, plan L5.3 and L5.4, ADR-114): edit, set aside, delete; bound in
« Rédiger les stories » only (`SKILL_TOOLS`).

A story is not a change operation (ADR-114: a model drafts it, Plane receives it, a send cannot be undone):
its actions stay in the story graph. So these tools write nothing and open no proposal row. Each checks what
code can check now and returns the card the chat shows (`ToolResult.story_proposal`); the PO decides on it
with the story's own routes, which check again when they run:

- edit (`propose_story_edit`): the model gives only what changes in the words; code builds the story after it
  from the words as they stand, keeps the persona, the evidence, the problem and the module as they are
  (the graph keeps them too, `stories/graphs/story.CODE_FIELDS`), and checks the criteria count. Appliquer
  resumes the story's review with `edit` (`POST /stories/{id}/resume`): the edit lives in the graph's state
  and survives the approval;
- set aside (`propose_story_reject`, its name the skill file's; ADR-127, « Laisser de côté »): Appliquer
  resumes the review with `set_aside`; the story is kept, editable, and taken back with « Reprendre »;
- delete (`propose_story_delete`): a draft or a set-aside story, soft (`DELETE /stories/{id}`), « Annuler »
  puts it back (`POST /stories/{id}/restore`).

The guards are the proposals' (`writes/proposal.py`): writes on, one card per message, the PO asks for a
change, and the story is one the PO named, had on screen or the conversation showed before any customer
text was read (rule 11). Never on a story sent to Plane (« US-s est déjà dans Plane (CAD-c) »), nor on one
that no longer waits. No path here reaches Plane (hard rule 4).
"""

from typing import Any, cast

from pydantic import Field, ValidationError

from app.assistant.refs import ObjectRef
from app.assistant.skills.story.lines import CRITERIA, IN_PLANE, ProposalKind, proposed_line
from app.assistant.tools.args import StoryKey, StrictArgs, invalid_args
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.ports import StoryCard
from app.assistant.tools.result import ToolError, ToolResult
from app.assistant.tools.text import model_text
from app.assistant.tools.writes.proposal import check_named, port_for
from app.stories.model import MAX_CRITERIA, MAX_LIST, MIN_CRITERIA, Criterion, UserStory

NEXT = (
    "la PO applique ou ignore la proposition avec les boutons de sa carte ; rien ne change sans sa décision"
)
NOT_FOUND = "{story} n'existe pas (ou plus) : demande à la PO de quelle story il s'agit"
NOT_WAITING = "{story} n'attend plus de décision ({status}) : rien à proposer"
APPROVED = "{story} est validée, son envoi dans Plane est à reprendre : elle ne se modifie plus ici"
UNCHANGED = "c'est déjà le texte de la story : rien à proposer"

# The words an edit may change, and the field each argument names (the PO's words; never the evidence, the
# persona, the problem or the module: code's).
EDITABLE: dict[str, str] = {
    "titre": "title",
    "en_tant_que": "as_a",
    "je_veux": "i_want",
    "afin_que": "so_that",
    "criteres": "acceptance_criteria",
    "hors_perimetre": "out_of_scope",
    "dependances": "dependencies",
    "questions": "open_questions",
}
STATUS_WORDS = {"draft": "brouillon", "approved": "validée", "pushed": "envoyée", "set_aside": "de côté"}


class StoryArgs(StrictArgs):
    story: StoryKey = Field(description="clé de la story, US-<n>")


class ProposeStoryEditArgs(StoryArgs):
    titre: str | None = Field(default=None, description="le nouveau titre, s'il change")
    en_tant_que: str | None = Field(default=None, description="le nouveau « en tant que », s'il change")
    je_veux: str | None = Field(default=None, description="le nouveau « je veux », s'il change")
    afin_que: str | None = Field(default=None, description="le nouveau « afin que », s'il change")
    criteres: list[Criterion] | None = Field(
        default=None,
        description=f"tous les critères après la modification ({MIN_CRITERIA} à {MAX_CRITERIA}), s'ils "
        "changent",
    )
    hors_perimetre: list[str] | None = Field(default=None, max_length=MAX_LIST, description="s'il change")
    dependances: list[str] | None = Field(default=None, max_length=MAX_LIST, description="si elles changent")
    questions: list[str] | None = Field(default=None, max_length=MAX_LIST, description="si elles changent")


async def _story_card(env: ToolEnv, story_id: int) -> tuple[ObjectRef, StoryCard]:
    """The story a card is proposed on, after the proposals' guards; refused when it is gone or in Plane."""
    port_for(env)  # writes on, one card per message, the PO asks for a change
    key = ObjectRef("story", story_id)
    check_named(env, key)
    card = await env.drafts.card(story_id)
    if card is None:
        raise ToolError(NOT_FOUND.format(story=key))
    if card.status == "pushed":
        raise ToolError(IN_PLANE.format(story=key, ref=await _sent_as(env, card)))
    if card.status == "approved":
        raise ToolError(APPROVED.format(story=key))
    return key, card


async def _sent_as(env: ToolEnv, card: StoryCard) -> str:
    """A sent story's Plane key (« CAD-4 »), from the backlog snapshot; its Plane id when it is not there."""
    item = card.plane_issue_id or ""
    return (await env.data.work_item_refs([item])).get(item, item) if item else "?"


def _waiting(key: ObjectRef, card: StoryCard) -> None:
    """An edit or a set aside decides the story's review: refused when it no longer waits there."""
    if not card.waiting:
        raise ToolError(NOT_WAITING.format(story=key, status=STATUS_WORDS.get(card.status, card.status)))


def edited(before: UserStory, args: ProposeStoryEditArgs) -> tuple[UserStory, tuple[str, ...]]:
    """The story after the edit, and the fields it changes, in the story's order. Code's fields stay as they
    are; a criteria count out of bounds, or words the story refuses, are a French `ToolError`."""
    given = args.model_dump(include=set(EDITABLE), exclude_none=True)
    if "criteres" in given and not MIN_CRITERIA <= len(given["criteres"]) <= MAX_CRITERIA:
        raise ToolError(CRITERIA)
    changes: dict[str, Any] = {EDITABLE[name]: value for name, value in given.items()}
    try:
        after = UserStory.model_validate({**before.model_dump(), **changes})
    except ValidationError as e:
        raise ToolError(f"modification invalide : {invalid_args(UserStory, e)}") from e
    changed = tuple(
        f for f in UserStory.model_fields if f in changes and getattr(after, f) != getattr(before, f)
    )
    if not changed:
        raise ToolError(UNCHANGED)
    return after, changed


def _words(value: object) -> str | list[str]:
    """A field after the edit as the model reads it: a sentence, a list of lines, a criterion in one line;
    capped and defused (the model wrote it from the PO's words)."""
    if isinstance(value, Criterion):
        return model_text(f"étant donné {value.given}, quand {value.when}, alors {value.then}", 300) or ""
    if isinstance(value, tuple):
        return [cast(str, _words(item)) for item in value]
    return model_text(str(value), 300) or ""


def _card(
    kind: ProposalKind, key: ObjectRef, card: StoryCard, extra: dict[str, Any] | None = None
) -> dict[str, Any]:
    """The card as the chat shows it: what René proposes on which story, and its line."""
    changed: tuple[str, ...] = tuple((extra or {}).get("changed", ()))
    return {
        "kind": kind,
        "story_id": card.story_id,
        "request_id": card.request_id,
        "line": proposed_line(kind, str(key), changed),
        **(extra or {}),
    }


def _result(
    kind: ProposalKind, key: ObjectRef, card: StoryCard, shown: dict[str, Any], **extra: Any
) -> ToolResult:
    """The card for the model (what it proposes, that the PO decides) and for the chat."""
    data = {"cible": str(key), "operation": OPERATION[kind], **shown, "statut": "en attente", "next": NEXT}
    return ToolResult(
        data=data,
        refs={"story": [card.story_id], "request": [card.request_id]},
        count=1,
        story_proposal=_card(kind, key, card, extra),
    )


OPERATION: dict[ProposalKind, str] = {
    "edit": "modifier la story",
    "set_aside": "laisser la story de côté",
    "delete": "supprimer la story",
}


async def propose_story_edit(args: ProposeStoryEditArgs, env: ToolEnv) -> ToolResult:
    """A card that edits a waiting story's words: its diff, before → after."""
    key, card = await _story_card(env, args.story)
    _waiting(key, card)
    before = await env.drafts.words(args.story)
    if before is None:  # pragma: no cover  (deleted between the two reads)
        raise ToolError(NOT_FOUND.format(story=key))
    after, changed = edited(before, args)
    shown = {
        "changements": [name for name, field in EDITABLE.items() if field in changed],
        "apres": {
            name: _words(getattr(after, field)) for name, field in EDITABLE.items() if field in changed
        },
    }
    return _result(
        "edit",
        key,
        card,
        shown,
        changed=list(changed),
        before=before.model_dump(mode="json"),
        after=after.model_dump(mode="json"),
    )


async def propose_story_reject(args: StoryArgs, env: ToolEnv) -> ToolResult:
    """A card that sets a waiting story aside (« Laisser de côté », ADR-127): nothing goes to Plane, the story
    is kept and editable. The tool keeps its name (`SKILL.md` lists it; renamed with that file)."""
    key, card = await _story_card(env, args.story)
    _waiting(key, card)
    return _result("set_aside", key, card, {})


async def propose_story_delete(args: StoryArgs, env: ToolEnv) -> ToolResult:
    """A card that deletes a draft or a set-aside story, softly: « Annuler » puts it back."""
    key, card = await _story_card(env, args.story)
    return _result("delete", key, card, {"annulable": "« Annuler » la remet"})
