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

from collections.abc import Mapping, Sequence
from typing import Any, Literal

from app.analysis.guided.graph import PauseReason, Seen
from app.analysis.guided.queue import OUTCOMES, Held, Note, Outcome
from app.analysis.guided.routing import NeedRoute
from app.analysis.guided.session import SEEN_SHOWN, Found, GuidedView
from app.assistant.graph.proposals import what_it_does
from app.assistant.guided.drive import DECISIONS, Asked, Driven, Refusal
from app.assistant.refs import ObjectRef
from app.assistant.tools.text import capped, defuse
from app.changes.service import ProposalView
from app.domain.keys import format_key
from app.runtime.guided.steps import BusyWhat

# What blocks a step, in the PO's words: another run that rewrites the analysis (`steps.BusyWhat`). A step of
# the session itself keeps each session's own line (`REFUSED["busy"]`).
BUSY_BY: dict[BusyWhat, str] = {
    "analysis": "L'analyse des retours est en cours. Réessayez dans un instant, quand elle sera terminée.",
    "prioritize": ("Le classement est en cours de calcul. Réessayez dans un instant, quand il sera terminé."),
    "reset": "Une remise à zéro de l'analyse est en cours. Réessayez quand elle sera terminée.",
    "batch": "Des stories sont en cours de rédaction. Réessayez dans un instant, quand elles seront prêtes.",
}


REFUSED: dict[Refusal, str] = {
    "not_on_screen": (
        "Cette proposition n'est plus celle à l'écran : la session a avancé depuis. Voici la proposition en "
        "cours."
    ),
    "nothing_waiting": "Aucune proposition n'attend de décision.",
    "not_paused": "La session n'est pas arrêtée : rien à reprendre.",
    "busy": (
        "Une étape de l'analyse est déjà en cours (ici, dans le panneau de Flux ou ailleurs). Réessayez dans "
        "un instant, quand elle sera terminée."
    ),
    "title": "Ce titre n'a pas pu être retenu : rien n'a été appliqué.",
    "unavailable": "L'analyse guidée n'est pas disponible ici.",
    # rev 2 layer 4a: the named feedback (`refused_line` says them, with their keys)
    "claimed": (
        "{keys} {est} en cours d'analyse par un autre utilisateur : réessayez quand {il} sera {libere}."
    ),
    "not_found": "Je ne trouve pas {keys} : pouvez-vous vérifier le numéro ?",
    "hors_analyse": (
        "{keys} {est} hors analyse. Souhaitez-vous que je {le} remette dans l'analyse pour {lanalyser} ?"
    ),
    "statement": "Cette reformulation n'a pas pu être retenue : rien n'a été appliqué.",
    # the two-step analysis (ADR-127)
    "stage_word": (
        "Dites-moi ce qui ne va pas : changez un besoin dans la carte ou le panneau, ou gardez ce retour "
        "pour plus tard."
    ),
    "route": "Ce besoin n'est pas sur la carte : rien n'a changé.",
    "no_change": "Je ne retrouve pas ce changement : rien à noter.",
}
DECIDED: dict[Outcome, str] = {
    "applied": "Proposition appliquée.",
    "edited": "Proposition appliquée avec votre titre.",
    "rejected": "Proposition ignorée.",
    "skipped": "Retour passé : ses besoins restants sont gardés pour plus tard.",
    "stale": "La proposition était périmée (l'analyse a changé entre-temps) : rien n'a été appliqué.",
    "reread": "Je relis ce retour…",
    "done": "Déjà fait par vous : rien de plus à appliquer.",
    "later": "C'est noté, je le garde pour plus tard : il reviendra avec les besoins en attente.",
    "excluded": "Entendu, ce besoin est classé sans suite : je ne vous le proposerai plus.",
    "replaced": "Je remplace cette proposition par la mienne :",
}
NEED_EDITED = "J'ai pris en compte votre modification du besoin : je vous propose à nouveau où il va."
BY_OTHER = "Un autre utilisateur vient de décider ce besoin : rien n'a été appliqué."
PAUSED: dict[PauseReason, str] = {
    "po": "Session arrêtée : « Reprendre » revient où vous en étiez.",
    "provider": (
        "Le serveur du modèle ne répond plus pour le moment : dès qu'il répond, « Reprendre » relit le même "
        "retour."
    ),
    "quiet": "Quelques retours passés sans rien à proposer : « Reprendre » continue la file.",
    "between": "« Retour suivant » continue la file.",
}
LAST_ONE = "C'était le dernier retour de la file : « Retour suivant » la termine."
NOTES: dict[Note, str] = {
    "read_failed": "Je n'ai pas réussi à lire ce retour correctement, même après un second essai : il reste "
    "nouveau, rien n'est perdu.",
    "kept": (
        "Ce retour porte un besoin que vous avez déjà validé : je garde votre lecture et je ne le relis pas. "
        "Je vous repropose seulement ses besoins encore ouverts."
    ),
    "nothing_to_place": "Rien à ranger : ce retour n'exprime aucune demande.",
    "flagged": "Retour signalé (consigne suspecte) : rien n'est rédigé à partir de ses mots.",
    "flagged_only": "Ses besoins ne rejoignent aucune demande existante : ils restent ouverts.",
    "recovered": "Le modèle n'a pas répondu après deux essais : le code a complété cette demande.",
}
CRASHED = "L'analyse de {key} s'est interrompue, mais rien n'est perdu : « Reprendre » la relance."
WAITING_MODEL = "Le modèle termine l'analyse d'un autre utilisateur : je commence dès qu'il est libre."
REREAD_FAILED = (
    "La relecture de {key} n'a pas abouti : la lecture n'était pas valide, même après un second essai. Rien "
    "n'est perdu, la proposition précédente reste en attente."
)
ASK_ASIDE = "Souhaitez-vous le garder pour plus tard, ou le classer sans suite ?"
DISMISSED = "Entendu : je n'y touche pas."  # « Non » to René's question at a start (not in §3.10: proposed)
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
DONE = "La file est terminée."
NOTHING_UNREAD = "Aucun retour à analyser : tous sont analysés."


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
    if driven.before.stage is not None:  # a step's card: its own line says it (`stage_of`)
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


