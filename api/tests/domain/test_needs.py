"""The readers under analysis v2's multi-need data (plan §13 lane D, `domain/needs.py`): Reach, triage and the
outcome read a feedback's kind in each request from its needs there, never from the feedback alone.

One small world, read by every test below:
- #1 (ACC-A, enterprise, urgent): a bug need in the bug request 20 and a feature need in the feature request
  10; its own `kind` is its first need's, `bug`;
- #2 (ACC-B): two feature needs in request 10, one not grounded yet (NULL): one evidence row, one account;
- #3 (ACC-C): a bug need the documentation answers (`exists`) left in request 20 by an earlier grouping;
- #4 (ACC-D): a single feature need the documentation answers, in no request.
"""

from datetime import UTC, datetime, timedelta

from app.analysis.requests.evidence import PlacedNeed, derived_evidence
from app.domain.needs import NeedFacts, evidence_kind, feedback_kinds, is_mixed, is_open, open_kinds
from app.prioritization.rules.triage import Report, TriageRules, triage
from app.runtime.outcome import bug_severities

NOW = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)
TRIAGE = TriageRules(blocking_accounts=1, large_accounts=5)
FEATURE, BUG = 10, 20

FEATURE_NEW = NeedFacts("feature", "new")
FEATURE_LIMIT = NeedFacts("feature", "known_limit")
FEATURE_UNGROUNDED = NeedFacts("feature", None)
FEATURE_EXISTS = NeedFacts("feature", "exists")
BUG_DEFECT = NeedFacts("bug", "defect")
BUG_EXISTS = NeedFacts("bug", "exists")
BUG_SHIPPED = NeedFacts("bug", "shipped")

FEEDBACK_KIND = {1: "bug", 2: "feature_request", 3: "bug", 4: "feature_request"}
ACCOUNT = {1: "ACC-A", 2: "ACC-B", 3: "ACC-C", 4: "ACC-D"}
SEGMENT = {1: "enterprise", 2: "smb", 3: "mid", 4: "smb"}
# The needs placed in requests, by (request, feedback): what `need_reader.request_needs` reads.
PLACED = {
    (FEATURE, 1): [FEATURE_NEW],
    (BUG, 1): [BUG_DEFECT],
    (FEATURE, 2): [FEATURE_LIMIT, FEATURE_UNGROUNDED],
    (BUG, 3): [BUG_EXISTS],
}
EVIDENCE = sorted(PLACED)  # the evidence rows: one per (request, feedback)


# ── The rules ───────────────────────────────────────────────────────────────────────────────────────


def test_a_need_is_open_until_the_documentation_answers_it() -> None:
    assert [is_open(r) for r in (None, "known_limit", "defect", "new")] == [True] * 4
    assert [is_open(r) for r in ("exists", "shipped")] == [False, False]
    assert open_kinds([BUG_DEFECT, FEATURE_UNGROUNDED, BUG_EXISTS]) == ("feature", "bug")
    assert open_kinds([FEATURE_EXISTS, BUG_SHIPPED]) == ()


def test_a_feedback_counts_under_its_own_kind_and_each_open_need_s() -> None:
    assert feedback_kinds("bug", [BUG_DEFECT, FEATURE_NEW]) == ("bug", "feature_request")
    assert feedback_kinds("feature_request", [FEATURE_NEW, BUG_EXISTS]) == ("feature_request",)
    assert feedback_kinds("question", []) == ("question",)
    assert feedback_kinds(None, []) == ()
    assert is_mixed([BUG_DEFECT, FEATURE_UNGROUNDED]) and not is_mixed([FEATURE_NEW, BUG_EXISTS])


def test_an_evidence_row_takes_the_kind_of_the_needs_it_places_in_that_request() -> None:
    assert evidence_kind("bug", [FEATURE_NEW]) == "feature_request"  # #1 in the feature request
    assert evidence_kind("bug", [BUG_DEFECT]) == "bug"  # #1 in the bug request
    assert evidence_kind("feature_request", [FEATURE_LIMIT, FEATURE_UNGROUNDED]) == "feature_request"
    assert evidence_kind("bug", [BUG_EXISTS]) == "question"  # answered by the docs: not a request
    assert evidence_kind("feature_request", [BUG_DEFECT, FEATURE_NEW]) == "feature_request"
    assert evidence_kind("ux", []) == "ux"  # evidence written before v2: the feedback's own kind


# ── Reach: one feedback, two requests, counted once in each ─────────────────────────────────────────


def test_two_needs_of_one_feedback_in_one_request_are_one_evidence_row_one_account() -> None:
    placed = [
        PlacedNeed(FEATURE, 2, position=1, quote="la seconde"),
        PlacedNeed(FEATURE, 2, position=0, quote="la première"),
        PlacedNeed(FEATURE, 1, position=1, quote="l'export"),
        PlacedNeed(BUG, 1, position=0, quote="ça plante"),
    ]
    rows = derived_evidence(placed)
    assert [(r.request_id, r.feedback_id, r.quote) for r in rows] == [
        (FEATURE, 1, "l'export"),
        (FEATURE, 2, "la première"),
        (BUG, 1, "ça plante"),
    ]


# ── Triage: the bug need's feedback is a report, the answered one is not ───────────────────────────


def _reports() -> list[Report]:
    return [
        Report(
            feedback_id=f,
            kind=evidence_kind(FEEDBACK_KIND[f], PLACED[(BUG, f)]),  # as `SqlTriageReader` does
            account_id=ACCOUNT[f],
            segment=SEGMENT[f],  # type: ignore[arg-type]
            urgency=3,
            received_at=NOW - timedelta(days=f),
            suspicious=False,
        )
        for r, f in EVIDENCE
        if r == BUG
    ]


def test_triage_counts_bug_needs_only_and_keeps_its_criteria() -> None:
    t = triage(_reports(), TRIAGE, NOW)
    assert t.counted == (1,)  # #3's need is a how-to: no report
    assert (t.blocking, t.large, t.severity) == (True, True, "S1")  # an urgent account, an enterprise one


def test_triage_of_a_mixed_feedback_that_opens_with_a_feature_still_counts_its_bug() -> None:
    report = Report(1, evidence_kind("feature_request", [BUG_DEFECT]), "ACC-A", "smb", 1, NOW, False)
    assert triage([report], TRIAGE, NOW).counted == (1,)


def test_the_outcome_triages_bug_requests_as_the_triage_page_does() -> None:
    rows = [
        (BUG, f, FEEDBACK_KIND[f], ACCOUNT[f], SEGMENT[f], 3, NOW - timedelta(days=f), False)
        for r, f in EVIDENCE
        if r == BUG
    ]
    assert bug_severities(rows, PLACED, TRIAGE, NOW) == {"S1": 1}
    answered = {**PLACED, (BUG, 1): [BUG_SHIPPED]}  # the defect shipped since: nothing left to triage
    assert bug_severities(rows, answered, TRIAGE, NOW) == {"S3": 1}
