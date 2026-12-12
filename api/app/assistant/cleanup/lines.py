"""What code says of the guided cleanup in René's chat, in French (LT 5c, conversation map §4.1). Pure: no
I/O, no model.

A step tells, in order, what it did (`told`): the answer to the last card (« C'est fait : REQ-35 a rejoint
REQ-34. »), the entry (« Je fais le ménage dans le backlog : 5 points à revoir… »), a resume, the card on
screen (« Point 2 sur 5 · … »), the stop or the end. Each told line is data (its kind and code's figures), so
the chat draws it in the PO's language through the UI's dictionaries (`chat.cleanup`); these French words are
the transcript's, kept in the thread so René knows on the next question what the PO decided. Every figure is
code's count from the session's view; no customer text is said.
"""

from collections.abc import Mapping
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from app.assistant.cleanup.drive import DECISIONS, Driven, Refusal
from app.assistant.guided.lines import BUSY_BY
from app.assistant.refs import ObjectRef
from app.cleanup.candidates import KINDS, Candidate, Kind
from app.cleanup.graph import OUTCOMES, Outcome
from app.cleanup.session import CleanupView
from app.domain.keys import KeyType, format_key

# The lines a step tells. Added, never renamed: a thread's entries keep them.
Line = Literal["decided", "entry", "nothing", "current", "resumed", "card", "stopped", "done", "crashed"]


class Told(BaseModel):
    """One line of a step: its kind, and code's facts for its words (the chat's and the transcript's)."""

    model_config = ConfigDict(frozen=True)

    line: Line
    candidate: Candidate | None = None  # `decided`: the card answered; `card`: the card on screen
    outcome: Outcome | None = None  # `decided`
    at: int | None = None  # `card`, `resumed`: the point on screen (« point 2 »)
    of: int | None = None  # `card`, `resumed`: of how many (« sur 5 »)
    found: dict[str, int] = {}  # `entry`: the points found, by kind
    tally: dict[str, int] = {}  # `done`: the PO's decisions, by outcome
    moot: int = 0  # `done`: points passed over, their objects changed meanwhile
    left: int | None = None  # `stopped`: the points left, the one on screen included


def _key(kind: KeyType, ident: int | None) -> str:
    return "?" if ident is None else format_key(kind, ident)


def _plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


FOUND_WORDS: dict[Kind, tuple[str, str]] = {
    "duplicate": ("doublon", "doublons"),
    "thin_request": ("demande à un seul besoin", "demandes à un seul besoin"),
    "thin_theme": ("thème presque vide", "thèmes presque vides"),
    "homeless_need": ("besoin sans demande", "besoins sans demande"),
    "waiting_need": ("besoin en attente depuis longtemps", "besoins en attente depuis longtemps"),
}
TALLY_WORDS: dict[Outcome, tuple[str, str]] = {
    "applied": ("appliqué", "appliqués"),
    "edited": ("appliqué avec votre titre", "appliqués avec votre titre"),
    "rejected": ("ignoré", "ignorés"),
    "skipped": ("passé", "passés"),
    "later": ("gardé pour plus tard", "gardés pour plus tard"),
    "excluded": ("classé sans suite", "classés sans suite"),
    "stale": ("périmé", "périmés"),
    "done": ("déjà fait par vous", "déjà faits par vous"),
}
REFUSED: dict[Refusal, str] = {
    "not_on_screen": (
        "Cette carte n'est plus celle à l'écran : le ménage a avancé depuis. Voici le point en cours."
    ),
    "nothing_waiting": "Aucun point du ménage n'attend de décision.",
    "not_paused": "Le ménage n'est pas arrêté : rien à reprendre.",
    "busy": (
        "Une étape du ménage est déjà en cours, ou une autre analyse modifie le backlog. Réessayez dans un "
        "instant."
    ),
    "title": "Ce titre n'a pas pu être retenu : rien n'a été appliqué.",
    "choice": (
        "« Plus tard » et « Sans suite » décident du sort d'un besoin : cette carte se décide avec Appliquer "
        "ou Ignorer."
    ),
    "choose": "Pour {key}, choisissez le sort de son besoin : « Sans suite » ou « Plus tard » ?",
    "unavailable": "Le ménage guidé n'est pas disponible ici.",
}
NOTHING = "Je ne vois rien à ranger : le backlog est en ordre."
CURRENT = "Le ménage est en cours : voici le point où vous en étiez."
CRASHED = (
    "Le ménage s'est interrompu sur une erreur de mon côté : rien n'est perdu. « Reprendre » repart du même "
    "point."
)