def _keys(ids: Sequence[int]) -> str:
    """« FB-12 », « FB-12 et FB-15 », « FB-12, FB-15 et FB-17 »."""
    keys = [format_key("feedback", i) for i in ids]
    return keys[0] if len(keys) == 1 else f"{', '.join(keys[:-1])} et {keys[-1]}"


def refused_line(driven: Driven) -> str:
    """Why the step moved nothing, with the named feedback it is about, in the singular or the plural."""
    assert driven.refused is not None
    if driven.refused == "busy" and driven.busy in BUSY_BY:
        return BUSY_BY[driven.busy]
    one = len(driven.feedback_ids) <= 1
    return REFUSED[driven.refused].format(
        keys=_keys(driven.feedback_ids) if driven.feedback_ids else "ce retour",
        est="est" if one else "sont",
        il="il" if one else "ils",
        libere="libéré" if one else "libérés",
        le="le" if one else "les",
        lanalyser="l'analyser" if one else "les analyser",
    )


def asked_line(asked: Asked) -> str:
    """René's question, with code's counts and lists (§3.10 A, C)."""
    if asked.kind == "ask_aside":
        return ASK_ASIDE
    if asked.kind == "ask_scope":
        n, p = len(asked.new), len(asked.partial)
        shown = [*asked.new, *asked.partial][:ASK_LISTED]
        more = "…" if n + p > len(shown) else ""
        new = f"{n} nouveau{'x' if n > 1 else ''} retour{'s' if n > 1 else ''}"
        partial = f"{p} retour{'s' if p > 1 else ''} partiel{'s' if p > 1 else ''}"
        return (
            f"{new} et {partial} attendent ({', '.join(format_key('feedback', i) for i in shown)}{more}). "
            "Je commence par les nouveaux, ou je reprends d'abord les partiels ?"
        )
    ids = asked.feedback_ids
    if len(ids) == 1:
        return f"{_keys(ids)} est déjà analysé. Souhaitez-vous que je le réanalyse ?"
    return f"{_keys(ids)} sont déjà analysés. Souhaitez-vous que je les réanalyse ?"


ASK_LISTED = 5  # feedback keys a scope question lists before « … »


