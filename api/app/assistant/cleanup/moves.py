"""What a PO message asks of the guided cleanup, read by code (LT 5c). Pure: no I/O, no model.

A message is a step of the cleanup, run by code with no model call, when it is:

- the router's read of « fais le ménage dans le backlog » (action `cleanup`) with « Organiser les demandes »
  the turn's skill: the session opens (`graph/read_intent.py`, `open_step`);
- a button of a cleanup card, sent with the message (`GuidedButton` with `flow="cleanup"`): Appliquer,
  Modifier, Ignorer, Passer, Plus tard, Sans suite for the card it shows; « Arrêter », « Reprendre »;
- inside the skill, while a cleanup card is the thread's last (`cleanup_shown`), a whole message that is a
  typed decision (« oui » applies, « non » ignores) or one of the session's words (« passer », « arrêter »,
  « reprendre », « plus tard », « sans suite »).

Anything else is a question for René. Only the PO's own message and click are read (rule 11).
"""

from app.assistant.guided.moves import SessionWord, Step, session_word
from app.domain.changes import typed_decision

SKILL = "organiser"  # the skill the cleanup runs in (`skills/organiser/SKILL.md`)
WORDS: frozenset[SessionWord] = frozenset({"skip", "stop", "resume", "later", "excluded"})


def open_step() -> Step:
    """The session opened: started, resumed when stopped, or its card shown again."""
    return Step(move="open", flow="cleanup")


def typed_step(message: str) -> Step | None:
    """The cleanup step a whole typed message is, while a cleanup card is on screen; else None."""
    word = session_word(message)
    move = typed_decision(message) or (word if word in WORDS else None)
    return None if move is None else Step(move=move, flow="cleanup")
