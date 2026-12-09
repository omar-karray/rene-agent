"""Versioned prompt files (app/core/prompts.py, hard rule 6): header, sections, single-pass rendering."""

from pathlib import Path

import pytest

from app.core.prompts import load_prompt

PROMPT = """<!-- version: 3 -->
<!-- v3: tightened the rubric (human note, never sent) -->
<!-- system -->
Tu classes des retours.
<!-- user -->
Retours :
{retours}
"""


def write(tmp_path: Path, text: str) -> Path:
    (tmp_path / "demo.md").write_text(text, encoding="utf-8")
    return tmp_path


def test_a_prompt_file_has_a_version_and_two_sections(tmp_path: Path) -> None:
    prompt = load_prompt("demo", write(tmp_path, PROMPT))

    assert (prompt.name, prompt.version, prompt.ref) == ("demo", "3", "demo v3")
    assert prompt.system == "Tu classes des retours."
    assert "human note" not in prompt.system + prompt.user  # comments are for humans, never sent


def test_the_history_is_the_notes_after_the_header_one_entry_per_version(tmp_path: Path) -> None:
    text = PROMPT.replace(
        "<!-- v3: tightened the rubric (human note, never sent) -->",
        "<!-- v1 (T4.1): first grid,\n     on two lines.\n     v2: anchors. -->\n<!-- v3: tightened. -->",
    )
    prompt = load_prompt("demo", write(tmp_path, text))

    assert prompt.history == ("v1 (T4.1): first grid, on two lines.", "v2: anchors.", "v3: tightened.")
    assert "anchors" not in prompt.system + prompt.user


def test_rendering_is_single_pass_so_customer_text_is_never_expanded(tmp_path: Path) -> None:
    prompt = load_prompt("demo", write(tmp_path, PROMPT))

    rendered = prompt.render_user(retours="texte client avec {retours} et {autre}")

    assert rendered == "Retours :\ntexte client avec {retours} et {autre}"


def test_every_placeholder_must_be_given(tmp_path: Path) -> None:
    prompt = load_prompt("demo", write(tmp_path, PROMPT))

    with pytest.raises(KeyError, match="retours"):
        prompt.render_user()
    with pytest.raises(KeyError, match="inconnu"):
        prompt.render_user(retours="x", inconnu="y")


def test_the_system_part_takes_trusted_context_in_one_pass(tmp_path: Path) -> None:
    text = PROMPT.replace("Tu classes des retours.", "Tu classes des retours.\nModules :\n{modules}")
    prompt = load_prompt("demo", write(tmp_path, text))

    rendered = prompt.render_system(modules="- Gantt {retours}")

    assert rendered == "Tu classes des retours.\nModules :\n- Gantt {retours}"  # a value is never expanded
    with pytest.raises(KeyError, match=r"system.*modules"):
        prompt.render_system()
    assert prompt.render_user(retours="x") == "Retours :\nx"  # each part has its own placeholders


@pytest.mark.parametrize(
    "text",
    [
        "<!-- system -->\nx\n<!-- user -->\ny\n",  # no version header
        "<!-- version: 1 -->\nx\n<!-- user -->\ny\n",  # no system section
        "<!-- version: 1 -->\n<!-- system -->\nx\n",  # no user section
    ],
)
def test_a_malformed_prompt_file_is_refused(tmp_path: Path, text: str) -> None:
    with pytest.raises(ValueError, match="demo"):
        load_prompt("demo", write(tmp_path, text))


def test_shipped_prompts_load() -> None:
    assert load_prompt("read_feedback").version
    for name, slot in (("match_to_backlog", "{besoin}"), ("write_requests", "{groupe}")):  # T4.4, T9.8
        prompt = load_prompt(name)
        assert prompt.version and slot in prompt.user and "{" not in prompt.system
    for name in ("invest_critic", "revise_story", "estimate_story"):  # T6.2, T6.3: the story is delimited
        prompt = load_prompt(name)
        assert prompt.version and "<story>\n{story}\n</story>" in prompt.user
        assert "{story}" not in prompt.system  # model text from customer words: user part only (rule 11)