def started_lines(driven: Driven) -> list[str]:
    """What a start says before its first feedback: the named ones, in order, and those left out because
    already analysed; or the scope taken when only one kind waited."""
    if driven.move != "open" or driven.refused is not None or driven.asked is not None:
        return []
    before = driven.before
    if before is not None and before.status not in ("idle", "done"):
        return []
    lines: list[str] = []
    if driven.analysed and driven.feedback_ids:
        done, taken = _keys(driven.analysed), _keys(driven.feedback_ids)
        verb = "est déjà analysé" if len(driven.analysed) == 1 else "sont déjà analysés"
        lines.append(f"{done} {verb} : je m'occupe donc de {taken}.")
    elif len(driven.feedback_ids) > 1:
        lines.append(f"J'analyse {_keys(driven.feedback_ids)}, dans cet ordre.")
    view = driven.view
    if driven.scope is not None and view is not None and view.progress is not None and view.progress.total:
        n = view.progress.total
        if driven.scope == "new":
            lines.append(
                f"J'analyse {'le' if n == 1 else 'les'} {n} nouveau{'x' if n > 1 else ''} "
                f"retour{'s' if n > 1 else ''}."
            )
        else:
            lines.append(
                f"Je reprends {'le' if n == 1 else 'les'} {n} retour{'s' if n > 1 else ''} "
                f"partiel{'s' if n > 1 else ''}."
            )
    return lines


def _where(view: GuidedView, proposal: ProposalView | None, driven: Driven | None = None) -> list[str]:
    """Where the session stands after a step: the feedback, what it left, the card, a pause, or the end."""
    if view.status == "done":
        ended = DONE if view.progress is not None and view.progress.total > 0 else NOTHING_UNREAD
        return [ended, *filter(None, [tally_line(view.tally)])]
    key = None if view.feedback_id is None else format_key("feedback", view.feedback_id)
    if view.status == "crashed":
        return [CRASHED.format(key=key or "ce retour")]
    if view.status == "running" and view.waiting_model:
        return [WAITING_MODEL]
    if _between(view):  # the end line said it all: what comes next
        return [PAUSED["between"] if view.next_feedback is not None else LAST_ONE]
    lines = list(filter(None, [progress_line(view)]))
    lines += [NOTES[note] for note in view.notes]
    if view.reread_failed and key is not None:
        lines.append(REREAD_FAILED.format(key=key))
    if view.status == "paused" and view.pause is not None:
        lines.append(PAUSED[view.pause.reason])
        if view.pause.reason == "po" and (left := remaining(view)) is not None:
            lines.append(f"Il reste {_feedback(left)} dans la file.")
    elif proposal is not None:
        lines.append(f"En attente de votre décision : {what_it_does(proposal)}.")
    elif view.status == "waiting" and view.stage == "needs" and _opened(driven):
        lines.append(NEEDS_ASK)
    return lines


STOPPED_HERE = "D'accord, on s'arrête là."


def _between(view: GuidedView | None) -> bool:
    """The session waits between two feedback, after a feedback's end line (ADR-127)."""
    if view is None or view.pause is None:
        return False
    return view.status == "paused" and view.pause.reason == "between"


NEEDS_ASK = "Relisez-les : validez-les tels quels, ou changez-en un ici ou dans le panneau."


def _opened(driven: Driven | None) -> bool:
    """The needs card on screen is new to the thread (not a need's change told back on it)."""
    return driven is None or driven.move != "note"


def step_text(driven: Driven, proposal: ProposalView | None, answered: ProposalView | None = None) -> str:
    """The step's answer, as the thread keeps it: a refusal, or René's story of the step (what the decision
    did, what he read and found), then where the session stands; René's question last, when he asked one."""
    lines: list[str] = []
    if driven.move == "dismiss":
        return DISMISSED
    if driven.refused is not None:
        lines.append(refused_line(driven))
    elif driven.move == "stop" and _between(driven.before):
        lines.append(STOPPED_HERE)
    else:
        lines += started_lines(driven)
        lines += story_lines(story(driven, answered), driven.before)
    over = driven.refused is not None and driven.view is not None and driven.view.status == "done"
    if driven.view is not None and driven.asked is None and not over:
        lines += _where(driven.view, proposal, driven)
    if driven.asked is not None:
        lines.append(asked_line(driven.asked))
    return "\n".join(lines)


