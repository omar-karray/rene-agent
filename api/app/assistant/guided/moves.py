"""What a PO message asks of the guided analysis, read by code (TC.37). Pure: no I/O, no model.

A message is a step of the session, run by code with no model call, when it is:

- the command `/analyser` (a skill command, `skills/commands.py`): open the session: start it, resume it
  when it is stopped, or show the proposal that waits. A feedback key after it (`/analyser FB-412`, what
  Flux's « Recevoir un retour client » sends) puts that feedback first in a new session. The router's read
  of an analysis asked in words (« analyse FB-412 », rev 2 L6.2) opens it the same way (`open_step`), from
  `read_intent` rather than here: that one is the model's read, not code's;
- a button of the chat's guided entries, sent with the message (`GuidedButton`): the card's Valider,
  Modifier, Plus tard, Sans suite, Modifier le besoin, Réanalyser for the proposal that card shows (Ignorer on
  a card parked before rev 2); « Passer », « Arrêter », « Reprendre »; on the two-step analysis's cards
  (ADR-127), « Valider les besoins », a need's route, « Valider les n », « Plus tard », « Réanalyser »,
  « Sortir le retour de l'analyse » for the feedback and the step that card shows; and `note`, a change the
  PO made to a need from the card or the panel (applied already through `/changes`), told back by code
  (« Noté : vous avez reformulé le besoin 2. »);
- inside the skill, a whole message that is a typed decision (`domain.changes.typed_decision`: « oui »
  applies, « non » ignores, as for René's own proposals) or one of the session's words (`SESSION_WORDS`).
  « Arrêter » ends the skill (rev 2 L6.3, `graph/guide.end_event`): a typed « reprendre »
  after it is a question for René, not a step; the « Reprendre » button (a `GuidedButton`) or `/analyser`
  resumes the session (owner, 2026-12-11).

Anything else is a question for René, answered as usual with the skill's read tools: it moves nothing. Only
the PO's own message and her click are read, never a tool result: a customer text cannot move the session
(rule 11).
"""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.analysis.guided.graph import Action, Stage
from app.analysis.guided.queue import Scope
from app.analysis.guided.routing import RouteChoice
from app.assistant.refs import ObjectRef
from app.domain.changes import typed_decision, typed_words
from app.domain.keys import find_keys
from app.domain.vocabulary import NeedKind

SKILL = "analyser"  # the skill code drives (`skills/analyser/SKILL.md`)
# Which guided loop a step moves (rev 2 layer 4b): the analysis, or the backlog's cleanup inside « Organiser
# les demandes » (`assistant/cleanup/`). Its buttons say it; the words are the same.
Flow = Literal["analysis", "cleanup"]
MAX_TITLE_CHARS = 500  # a button's title or statement, bounded before the change service checks it
NAMED_MAX = 50  # feedback one command names (the panel's route takes as many)

# What code does: `open` the session (the command), answer the proposal on screen (`Action`: apply, edit,
# reject, skip, reread, stop; rev 2 layer 4a: later, excluded, edit_need), or `resume` a stopped one;
# `dismiss` (rev 2 layer 4a): « Non » to René's question at a start, nothing moves. Added, never renamed: a
# thread's entries keep their moves.
Move = Literal[
    "open",
    "apply",
    "edit",
    "reject",
    "skip",
    "reread",
    "stop",
    "resume",
    "later",
    "excluded",
    "edit_need",
    "dismiss",
    # the two-step analysis (ADR-127): « Valider » a step, a need's route, « Sortir le retour de
    # l'analyse »; `note`: a change the PO made to a need, told back
    "validate",
    "route",
    "exclude",
    "note",
]
STAGE_MOVES: frozenset[Move] = frozenset({"validate", "route", "exclude"})
SessionWord = Literal["skip", "reread", "stop", "resume", "later", "excluded"]

# The whole message, folded as a typed decision is (`typed_words`), must be one of these; English twins for
# the English UI's buttons typed by hand.
SESSION_WORDS: dict[str, SessionWord] = {
    **dict.fromkeys(("passer", "passe", "passe ce retour", "retour suivant", "skip"), "skip"),
    **dict.fromkeys(("reanalyser", "reanalyse", "relire", "relis ce retour", "reanalyze"), "reread"),
    **dict.fromkeys(("arreter", "arrete", "arreter la", "stop", "pause", "on s arrete la"), "stop"),
    **dict.fromkeys(("reprendre", "reprends", "continuer", "continue", "on reprend", "resume"), "resume"),
    # rev 2 layer 4a: the answer to « Souhaitez-vous le garder pour plus tard, ou le classer sans suite ? »
    **dict.fromkeys(("plus tard", "pour plus tard", "garde le pour plus tard", "later"), "later"),
    **dict.fromkeys(("sans suite", "classe sans suite", "classe le sans suite", "no follow up"), "excluded"),
}
# The answer to « Je commence par les nouveaux, ou je reprends d'abord les partiels ? » (`ask_scope`).
SCOPE_WORDS: dict[str, Scope] = {
    **dict.fromkeys(("les nouveaux", "nouveaux", "les nouveaux d abord", "new", "the new ones"), "new"),
    **dict.fromkeys(
        ("les partiels", "partiels", "les partiels d abord", "partial", "the partial ones"), "partial"
    ),
}


