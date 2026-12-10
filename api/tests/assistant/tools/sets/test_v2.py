"""René's set (`app/assistant/tools/sets/v2.py`, ADR-068): its descriptions, and the reused readers'
notes and refusals rewritten into the set's own calls."""

import json

from app.assistant.tools.sets.v2 import V2, V2_NAMES, V2_TOOLS, v2_notes, v2_words
from tests.assistant.support.reads import refused


def test_every_v2_description_says_which_questions_it_answers_and_names_no_v1_tool() -> None:
    for tool in V2_TOOLS.values():
        text = json.dumps(tool.spec.schema(), ensure_ascii=False)
        assert not set(V2_NAMES) & set(text.replace('"', " ").replace("(", " ").split()), tool.name
    for name in ("get_items", "list_items", "count_items", "search"):
        assert "« " in V2_TOOLS[name].spec.description  # an example question


def test_a_refusal_from_a_reused_reader_names_the_v2_calls() -> None:
    text = refused("list_items", {"type": "feedback", "theme": "TH-99"})
    assert "list_items(type=theme)" in text and "get_themes" not in text


def test_v2_words_rewrite_code_s_notes_never_other_fields() -> None:
    data = {
        "note": "trouve-le avec get_themes",
        "items": [{"texte_client": "get_themes"}],
        "notes": ["get_object"],
    }
    assert v2_notes(data) == {
        "note": "trouve-le avec list_items(type=theme)",
        "items": [{"texte_client": "get_themes"}],
        "notes": ["get_items"],
    }
    assert v2_words("search_docs puis get_method") == "search(scope=docs) puis get_method"


def test_the_descriptions_tell_the_docs_from_the_wiki_the_triage_and_the_period() -> None:
    search_text = V2_TOOLS["search"].spec.description
    assert "docs (la documentation de René, donc la tienne" in search_text
    assert "wiki (le wiki interne de Cadenza" in search_text
    scope = V2_TOOLS["search"].spec.args.model_json_schema()["properties"]["scope"]["description"]
    assert "la documentation de René, la tienne" in scope and "le wiki interne de Cadenza" in scope
    counting = V2_TOOLS["count_items"].spec.description  # « à trier » = new (owner, 2026-12-08)
    assert "kind=bug, status=new" in counting and "tous les bugs : sans status" in counting
    assert "kind=bug sans status : le tri des bugs" in V2_TOOLS["list_items"].spec.description
    assert "days seulement si la question nomme une période" in V2_TOOLS["count_items"].spec.description
    # the reminder's lines say the same of each corpus (`gists`)
    assert "la documentation de René, la tienne" in V2.gists["search"]
    assert "le wiki interne de Cadenza" in V2.gists["search"]
    assert "le tri des bugs" in V2.gists["list_items"] and "by_rene" in V2.gists["list_items"]