def why_line(c: Candidate) -> str:
    """Why code proposes the card, with its keys and code's figures."""
    match c.kind:
        case "duplicate":
            a, b = _key("request", c.subject), _key("request", c.into)
            close = "" if c.similarity is None else f" (proches à {round(c.similarity * 100)} %)"
            return f"{a} et {b} disent la même chose{close} : je propose de fusionner {a} dans {b}."
        case "thin_request":
            return (
                f"{_key('request', c.subject)} ne porte qu'un seul besoin : je propose de la retirer des "
                "demandes. Son besoin : « Sans suite » ou « Plus tard » ?"
            )
        case "thin_theme" if c.into is None:
            return f"{_key('theme', c.subject)} ne contient plus aucune demande : je propose de le supprimer."
        case "thin_theme":
            return (
                f"{_key('theme', c.subject)} ne contient qu'une demande : je propose de le fusionner dans "
                f"{_key('theme', c.into)}, le thème le plus proche."
            )
        case "homeless_need":
            return (
                f"Le besoin {_key('need', c.subject)} n'est rangé dans aucune demande, et aucune ne lui "
                "ressemble : je propose d'en faire une nouvelle demande."
            )
        case "waiting_need":
            aside = "classé sans suite" if c.aside == "excluded" else "gardé pour plus tard"
            days = _plural(c.waited_days or 0, "jour", "jours")
            return (
                f"Le besoin {_key('need', c.subject)} est {aside} depuis {days} : je propose d'en faire une "
                "nouvelle demande, ou vous le laissez de côté."
            )


def decided_line(c: Candidate | None, outcome: Outcome) -> str:
    """What the PO's answer did, said with the card's keys (« C'est fait : REQ-35 a rejoint REQ-34. »)."""
    match outcome:
        case "rejected":
            return "Entendu, je laisse tout en l'état : rien n'a changé. Je ne vous le reproposerai pas."
        case "skipped":
            return "Point passé : il reviendra au prochain ménage."
        case "stale":
            return "Cette carte était périmée (le backlog a changé entre-temps) : rien n'a été appliqué."
        case "done":
            return "Déjà fait par vous : rien de plus à appliquer."
    if c is None:
        return "C'est fait."
    fate = {"later": "gardé pour plus tard", "excluded": "classé sans suite"}.get(outcome)
    match c.kind:
        case "duplicate":
            return f"C'est fait : {_key('request', c.subject)} a rejoint {_key('request', c.into)}."
        case "thin_request":
            kept = fate or "gardé pour plus tard"
            return f"C'est fait : {_key('request', c.subject)} est retirée, son besoin {kept}."
        case "thin_theme" if c.into is None:
            return f"C'est fait : {_key('theme', c.subject)} est supprimé."
        case "thin_theme":
            return f"C'est fait : {_key('theme', c.subject)} a rejoint {_key('theme', c.into)}."
    need = _key("need", c.subject)
    if fate is not None:
        return f"C'est noté : le besoin {need} est {fate}."
    titled = ", avec votre titre" if outcome == "edited" else ""
    return f"C'est fait : le besoin {need} a sa nouvelle demande{titled}."


def entry_line(found: Mapping[str, int]) -> str:
    n = sum(found.values())
    detail = ", ".join(_plural(found[k], *FOUND_WORDS[k]) for k in KINDS if found.get(k, 0) > 0)
    return (
        f"Je fais le ménage dans le backlog : {_plural(n, 'point à revoir', 'points à revoir')} ({detail}). "
        "Je vous les propose un par un : vous décidez de chacun."
    )


def done_line(tally: Mapping[str, int], moot: int) -> str:
    counts = [(o, tally.get(o, 0)) for o in OUTCOMES if tally.get(o, 0) > 0]
    said = ", ".join(_plural(n, *TALLY_WORDS[o]) for o, n in counts)
    line = "Le ménage est fait." + (f" Vos décisions : {said}." if said else "")
    if moot == 1:
        line += " 1 point n'était plus d'actualité : je l'ai passé."
    elif moot > 1:
        line += f" {moot} points n'étaient plus d'actualité : je les ai passés."
    return line


