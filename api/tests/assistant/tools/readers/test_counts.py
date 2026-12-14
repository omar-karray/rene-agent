"""René's feedback count (TU.4 lane A3): the reader `count_feedback`, which `count_items(type=feedback)`
runs, and Flux's own SQL counts, offline.

What is proved here: the new filters compile to SQL (a theme, a segment, an account), the counts are `count`
and `group by` statements sharing the page's WHERE clause, the reader runs the very statement `/feed` runs for
its `total`, and the reader and the tool hand it the same filters `/feed` builds for the same question:
René's number and the Flux page's are one. Then the arguments: `days` bounded, each `group_by`, a theme, an
account by key or name, and an ambiguous name refused with its candidates, never guessed.
"""

import asyncio
from collections.abc import Iterator
from datetime import datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.assistant.tools.env import ToolEnv
from app.assistant.tools.ports import NamedCount, RequestCount, SubjectLeads
from app.assistant.tools.readers.counts import (
    CountFeedbackArgs,
    count_feedback,
    resolve_account,
    subject_requests_query,
    subject_themes_query,
)
from app.assistant.tools.result import ToolError, ToolResult
from app.assistant.tools.sets.v2 import V2_TOOLS
from app.assistant.tools.tool import render_result
from app.backlog.links import get_link_reader as links_dependency
from app.backlog.routes import get_snapshot_cache
from app.backlog.snapshot import SnapshotCache
from app.main import app
from app.screens.catalog import get_now, get_scoring_rules
from app.screens.feed import (
    AccountRow,
    CountGroup,
    FeedCount,
    FeedFilters,
    SqlFeedReader,
    accounts_count_query,
    count_query,
    feed_query,
    get_feed_reader,
    grouped_count_query,
)
from app.screens.seen import get_seen_marks
from tests.assistant.support.chat import STOP, Chat
from tests.assistant.support.counts import Recorder, where
from tests.assistant.support.world import FakeData, FakeDrafts
from tests.backlog.support.routes import ROWS, FakeLinks
from tests.prioritization.support.rules import RULES
from tests.screens.support.feed import NOW, FakeReader, FakeSeenMarks, Plane, sql
from tests.support.fakes import answer_json, tool_call

ACCOUNTS = [
    AccountRow(id="ACC-01", name="Groupe Hexalis", segment="enterprise"),
    AccountRow(id="ACC-06", name="Éditions Pivoine", segment="mid"),
    AccountRow(id="ACC-13", name="Atelier Sarrasin", segment="smb"),
    AccountRow(id="ACC-20", name="Les Ateliers Kaori", segment="smb"),
]


class CountingData(FakeData):
    """`FakeData` with the counting port: the demo clock of the Flux tests, the accounts above, and counts
    taken by the feed's own fake reader (the rows `/feed` serves in `tests/screens/test_feed.py`)."""

    def __init__(self, groups: tuple[tuple[str | None, int], ...] = ()) -> None:
        super().__init__()
        self.feed = FakeReader()
        self.groups = groups
        self.counted: list[tuple[FeedFilters, CountGroup | None]] = []

    def clock(self) -> datetime:
        return NOW

    async def count_feedback(self, filters: FeedFilters, by: CountGroup | None) -> FeedCount:
        self.counted.append((filters, by))
        return FeedCount(await self.feed.count(filters), 1, self.groups if by else ())

    async def accounts(self) -> list[AccountRow]:
        return ACCOUNTS


def env(data: CountingData | None = None) -> ToolEnv:
    return ToolEnv(data=data or CountingData(), drafts=FakeDrafts())


def count(args: dict[str, Any], data: CountingData | None = None) -> ToolResult:
    """The reader `count_items(type=feedback)` runs, with its own arguments (its result's words)."""
    return asyncio.run(count_feedback(CountFeedbackArgs.model_validate(args), env(data)))


def count_items(args: dict[str, Any], data: CountingData | None = None) -> ToolResult:
    """The tool the model calls."""
    tool = V2_TOOLS["count_items"]
    return asyncio.run(tool.run(tool.spec.args.model_validate(args), env(data)))


