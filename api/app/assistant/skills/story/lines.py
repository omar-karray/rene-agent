"""The lines code writes in a story's conversation (rev 2 layer 4b, conversation map §5.1): French, the
transcript's. The chat writes the same lines in French or English from the same data (`web/lib/i18n/
story-lines-*.ts`), so each one is named by a code and the keys it holds, never by its text. Pure.

    code       when                                                   René says (FR)
    drafted    a new draft is ready (B)                               « La story US-s est prête : elle attend
                                                                       votre validation. »
    another    another draft for the same request is ready (B)        the same line
    waiting    the request's draft already waited (A)                 « Une story attend déjà votre
                                                                       validation pour REQ-m : la voici.
                                                                       Souhaitez-vous plutôt que j'en rédige
                                                                       une autre ? »

What René's cards on a story say (D), what code refuses (E), and L4.6's story line live beside these:
`PROPOSED`, `REFUSED`, `cited_line`.
"""

from collections.abc import Mapping
from typing import Any, Final, Literal

from app.stories.model import MAX_CRITERIA, MIN_CRITERIA

LineCode = Literal["drafted", "another", "waiting"]

DRAFTED: Final = "La story {story} est prête : elle attend votre validation."
WAITING: Final = (
    "Une story attend déjà votre validation pour {request} : la voici. Souhaitez-vous plutôt que j'en "
    "rédige une autre ?"
)
LINES: Final[Mapping[LineCode, str]] = {"drafted": DRAFTED, "another": DRAFTED, "waiting": WAITING}


def story_line_text(line: Mapping[str, Any]) -> str:
    """A story card's line (`writes/story.story_line`'s data) in French."""
    code: LineCode = line["line"]
    return LINES[code].format(story=line["story"], request=line["request"])


# ── René's cards on a story (map §5.1 D): « En attente de votre décision : … » ──────────────────────────
# `set_aside`: « Laisser de côté » (ADR-127): the card `propose_story_reject` makes (its name the skill
# file's).
ProposalKind = Literal["edit", "set_aside", "delete"]
PROPOSED: Final[Mapping[ProposalKind, str]] = {
    "edit": "En attente de votre décision : modifier la story {story} ({changes}).",
    "set_aside": "En attente de votre décision : laisser la story {story} de côté.",
    "delete": "En attente de votre décision : supprimer la story {story}.",
}
# What an edit changes, as its card's line names it (« le titre, les critères »).
FIELD_WORDS: Final[Mapping[str, str]] = {
    "title": "le titre",
    "as_a": "le « en tant que »",
    "i_want": "le « je veux »",
    "so_that": "le « afin que »",
    "acceptance_criteria": "les critères",
    "out_of_scope": "le hors périmètre",
    "dependencies": "les dépendances",
    "open_questions": "les questions ouvertes",
}


def proposed_line(kind: ProposalKind, story: str, changed: tuple[str, ...] = ()) -> str:
    """The line on René's card on a story, in French: what the PO decides."""
    changes = ", ".join(FIELD_WORDS[f] for f in changed)
    return PROPOSED[kind].format(story=story, changes=changes)


# ── What code refuses (map §5.1 E), read by the model as the tool's answer ──────────────────────────────
IN_PLANE: Final = "{story} est déjà dans Plane ({ref}) : c'est désormais là-bas qu'elle se gère."
CRITERIA: Final = (
    f"Une story compte entre {MIN_CRITERIA} et {MAX_CRITERIA} critères : je n'ai donc pas appliqué cette "
    "modification."
)


# ── L4.6: a need a story cites moved (map §3.10 H) ──────────────────────────────────────────────────────
CITED_WAITING: Final = (
    "La story {story} de {request} s'appuyait sur ce besoin : souhaitez-vous que je la régénère ?"
)
CITED_SENT: Final = (
    "La story {story} est déjà dans Plane ({ref}) : elle garde les preuves avec lesquelles elle a été "
    "envoyée."
)


def cited_line(story: str, request: str, ref: str | None) -> str:
    """What René says of a story citing a need the PO moved or took out (L4.6): a waiting draft may be
    regenerated; a story in Plane keeps what it was sent with (`ref`: its work item, « CAD-4 »)."""
    if ref is not None:
        return CITED_SENT.format(story=story, ref=ref)
    return CITED_WAITING.format(story=story, request=request)