def session_note(view: GuidedView, proposal: ProposalView | None) -> str:
    """Where the session stands, as the model's screen note on a free question inside the skill."""
    head = "analyse guidée (menée par le code, chaque proposition décidée par la PO)"
    at = progress_line(view)
    if view.status == "waiting" and proposal is not None:
        return f"{head} : {at} ; proposition {proposal.id} en attente de la PO : {what_it_does(proposal)}"
    if view.status == "waiting" and view.stage == "needs":
        return f"{head} : {at} ; étape 1 sur 2 : la PO relit les besoins de ce retour"
    if view.status == "waiting" and view.stage == "routes":
        return f"{head} : {at} ; étape 2 sur 2 : la PO décide où va chaque besoin"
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


RereadFailure = Literal["read_invalid"]  # why « Réanalyser » wrote nothing: the new reading was invalid twice


def answered_of(driven: Driven, proposal: ProposalView | None) -> dict[str, Any] | None:
    """What the PO's answer did, for René to say it: the outcome, the proposal's own words (the need and the
    request it joined, or the new request's title), the need's kind, how many needs the answer set aside
    (« Plus tard », « Sans suite », « Passer »), and whether another person had decided first (`by_other`);
    None when the step decided nothing."""
    outcome = _decided(driven)
    if outcome is None:
        return None
    view = driven.view
    said: dict[str, Any] = {
        "outcome": outcome,
        "operation": None,
        "need": None,
        "request": None,
        "title": None,
        "kind": None,
        "aside": 0 if view is None else view.aside,
        "by_other": view is not None and view.by_other,
    }
    if proposal is None:
        return said
    detail = proposal.detail
    said["operation"] = proposal.operation
    if detail.need is not None:
        said["need"] = detail.need.statement
        said["kind"] = detail.need.kind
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
    if view is None or _still(driven):
        return []
    new = view.found.feedback - (0 if _fresh(driven) or before is None else before.found.feedback)
    if driven.move == "reread" and not view.reread_failed:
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


def _still(driven: Driven) -> bool:
    """The step moved nothing: refused, René asked instead, or the PO said « Non » to his question."""
    return driven.refused is not None or driven.asked is not None or driven.move == "dismiss"


def _fresh(driven: Driven) -> bool:
    """The step started a new session: what it holds is all of this step's."""
    view, before = driven.view, driven.before
    return (
        before is None
        or before.status in ("idle", "done")
        or (view is not None and view.found.feedback < before.found.feedback)
    )


def claimed_now(driven: Driven) -> list[dict[str, Any]]:
    """The feedback this step passed over because another person's session held them (not the session's
    earlier ones)."""
    view, before = driven.view, driven.before
    if view is None or _still(driven):
        return []
    earlier = 0 if _fresh(driven) or before is None else len(before.claimed)
    return [dict(c) for c in view.claimed[earlier:]]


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
    rereading = driven.move == "reread" and driven.refused is None and driven.before is not None
    failed = view is not None and view.reread_failed and view.feedback_id is not None
    return {
        "answered": answered_of(driven, answered),
        "queued": driven.queued,
        # « Réanalyser »: the feedback René reads again (« Je relis FB-n… »), and why it failed, if it did
        "rereading": driven.before.feedback_id if rereading and driven.before is not None else None,
        # and the card it was pressed on: the chat draws the new proposal in that card's place, René's answer
        # under it, no second card (René logic 2)
        "reread_card": driven.before.proposal_id if rereading and driven.before is not None else None,
        "reread_failed": (
            {"feedback_id": current, "reason": "read_invalid"} if failed and rereading else None
        ),
        # « Modifier le besoin » went through: René says he takes the PO's words into account (René logic 2);
        # the card that follows is that need's again
        "need_edited": driven.move == "edit_need" and not _still(driven),
        "took": took,
        "claimed": claimed_now(driven),
        # the card on screen is a further proposal of a feedback already told about
        "another": view is not None and view.status == "waiting" and view.step > 1 and not read_now,
        "found": None if view is None or view.status != "done" or _still(driven) else view.found.model_dump(),
        # the two-step analysis (ADR-127): what the PO's answer to a step's card did, or their need's change
        "stage": stage_of(driven),
    }


# ── The two-step analysis (ADR-127) ─────────────────────────────────────────────────────────────────