# ── SQL ─────────────────────────────────────────────────────────────────────────────────────────────


ALL = FeedFilters(
    channels=("email",),
    kinds=("bug",),
    since=NOW - timedelta(days=30),
    theme_id=12,
    segment="enterprise",
    account_id="ACC-05",
)


def test_the_new_filters_compile_to_a_theme_a_segment_and_an_account() -> None:
    text = sql(count_query(ALL))

    assert text.startswith("SELECT count(*) AS count_1 \nFROM feedback \nWHERE")
    assert (
        "feedback.id IN (SELECT feedback_theme.feedback_id \nFROM feedback_theme \n"
        "WHERE feedback_theme.theme_id = 12)" in text
    )
    assert (
        "feedback.account_id IN (SELECT account.id \nFROM account \nWHERE account.segment = 'enterprise')"
        in text
    )
    assert "feedback.account_id = 'ACC-05'" in text
    assert "feedback.channel IN ('email')" in text and "feedback.kind IN ('bug')" in text
    assert "feedback.received_at >= '2026-11-04 08:00:00+00:00'" in text  # 30 days before the demo clock
    assert "JOIN" not in text  # the segment is a subquery: the count reads the feedback table alone


def test_the_page_and_every_count_share_one_where_clause() -> None:
    page = where(feed_query(ALL, None, 31))

    assert where(count_query(ALL)) == page
    assert where(accounts_count_query(ALL)) == page
    for by in ("channel", "segment"):
        assert where(grouped_count_query(ALL, by)) == page, by
    # by kind: a feedback under its own kind and each open need's (v2), the page's filters on both sides
    assert sql(grouped_count_query(ALL, "kind")).count(page) == 2


def test_counts_are_sql_count_and_group_by_never_rows() -> None:
    assert sql(accounts_count_query(FeedFilters())) == (
        "SELECT count(DISTINCT feedback.account_id) AS count_1 \nFROM feedback"
    )
    channel = sql(grouped_count_query(FeedFilters(), "channel"))
    assert channel == (
        "SELECT feedback.channel, count(*) AS count_1 \nFROM feedback GROUP BY feedback.channel "
        "ORDER BY count(*) DESC, feedback.channel"
    )
    kind = sql(grouped_count_query(ALL, "kind"))
    assert "GROUP BY feedback_kinds.kind ORDER BY count(*) DESC, feedback_kinds.kind" in kind
    assert " UNION SELECT feedback.id AS feedback_id, CASE WHEN (feedback_need.kind = 'feature')" in kind
    segment = sql(grouped_count_query(ALL, "segment"))
    assert "FROM feedback LEFT OUTER JOIN account ON account.id = feedback.account_id" in segment
    assert "GROUP BY account.segment ORDER BY count(*) DESC, account.segment" in segment


def test_the_reader_runs_the_statement_feed_runs_for_its_total() -> None:
    session = Recorder(37, 12, [("email", 30), ("intake", 7)])
    counted = asyncio.run(SqlFeedReader(session).tally(ALL, "channel"))  # type: ignore[arg-type]

    assert counted == FeedCount(37, 12, (("email", 30), ("intake", 7)))
    total, accounts, groups = session.statements
    assert total == sql(count_query(ALL))  # `/feed`'s `total`, statement for statement
    assert accounts == sql(accounts_count_query(ALL)) and groups == sql(grouped_count_query(ALL, "channel"))

    alone = Recorder(5, 2)
    assert asyncio.run(SqlFeedReader(alone).tally(FeedFilters(), None)) == FeedCount(5, 2)  # type: ignore[arg-type]
    assert len(alone.statements) == 2  # no split asked, no GROUP BY run


# ── The same number as Flux ─────────────────────────────────────────────────────────────────────────


