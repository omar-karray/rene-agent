"""What code says of the guided analysis in René's chat, in French (TC.37). Pure: no I/O, no model.

René tells the step as it went (`story`): what the PO's answer did (« C'est fait : le besoin « … » rejoint
REQ-256 »), each feedback he read during the step and what he found in it (« J'ai analysé FB-889 : j'y trouve
2 besoins. Je commence par le premier. »), that the card on screen is another need of the same feedback, a
feedback the PO named that waits behind the card, and at the end what the session found. Code counts; the
words are fixed.

Two readers. The thread: a step's answer text (`step_text`) is kept in the history and in the model's
transcript, so René knows on the next question what the PO decided and what waits. The model: on a free
question inside the skill, one screen note says where the session stands (`session_note`). The chat draws a
step from its data (`payload`), through the UI's dictionaries; these words are the transcript's.

Every figure here (« retour 2 sur 5 », the tally) is code's count from the session's view; every title is
capped and defused (`proposals.what_it_does`): René's words come from customer text.
"""

from collections.abc import Mapping
from typing import Any

from app.analysis.guided.graph import PauseReason, Seen
from app.analysis.guided.queue import OUTCOMES, Held, Note, Outcome
from app.analysis.guided.session import SEEN_SHOWN, Found, GuidedView
from app.assistant.graph.proposals import what_it_does
from app.assistant.guided.drive import DECISIONS, Driven, Refusal
from app.assistant.refs import ObjectRef
from app.assistant.tools.text import capped, defuse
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
    "reread": "Proposition écartée : je relis ce retour.",
    "done": "Déjà fait par vous : rien de plus à appliquer.",
    "later": "C'est noté, je le garde pour plus tard : il reviendra avec les besoins en attente.",
    "excluded": "Entendu, ce besoin est classé sans suite : je ne vous le proposerai plus.",
    "replaced": "Je remplace cette proposition par la mienne :",
}
PAUSED: dict[PauseReason, str] = {
    "po": "Session arrêtée : « Reprendre » revient où vous en étiez.",
    "provider": "Le serveur du modèle ne répond plus : « Reprendre » relit le même retour quand il répond.",
    "quiet": "Quelques retours passés sans rien à proposer : « Reprendre » continue la file.",
}
NOTES: dict[Note, str] = {
    "read_failed": "Lecture invalide deux fois : ce retour reste non lu.",
    "kept": (
        "Ce retour porte un besoin que vous avez déjà validé : sa lecture est la vôtre, je ne le relis "
        "pas. Je vous repropose ses besoins encore ouverts."
    ),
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
    "reread": ("réanalysée", "réanalysées"),
    "done": ("déjà faite par vous", "déjà faites par vous"),
    "later": ("gardé pour plus tard", "gardés pour plus tard"),
    "excluded": ("sans suite", "sans suite"),
    "replaced": ("remplacée", "remplacées"),
}
DONE = "La file est terminée : chaque retour a été lu."
NOTHING_UNREAD = "Aucun retour à analyser : tous sont déjà lus."


def _cap(text: str) -> str:
    """René's words in a line: capped and defused (they come from customer text)."""
    return defuse(capped(text, 120))


def _needs(n: int) -> str:
    return f"{n} besoin{'s' if n > 1 else ''}"


def _feedback(n: int) -> str:
    return f"{n} retour{'s' if n > 1 else ''}"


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


def step_text(driven: Driven, proposal: ProposalView | None, answered: ProposalView | None = None) -> str:
    """The step's answer, as the thread keeps it: a refusal, or René's story of the step (what the decision
    did, what he read and found), then where the session stands."""
    lines: list[str] = []
    if driven.refused is not None:
        lines.append(REFUSED[driven.refused])
    else:
        lines += story_lines(story(driven, answered), driven.before)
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
    # A place's target: the request joined. Rev 2's need operations name a need, not citable by René yet.
    if proposal is not None and proposal.operation != "create" and proposal.target.type != "need":
        refs.append(ObjectRef(proposal.target.type, proposal.target.id))
    return refs


