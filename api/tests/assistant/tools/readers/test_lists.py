"""`list_items` and `count_items` (`app/assistant/tools/readers/lists.py`): the ranking by default with a
total counted by code, bugs triaged, paging with a cursor, Flux's own counts for feedback, filters a
type does not have refused, needs, themes by trend, stories, counts split by code and their period,
and the cut line's neighbours with their positions."""

from datetime import timedelta
from typing import Any

from app.screens.feed import Cursor
from tests.assistant.support.plans import feature, plan_of
from tests.assistant.support.reads import refused, run
from tests.assistant.support.world import NOW, FakeData


# ── list_items ───────────────────────────────────────────────────────────────────────────────────────
def test_requests_are_the_ranking_by_default_with_a_total_counted_by_code_and_the_rest_noted() -> None:
    result = run("list_items", {"type": "request"})

    data = result.data
    assert (data["tri"], data["total"], data["count"]) == ("rank", 2, 2)
    assert [i["ref"] for i in data["items"]] == ["REQ-11", "REQ-12"]
    assert data["items"][0]["facts"]["position"] == 1
    assert any("1 demande(s)" in n for n in data["notes"])  # REQ-15, a feature not ranked
    assert any("kind=bug" in n for n in data["notes"])  # the bugs set aside, and how to read them


def test_bugs_are_triaged_whatever_sort_was_asked_and_the_switch_is_said() -> None:
    result = run("list_items", {"type": "request", "kind": "bug", "sort": "rank"})

    assert result.data["tri"] == "severity" and [i["ref"] for i in result.data["items"]] == [
        "REQ-14",
        "REQ-16",
    ]
    assert result.data["notes"][0] == "tri rank : ne s'applique pas ici, tri severity"


def test_a_list_pages_with_its_cursor_and_its_total_does_not_move() -> None:
    first = run("list_items", {"type": "request", "sort": "size", "limit": 2})
    second = run(
        "list_items", {"type": "request", "sort": "size", "limit": 2, "cursor": first.data["next_cursor"]}
    )

    assert [i["ref"] for i in first.data["items"]] == ["REQ-11", "REQ-14"]  # the most evidence first
    assert [i["ref"] for i in second.data["items"]] == ["REQ-12", "REQ-16"]
    assert first.data["total"] == second.data["total"] == 5
    assert run("list_items", {"type": "request", "sort": "size", "limit": 99}).data["count"] == 5  # ≤ 10


def test_feedback_lists_page_flux_and_take_flux_s_own_count_as_total() -> None:
    data = FakeData()
    result = run("list_items", {"type": "feedback", "channel": "email", "days": 30, "limit": 2}, data)

    assert result.data["total"] == 37  # Flux's count for the filters, never the rows shown
    assert [i["ref"] for i in result.data["items"]] == ["FB-301", "FB-302"]
    assert data.paged[0][2] == 3  # one more than shown: whether a page follows
    filters, _ = data.counted[0]
    assert filters.channels == ("email",) and filters.since == NOW - timedelta(days=30)
    after = Cursor.decode(result.data["next_cursor"])
    assert after.id == 302


def test_a_filter_the_type_does_not_have_is_refused_never_ignored() -> None:
    assert "le filtre channel ne s'applique pas au type theme" in refused(
        "list_items", {"type": "theme", "channel": "email"}
    )
    assert "status rouge" in refused("list_items", {"type": "request", "status": "rouge"})
    assert "request=REQ-<n>" in refused("list_items", {"type": "need"})
    assert "curseur invalide" in refused("list_items", {"type": "theme", "cursor": "abc"})


def test_a_request_s_needs_are_listed_with_their_verdict_and_cited_section() -> None:
    result = run("list_items", {"type": "need", "request": "REQ-11"})

    items = result.data["items"]
    assert [(i["ref"], i["type"], i["facts"]["numero"]) for i in items] == [  # « besoin 1 », counted from 1
        ("FB-101", "need", 1),
        ("FB-102", "need", 1),
        ("FB-208", "need", 1),
    ]
    assert items[1]["relations"]["wiki"] == {"count": 1, "refs": ["wiki:42"]}
    assert items[2]["label"] is None and items[2]["facts"]["signale"] is True  # flagged: no words


def test_themes_by_trend_put_a_spike_first() -> None:
    result = run("list_items", {"type": "theme", "sort": "trend"})
    assert [i["ref"] for i in result.data["items"]] == ["TH-1", "TH-2"]
    assert result.data["items"][0]["facts"]["trend"]["spike"] is True


def test_stories_are_listed_with_their_request_and_plane_keys() -> None:
    result = run("list_items", {"type": "story", "status": "pushed"})

    (story,) = result.data["items"]
    assert story["ref"] == "US-8" and story["relations"]["request"] == {"count": 1, "refs": ["REQ-11"]}
    assert story["relations"]["backlog"]["refs"] == ["CAD-185"]


# ── count_items ──────────────────────────────────────────────────────────────────────────────────────
def test_a_feedback_count_is_count_feedback_s_with_its_split() -> None:
    data = FakeData()
    result = run("count_items", {"type": "feedback", "group_by": "channel", "account": "ACC-05"}, data)

    assert (result.data["total"], result.data["accounts"]) == (37, 9)
    assert result.data["groups"] == [{"key": "email", "count": 30}, {"key": "intake", "count": 7}]
    assert data.counted[0][0].account_id == "ACC-05" and result.refs["account"] == [5]


def test_other_types_are_counted_and_split_by_code() -> None:
    result = run("count_items", {"type": "request", "group_by": "kind"})

    assert result.data["total"] == 5  # every request, the ranked and the others
    assert result.data["groups"] == [{"key": "feature", "count": 3}, {"key": "bug", "count": 2}]
    assert "ne s'applique pas" in refused("count_items", {"type": "theme", "group_by": "channel"})


def test_a_feedback_count_says_its_period() -> None:
    assert run("count_items", {"type": "feedback"}).data["periode"].startswith("sur tout l'historique")
    assert run("count_items", {"type": "feedback", "days": 7}).data["periode"] == "sur les 7 derniers jours"


# ── The cut line names its neighbours with their positions ───────────────────────────────────────────
def test_the_request_just_under_the_cut_line_is_named_with_its_own_position() -> None:
    """The 112 q09 shape: three requests fit, the 4th is just below; `ligne_de_coupe: 3` is a count."""
    plan = plan_of(
        [
            feature(1, 11, "Export Gantt PDF", 4.2, ["101"]),
            feature(2, 12, "SSO SAML", 3.1, ["102"]),
            feature(3, 14, "Push Android", 2.0, ["101"]),
            feature(4, 16, "Webhooks", 1.1, ["102"], next_sprint=False, rice_rank=9),
        ]
    )

    class Planned(FakeData):
        async def plan(self, lens: str | None) -> Any:
            return plan

    result = run("list_items", {"type": "request", "sort": "rank", "limit": 2}, Planned())
    data = result.data
    assert data["ligne_de_coupe"] == 3
    above, below = data["derniere_au_dessus"], data["premiere_sous_la_ligne"]
    assert (above["ref"], above["position"], below["ref"], below["position"]) == ("REQ-14", 3, "REQ-16", 4)
    assert "pas une position" in data["plan_note"]
    assert {14, 16} <= set(result.refs["request"])  # citable although past the rows shown
