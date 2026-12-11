"""A skill that ships nowhere (rev 2 L6): the skill switch's mechanism is generic, and a test proves it on
this one beside the shipped skills, as the story skill (layer 4b) will use it."""

from collections.abc import Iterator
from contextlib import contextmanager

from app.assistant.skills.model import Skill, parse_skill
from app.assistant.skills.registry import SKILLS

FRONT = "---\nname: {name}\ntitle: Rédiger une story\ndescription: Une description assez longue\nversion: 1\n"
ON_STORIES = "loads_on: [draft_story]\n"


def unshipped_skill(name: str = "story", extra: str = ON_STORIES) -> Skill:
    """A skill read from its front matter as the registry reads a `SKILL.md`; `extra`, its trigger lines."""
    return parse_skill(FRONT.format(name=name) + f"tools: [get_items]\nmode: Story\n{extra}---\nLa méthode.")


@contextmanager
def shipped(skill: Skill) -> Iterator[Skill]:
    """The skill in the registry for the duration of a test, as if a folder of `skills/` held it; a shipped
    skill of the same name is replaced, then put back."""
    before = SKILLS.get(skill.name)
    SKILLS[skill.name] = skill
    try:
        yield skill
    finally:
        if before is None:
            del SKILLS[skill.name]
        else:
            SKILLS[skill.name] = before