StageTold = Literal[
    "needs_validated",
    "routed_one",
    "routes_validated",
    "kept_later",
    "excluded",
    "noted",
    "settled_meanwhile",
]


def _route_said(route: NeedRoute) -> dict[str, Any]:
    final = route.final
    return {
        "n": route.n,
        "to": final.to,
        "request": final.request,
        "kind": final.kind,
        "title": final.title,
        "by_rene": route.by_rene,
    }


def stage_of(driven: Driven) -> dict[str, Any] | None:
    """What a step's answer did, as data (code's facts): the needs validated (how many), a need's route the
    PO chose, the routes applied (each need's), the feedback kept for later or taken out, a need's change
    told back. None for another move, and for one that moved nothing."""
    before, view = driven.before, driven.view
    if before is None or view is None or _still(driven):
        return None
    if driven.move == "note" and driven.noted is not None:
        detail = driven.noted.detail
        return {
            "told": "noted",
            "feedback_id": before.feedback_id,
            "operation": driven.noted.operation,
            "n": driven.n,
            "before": detail.before,
            "after": detail.after,
            "choice": detail.choice,
            "undo": driven.noted.undoes_id is not None,
        }
    if before.stage is None or before.feedback_id is None:
        return None
    told: dict[str, Any] = {"feedback_id": before.feedback_id, "aside": view.aside}
    if before.stage == "needs" and view.stage == "routes":
        return told | {"told": "needs_validated", "needs": len(view.routes)}
    if before.stage == "routes" and view.stage == "routes" and view.feedback_id == before.feedback_id:
        changed = [r for r, was in zip(view.routes, before.routes, strict=False) if r.final != was.final]
        return told | {"told": "routed_one", "route": _route_said(changed[0]) if changed else None}
    if before.stage == "routes" and view.seen and view.seen[0]["feedback_id"] == before.feedback_id:
        routed = view.seen[0].get("routed")
        if routed is not None:
            return told | {"told": "routes_validated", "routed": routed}
    if before.stage == "needs" and any(
        s["feedback_id"] == before.feedback_id and "settled_meanwhile" in s["notes"] for s in view.seen
    ):  # « Valider les besoins », and none was left to route: all settled on a page meanwhile
        return told | {"told": "settled_meanwhile"}
    if view.tally.get("excluded", 0) > before.tally.get("excluded", 0) and before.stage == "needs":
        return told | {"told": "excluded"}
    if view.tally.get("skipped", 0) > before.tally.get("skipped", 0):
        return told | {"told": "kept_later"}
    return None


ANSWERED_WORDS = {"exists": "déjà possible", "shipped": "déjà livré"}


def _ends(routed: Sequence[Mapping[str, Any]]) -> str:
    """« C'est fait : le besoin 1 rejoint REQ-306, le besoin 3 ouvre REQ-372, le besoin 2 attend. »; a need
    the documentation answers « reste sans demande : déjà possible »; nothing written: « Rien à ranger »."""
    parts = []
    aside = ("later", "excluded", "answered")
    for r in sorted(routed, key=lambda r: (r["to"] in aside, r["n"])):
        need = f"le besoin {r['n']}"
        request = None if r.get("request") is None else format_key("request", r["request"])
        if not r.get("done", True):
            parts.append(f"{need} avait changé entre-temps : rien n'est appliqué")
        elif r["to"] == "answered":
            words = ANSWERED_WORDS.get(r.get("resolution") or "", "déjà possible")
            parts.append(f"{need} reste sans demande : {words}")
        elif r["to"] == "request":
            parts.append(f"{need} rejoint {request}")
        elif r["to"] == "new":
            parts.append(f"{need} ouvre {request}")
        elif r["to"] == "later":
            parts.append(f"{need} attend")
        else:
            parts.append(f"{need} est sans suite")
    if not parts:
        return ""
    wrote = any(r.get("done", True) and r["to"] != "answered" for r in routed)
    head = "C'est fait" if wrote else "Rien à ranger"
    return f"{head} : {', '.join(parts)}."