# What René asked and waits for, the PO's next answer taking it (rev 2 layer 4a): `ask_scope`, a bare
# `/analyser` with new and partial feedback both waiting (« Je commence par les nouveaux, ou je reprends
# d'abord les partiels ? »); `ask_reanalyse`, feedback already analysed, named, or « Réanalyser » on a need
# the PO validated (« Souhaitez-vous que je le réanalyse ? »); `ask_aside`, a typed « non » on a card
# (« Souhaitez-vous le garder pour plus tard, ou le classer sans suite ? »).
Ask = Literal["ask_scope", "ask_reanalyse", "ask_aside"]


class Asked(BaseModel):
    """René's question, with code's facts for its words and for the answer that takes it: `new` and
    `partial`, the feedback of each scope, oldest first (`ask_scope`: the counts are the lists' lengths);
    `feedback_ids`, the feedback he would read again (`ask_reanalyse`); `need`, the statement of the need the
    PO validated (`ask_reanalyse` from « Réanalyser »); `proposal_id`, the card a « non » answered
    (`ask_aside`)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: Ask
    new: list[int] = []
    partial: list[int] = []
    feedback_ids: list[int] = []
    need: str | None = None
    proposal_id: int | None = None


class GuidedButton(BaseModel):
    """A button of a guided entry in the chat, sent with the PO's message: the card's decision for the
    proposal it shows (`proposal_id`), « Passer » and « Arrêter » for that proposal too, « Reprendre » alone.
    Naming the card lets code refuse a click on a card that is no longer the one on screen. Modifier carries
    the new request's `title`; « Modifier le besoin » (`edit_need`) the PO's `statement` and / or the need's
    `kind`, and `need`, which of the card's needs (a new request may hold several). « Ouvrir » (`open`, rev 2
    layer 4a) answers René's question at a start: `scope` (« Les nouveaux » / « Les partiels »), or `named`
    with `again` (« Oui » to « je le réanalyse ? »); it names no proposal."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    action: Literal[Action, "resume", "open", "dismiss", "validate", "route", "exclude", "note"]
    proposal_id: int | None = None
    # the two-step analysis (ADR-127): the card's feedback and step, in place of a proposal; a need's route;
    # the change a `note` tells, and the need's number as the card shows it
    feedback_id: int | None = None
    stage: Stage | None = None
    route: RouteChoice | None = None
    change_id: int | None = None
    n: int | None = Field(default=None, ge=1, le=99)
    title: str | None = Field(default=None, max_length=MAX_TITLE_CHARS)
    statement: str | None = Field(default=None, max_length=MAX_TITLE_CHARS)
    kind: NeedKind | None = None
    need: int | None = None
    scope: Scope | None = None
    named: list[int] = Field(default_factory=list, max_length=NAMED_MAX)
    again: bool = False
    flow: Flow = "analysis"

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        on_stage = self.feedback_id is not None and self.stage is not None
        if (self.feedback_id is None) != (self.stage is None):
            raise ValueError("a step's card is named by its feedback and its step together")
        if self.action in STAGE_MOVES and not on_stage:
            raise ValueError("« Valider », a route and « Sortir » name the step's card they answer")
        if self.proposal_id is not None and on_stage:
            raise ValueError("a button answers a proposal or a step's card, not both")
        named = self.proposal_id is not None or on_stage
        # « Arrêter là » between two feedback (ADR-127) names no card: none is on screen
        between_stop = self.action == "stop" and not named
        if not between_stop and named == (self.action in ("resume", "open", "dismiss", "note")):
            raise ValueError(
                "a button names the card it answers, « Reprendre », « Ouvrir », « Non » and a note none"
            )
        if (self.route is not None) != (self.action == "route"):
            raise ValueError("a route comes with `route`, and only with it")
        if (self.change_id is not None) != (self.action == "note") or (self.n is None) != (
            self.action != "note"
        ):
            raise ValueError("a change and the need's number come with `note`, and only with it")
        if (self.title is not None) != (self.action == "edit"):
            raise ValueError("a title comes with `edit`, and only with it")
        if (self.statement is not None or self.kind is not None) != (self.action == "edit_need"):
            raise ValueError("a statement or a kind comes with `edit_need`, and `edit_need` with one of them")
        if self.need is not None and self.action != "edit_need":
            raise ValueError("a need is named with `edit_need` only")
        if (self.scope is not None or self.named or self.again) and self.action != "open":
            raise ValueError("a scope, named feedback or `again` come with `open` only")
        if self.again and not self.named:
            raise ValueError("`again` reads named feedback again: name them")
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
    need: int | None = None  # `edit_need` only: which of the card's needs
    first: int | None = None  # `open` only: the feedback the PO named first (the one a waiting card queues)
    # `open` only (rev 2 layer 4a): the scope the PO chose, the feedback named (the session's whole queue,
    # in order), and whether to read them again though already read (their « oui » to « je le réanalyse ? »)
    scope: Scope | None = None
    named: list[int] = []
    again: bool = False
    flow: Flow = "analysis"  # rev 2 layer 4b: the cleanup's steps go to `assistant/cleanup/`
    # the two-step analysis (ADR-127): the step's card a button answered, a need's route, a note's change
    feedback_id: int | None = None
    stage: Stage | None = None
    route: RouteChoice | None = None
    change_id: int | None = None
    n: int | None = None