# ── The story of a step ─────────────────────────────────────────────────────────────────────────────


def answered_of(driven: Driven, proposal: ProposalView | None) -> dict[str, Any] | None:
    """What the PO's answer did, for René to say it: the outcome, and the proposal's own words (the need and
    the request it joined, or the new request's title); None when the step decided nothing."""
    outcome = _decided(driven)
    if outcome is None:
        return None
    said: dict[str, Any] = {
        "outcome": outcome,
        "operation": None,
        "need": None,
        "request": None,
        "title": None,
    }
    if proposal is None:
        return said
    detail = proposal.detail
    said["operation"] = proposal.operation
    if detail.need is not None:
        said["need"] = detail.need.statement
    if detail.destination is not None:
        said["request"] = detail.destination.key
        said["title"] = detail.destination.title
    elif detail.subject is not None:
        said["title"] = detail.subject.title
    return said


def took_of(driven: Driven) -> list[dict[str, Any]]:
    """The feedback the step read, in order, with what René found in each (code's counts): those taken since
    the session before it (a new session: all of its), and the current one again after « Réanalyser »."""
    view, before = driven.view, driven.before
    if view is None or driven.refused is not None:
        return []
    fresh = before is None or before.status in ("idle", "done") or view.found.feedback < before.found.feedback
    new = view.found.feedback - (0 if fresh else before.found.feedback if before else 0)
    if driven.move == "reread":
        new += 1
    taken = view.seen[: min(max(new, 0), SEEN_SHOWN)]
    return [
        {
            "feedback_id": seen["feedback_id"],
            "kind": held_of(seen),
            "needs": seen.get("needs", 0),
            "proposals": seen["proposals"],
            "joins": seen.get("joins", 0),
            "creates": seen.get("creates", 0),
            "flagged": "flagged" in seen["notes"],
            "read_failed": "read_failed" in seen["notes"],
            "again": driven.move == "reread" and i == len(taken) - 1,
        }
        for i, seen in enumerate(taken)
    ][::-1]


def held_of(seen: Seen) -> Held:
    """What a feedback taken held: as the session recorded it, else (a session checkpointed before rev 2
    layer 4a) from its notes and counts, where a bug and a compliment read as a need and a question."""
    if (kind := seen.get("kind")) is not None:
        return kind
    if "flagged" in seen["notes"]:
        return "flagged"
    return "need" if seen.get("needs", 0) > 0 else "question"


def remaining(view: GuidedView | None) -> int | None:
    """The feedback of the queue not done yet, the one on screen included (« Il reste {r} retours dans la
    file. »); None with no session, or once it is done."""
    if view is None or view.progress is None or view.status == "done":
        return None
    return view.progress.left + (1 if view.feedback_id is not None else 0)


def story(driven: Driven, answered: ProposalView | None) -> dict[str, Any]:
    """The step as René tells it, as data (the chat says it through its dictionaries)."""
    view = driven.view
    took = took_of(driven)
    current = None if view is None else view.feedback_id
    read_now = any(t["feedback_id"] == current and not t["again"] for t in took) or any(
        t["again"] for t in took
    )
    return {
        "answered": answered_of(driven, answered),
        "queued": driven.queued,
        "took": took,
        # the card on screen is a further proposal of a feedback already told about
        "another": view is not None and view.status == "waiting" and view.step > 1 and not read_now,
        "found": None if view is None or view.status != "done" else view.found.model_dump(),
    }


