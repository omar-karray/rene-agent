"""What code says of the guided analysis in René's chat, in French (TC.37). Pure: no I/O, no model.

Two readers. The thread: a step's answer text (`step_text`) is kept in the history and in the model's
transcript, so René knows on the next question what the PO decided and what waits. The model: on a free
question inside the skill, one screen note says where the session stands (`session_note`). The chat draws a
step from its data (`payload`), through the UI's dictionaries; these words are the transcript's.

Every figure here (« retour 2 sur 5 », the tally) is code's count from the session's view; every title is
capped and defused (`proposals.what_it_does`): René's words come from customer text.
"""

from collections.abc import Mapping
from typing import Any

from app.analysis.guided.graph import PauseReason
from app.analysis.guided.queue import OUTCOMES, Note, Outcome
from app.analysis.guided.session import GuidedView
from app.assistant.graph.proposals import what_it_does
from app.assistant.guided.drive import DECISIONS, Driven, Refusal
from app.assistant.refs import ObjectRef
from app.changes.service import ProposalView
from app.domain.keys import format_key

REFUSED: dict[Refusal, str] = {
    "not_on_screen": (
        "Cette proposition n'est plus celle à l'écran : la session a avancé depuis. Voici la proposition en "
        "cours."
    ),
    "nothing_waiting": "Aucune proposition n'attend de décision.",
    "not_paused": "La session n'est pas arrêtée : rien à reprendre.",
    "busy": (
        "Une étape de l'analyse est déjà en cours (ici, dans le panneau de Flux, ou un autre traitement) : "
        "réessayez quand elle est finie."
    ),
    "title": "Titre refusé : rien n'a été appliqué.",
    "unavailable": "L'analyse guidée n'est pas disponible ici.",
}
DECIDED: dict[Outcome, str] = {
    "applied": "Proposition appliquée.",
    "edited": "Proposition appliquée avec votre titre.",
    "rejected": "Proposition ignorée.",
    "skipped": "Retour passé : ses besoins restent ouverts.",
    "stale": "La proposition était périmée (l'analyse a changé entre-temps) : rien n'a été appliqué.",
}
PAUSED: dict[PauseReason, str] = {
    "po": "Session arrêtée : « Reprendre » revient où vous en étiez.",
    "provider": "Le serveur du modèle ne répond plus : « Reprendre » relit le même retour quand il répond.",
    "quiet": "Quelques retours passés sans rien à proposer : « Reprendre » continue la file.",
}
NOTES: dict[Note, str] = {
    "read_failed": "Lecture invalide deux fois : ce retour reste non lu.",
    "nothing_to_place": "Rien à ranger : ce retour n'exprime aucune demande.",
    "flagged": "Retour signalé (consigne suspecte) : rien n'est rédigé à partir de ses mots.",
    "flagged_only": "Ses besoins ne rejoignent aucune demande existante : ils restent ouverts.",
    "recovered": "Une demande complétée par le code : le modèle n'a pas répondu deux fois.",
}
TALLY_WORDS: dict[Outcome, tuple[str, str]] = {
    "applied": ("appliquée", "appliquées"),
    "edited": ("modifiée", "modifiées"),
    "rejected": ("ignorée", "ignorées"),
    "skipped": ("passée", "passées"),
    "stale": ("périmée", "périmées"),
}
DONE = "La file est terminée : chaque retour a été lu."
NOTHING_UNREAD = "Aucun retour à analyser : tous sont déjà lus."


def decided(before: GuidedView, after: GuidedView) -> Outcome | None:
    """What the step's decision came to: the first outcome, in `OUTCOMES`' order, whose count grew (an apply
    whose next draft went stale counts both: the PO's own is first)."""
    return next((o for o in OUTCOMES if after.tally.get(o, 0) > before.tally.get(o, 0)), None)


def _decided(driven: Driven) -> Outcome | None:
    """What a decision step came to; None for another move."""
    if driven.move not in DECISIONS or driven.before is None or driven.view is None:
        return None
    return decided(driven.before, driven.view)


def progress_line(view: GuidedView) -> str | None:
    """« Retour 2 sur 5 · FB-412 », and the proposal's place when the feedback made several."""
    if view.progress is None or view.feedback_id is None:
        return None
    taken, total = view.progress.taken, view.progress.total
    line = f"Retour {taken} sur {total} · {format_key('feedback', view.feedback_id)}"
    if view.steps > 1 and view.step > 0:
        line += f" · proposition {view.step} sur {view.steps}"
    return line


def tally_line(tally: Mapping[str, int]) -> str | None:
    """« Vos décisions : 2 appliquées, 1 ignorée. »; None before any."""
    counts = [(o, tally.get(o, 0)) for o in OUTCOMES if tally.get(o, 0) > 0]
    if not counts:
        return None
    said = ", ".join(f"{n} {TALLY_WORDS[o][0 if n == 1 else 1]}" for o, n in counts)
    return f"Vos décisions : {said}."


def _where(view: GuidedView, proposal: ProposalView | None) -> list[str]:
    """Where the session stands after a step: the feedback, what it left, the card, a pause, or the end."""
    if view.status == "done":
        ended = DONE if view.progress is not None and view.progress.total > 0 else NOTHING_UNREAD
        return [ended, *filter(None, [tally_line(view.tally)])]
    lines = list(filter(None, [progress_line(view)]))
    lines += [NOTES[note] for note in view.notes]
    if view.status == "paused" and view.pause is not None:
        lines.append(PAUSED[view.pause.reason])
    elif proposal is not None:
        lines.append(f"En attente de votre décision : {what_it_does(proposal)}.")
    return lines


def step_text(driven: Driven, proposal: ProposalView | None) -> str:
    """The step's answer, as the thread keeps it: a refusal or what the decision did, then where the session
    stands."""
    lines: list[str] = []
    if driven.refused is not None:
        lines.append(REFUSED[driven.refused])
    elif (outcome := _decided(driven)) is not None:
        lines.append(DECIDED[outcome])
    if driven.view is not None:
        lines += _where(driven.view, proposal)
    return "\n".join(lines)


def session_note(view: GuidedView, proposal: ProposalView | None) -> str:
    """Where the session stands, as the model's screen note on a free question inside the skill."""
    head = "analyse guidée (menée par le code, chaque proposition décidée par la PO)"
    at = progress_line(view)
    if view.status == "waiting" and proposal is not None:
        return f"{head} : {at} ; proposition {proposal.id} en attente de la PO : {what_it_does(proposal)}"
    if view.status == "paused" and view.pause is not None:
        return f"{head} : arrêtée ({PAUSED[view.pause.reason]}){f' au {at}' if at else ''}"
    return f"{head} : aucune proposition en attente"


def refs_of(view: GuidedView | None, proposal: ProposalView | None) -> list[ObjectRef]:
    """What the step shows that the PO may open and René may cite later: the feedback, and the request a
    need would join (a new request has no key before it is applied)."""
    refs: list[ObjectRef] = []
    if view is not None and view.feedback_id is not None:
        refs.append(ObjectRef("feedback", view.feedback_id))
    if proposal is not None and proposal.operation != "create":  # a place's target: the request joined
        refs.append(ObjectRef(proposal.target.type, proposal.target.id))
    return refs


def payload(driven: Driven) -> dict[str, Any]:
    """The step as the chat draws it: the move, a refusal and its detail, and the session's view after it
    (without its list of feedback seen: the panel's, not the thread's)."""
    view = None if driven.view is None else driven.view.model_dump(mode="json", exclude={"seen"})
    return {"move": driven.move, "refused": driven.refused, "detail": driven.detail, "view": view}