def session_word(message: str) -> SessionWord | None:
    """« Passer » → skip, « Réanalyser » → reread, « Arrêter » → stop, « Reprendre » → resume, « Plus tard »
    → later, « Sans suite » → excluded, when the whole message is one of a few phrasings; else None."""
    return SESSION_WORDS.get(typed_words(message))


def named_feedback(message: str) -> list[int]:
    """The feedback keys in the PO's command, in order, each once (« /analyser FB-412 FB-17 » → [412, 17])."""
    keys = [key.id for _, _, key in find_keys(message) if key.type == "feedback"]
    return list(dict.fromkeys(keys))[:NAMED_MAX]


def first_feedback(message: str) -> int | None:
    """The first feedback key in the PO's command (« /analyser FB-412 » → 412), else None."""
    return next(iter(named_feedback(message)), None)


def open_step(named: list[int]) -> Step:
    """The session opened on the feedback named, in order (the first one first), or on its own queue when
    none is: `/analyser FB-412`, and the router's analysis read of « analyse FB-412 » (rev 2 L6.2,
    `graph/read_intent.py`). Feedback already read are asked about first (« je le réanalyse ? »)."""
    named = list(dict.fromkeys(named))[:NAMED_MAX]
    return Step(move="open", first=next(iter(named), None), named=named)


def on_subject(step: Step, subject: ObjectRef | None) -> Step:
    """A bare start (`/analyser`, « analyse » with no feedback named) on the thread's subject when it is a
    feedback (René logic 2, the owner's thread: they chose the feedback, the session took the oldest): that
    feedback first, then the rest of the queue (`first`, not `named`: the scope's queue goes on after it, and
    René does not ask which scope first). A start that names feedback, or chose its scope, stays as it is."""
    bare = step.move == "open" and not step.named and step.first is None and step.scope is None
    if not bare or subject is None or subject.type != "feedback":
        return step
    return step.model_copy(update={"first": int(subject.id)})


def answer_to(asked: Asked, message: str) -> Step | None:
    """The PO's typed answer to René's question at a start, or None: « les nouveaux » / « les partiels » to
    `ask_scope`; « oui » to `ask_reanalyse` reads the feedback again, « non » leaves them as they are. The
    chat's buttons send the same steps as `GuidedButton`s (`open` with `scope`, `open` with `named` and
    `again`, `dismiss`): they never depend on these words."""
    if asked.kind == "ask_scope" and (scope := SCOPE_WORDS.get(typed_words(message))) is not None:
        return Step(move="open", scope=scope)
    if asked.kind == "ask_reanalyse" and asked.feedback_ids:
        typed = typed_decision(message)
        if typed == "apply":
            return Step(move="open", named=asked.feedback_ids, first=asked.feedback_ids[0], again=True)
        if typed == "reject":
            return Step(move="dismiss")
    return None


def step_of(
    message: str,
    button: GuidedButton | None,
    *,
    command: bool,
    in_skill: bool,
    asked: Asked | None = None,
) -> Step | None:
    """The step this message asks of the session, or None: a question for René. `command`: the message is
    `/analyser`; `in_skill`: the thread is in « Analyser les retours » (the focus's skill); `asked`: René's
    question the thread waits an answer to (rev 2 layer 4a)."""
    if button is not None:
        return Step(
            move=button.action,
            proposal_id=button.proposal_id,
            title=button.title,
            statement=button.statement,
            kind=button.kind,
            need=button.need,
            scope=button.scope,
            named=button.named,
            first=next(iter(button.named), None),
            again=button.again,
            flow=button.flow,
            feedback_id=button.feedback_id,
            stage=button.stage,
            route=button.route,
            change_id=button.change_id,
            n=button.n,
        )
    if command:
        return open_step(named_feedback(message))
    if not in_skill:
        return None
    if asked is not None and (answer := answer_to(asked, message)) is not None:
        return answer
    word = typed_decision(message) or session_word(message)
    return None if word is None else Step(move=word)
