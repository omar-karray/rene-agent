"""What prioritize v2 reads of a request (TV.1 V2, review D3), offline: the needs shown to the model, chosen
by code, the evidence the factors count, the fingerprint's need ids, and the store's assembly of its rows."""

from datetime import UTC, datetime

from app.prioritization.evidence.model import RequestNeed
from app.prioritization.evidence.select import (
    MAX_QUOTE_CHARS,
    MAX_QUOTES,
    cited_needs,
    open_need_ids,
    scored_evidence,
    select_needs,
)
from app.prioritization.evidence.store import NeedRow, RequestRow, section_title, sources_of
from tests.prioritization.support.judging import need, request


def shown_ids(source_needs: list[RequestNeed]) -> list[int]:
    return [s.need.evidence.need_id for s in select_needs(request(1, "Rappels par SMS", source_needs))]


def test_one_need_per_account_before_a_second_need_of_any_account() -> None:
    needs = [need(1, 10, "A"), need(2, 11, "A"), need(3, 12, "B"), need(4, 13, "C")]
    assert shown_ids(needs)[:3] == [1, 3, 4]
    assert shown_ids(needs)[3] == 2


def test_segments_then_channels_spread_inside_a_turn() -> None:
    needs = [
        need(1, 10, "A", "smb", "email"),
        need(2, 11, "B", "smb", "email"),
        need(3, 12, "C", "smb", "inapp"),
        need(4, 13, "D", "enterprise", "email"),
    ]
    # A first (lowest id); then the enterprise account (a new segment); then C (a new channel); B last
    assert shown_ids(needs) == [1, 4, 3, 2]


def test_needs_with_verified_quotes_come_first_and_the_order_is_deterministic() -> None:
    needs = [need(1, 10, "A", quotes=()), need(2, 11, "A"), need(3, 12, "B", quotes=())]
    assert shown_ids(needs) == [2, 3, 1]  # A's quoted need first; B (no quote) still before A's second
    assert shown_ids(list(reversed(needs))) == [2, 3, 1]


def test_a_flagged_answered_or_unattributed_need_is_never_shown() -> None:
    needs = [
        need(1, 10, "A", suspicious=True),  # signal #7: never shown (rule 11)
        need(2, 11, "B", resolution="exists"),  # the documentation answers it: not a request
        need(3, 12, "C", kind="bug", resolution="defect"),  # a bug report: triage, not RICE
        need(4, 13, "D"),
    ]
    assert shown_ids(needs) == [4]


def test_at_most_eight_needs_numbered_from_one_quotes_bounded() -> None:
    long_quote = "x" * (MAX_QUOTE_CHARS + 50)
    needs = [need(n, 100 + n, f"A{n:02}", quotes=(long_quote, "b", "c")) for n in range(1, 12)]
    shown = select_needs(request(1, "Rappels par SMS", needs))
    assert [s.index for s in shown] == list(range(1, 9))
    assert len(shown[0].quotes) == MAX_QUOTES and len(shown[0].quotes[0]) == MAX_QUOTE_CHARS


def test_no_need_to_show_means_nothing_to_judge() -> None:
    assert select_needs(request(1, "Rappels par SMS", [need(1, 10, "A", suspicious=True)])) == ()


def test_the_factors_count_flagged_needs_too_and_the_fingerprint_reads_open_needs() -> None:
    source = request(
        1,
        "Rappels par SMS",
        [need(5, 10, "A", suspicious=True), need(2, 11, "B", resolution="shipped"), need(3, 12, "C")],
    )
    # the scoring sets the flagged one aside and says so; the answered one is a `question`, not a request
    assert [e.need_id for e in scored_evidence(source)] == [5, 2, 3]
    assert [e.kind for e in scored_evidence(source)] == ["feature_request", "question", "feature_request"]
    assert open_need_ids(source) == (3, 5)  # flagged or not, sorted; the shipped one answers nothing


def test_citations_map_back_to_needs() -> None:
    shown = select_needs(request(1, "Rappels par SMS", [need(7, 70, "A"), need(9, 90, "B")]))
    assert [n.evidence.need_id for n in cited_needs(shown, [2, 1])] == [9, 7]


# ── The store's assembly ────────────────────────────────────────────────────────────────────────────

AT = datetime(2026, 12, 1, tzinfo=UTC)


def row(need_id: int, request_id: int, feedback_id: int, account: str | None, **fields: object) -> NeedRow:
    values: dict[str, object] = {
        "request_id": request_id,
        "need_id": need_id,
        "feedback_id": feedback_id,
        "kind": "feature",
        "resolution": "new",
        "statement": f"Besoin {need_id}",
        "quotes": ("une citation",),
        "module": None,
        "cited": (),
        "account_id": account,
        "segment": "mid" if account else None,
        "channel": "email",
        "sentiment": -0.3,
        "suspicious": False,
        "internal": False,
        "received_at": AT,
    }
    return NeedRow.model_validate(values | fields)


def test_sources_hold_each_requests_needs_with_their_grounding_and_stories() -> None:
    requests = [
        RequestRow(id=2, kind="feature", title="Filtres", description="", theme_id=None, backlog_ref=None),
        RequestRow(id=1, kind="feature", title="Rappels", description="d", theme_id=4, backlog_ref="CAD-7"),
        RequestRow(id=3, kind="bug", title="Crash", description="", theme_id=None, backlog_ref=None),
    ]
    needs = [
        row(11, 1, 100, "ACC-A", resolution="known_limit", cited=(55, 99)),  # 99: a section since removed
        row(12, 1, 101, None),  # no account: listed, not scored
        row(13, 2, 100, "ACC-A"),  # the same feedback's second need, in another request
        row(14, 1, 102, "ACC-B", resolution="exists"),
    ]
    sources = sources_of(requests, needs, {55: "Planning · Limites connues"}, {1: {8: 3, 9: 5}})

    assert [s.request_id for s in sources] == [1, 2, 3]
    first = sources[0]
    assert [n.evidence.need_id for n in first.needs] == [11, 14]
    assert first.needs[0].cited_sections == ("Planning · Limites connues",)
    assert first.needs[0].evidence.documented and not first.needs[1].evidence.documented  # cited or not
    assert first.needs[0].evidence.kind == "feature_request" and first.needs[1].evidence.kind == "question"
    assert first.unattributed == (101,) and first.story_points == {8: 3, 9: 5}
    assert first.backlog_ref == "CAD-7" and first.theme_id == 4
    assert [n.statement for n in sources[1].needs] == ["Besoin 13"]  # never the other request's need
    assert sources[2].kind == "bug" and sources[2].needs == ()


def test_a_section_reads_as_page_then_heading() -> None:
    assert section_title("Planning", "Planning") == "Planning"
    assert section_title("Planning", "Limites connues") == "Planning · Limites connues"