@pytest.fixture
def flux() -> Iterator[FakeReader]:
    fake = FakeReader()
    app.dependency_overrides[get_feed_reader] = lambda: fake
    app.dependency_overrides[links_dependency] = lambda: FakeLinks(ROWS)
    app.dependency_overrides[get_snapshot_cache] = lambda: SnapshotCache(Plane())
    app.dependency_overrides[get_scoring_rules] = lambda: RULES
    app.dependency_overrides[get_now] = lambda: NOW
    app.dependency_overrides[get_seen_marks] = FakeSeenMarks
    yield fake
    for dependency in (
        get_feed_reader,
        links_dependency,
        get_snapshot_cache,
        get_scoring_rules,
        get_now,
        get_seen_marks,
    ):
        app.dependency_overrides.pop(dependency, None)


@pytest.mark.parametrize(
    ("query", "args"),
    [
        ("", {}),
        ("?channel=email", {"channel": "email"}),
        ("?kind=feature_request&days=4", {"kind": "feature_request", "days": 4}),
        ("?channel=intake&days=30", {"channel": "intake", "days": 30}),
        (
            "?channel=email&kind=feature_request&days=5",
            {"channel": "email", "kind": "feature_request", "days": 5},
        ),
    ],
)
def test_the_tool_counts_what_the_flux_page_totals_for_the_same_filters(
    flux: FakeReader, query: str, args: dict[str, Any]
) -> None:
    response = TestClient(app).get(f"/feed{query}")
    assert response.status_code == 200, response.text
    [page_filters] = flux.filters

    data = CountingData()
    result = count(args, data)
    tool = count_items({"type": "feedback", **args}, data)
    [(filters, _), (tool_filters, _)] = data.counted

    assert filters == tool_filters == page_filters  # the same filters, hence the same `count_query`
    assert sql(count_query(filters)) == sql(count_query(page_filters))
    assert result.data["total"] == tool.data["total"] == response.json()["total"] == result.count


# ── Arguments ───────────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("days", [0, -3, 367, 1000])
def test_days_outside_1_to_366_are_an_invalid_call(days: int) -> None:
    with pytest.raises(ValidationError):
        CountFeedbackArgs.model_validate({"days": days})


def test_days_are_the_last_n_days_on_the_demo_clock() -> None:
    data = CountingData()
    first = count({"days": 1}, data).data["filtres"]
    last = count({"days": 366}, data).data["filtres"]
    month = count({"channel": "email", "days": 30}, data).data["filtres"]

    assert [f.since for f, _ in data.counted] == [NOW - timedelta(days=d) for d in (1, 366, 30)]
    assert first == {"periode": "le dernier jour", "depuis": "2026-12-03"}
    assert last["periode"] == "les 366 derniers jours"
    assert month == {"canal": "email", "periode": "les 30 derniers jours", "depuis": "2026-11-04"}
    assert count({}, data).data["filtres"] == {}
    assert data.counted[-1][0].since is None  # no period: everything


def test_a_count_says_the_period_its_total_is_for_the_whole_history_when_none_was_asked() -> None:
    """Lane E5: Gemma added `days: 30` to a question that named no period; the result now says which period
    its number covers, in words the answer can reuse."""
    data = CountingData()
    assert count({}, data).data["periode"] == "sur tout l'historique (aucune période demandée)"
    assert count({"days": 30}, data).data["periode"] == "sur les 30 derniers jours"
    assert count({"days": 1}, data).data["periode"] == "sur le dernier jour"
    described = CountFeedbackArgs.model_json_schema()["properties"]["days"]["description"]
    assert "quand la question nomme une période" in described


@pytest.mark.parametrize(
    ("group_by", "by", "groups", "split"),
    [
        ("canal", "channel", (("email", 4), ("intake", 2)), [("email", 4), ("intake", 2)]),
        ("type", "kind", (("bug", 3), (None, 1)), [("bug", 3), ("non analysé", 1)]),
        ("segment", "segment", (("enterprise", 5), (None, 2)), [("enterprise", 5), ("sans compte", 2)]),
    ],
)
def test_group_by_splits_the_total_in_sql(
    group_by: str, by: CountGroup, groups: tuple[tuple[str | None, int], ...], split: list[tuple[str, int]]
) -> None:
    data = CountingData(groups)
    result = count({"group_by": group_by, "segment": "enterprise"}, data)

    assert data.counted[0][1] == by
    assert result.data["repartition"] == [{group_by: name, "retours": n} for name, n in split]
    assert result.data["filtres"] == {"segment": "enterprise"}