def told_of(driven: Driven) -> list[Told]:
    """The lines the step tells, in order; none for a refusal (`refused_line` says it)."""
    before, view = driven.before, driven.view
    if driven.refused is not None or view is None:
        return []
    told: list[Told] = []
    decided = driven.move in DECISIONS - {"stop"}
    if decided and view.last is not None:
        told.append(Told(line="decided", candidate=view.last.candidate, outcome=view.last.outcome))
    was = None if before is None else before.status
    progress = view.progress
    if driven.move == "open" and was == "waiting":
        told.append(Told(line="current"))
    elif driven.move == "resume" or (driven.move == "open" and was in ("paused", "crashed")):
        if view.status == "waiting" and progress is not None:
            told.append(Told(line="resumed", at=progress.taken, of=progress.total))
    elif driven.move == "open" and view.status == "waiting":
        told.append(Told(line="entry", found=view.found))
    if view.status == "waiting" and progress is not None:
        told.append(Told(line="card", candidate=view.candidate, at=progress.taken, of=progress.total))
    elif view.status == "paused" and progress is not None:
        told.append(Told(line="stopped", left=progress.left + (view.proposal_id is not None)))
    elif view.status == "crashed":
        told.append(Told(line="crashed"))
    elif view.status == "done":
        nothing = driven.move == "open" and (progress is None or progress.taken == 0)
        told.append(Told(line="nothing") if nothing else Told(line="done", tally=view.tally, moot=view.moot))
    return told


def said(t: Told) -> str:
    """A told line in French (the transcript's words; the chat draws its own, from the same data)."""
    match t.line:
        case "decided":
            assert t.outcome is not None
            return decided_line(t.candidate, t.outcome)
        case "entry":
            return entry_line(t.found)
        case "nothing":
            return NOTHING
        case "current":
            return CURRENT
        case "resumed":
            return f"Je reprends le ménage : point {t.at} sur {t.of}."
        case "card":
            assert t.candidate is not None
            return f"Point {t.at} sur {t.of} · {why_line(t.candidate)}"
        case "stopped":
            left = _plural(t.left or 0, "point", "points")
            return f"Je m'arrête là : il reste {left}. « Reprendre » revient où vous en étiez."
        case "done":
            return done_line(t.tally, t.moot)
        case "crashed":
            return CRASHED


def refused_line(driven: Driven) -> str:
    assert driven.refused is not None
    if driven.refused == "busy" and driven.busy in BUSY_BY:
        return BUSY_BY[driven.busy]
    line = REFUSED[driven.refused]
    if driven.refused == "choose":
        card = None if driven.before is None else driven.before.candidate
        return line.format(key=_key("request", None if card is None else card.subject))
    return line


def step_text(driven: Driven) -> str:
    """The step's answer, as the thread keeps it and the model's transcript reads it."""
    lines = [refused_line(driven)] if driven.refused is not None else []
    lines += [said(t) for t in told_of(driven)]
    return "\n\n".join(lines)


def refs_of(view: CleanupView | None) -> list[ObjectRef]:
    """What the card on screen is about, citable: its request(s) or theme(s); a need is not a citable type."""
    c = None if view is None else view.candidate
    if c is None:
        return []
    match c.kind:
        case "duplicate" | "thin_request":
            ids = [c.subject, *([] if c.into is None else [c.into])]
            return [ObjectRef("request", i) for i in ids]
        case "thin_theme":
            ids = [c.subject, *([] if c.into is None else [c.into])]
            return [ObjectRef("theme", i) for i in ids]
    return []


def payload(driven: Driven) -> dict[str, Any]:
    """The step as the chat draws it: the move, a refusal and its detail, the lines told, the view after."""
    return {
        "flow": "cleanup",
        "move": driven.move,
        "refused": driven.refused,
        "detail": driven.detail,
        "told": [t.model_dump(mode="json") for t in told_of(driven)],
        "view": None if driven.view is None else driven.view.model_dump(mode="json"),
    }


def session_note(view: CleanupView) -> str | None:
    """Inside the skill, on a free question while the cleanup waits: where it stands (the model's note)."""
    if view.status not in ("waiting", "paused") or view.progress is None or view.candidate is None:
        return None
    state = (
        "attend la décision de la PO" if view.status == "waiting" else "est arrêté (« Reprendre » le reprend)"
    )
    return (
        f"le ménage guidé du backlog {state} sur le point {view.progress.taken} sur {view.progress.total} : "
        f"{why_line(view.candidate)}"
    )
