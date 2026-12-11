"""What a PO message asks of the guided analysis, read by code (TC.37). Pure: no I/O, no model.

A message is a step of the session, run by code with no model call, when it is:

- the command `/analyser` (a skill command, `skills/commands.py`): open the session: start it, resume it
  when it is stopped, or show the proposal that waits. A feedback key after it (`/analyser FB-412`, what
  Flux's « Recevoir un retour client » sends) puts that feedback first in a new session;
- a button of the chat's guided entries, sent with the message (`GuidedButton`): the card's Valider,
  Modifier, Plus tard, Sans suite, Modifier le besoin, Réanalyser for the proposal that card shows (Ignorer on
  a card parked before rev 2); « Passer », « Arrêter », « Reprendre »;
- inside the skill, a whole message that is a typed decision (`domain.changes.typed_decision`: « oui »
  applies, « non » ignores, as for René's own proposals) or one of the session's words (`SESSION_WORDS`).

Anything else is a question for René, answered as usual with the skill's read tools: it moves nothing. Only
the PO's own message and her click are read, never a tool result: a customer text cannot move the session
(rule 11).
"""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.analysis.guided.graph import Action
from app.domain.changes import typed_decision, typed_words
from app.domain.keys import find_keys
from app.domain.vocabulary import NeedKind

SKILL = "analyser"  # the skill code drives (`skills/analyser/SKILL.md`)
MAX_TITLE_CHARS = 500  # a button's title or statement, bounded before the change service checks it

# What code does: `open` the session (the command), answer the proposal on screen (`Action`: apply, edit,
# reject, skip, reread, stop; rev 2 layer 4a: later, excluded, edit_need), or `resume` a stopped one. Added,
# never renamed: a thread's entries keep their moves.
Move = Literal[
    "open", "apply", "edit", "reject", "skip", "reread", "stop", "resume", "later", "excluded", "edit_need"
]
SessionWord = Literal["skip", "reread", "stop", "resume"]

# The whole message, folded as a typed decision is (`typed_words`), must be one of these; English twins for
# the English UI's buttons typed by hand.
SESSION_WORDS: dict[str, SessionWord] = {
    **dict.fromkeys(("passer", "passe", "passe ce retour", "retour suivant", "skip"), "skip"),
    **dict.fromkeys(("reanalyser", "reanalyse", "relire", "relis ce retour", "reanalyze"), "reread"),
    **dict.fromkeys(("arreter", "arrete", "stop", "pause", "on s arrete la"), "stop"),
    **dict.fromkeys(("reprendre", "reprends", "continuer", "continue", "on reprend", "resume"), "resume"),
}


class GuidedButton(BaseModel):
    """A button of a guided entry in the chat, sent with the PO's message: the card's decision for the
    proposal it shows (`proposal_id`), « Passer » and « Arrêter » for that proposal too, « Reprendre » alone.
    Naming the card lets code refuse a click on a card that is no longer the one on screen. Modifier carries
    the new request's `title`; « Modifier le besoin » (`edit_need`) the PO's `statement` and / or the need's
    `kind`."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    action: Literal[Action, "resume"]
    proposal_id: int | None = None
    title: str | None = Field(default=None, max_length=MAX_TITLE_CHARS)
    statement: str | None = Field(default=None, max_length=MAX_TITLE_CHARS)
    kind: NeedKind | None = None

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if (self.proposal_id is None) != (self.action == "resume"):
            raise ValueError("a button names the proposal it answers, « Reprendre » none")
        if (self.title is not None) != (self.action == "edit"):
            raise ValueError("a title comes with `edit`, and only with it")
        if (self.statement is not None or self.kind is not None) != (self.action == "edit_need"):
            raise ValueError("a statement or a kind comes with `edit_need`, and `edit_need` with one of them")
        return self


class Step(BaseModel):
    """One step of the session code runs for this message. `proposal_id`: the card a button answered; None
    for a typed word, which answers the proposal the thread shows last."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    move: Move
    proposal_id: int | None = None
    title: str | None = None
    statement: str | None = None  # `edit_need` only
    kind: NeedKind | None = None  # `edit_need` only
    first: int | None = None  # `open` only: the feedback a new session reads first


def session_word(message: str) -> SessionWord | None:
    """« Passer » → skip, « Réanalyser » → reread, « Arrêter » → stop, « Reprendre » → resume, when the
    whole message is one of a few phrasings; else None."""
    return SESSION_WORDS.get(typed_words(message))


def first_feedback(message: str) -> int | None:
    """The first feedback key in the PO's command (« /analyser FB-412 » → 412), else None."""
    return next((key.id for _, _, key in find_keys(message) if key.type == "feedback"), None)


def step_of(message: str, button: GuidedButton | None, *, command: bool, in_skill: bool) -> Step | None:
    """The step this message asks of the session, or None: a question for René. `command`: the message is
    `/analyser`; `in_skill`: the thread is in « Analyser les retours » (the focus's skill)."""
    if button is not None:
        return Step(
            move=button.action,
            proposal_id=button.proposal_id,
            title=button.title,
            statement=button.statement,
            kind=button.kind,
        )
    if command:
        return Step(move="open", first=first_feedback(message))
    if not in_skill:
        return None
    word = typed_decision(message) or session_word(message)
    return None if word is None else Step(move=word)