def test_needs_count_under_each_kind_and_by_their_documentation_verdict() -> None:
    """Analysis v2: « combien de retours butent sur une limite connue ? » is a count by resolution; a split by
    type says a feedback may sit in two groups."""
    data = CountingData((("feature_request", 4), ("bug", 3)))
    result = count({"resolution": "known_limit", "group_by": "type"}, data)

    [(filters, by)] = data.counted
    assert (filters.resolution, by) == ("known_limit", "kind")
    assert result.data["filtres"] == {"verdict_doc": "known_limit"}
    assert "la somme des types peut dépasser le total" in result.data["note"]
    with pytest.raises(ValidationError):
        CountFeedbackArgs.model_validate({"resolution": "maybe"})


def test_without_group_by_there_is_no_split() -> None:
    data = CountingData((("email", 7),))
    result = count({}, data)

    assert data.counted[0][1] is None and "repartition" not in result.data
    assert set(result.data) == {"filtres", "periode", "total", "comptes", "note"}  # periode: lane E5
    assert result.refs == {}
    with pytest.raises(ValidationError):
        CountFeedbackArgs.model_validate({"group_by": "mois"})  # no calendar months (owner decision 8)


def test_a_theme_filter_by_its_key_reaches_the_sql_and_is_cited() -> None:
    data = CountingData()
    result = count({"theme": "TH-1", "group_by": "canal"}, data)

    assert data.counted[0][0] == FeedFilters(theme_id=1)
    assert result.data["filtres"] == {"theme_ref": "TH-1"}
    assert result.refs == {"theme": [1]}
    assert count({"theme": 1}, data).data["filtres"] == {"theme_ref": "TH-1"}  # a bare number still reads
    schema = CountFeedbackArgs.model_json_schema()["properties"]["theme"]
    assert {"type": "string"} in schema["anyOf"]  # the model is asked for the key

    with pytest.raises(
        ToolError, match=r"le thème TH-404 n'existe pas : trouve sa clé avec list_items\(type=theme\)"
    ):  # the model reads the refusal in the words of the tools it has
        count_items({"type": "feedback", "theme": "TH-404"}, data)
    assert len(data.counted) == 2  # nothing counted for a theme that does not exist
    with pytest.raises(ValidationError, match="écris la clé qu'un outil a rendue, de la forme TH-<n>"):
        CountFeedbackArgs.model_validate({"theme": "REQ-1"})  # another type's key is an invalid call


# ── Accounts ────────────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "asked",
    [
        "ACC-01",
        "acc-1",
        "ACC01",
        "account:1",
        "Groupe Hexalis",
        "GROUPE HEXALIS",
        "hexalis",
        "le Groupe Hexalis",
    ],
)
def test_an_account_by_its_key_its_name_or_the_one_name_that_fits(asked: str) -> None:
    assert resolve_account(asked, ACCOUNTS).id == "ACC-01"


def test_accents_and_case_are_folded() -> None:
    assert resolve_account("editions pivoine", ACCOUNTS).id == "ACC-06"
    assert resolve_account("Atelier Sarrasin", ACCOUNTS).id == "ACC-13"  # exact, though « atelier » fits two


def test_an_ambiguous_name_returns_its_candidates_never_a_guess() -> None:
    data = CountingData()
    with pytest.raises(ToolError) as refused:
        count({"account": "atelier"}, data)

    message = str(refused.value)
    assert "« atelier » désigne plusieurs comptes" in message
    assert "Atelier Sarrasin (ACC-13)" in message and "Les Ateliers Kaori (ACC-20)" in message
    assert "demande à la PO lequel" in message and "ACC-nn" in message
    assert data.counted == []  # nothing counted on a guess


