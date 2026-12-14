"""René's skills (`app/assistant/skills/`): every shipped skill parses, adds at most seven known tools of its
own to the base the set binds anyway (ADR-112), and is listed by title; a malformed file is refused; their
examples are invented."""

import re
from pathlib import Path

import pytest

from app.assistant.skills.model import MAX_LISTED, MAX_TOOLS, SkillError, own_tools, parse_skill
from app.assistant.skills.registry import SKILLS, SKILLS_DIR, active_text, catalogue, load_skills
from app.assistant.tools.sets.toolset import SKILL_TOOLS, WRITE_TOOLS
from app.assistant.tools.sets.v2 import V2
from tests.support import paths

ROOT = paths.REPO


def test_every_shipped_skill_parses_adds_at_most_seven_known_tools_and_is_listed_by_title() -> None:
    assert set(SKILLS) == {"analyser", "organiser", "point", "story"}  # TC.37: « Analyser les retours »
    known = {*V2.reads, *WRITE_TOOLS, *SKILL_TOOLS}
    for skill in SKILLS.values():
        assert len(own_tools(skill, V2.bound(True))) <= MAX_TOOLS, skill.name
        assert len(skill.tools) <= MAX_LISTED and set(skill.tools) <= known, skill.name
        assert f"« {skill.title} »" in catalogue() and skill.body not in catalogue()  # titles, never bodies
        assert active_text(skill).startswith(f"« {skill.title} »") and skill.body in active_text(skill)
    assert active_text(None) == "(aucune)"
    # the skill's own list first, then the base proposals it never takes away (plan rule 4)
    assert list(V2.bound(True, SKILLS["organiser"].tools)) == [*SKILLS["organiser"].tools, *WRITE_TOOLS]
    assert list(V2.bound(False, SKILLS["organiser"].tools)) == ["get_items", "list_items", "search"]
    assert V2.tokens(True, SKILLS["point"].tools) < V2.tokens(False)


def test_a_skill_s_method_names_only_tools_its_turns_bind() -> None:
    """A tool the method names in backticks is one a turn in the skill binds, writes on: its own list, or a
    base proposal it never takes away (`propose_place`, `propose_create` in « Analyser les retours » are base
    ones). The analyser's text names them and its list does not: they are still in reach (fix pass, item
    9)."""
    every = {*V2.reads, *WRITE_TOOLS, *SKILL_TOOLS}
    for skill in SKILLS.values():
        named = set(re.findall(r"`([a-z_]+)`", skill.body)) & every
        assert named <= set(V2.bound(True, skill.tools)), (
            skill.name,
            named - set(V2.bound(True, skill.tools)),
        )
    assert {"propose_place", "propose_create"} <= set(V2.bound(True, SKILLS["analyser"].tools))


def test_a_skill_file_without_front_matter_or_with_too_many_tools_is_refused(tmp_path: Path) -> None:
    with pytest.raises(SkillError):
        parse_skill("no front matter")
    eight = ", ".join(f"t{i}" for i in range(MAX_LISTED + 1))  # past the front matter's cap
    text = (
        "---\nname: x1\ntitle: Titre\ndescription: Une description assez longue\nversion: 1\n"
        f"tools: [{eight}]\n---\nb"
    )
    with pytest.raises(SkillError):
        parse_skill(text)
    (tmp_path / "autre").mkdir()
    (tmp_path / "autre" / "SKILL.md").write_text(text.replace(eight, "get_items"), encoding="utf-8")
    with pytest.raises(SkillError, match="folder"):
        load_skills(tmp_path)


def test_the_skills_examples_are_invented_never_copied_from_the_seed_or_the_bench() -> None:
    examples = []
    for path in SKILLS_DIR.glob("*/SKILL.md"):
        body = path.read_text(encoding="utf-8")
        examples += re.findall(r"« ([^»]{20,}) »", body.split("## Exemple")[-1])
    assert examples
    corpus = "".join(
        p.read_text(encoding="utf-8", errors="ignore")
        for folder in ("seed", "evals")
        for p in (ROOT / folder).rglob("*")
        if p.is_file()
        and p.suffix in (".yaml", ".yml", ".json", ".md", ".jsonl")
        and "runs" not in p.parts  # the bench's exports record the skill's text itself, never read as data
    )
    assert not [e for e in examples if e.strip() in corpus]