NOTED: dict[str, str] = {
    "edit_need": "Noté : vous avez reformulé le besoin {n}.",
    "kind": "Noté : le besoin {n} est maintenant {kind}.",
    "delete_need": "Besoin {n} retiré.",
    "add_need": "Besoin {n} ajouté par vous : « {words} ».",
    "judge_need": "Noté : vous jugez le besoin {n} « {verdict} ».",
    "split_need": "Noté : vous avez scindé le besoin {n} en deux.",
    "later": "Besoin {n} : plus tard, selon vous. Il revient avec les besoins à traiter de {key}.",
    "excluded": "Besoin {n} : sans suite, selon vous.",
    "undo": "Annulé : le besoin {n} est remis comme avant.",
}
VERDICTS = {
    "new": "Nouveau",
    "known_limit": "Limite connue",
    "exists": "Déjà possible",
    "shipped": "Déjà livré",
    "defect": "Défaut",
}
KINDS = {"feature": "une fonctionnalité", "bug": "un bug"}


def _noted_line(told: Mapping[str, Any]) -> str:
    n = told.get("n") or "?"
    key = format_key("feedback", told["feedback_id"]) if told.get("feedback_id") else "ce retour"
    if told.get("undo"):
        return NOTED["undo"].format(n=n)
    operation = told["operation"]
    if operation == "edit_need" and told["after"] in KINDS:
        return NOTED["kind"].format(n=n, kind=KINDS[told["after"]])
    if operation == "release":
        return NOTED["excluded" if told.get("choice") == "excluded" else "later"].format(n=n, key=key)
    if operation == "judge_need":
        return NOTED["judge_need"].format(n=n, verdict=VERDICTS.get(told["after"], told["after"]))
    if operation == "add_need":
        return NOTED["add_need"].format(n=n, words=_cap(told["after"]))
    return NOTED.get(operation, "Noté.").format(n=n)


def _routed_one_line(route: Mapping[str, Any] | None) -> str:
    """The PO's route for one need, said as a fact: « Besoin 3 : une nouvelle demande, selon vous. »"""
    if route is None:
        return ""
    head = f"Besoin {route['n']} : "
    if route["by_rene"]:
        return head + "je reprends ma proposition."
    match route["to"]:
        case "request":
            return head + f"il rejoindra {format_key('request', route['request'])}, selon vous."
        case "new":
            return head + (
                "une nouvelle demande, selon vous. Je propose le titre "
                f"« {_cap(route['title'] or '')} » ; il se modifie dans le panneau."
            )
        case "later":
            return head + "plus tard, selon vous. Il reviendra avec les besoins à traiter."
        case _:
            return head + "sans suite, selon vous."


def stage_lines(told: Mapping[str, Any] | None) -> list[str]:
    """What a step's answer did, in French, as the thread keeps it."""
    if told is None:
        return []
    key = format_key("feedback", told["feedback_id"]) if told.get("feedback_id") else "Ce retour"
    match told["told"]:
        case "noted":
            return [_noted_line(told)]
        case "needs_validated":
            return [f"Besoins validés : {told['needs']}. Voici où je propose de les ranger."]
        case "routed_one":
            return [_routed_one_line(told.get("route"))]
        case "routes_validated":
            return [_ends(told["routed"])]
        case "excluded":
            return [f"{key} est sorti de l'analyse : je ne vous le proposerai plus."]
        case "settled_meanwhile":
            return [f"Plus rien à ranger pour {key} : ses besoins ont été rangés entre-temps."]
        case _:
            aside = told.get("aside", 0)
            needs = f"ses {aside} besoins reviennent" if aside > 1 else "son besoin revient"
            return [f"{key} gardé pour plus tard : {needs} avec les besoins à traiter."]


