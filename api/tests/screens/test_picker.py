"""`GET /assistant/refs`, René's `@` picker: keys, numbers and words read by code, on a fake source.

The order is the contract: the object a key or number names first, then the ids its digits begin, then words
by score, ties by type (request, theme, feedback, story, account) and the type's own order."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.screens.catalog import RequestRow, ThemeRow
from app.screens.feed import AccountRow, FeedFilters, FeedRow
from app.screens.picker import FEEDBACK_HITS, Asked, get_picker_source, read_query
from app.stories.store import StoryRow

NOW = datetime(2026, 12, 4, 8, 0, tzinfo=UTC)


def request_row(id: int, title: str, **fields: Any) -> RequestRow:
    values: dict[str, Any] = {
        "id": id,
        "title": title,
        "description": "Description.",
        "kind": "feature",
        "status": "new",
        "theme_id": None,
        "evidence_count": 2,
        "accounts": 2,
        "backlog_match": None,
        "first_run_id": None,
    }
    return RequestRow.model_validate(values | fields)


def theme_row(id: int, label: str, summary: str = "Résumé.") -> ThemeRow:
    return ThemeRow(id=id, label=label, summary=summary, user_problem="Problème.", first_run_id=1)


def feed_row(id: int, text: str, days_ago: int, key_quote: str | None = None) -> FeedRow:
    return FeedRow(
        id=id,
        channel="email",
        received_at=NOW - timedelta(days=days_ago),
        text=text,
        key_quote=key_quote,
        kind=None,
        urgency=None,
        sentiment=None,
        needs=(),
        suspicious=False,
        internal_author=False,
        analysed=True,
        status="analysed",
        account=None,
    )


def story_row(id: int, title: str, status: str = "draft") -> StoryRow:
    return StoryRow.model_validate(
        {
            "id": id,
            "request_id": 1,
            "thread_id": f"story-{id}",
            "title": title,
            "status": status,
            "points": None,
            "invest_passed": None,
        }
    )


class FakeSource:
    """The screens' readers, faked: Flux's page filters by id and by text, newest first."""

    def __init__(self) -> None:
        self.request_rows = [
            request_row(1, "Export PDF du Gantt", theme_id=12, accounts=5, evidence_count=9),
            request_row(12, "Connexion SSO SAML", theme_id=12, accounts=3),
            request_row(120, "Rappels par SMS", kind="bug", accounts=1),
            request_row(4, "Notifications push", theme_id=2, accounts=4),
        ]
        self.theme_rows = [
            theme_row(2, "Notifications mobiles"),
            theme_row(12, "Planification et Gantt", "Exporter et partager le planning."),
            theme_row(7, "Événements récurrents"),
        ]
        self.feed_rows = [  # newest first, as Flux pages
            feed_row(12, "Le Gantt ne s'exporte pas en PDF, c'est bloquant.", 1, "Le Gantt ne s'exporte pas"),
            feed_row(30, "Merci pour la mise à jour. " * 10, 2),
            feed_row(31, "Les rappels SMS arrivent en double.", 3),
            feed_row(32, "Rien à signaler.", 4),
        ]
        self.story_rows = [story_row(12, "Exporter le Gantt en PDF"), story_row(5, "SSO SAML", "pushed")]
        self.account_rows = [
            AccountRow(id="ACC-12", name="Éditions Pivoine", segment="mid"),
            AccountRow(id="ACC-03", name="Atelier Kaori", segment="smb"),
        ]
        self.feedback_asked: list[tuple[FeedFilters, int]] = []

    async def requests(self) -> list[RequestRow]:
        return self.request_rows

    async def themes(self) -> list[ThemeRow]:
        return self.theme_rows

    async def stories(self) -> list[StoryRow]:
        return self.story_rows

    async def accounts(self) -> list[AccountRow]:
        return self.account_rows

    async def feedback(self, filters: FeedFilters, limit: int) -> list[FeedRow]:
        self.feedback_asked.append((filters, limit))
        rows = [
            f
            for f in self.feed_rows
            if (filters.ids is None or f.id in filters.ids)
            and (filters.q is None or filters.q.lower() in f.text.lower())
        ]
        return rows[:limit]


@pytest.fixture
def source() -> Iterator[FakeSource]:
    fake = FakeSource()
    app.dependency_overrides[get_picker_source] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_picker_source, None)


def refs(**params: Any) -> list[dict[str, Any]]:
    response = TestClient(app).get("/assistant/refs", params=params)
    assert response.status_code == 200, response.text
    rows: list[dict[str, Any]] = response.json()
    return rows


def keys(**params: Any) -> list[str]:
    return [row["ref"] for row in refs(**params)]


# ── Reading the query (pure) ────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("typed", "asked"),
    [
        ("REQ-12", Asked("REQ-12", "request", 12)),
        (" req12 ", Asked("req12", "request", 12)),
        ("acc-05", Asked("acc-05", "account", 5)),
        ("CAD-17", Asked("CAD-17", "backlog", 17)),  # a key the picker does not offer
        ("th", Asked("th", "theme")),
        ("US-", Asked("US-", "story")),
        ("12", Asked("12", None, 12)),
        ("#12", Asked("#12", None, 12)),
        ("export gantt", Asked("export gantt")),
        ("", Asked("")),
    ],
)
def test_the_query_is_read_as_a_key_a_prefix_a_number_or_words(typed: str, asked: Asked) -> None:
    assert read_query(typed) == asked


# ── Keys and numbers ────────────────────────────────────────────────────────────────────────────────


def test_a_bare_number_offers_every_object_of_that_id_by_type_then_the_ids_it_begins(
    source: FakeSource,
) -> None:
    assert keys(q="12") == ["REQ-12", "TH-12", "FB-12", "US-12", "ACC-12", "REQ-120"]
    assert source.feedback_asked == [(FeedFilters(ids=frozenset({12})), 1)]  # one feedback, by its id


def test_a_key_offers_its_object_first_then_the_ids_its_digits_begin(source: FakeSource) -> None:
    assert keys(q="REQ-12") == ["REQ-12", "REQ-120"]
    assert keys(q="req-1") == ["REQ-1", "REQ-12", "REQ-120"]
    assert source.feedback_asked == []  # a request key reads no feedback


def test_a_key_of_a_type_the_picker_does_not_offer_finds_nothing(source: FakeSource) -> None:
    assert keys(q="CAD-17") == []
    assert keys(q="REQ-99") == []


def test_a_prefix_alone_lists_that_type_in_its_own_order(source: FakeSource) -> None:
    assert keys(q="th") == ["TH-12", "TH-2", "TH-7"]  # the most requests first (2, 1, 0)
    assert keys(q="ACC") == ["ACC-03", "ACC-12"]  # by name


# ── Words ───────────────────────────────────────────────────────────────────────────────────────────


def test_words_find_every_type_best_score_first_then_by_type(source: FakeSource) -> None:
    # « gantt » in a title or label counts 2; every hit ties, so the type order decides.
    assert keys(q="gantt") == ["REQ-1", "TH-12", "FB-12", "US-12"]
    assert source.feedback_asked == [(FeedFilters(q="gantt"), FEEDBACK_HITS)]  # Flux's text filter
    # Two words in a request's title beat one in a theme's.
    assert keys(q="export gantt")[0] == "REQ-1"


def test_words_ignore_accents_and_case(source: FakeSource) -> None:
    assert keys(q="EVENEMENTS") == ["TH-7"]
    assert keys(q="pivoine") == ["ACC-12"]


def test_a_query_of_stopwords_only_is_the_empty_query(source: FakeSource) -> None:
    assert keys(q="le") == keys(q="")


# ── Nothing typed ───────────────────────────────────────────────────────────────────────────────────


def test_nothing_typed_offers_the_first_few_of_each_type(source: FakeSource) -> None:
    assert keys() == [
        "REQ-1", "REQ-4", "REQ-12",  # the most accounts first
        "TH-12", "TH-2", "TH-7",  # the most requests first
        "FB-12", "FB-30", "FB-31",  # the newest
        "US-12", "US-5",  # the newest
        "ACC-03",  # by name; the limit (12) cuts the rest
    ]  # fmt: skip
    assert len(keys(limit=20)) == 13


# ── Rows ────────────────────────────────────────────────────────────────────────────────────────────


def test_each_row_carries_its_key_type_label_and_hint(source: FakeSource) -> None:
    by_ref = {row["ref"]: row for row in refs(q="12")}
    assert by_ref["REQ-12"] | {"hint": None} == {
        "ref": "REQ-12",
        "type": "request",
        "label": "Connexion SSO SAML",
        "hint": None,
    }

    def hint(ref: str) -> dict[str, Any]:
        return {k: v for k, v in by_ref[ref]["hint"].items() if v is not None}

    assert hint("REQ-12") == {"kind": "feature", "feedback": 2}
    assert hint("REQ-120") == {"kind": "bug", "feedback": 2}
    assert hint("TH-12") == {"requests": 2}
    assert hint("FB-12") == {"channel": "email"}
    assert hint("US-12") == {"status": "draft"}
    assert hint("ACC-12") == {"segment": "mid"}


def test_a_feedback_is_labelled_by_its_key_quote_else_the_start_of_its_text(source: FakeSource) -> None:
    labels = {row["ref"]: row["label"] for row in refs(types="feedback")}
    assert labels["FB-12"] == "Le Gantt ne s'exporte pas"
    assert labels["FB-30"].startswith("Merci pour la mise à jour.")
    assert labels["FB-30"].endswith("…") and len(labels["FB-30"]) <= 91


# ── Arguments ───────────────────────────────────────────────────────────────────────────────────────


def test_types_restrict_the_rows_and_skip_the_other_readers(source: FakeSource) -> None:
    assert keys(q="12", types="theme,story") == ["TH-12", "US-12"]
    assert source.feedback_asked == []


@pytest.mark.parametrize(
    "params",
    [{"types": "request,backlog"}, {"limit": 0}, {"limit": 21}, {"q": "x" * 81}],
)
def test_bad_arguments_are_refused(source: FakeSource, params: dict[str, Any]) -> None:
    assert TestClient(app).get("/assistant/refs", params=params).status_code == 422


def test_the_limit_cuts_the_list(source: FakeSource) -> None:
    assert keys(q="12", limit=2) == ["REQ-12", "TH-12"]
