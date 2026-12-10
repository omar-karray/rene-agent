"""`search` (`app/assistant/tools/readers/search.py`): each scope runs its reader with rows as items,
requests and themes found by their words, filters checked against the scope, and a wiki search that
says its sections are the nearest, not always an answer."""

from tests.assistant.support.knowledge import Hits, hit
from tests.assistant.support.reads import refused, run
from tests.assistant.support.world import FakeData


# ── search ───────────────────────────────────────────────────────────────────────────────────────────
def test_search_runs_its_scope_s_reader_with_rows_as_items() -> None:
    data = FakeData()
    result = run("search", {"query": "export Gantt", "scope": "feedback", "limit": 2}, data)

    assert result.data["scope"] == "feedback" and "extrait" in result.data  # an excerpt, never a count
    assert [i["ref"] for i in result.data["items"]] == ["FB-101", "FB-102"]
    assert result.data["items"][0]["relations"]["theme"]["refs"] == ["TH-1"]
    assert data.searches[0]["limit"] == 2


def test_requests_and_themes_are_found_by_their_words_best_first() -> None:
    found = run("search", {"query": "export", "scope": "request"})
    assert [i["ref"] for i in found.data["items"]] == ["REQ-11"] and found.data["total"] == 1
    themes = run("search", {"query": "notifications", "scope": "theme"})
    assert [i["ref"] for i in themes.data["items"]] == ["TH-2"]
    nothing = run("search", {"query": "zèbre", "scope": "request"})
    assert nothing.data["items"] == [] and "list_items(type=request)" in nothing.data["note"]


def test_a_filter_outside_its_scope_is_refused() -> None:
    assert "scope=feedback" in refused("search", {"query": "x", "scope": "feedback", "state": "started"})


# ── A search's sections are the nearest, not always an answer ────────────────────────────────────────
def test_a_wiki_search_says_its_sections_may_not_answer_and_to_cite_none_then() -> None:
    result = run("search", {"query": "politique de conservation", "scope": "wiki"}, Hits({"fr": [hit(3)]}))
    note = result.data["note_pertinence"]
    assert "pas forcément celles qui répondent" in note and "le wiki Cadenza n'en parle pas" in note
    empty = run("search", {"query": "conservation", "scope": "wiki"}, Hits({}))
    assert "note_pertinence" not in empty.data  # nothing found says so on its own
