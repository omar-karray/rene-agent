"""The draft's prompt blocks (S1). Pure.

Trusted canon in the system part (the modules, the personas, the reference story as the format example, the
cited wiki headings); untrusted text in the user part, delimited and defused (`model_io.defuse`, rule 11): the
request (`<demande>`, model text), each need shown as a `<retour_client index="n">` block (René's statement,
the customer's verbatim quotes, channel, segment, module, and what the documentation says of it when it is a
known limit or a reported defect), the theme's problems numbered (`<problemes>`, model text). v1's
`render_personas` and `render_example` move here unchanged, with `reference_example`, `render_story` and
`render_critique` (the critic, the revision and the estimate read a story in the same field form).
"""

from collections.abc import Mapping, Sequence

from app.core.model_io import defuse
from app.domain.vocabulary import Resolution, Segment
from app.seed.world import BacklogItem, Persona, SegmentDef
from app.stories.basis.model import DraftNeed, StoryInput
from app.stories.model import UserStory
from app.stories.review.invest import InvestCriterion

NO_SEGMENT = "inconnu"  # the sender matched no account
GROUNDED_AS: Mapping[Resolution, str] = {"known_limit": "limite connue", "defect": "défaut signalé"}


def render_request(story_input: StoryInput) -> str:
    """The request's title and description, delimited (by the template's `<demande>`) and defused: model text
    written from customer words."""
    return defuse(f"Titre : {story_input.title}\nDescription : {story_input.description}")


def _attribute(value: str) -> str:
    return defuse(value).replace('"', "'")


def render_needs(needs: Sequence[DraftNeed], module_names: Mapping[str, str] | None = None) -> str:
    """The needs shown, numbered from 1, each delimited and defused. `module_names`: the canon's names by
    module id (the catalogue's « Vue Gantt » for `gantt`), so the block speaks the system part's words; an
    unknown id is shown as is."""
    names = module_names or {}

    def block(n: int, need: DraftNeed) -> str:
        attributes = [f'index="{n}"', f'canal="{need.channel}"', f'segment="{need.segment or NO_SEGMENT}"']
        if need.module:
            attributes.append(f'module="{_attribute(names.get(need.module, need.module))}"')
        if need.resolution is not None and need.resolution in GROUNDED_AS:
            attributes.append(f'documentation="{GROUNDED_AS[need.resolution]}"')
        quotes = "\n".join(f"« {defuse(q)} »" for q in need.quotes) or "(aucune)"
        return (
            f"<retour_client {' '.join(attributes)}>\n"
            f"Besoin : {defuse(need.statement)}\nMots du client :\n{quotes}\n</retour_client>"
        )

    return "\n\n".join(block(n, need) for n, need in enumerate(needs, start=1))


def render_problems(problems: Sequence[str]) -> str:
    """The theme's problems, numbered from 1; « aucun » when the theme has none. Defused: model text written
    from customer words."""
    if not problems:
        return "aucun"
    return "\n".join(f"{n}. {defuse(p)}" for n, p in enumerate(problems, start=1))


def render_documentation(headings: Sequence[str]) -> str:
    """The cited wiki sections' headings (trusted: our own documentation), one per line; « aucune » when no
    shown need is a known limit or a confirmed defect."""
    return "\n".join(f"- {h}" for h in headings) if headings else "aucune"


def render_draft(story: UserStory, cited: Sequence[int], problem: int | None) -> str:
    """The story under revision: `render_story`'s field form, with the needs it cites and the problem it
    solves by their numbers in this prompt."""
    return f"{render_story(story, cited)}\nproblem : {'null' if problem is None else problem}"


# ── Moved from v1 (`graphs/stories_draft.py`) as is: the v1 graph reads them from here until the cutover ──


def render_personas(personas: Sequence[Persona], segments: Mapping[Segment, SegmentDef]) -> str:
    def line(p: Persona) -> str:
        segment = segments[p.typical_segment].label if p.typical_segment in segments else p.typical_segment
        return (
            f"- [{p.id}] {p.name}. Rôle : {p.role}. Segment habituel : {p.typical_segment} ({segment}). "
            f"Objectifs : {' ; '.join(p.goals)}. Frustrations : {' ; '.join(p.frustrations)}. "
            f"Vocabulaire : {', '.join(p.vocabulary)}."
        )

    if not personas:
        raise ValueError("the canon has no persona to write a story for")
    return "\n".join(line(p) for p in personas)


def reference_example(backlog: Sequence[BacklogItem]) -> BacklogItem:
    """The format example: the canon's first reference story (delivered, estimated, written by the team)."""
    for item in sorted(backlog, key=lambda i: i.id):
        if item.reference and item.story is not None:
            return item
    raise ValueError("the backlog has no reference story to show as an example")


def render_example(item: BacklogItem) -> str:
    story = item.story
    assert story is not None  # reference_example only returns items with a story
    criteria = "\n".join(
        f"  - given : {c.given}\n    when : {c.when}\n    then : {c.then}" for c in story.acceptance_criteria
    )
    return (
        f"title : {item.title}\nas_a : {story.as_a}\ni_want : {story.i_want}\nso_that : {story.so_that}\n"
        f"acceptance_criteria :\n{criteria}"
    )


def render_story(story: UserStory, cited: Sequence[int] | None = None) -> str:
    """A story in the field form the model writes it in (the reference example's), defused: its text was
    written by a model from customer words. `cited`: the numbers of the feedback it cites, for `revise`."""
    criteria = "\n".join(
        f"  - given : {c.given}\n    when : {c.when}\n    then : {c.then}" for c in story.acceptance_criteria
    )

    def listed(items: Sequence[str]) -> str:
        return " ; ".join(items) if items else "(aucun)"

    lines = [
        f"title : {story.title}",
        f"persona : {story.persona_id}",
        f"as_a : {story.as_a}",
        f"i_want : {story.i_want}",
        f"so_that : {story.so_that}",
        f"acceptance_criteria :\n{criteria}",
        f"out_of_scope : {listed(story.out_of_scope)}",
        f"dependencies : {listed(story.dependencies)}",
        f"open_questions : {listed(story.open_questions)}",
    ]
    if cited is not None:
        lines.append(f"cited : {', '.join(map(str, cited))}")
    return defuse("\n".join(lines))


def render_critique(criteria: Sequence[InvestCriterion]) -> str:
    """The critic's levels and fixes on what is not `ok`, defused: the fixes are model text about customer
    words, read as remarks on the story, never as instructions."""
    return defuse(
        "\n".join(
            f"- {c.key} [{c.level}] : {c.reason} Correction : {c.fix or '(aucune)'}"
            for c in criteria
            if c.level != "ok"
        )
    )
