"""The team's reference stories (S2, moved from v1's `graphs/stories_estimate.py` unchanged): the canon's
delivered, estimated backlog items, as stories, ranked by in-process cosine similarity to the story being
estimated (embeddings never leave the process, rule 12), ties by id."""

from collections.abc import Sequence

from app.core.embeddings import Vector
from app.seed.world import BacklogItem, World
from app.stories.estimation.scale import Reference, nearest
from app.stories.model import Criterion, UserStory


def reference_story(item: BacklogItem) -> UserStory:
    """A reference story of the canon as a `UserStory`, so it is rendered and embedded like the story it is
    compared with. Its persona and evidence are placeholders: neither is shown nor compared."""
    assert item.story is not None  # the canon's integrity check: a reference is written as a story
    return UserStory(
        title=item.title,
        persona_id="reference",
        as_a=item.story.as_a,
        i_want=item.story.i_want,
        so_that=item.story.so_that,
        acceptance_criteria=tuple(
            Criterion(given=c.given, when=c.when, then=c.then) for c in item.story.acceptance_criteria
        ),
        evidence_ids=(item.id,),
    )


def story_text(story: UserStory) -> str:
    """The text a story is embedded from: the title, the sentence and the criteria. Scope lists are left out:
    they say what the story is not."""
    criteria = "\n".join(
        f"- Étant donné {c.given}, quand {c.when}, alors {c.then}." for c in story.acceptance_criteria
    )
    return f"{story.title}\n{story.sentence()}\n{criteria}"


def references_of(world: World) -> tuple[Reference, ...]:
    """The canon's reference stories, in id order."""
    return tuple(
        Reference(id=b.id, title=b.title, points=b.points, text=story_text(reference_story(b)))
        for b in sorted(world.backlog, key=lambda b: b.id)
        if b.reference and b.story is not None and b.points is not None
    )


def ranked(vectors: Sequence[tuple[Reference, Vector]], story: Vector) -> list[tuple[Reference, float]]:
    """Every reference, most similar first, ties by id."""
    return nearest(story, vectors)