def _answered_line(said: Mapping[str, Any]) -> str:
    outcome = said["outcome"]
    if outcome not in ("applied", "edited") or said["operation"] is None:
        return DECIDED[outcome]
    if said["operation"] == "place" and said["need"] and said["request"]:
        return f"C'est fait : le besoin « {_cap(said['need'])} » rejoint {said['request']}."
    if said["operation"] == "create" and said["title"]:
        mine = " avec votre titre" if outcome == "edited" else ""
        return f"C'est fait : la demande « {_cap(said['title'])} » est créée{mine}."
    return DECIDED[outcome]


def _took_line(took: Mapping[str, Any], *, following: bool) -> str:
    key = format_key("feedback", took["feedback_id"])
    verb = "J'ai relu" if took["again"] else "J'ai analysé"
    head = f"{'Retour suivant. ' if following else ''}{verb} {key}"
    warned = " " + FLAGGED_NOW if took["flagged"] else ""
    if took["needs"] == 0 or took["proposals"] == 0:
        return f"{head} : rien à vous proposer.{warned}"
    line = f"{head} : j'y trouve {_needs(took['needs'])}."
    if took["proposals"] > 1:
        line += " Je commence par le premier."
    return line + warned


FLAGGED_NOW = "Attention : ce retour contient des consignes qui me sont adressées. Je les ignore."


def _flagged_line(found: Found) -> str:
    """The session's end: the feedback that held instructions aimed at René, said again."""
    if not found.flagged:
        return ""
    keys = ", ".join(format_key("feedback", i) for i in found.flagged)
    held = "contenait" if len(found.flagged) == 1 else "contenaient"
    return (
        f"{keys} {held} des consignes qui m'étaient adressées : je les ai ignorées, rien n'est rédigé à "
        "partir de ses mots."
    )


def _found_line(found: Found) -> str:
    if found.feedback == 0:
        return ""
    parts = []
    if found.joins:
        parts.append(f"{found.joins} rejoigne{'nt' if found.joins > 1 else ''} des demandes existantes")
    if found.creates:
        plural = "s" if found.creates > 1 else ""
        parts.append(f"{found.creates} nouvelle{plural} demande{plural}")
    detail = f" ({', '.join(parts)})" if parts else ""
    if found.needs == 0:
        return f"J'ai analysé {_feedback(found.feedback)} : rien à ranger."
    return f"J'ai analysé {_feedback(found.feedback)} et trouvé {_needs(found.needs)}{detail}."


def story_lines(told: Mapping[str, Any], before: GuidedView | None) -> list[str]:
    """The story in French, as the thread keeps it."""
    lines: list[str] = []
    if told["answered"] is not None:
        lines.append(_answered_line(told["answered"]))
    if told["queued"] is not None and before is not None and before.feedback_id is not None:
        waiting, named = format_key("feedback", before.feedback_id), format_key("feedback", told["queued"])
        lines.append(
            f"Une proposition sur {waiting} attend encore votre décision : {named} sera analysé juste après."
        )
    for i, took in enumerate(told["took"]):
        following = i > 0 or (told["answered"] is not None and not took["again"])
        lines.append(_took_line(took, following=following))
    if told["another"]:
        lines.append("Ce retour porte une autre proposition :")
    if told["found"] is not None:
        found = Found.model_validate(told["found"])
        lines += [_found_line(found), _flagged_line(found)]
    return [line for line in lines if line]


def payload(driven: Driven, answered: ProposalView | None = None) -> dict[str, Any]:
    """The step as the chat draws it: the move, a refusal, its detail and the named feedback it is about, the
    story René tells, what he asked and waits for, the feedback left in the queue (code's count), and the
    session's view after it (without its list of feedback seen: the panel's, not the thread's)."""
    view = None if driven.view is None else driven.view.model_dump(mode="json", exclude={"seen"})
    return {
        "move": driven.move,
        "refused": driven.refused,
        "detail": driven.detail,
        "feedback_ids": driven.feedback_ids,
        "story": story(driven, answered),
        "asked": None if driven.asked is None else driven.asked.model_dump(mode="json"),
        "remaining": remaining(driven.view),
        "view": view,
    }