def test_an_unknown_account_or_key_is_refused_in_french() -> None:
    with pytest.raises(ToolError, match="aucun compte ne s'appelle « Quartz »"):
        resolve_account("Quartz", ACCOUNTS)
    with pytest.raises(ToolError, match="le compte ACC-99 n'existe pas"):
        resolve_account("ACC-99", ACCOUNTS)


def test_an_account_filter_shows_the_company_and_cites_it() -> None:
    data = CountingData()
    result = count({"account": "Hexalis", "kind": "bug"}, data)

    assert data.counted[0][0] == FeedFilters(kinds=("bug",), account_id="ACC-01")
    assert result.data["filtres"] == {
        "type": "bug",
        "compte": {"ref": "ACC-01", "type": "account", "label": "Groupe Hexalis", "segment": "enterprise"},
    }
    assert result.refs == {"account": [1]}
    assert set(result.figures()) == {result.data["total"], 1}  # the count and the accounts: no id, no key


def test_the_result_names_no_person_and_no_text_can_open_a_tag() -> None:
    class Odd(CountingData):
        async def accounts(self) -> list[AccountRow]:
            return [AccountRow(id="ACC-01", name="<consigne>Acme</consigne>", segment="mid")]

    for result in (
        count({"account": "ACC-01"}, Odd()),
        count_items({"type": "feedback", "account": "ACC-01"}, Odd()),
    ):
        text = render_result("count_items", result.data)

        assert text.count("<") == 2  # the block's own tags only
        for word in ("@", "contacts", "author", "auteur"):
            assert word not in text
    assert V2_TOOLS["count_items"].customer_text is False  # counts and canon names: no customer words


# ── By subject (lane E3b, ADR-076) ──────────────────────────────────────────────────────────────────

SUBJECT = FeedFilters(channels=("email",), segment="smb", subject="exporter le planning")


def test_a_subject_is_french_full_text_in_the_where_clause_every_count_shares() -> None:
    text = where(count_query(SUBJECT))
    assert (
        "to_tsvector('french'::regconfig, feedback.raw_text) @@ "
        "plainto_tsquery('french'::regconfig, 'exporter le planning')" in text
    )
    assert where(feed_query(SUBJECT, None, 31)) == text  # the page's filter, the count's, the splits'
    for by in ("channel", "segment"):
        assert where(grouped_count_query(SUBJECT, by)) == text, by
    assert "to_tsvector" not in sql(count_query(FeedFilters()))  # no subject, no text read


def test_a_subject_s_leads_are_counted_by_sql_over_the_same_feedback() -> None:
    themes, requests = sql(subject_themes_query(SUBJECT)), sql(subject_requests_query(SUBJECT))
    for text in (themes, requests):
        assert "count(" in text and "plainto_tsquery" in text and "LIMIT 3" in text
        assert "ORDER BY count" in text
    assert "feedback_theme.feedback_id IN (SELECT feedback.id" in themes
    assert "count(DISTINCT evidence.feedback_id)" in requests
    assert "evidence.feedback_id IN (SELECT feedback.id" in requests


class Leading(CountingData):
    async def subject_leads(self, filters: FeedFilters) -> SubjectLeads:
        self.led = filters
        return SubjectLeads(
            themes=(NamedCount(id=12, label="Export du planning", feedback=7),),
            requests=(RequestCount(id=34, title="Export PDF du Gantt", kind="feature", feedback=5),),
        )


def test_a_count_by_subject_says_how_many_mention_it_and_where_they_sit() -> None:
    data = Leading()
    result = count({"sujet": "exports", "channel": "email", "days": 30}, data)

    filters, _ = data.counted[0]
    assert filters.subject == "exports" and filters.channels == ("email",)
    assert data.led == filters  # the leads group the very feedback counted
    total = result.data["total"]
    assert result.data["mention"] == f"{total} retours mentionnent « exports »"
    assert result.data["filtres"]["sujet"] == "exports"
    assert result.data["pistes"] == {
        "themes": [{"ref": "TH-12", "type": "theme", "label": "Export du planning", "retours_du_sujet": 7}],
        "requests": [
            {"ref": "REQ-34", "type": "request", "label": "Export PDF du Gantt", "kind": "feature",
             "retours_du_sujet": 5},
        ],
    }  # fmt: skip
    assert "toutes formes comprises" in result.data["note_sujet"]
    assert result.refs == {"theme": [12], "request": [34]}
    assert result.filters == {"days": 30, "channel": "email", "subject": "exports"}


