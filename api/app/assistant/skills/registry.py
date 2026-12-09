"""The skills of this package, loaded once at import from their `SKILL.md` files (ADR-091).

`SKILLS` maps a skill's name to the skill; a folder without a valid `SKILL.md`, a name that is not its
folder's, fails at import (a skill cannot ship broken). `catalogue()` is what the system prompt lists: the
title and description of each, never the bodies (progressive disclosure); `active_text(skill)` is the body
loaded when the PO starts it.
"""

from pathlib import Path

from app.assistant.skills.model import Skill, SkillError, parse_skill

SKILLS_DIR = Path(__file__).resolve().parent
NONE = "(aucune)"


def load_skills(directory: Path = SKILLS_DIR) -> dict[str, Skill]:
    """Every skill under `directory`, one folder each, by name, in folder order."""
    found: dict[str, Skill] = {}
    for path in sorted(directory.glob("*/SKILL.md")):
        skill = parse_skill(path.read_text(encoding="utf-8"))
        if skill.name != path.parent.name:
            raise SkillError(f"{path}: the skill's name {skill.name!r} is not its folder's")
        found[skill.name] = skill
    return found


SKILLS: dict[str, Skill] = load_skills()


def skill_named(name: str | None) -> Skill | None:
    """The skill of that name, or None (no skill, or one no longer shipped: the thread leaves it)."""
    return None if name is None else SKILLS.get(name)


def catalogue() -> str:
    """The skills as the system prompt lists them: command, title, description; one line each."""
    lines = [f"- `{s.command}` — « {s.title} » : {s.description}" for s in SKILLS.values()]
    return "\n".join(lines) or NONE


def active_text(skill: Skill | None) -> str:
    """The method of the skill the PO started, as the system prompt carries it; « (aucune) » otherwise."""
    if skill is None:
        return NONE
    return f"« {skill.title} » ({skill.command}, version {skill.version})\n\n{skill.body}"