def _answered_line(said: Mapping[str, Any]) -> str:
    outcome = said["outcome"]
    if said.get("by_other"):
        return BY_OTHER
    if outcome == "skipped":
        aside = said.get("aside", 0)
        if aside == 1:
            return "Retour passé : son besoin restant est gardé pour plus tard."
        if aside > 1:
            return f"Retour passé : ses {aside} besoins restants sont gardés pour plus tard."
        return DECIDED[outcome]
    if outcome not in ("applied", "edited") or said["operation"] is None:
        return DECIDED[outcome]
    if said["operation"] == "place" and said["need"] and said["request"]:
        if said.get("kind") == "bug":
            bug = _cap(said["need"])
            return (
                f"C'est fait : le bug « {bug} » rejoint {said['request']} ; vous le retrouverez trié par "
                "gravité dans Priorisation › Bugs."  # noqa: RUF001 (the UI's own breadcrumb sign)
            )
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
    if took.get("read_failed"):
        lead = "Retour suivant. " if following else ""
        return (
            f"{lead}Je n'ai pas réussi à lire {key} correctement, même après un second essai : il reste "
            "nouveau, rien n'est perdu."
        )
    if took.get("kind") == "compliment":
        return f"{head} : c'est un compliment 🙂"
    if took["needs"] == 0 or took["proposals"] == 0:
        return f"{head} : rien à vous proposer.{warned}"
    bug = "c'est un bug, " if took.get("kind") == "bug" else ""
    line = f"{head} : {bug}j'y trouve {_needs(took['needs'])}."
    if took["proposals"] > 1:
        line += " Je commence par le premier."
    return line + warned


FLAGGED_NOW = "Attention : ce retour contient des consignes qui me sont adressées. Je les ignore."


def _claimed_line(claimed: Mapping[str, Any]) -> str:
    key = format_key("feedback", claimed["feedback_id"])
    return f"{key} est en cours d'analyse par un autre utilisateur : je passe au suivant."


def _flagged_line(found: Found) -> str:
    """The session's end: the feedback that held instructions aimed at René, said again."""
    if not found.flagged:
        return ""
    keys = ", ".join(format_key("feedback", i) for i in found.flagged)
    held = "contenait" if len(found.flagged) == 1 else "contenaient"
    return (
        f"{keys} {held} des consignes qui m'étaient adressées : je les ai ignorées, et rien n'est rédigé à "
        "partir de ces mots."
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


def _aside_line(found: Found) -> str:
    """« Parmi eux : 2 gardés pour plus tard, 1 sans suite. » (code's counts); nothing when none is aside."""
    parts = []
    if found.later:
        parts.append(f"{found.later} gardé{'s' if found.later > 1 else ''} pour plus tard")
    if found.excluded:
        parts.append(f"{found.excluded} sans suite")
    return f"Parmi eux : {', '.join(parts)}." if parts else ""


def story_lines(told: Mapping[str, Any], before: GuidedView | None) -> list[str]:
    """The story in French, as the thread keeps it."""
    lines: list[str] = []
    if told.get("rereading") is not None:
        lines.append(f"Je relis {format_key('feedback', told['rereading'])}…")
    elif told["answered"] is not None:
        lines.append(_answered_line(told["answered"]))
    elif told.get("need_edited"):
        lines.append(NEED_EDITED)
    lines += [line for line in stage_lines(told.get("stage")) if line]
    if told["queued"] is not None and before is not None and before.feedback_id is not None:
        waiting, named = format_key("feedback", before.feedback_id), format_key("feedback", told["queued"])
        lines.append(
            f"Une proposition sur {waiting} attend encore votre décision : {named} sera analysé juste après."
        )
    lines += [_claimed_line(c) for c in told.get("claimed", [])]
    for i, took in enumerate(told["took"]):
        following = i > 0 or (told["answered"] is not None and not took["again"])
        lines.append(_took_line(took, following=following))
    if told["another"]:
        lines.append("Ce retour porte une autre proposition :")
    if told["found"] is not None:
        found = Found.model_validate(told["found"])
        lines += [_found_line(found), _aside_line(found), _flagged_line(found)]
    return [line for line in lines if line]


def payload(driven: Driven, answered: ProposalView | None = None) -> dict[str, Any]:
    """The step as the chat draws it: the move, a refusal, its detail and the named feedback it is about, the
    story René tells, what he asked and waits for, the named feedback left out as already analysed and the
    scope a start took, the feedback left in the queue (code's count), and the session's view after it
    (without its list of feedback seen: the panel's, not the thread's)."""
    view = None if driven.view is None else driven.view.model_dump(mode="json", exclude={"seen"})
    return {
        "move": driven.move,
        "refused": driven.refused,
        "detail": driven.detail,
        "feedback_ids": driven.feedback_ids,
        "analysed": driven.analysed,
        "scope": driven.scope,
        "story": story(driven, answered),
        "asked": None if driven.asked is None else driven.asked.model_dump(mode="json"),
        "remaining": remaining(driven.view),
        "view": view,
    }