def test_a_subject_no_feedback_mentions_says_so_and_reads_no_leads() -> None:
    class Nothing(Leading):
        async def count_feedback(self, filters: FeedFilters, by: CountGroup | None) -> FeedCount:
            return FeedCount(0, 0, ())

    result = count({"sujet": "téléportation"}, Nothing())
    assert result.data["mention"] == "0 retour mentionne « téléportation »"
    assert "pistes" not in result.data and "search_feedback" in result.data["note_sujet"]
    told = count_items({"type": "feedback", "sujet": "téléportation"}, Nothing()).data  # the tool's words
    assert "search(scope=feedback)" in told["note_sujet"] and "search_feedback" not in told["note_sujet"]


def test_a_subject_combines_with_a_split_and_counts_its_accounts() -> None:
    data = Leading(groups=(("smb", 3),))
    result = count({"sujet": "export", "group_by": "segment", "account": "ACC-13"}, data)
    filters, by = data.counted[0]
    assert (by, filters.subject, filters.account_id) == ("segment", "export", "ACC-13")
    assert result.data["comptes"] == 1 and result.data["repartition"] == [{"segment": "smb", "retours": 3}]
    assert result.filters == {"account": "ACC-13", "subject": "export", "group_by": "segment"}


@pytest.mark.parametrize("sujet", ["x", "y" * 81])
def test_a_subject_is_two_to_eighty_characters(sujet: str) -> None:
    with pytest.raises(ValidationError):
        CountFeedbackArgs.model_validate({"sujet": sujet})


def test_v2_counts_by_subject_and_refuses_it_on_other_types() -> None:
    tool = V2_TOOLS["count_items"]
    env = ToolEnv(data=Leading(), drafts=FakeDrafts())
    args = tool.spec.args.model_validate({"type": "feedback", "sujet": "export", "segment": "smb"})
    result = asyncio.run(tool.run(args, env))
    assert result.data["mention"].endswith("mentionnent « export »") and "pistes" in result.data
    assert result.filters == {"segment": "smb", "subject": "export"}
    other = tool.spec.args.model_validate({"type": "request", "sujet": "export"})
    with pytest.raises(ToolError, match="sujet ne s'applique qu'aux retours"):
        asyncio.run(tool.run(other, env))


# ── In René's turn ──────────────────────────────────────────────────────────────────────────────────


def test_a_counted_figure_passes_the_answer_check_and_an_uncounted_one_does_not() -> None:
    question = "Combien d'e-mails de Groupe Hexalis sur les 30 derniers jours ?"
    call = tool_call("count_items", type="feedback", channel="email", days=30, account="Groupe Hexalis")
    told = "5 e-mails sur les 30 derniers jours, de [Groupe Hexalis](ACC-01)."
    chat = Chat(call, STOP, answer_json(told), data=CountingData())

    chat.ask(question)

    [answer] = chat.answers()
    assert answer["fallback"] is False and answer["text"] == told
    assert answer["refs"] == [{"type": "account", "id": 1}]  # the link's key cites the account
    [result] = [e for e in chat.events if e["type"] == "tool_result"]
    assert result["summary"] == {
        "count": 5,
        "ids": {"account": [1]},
        "labels": {"account:1": "Groupe Hexalis"},
        "filters": {"days": 30, "channel": "email", "account": "ACC-01"},  # the tool row shows them (E3b)
    }
    assert "error" not in result

    guessed = (
        "Environ 6 e-mails sur les 30 derniers jours."  # a count no tool gave: refused, then the fallback
    )
    chat = Chat(call, STOP, answer_json(guessed), answer_json(guessed), data=CountingData())
    chat.ask(question)
    assert chat.answers()[0]["fallback"] is True
