"""How a story leaves René (T6.4): the same rendering for the two places it goes, the exported `.md` copy
in storage and the description of the Plane work item, with the relative estimate's line when there is one
(T6.3, `estimation.scale.estimate_line`). French, like every generated text (AGENTS.md rule 10); every text is
escaped for HTML, since it was written by a model from customer words.

Moved as is from `domain/story.py` (TV.1 W0). S2 adds the « Pourquoi » section of the Plane payload (D11,
owner decision 14): the theme problem the story solves, the cited needs' statements (René's words), and the
feedback keys, each linking back to René; never a customer quote. It takes the place of the evidence line in
the Plane description; the Markdown export keeps the evidence line.
"""

from dataclasses import dataclass
from html import escape

from app.core.brand import NAME
from app.stories.estimation.scale import Estimate, estimate_line
from app.stories.model import UserStory


def _sections(story: UserStory) -> list[tuple[str, tuple[str, ...]]]:
    criteria = tuple(
        f"Étant donné {c.given}, quand {c.when}, alors {c.then}." for c in story.acceptance_criteria
    )
    return [
        ("Critères d'acceptation", criteria),
        ("Hors périmètre", story.out_of_scope),
        ("Dépendances", story.dependencies),
        ("Questions ouvertes", story.open_questions),
    ]


def _evidence_line(story: UserStory) -> str:
    count = len(story.evidence_ids)
    noun = "retour client" if count == 1 else "retours clients"
    return f"Preuves : {count} {noun} ({', '.join(f'#{i}' for i in story.evidence_ids)}), dans {NAME}."


def to_markdown(story: UserStory, estimate: Estimate | None = None) -> str:
    lines = [f"# {story.title}", "", story.sentence(), ""]
    for heading, items in _sections(story):
        if items:
            lines += [f"## {heading}", "", *(f"- {item}" for item in items), ""]
    if estimate is not None:
        lines += [estimate_line(estimate), ""]
    lines += [f"_{_evidence_line(story)}_", ""]
    return "\n".join(lines)


@dataclass(frozen=True)
class FeedbackLink:
    key: str  # « FB-412 »
    url: str | None  # its page in René; None: no public address configured


@dataclass(frozen=True)
class Why:
    """The « Pourquoi » of a Plane work item: what code knows of the story's reason, no customer quote."""

    problem: str | None  # the theme problem the story solves (model text)
    statements: tuple[str, ...]  # the cited needs, in René's words (model text)
    feedback: tuple[FeedbackLink, ...]  # the evidence, by key (code)


def _link(link: FeedbackLink) -> str:
    if link.url is None:
        return escape(link.key)
    return f'<a href="{escape(link.url, quote=True)}">{escape(link.key)}</a>'


def _why_html(why: Why) -> list[str]:
    parts = ["<h3>Pourquoi</h3>"]
    if why.problem:
        parts.append(f"<p>Problème traité : {escape(why.problem)}</p>")
    if why.statements:
        parts.append("<p>Besoins des clients, énoncés par René :</p>")
        parts.append("<ul>" + "".join(f"<li>{escape(s)}</li>" for s in why.statements) + "</ul>")
    count = len(why.feedback)
    noun = "retour client" if count == 1 else "retours clients"
    keys = ", ".join(_link(link) for link in why.feedback)
    parts.append(f"<p><em>Preuves : {count} {noun} ({keys}), dans {escape(NAME)}.</em></p>")
    return parts


def points_line(points: int | None, estimate: Estimate | None) -> str | None:
    """The PO's points (ADR-127), when they set points other than René's estimate: « Points : 8, choisis
    par la PO. »; None otherwise (the estimate's line says the points)."""
    if points is None or (estimate is not None and points == estimate.points):
        return None
    return f"Points : {points}, choisis par la PO."


def to_html(
    story: UserStory, estimate: Estimate | None = None, why: Why | None = None, *, points: int | None = None
) -> str:
    """The Plane description. With `why`, its « Pourquoi » section closes it instead of the evidence line;
    with the PO's `points`, their line comes before René's estimate."""
    parts = [f"<p>{escape(story.sentence())}</p>"]
    for heading, items in _sections(story):
        if items:
            parts.append(f"<h3>{escape(heading)}</h3>")
            parts.append("<ul>" + "".join(f"<li>{escape(item)}</li>" for item in items) + "</ul>")
    if (line := points_line(points, estimate)) is not None:
        parts.append(f"<p>{escape(line)}</p>")
    if estimate is not None:  # model text (sub-story titles): escaped like the rest
        parts.append(f"<p>{escape(estimate_line(estimate))}</p>")
    if why is None:
        parts.append(f"<p><em>{escape(_evidence_line(story))}</em></p>")
    else:
        parts += _why_html(why)
    return "".join(parts)
