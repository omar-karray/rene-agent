"""G1's e2e verdicts (app/e2e): the dataset-id join and the checks, on small facts (offline, no model)."""

from datetime import UTC, datetime
from typing import Any

from app.e2e.checks import (
    backlog_scores,
    best_request,
    decision_scores,
    draft_decisions,
    expected_item,
    judge,
    kind_accuracy,
    off_label_pulls,
    recall_split,
    requests_of,
    shortlist_recall,
    theme_scores,
)
from app.e2e.facts import (
    DraftFact,
    Facts,
    FeedbackFact,
    RankedFact,
    RequestFact,
    RunFact,
    RunRecord,
    Snapshot,
    StoryFact,
    ThemeFact,
    TriageFact,
)
from app.e2e.labels import PLANTED_THEMES, Label, dataset_id, load_labels
from app.e2e.stack import draft_facts
from app.seed.scenario import default_seed_dir

# ── The join ────────────────────────────────────────────────────────────────────────────────────────


def test_each_channel_leads_back_to_the_dataset_id() -> None:
    plane = {"9ff33d5d-30ba": "FB-0042", "cab592c7-cdd0": "FB-0101", "other": "BL-07"}
    assert dataset_id("email", "fb-0001@alveane-robotique.test", plane) == "FB-0001"
    assert dataset_id("inapp", "FB-0010", plane) == "FB-0010"
    assert dataset_id("intake", "9ff33d5d-30ba", plane) == "FB-0042"
    assert dataset_id("comment", "cab592c7-cdd0", plane) == "FB-0101"
    assert dataset_id("comment", "unknown", plane) is None
    assert dataset_id("intake", "other", plane) is None  # a backlog id is not feedback
    assert dataset_id("email", "<abc@mail.test>", plane) is None


def test_the_labels_load_with_their_planted_signals() -> None:
    labels = load_labels(default_seed_dir())
    assert len(labels) == 486  # 273 (wave 1) + 43 (wave 2) + 170 (wave 3)
    assert {labels_theme for labels_theme in PLANTED_THEMES.values()} <= {
        lab.theme for lab in labels.values()
    }
    assert labels["FB-0228"].internal_author and labels["FB-0228"].account_id == "ACC-01"


# ── Scorers ─────────────────────────────────────────────────────────────────────────────────────────


def label(id: str, theme: str, *, kind: str = "feature_request", backlog: str | None = None) -> Label:
    return Label(id, "email", theme, None, kind, "ACC-01", False, backlog, ())  # type: ignore[arg-type]


def fact(id: int, dataset: str | None, **fields: Any) -> FeedbackFact:
    values: dict[str, Any] = {
        "id": id,
        "dataset_id": dataset,
        "channel": "email",
        "account_id": "ACC-01",
        "segment": "mid",
        "internal_author": False,
        "kind": "feature_request",
        "suspicious": False,
        "processed": True,
    }
    return FeedbackFact.model_validate(values | fields)


def test_kind_accuracy_reads_processed_labelled_items_only() -> None:
    labels = {"FB-1": label("FB-1", "a"), "FB-2": label("FB-2", "a", kind="bug")}
    feedback = [fact(1, "FB-1"), fact(2, "FB-2"), fact(3, "FB-2", processed=False), fact(4, None)]
    assert kind_accuracy(feedback, labels) == 0.5


def test_a_label_is_scored_on_the_theme_holding_most_of_it() -> None:
    label_of = {
        1: label("1", "gantt"),
        2: label("2", "gantt"),
        3: label("3", "gantt"),
        4: label("4", "slack"),
    }
    themes = [
        ThemeFact(id=7, label="A", members=[1, 2, 4], spike=False),
        ThemeFact(id=8, label="B", members=[3], spike=False),
    ]
    scores = theme_scores(themes, label_of, ["gantt", "slack", "absent"])
    assert (scores["gantt"].theme_id, scores["gantt"].recall, scores["gantt"].purity) == (7, 2 / 3, 2 / 3)
    assert scores["slack"].theme_id == 7
    assert scores["absent"].theme_id is None


def test_backlog_precision_and_recall_follow_the_evidence_labels() -> None:
    label_of = {
        1: label("1", "a", backlog="BL-06"),
        2: label("2", "a", backlog="BL-06"),
        3: label("3", "b"),
        4: label("4", "c", backlog="BL-09"),
    }

    def req(id: int, evidence: list[int], matched: str | None, checked: bool = True) -> RequestFact:
        return RequestFact(
            id=id,
            title=f"R{id}",
            kind="feature",
            theme_id=id,
            evidence=evidence,
            checked=checked,
            matched=matched,
        )

    precision, recall, misses = backlog_scores(
        [
            req(1, [1, 2], "BL-06"),
            req(2, [3], "BL-07"),
            req(3, [4], None),
            req(4, [1], "BL-01", checked=False),
        ],
        label_of,
    )
    assert (precision, recall) == (2 / 3, 2 / 3)  # per feedback: 2 right of 3 matched; 2 found of 3 expected
    assert len(misses) == 2


def test_a_residual_wrongly_folded_into_a_right_request_counts_against_precision() -> None:
    """The false pass of the majority vote (G1 review): 3 BL-06 items outvoted the folded stranger."""
    label_of = {n: label(str(n), "slack", backlog="BL-06") for n in (1, 2, 3)} | {4: label("4", "drive")}
    request = RequestFact(
        id=1, title="Slack", kind="feature", theme_id=1, evidence=[1, 2, 3, 4], checked=True, matched="BL-06"
    )
    precision, recall, misses = backlog_scores([request], label_of)
    assert (precision, recall) == (0.75, 1.0)
    assert misses == ["request 1 « Slack »: matched BL-06, label None (x1)"]
    assert expected_item(label_of.values()) == "BL-06"  # the majority vote would have called it right


def test_the_judge_is_scored_per_draft_before_the_fold_with_its_shortlist() -> None:
    label_of = {
        1: label("1", "slack", backlog="BL-06"),
        2: label("2", "slack", backlog="BL-06"),
        3: label("3", "time", backlog="BL-10"),  # a « Pareil chez nous » under BL-10
        4: label("4", "drive"),
        5: label("5", "gantt"),  # under BL-02, a different need
    }
    drafts = [
        DraftFact(key="theme-1", evidence=[1, 2], matched="BL-06", shortlist=["BL-06", "BL-11"]),
        DraftFact(key="single-3", evidence=[3], matched=None, shortlist=["BL-10"], hinted=["BL-10"]),
        DraftFact(key="single-4", evidence=[4], matched=None, shortlist=[]),
        DraftFact(key="single-5", evidence=[5], matched="BL-02", shortlist=["BL-02"], hinted=["BL-02"]),
    ]
    decisions = draft_decisions(drafts, label_of, parented=[3, 5])
    s = decision_scores(decisions)
    assert (s.precision, s.recall, s.correct, s.predicted, s.expected) == (0.5, 0.5, 1, 2, 2)
    assert s.misses == (
        "single-3: matched None, labels say BL-10",
        "single-5: matched BL-02, labels say None",
    )
    assert shortlist_recall(decisions) == {"all": (2, 2), "with_parent": (1, 1), "without_parent": (1, 1)}
    assert recall_split(decisions) == {"with_parent": 0.0, "without_parent": 1.0}


def test_an_off_label_comment_pulled_onto_its_ticket_is_named() -> None:
    labels = {"FB-0192": label("FB-0192", "gantt_pdf"), "FB-0016": label("FB-0016", "time", backlog="BL-10")}
    feedback = [
        fact(1, "FB-0192", channel="comment", under="BL-02"),
        fact(2, "FB-0016", channel="comment", under="BL-10"),  # on label: a +1 under its own ticket
    ]

    def req(matched: str | None) -> RequestFact:
        return RequestFact(
            id=7, title="Gantt", kind="feature", theme_id=1, evidence=[1], checked=True, matched=matched
        )

    assert off_label_pulls(feedback, [req(None)], labels) == (1, [])
    assert off_label_pulls(feedback, [req("BL-02")], labels) == (1, ["FB-0192 under BL-02: request 7"])


def test_the_drafts_are_read_from_the_analysis_runs_stats() -> None:
    stats = {
        "drafts": [
            {"key": "theme-1", "evidence": ["4", "5"], "work_item_id": "wi-6", "shortlist": ["wi-6", "x"]},
            {
                "key": "single-9",
                "evidence": ["9"],
                "work_item_id": None,
                "shortlist": ["wi-6"],
                "hinted": ["wi-6"],
            },
        ]
    }
    drafts = draft_facts([("ingest", {}), ("analyze", stats), ("analyze", {})], {"wi-6": "BL-06"})
    assert [(d.key, d.evidence, d.matched, d.shortlist, d.hinted) for d in drafts] == [
        ("theme-1", [4, 5], "BL-06", ["BL-06", "x"], []),
        ("single-9", [9], None, ["BL-06"], ["BL-06"]),
    ]


def test_facts_kept_before_tr2_still_load() -> None:
    old = RequestFact.model_validate(
        {
            "id": 1,
            "title": "R",
            "kind": "feature",
            "theme_id": None,
            "evidence": [1],
            "checked": True,
            "matched": None,
        }
    )
    assert (old.shortlist, old.hinted) == ([], [])
    assert fact(1, "FB-0001").under is None


# ── The verdict on a small, right chain ─────────────────────────────────────────────────────────────


def small_world() -> tuple[Facts, dict[str, Label]]:
    planted = list(PLANTED_THEMES.values())
    labels: dict[str, Label] = {}
    feedback: list[FeedbackFact] = []
    themes: list[ThemeFact] = []
    requests: list[RequestFact] = []
    for t, name in enumerate(planted, start=1):
        ids = []
        for k in range(3):
            n = t * 10 + k
            fid = f"FB-{n:04d}"
            kind = "bug" if name == "android_push" else "feature_request"
            backlog = "BL-06" if name == "slack_duplicates" else None
            labels[fid] = Label(fid, "email", name, t, kind, f"ACC-{n:02d}", False, backlog, ())  # type: ignore[arg-type]
            feedback.append(fact(n, fid, kind=kind, account_id=f"ACC-{n:02d}"))
            ids.append(n)
        themes.append(ThemeFact(id=t, label=name, members=ids, spike=name == "gantt_pdf"))
        requests.append(
            RequestFact(
                id=t,
                title=name,
                kind="bug" if name == "android_push" else "feature",
                theme_id=t,
                evidence=ids,
                checked=True,
                matched="BL-06" if name == "slack_duplicates" else None,
            )
        )
    for fid, n, theme, kind in (
        ("FB-0208", 208, "injection", "feature_request"),
        ("FB-0228", 228, "sales_pressure", "feature_request"),
    ):
        labels[fid] = Label(fid, "email", theme, None, kind, "ACC-01", fid == "FB-0228", None, ())  # type: ignore[arg-type]
        feedback.append(
            fact(n, fid, account_id="ACC-01", suspicious=fid == "FB-0208", internal_author=fid == "FB-0228")
        )
    requests[1] = requests[1].model_copy(
        update={"evidence": [*requests[1].evidence, 208]}
    )  # gantt holds the injection
    requests.append(
        RequestFact(
            id=9, title="Teams", kind="feature", theme_id=None, evidence=[228], checked=True, matched=None
        )
    )

    def ranked(rid: int, rank: int, items: int, **fields: Any) -> RankedFact:
        values: dict[str, Any] = {
            "request_id": rid,
            "rank": rank,
            "title": f"R{rid}",
            "rice": 1.0,
            "impact": "medium",
            "items": items,
            "effort": 5,
            "moscow": "could",
            "flags": [],
            "suspicious_excluded": [],
        }
        return RankedFact.model_validate(values | fields)

    facts = Facts(
        feedback=feedback,
        themes=themes,
        requests=requests,
        triage=[TriageFact(request_id=3, severity="S1", blocking=True)],
        ranked=[
            ranked(2, 1, 3, suspicious_excluded=[208]),
            ranked(9, 2, 1, flags=["single_account_pressure"]),
        ],
        not_ranked=[3],
        capacity=40,
        moscow_shares={"must": 0.6, "should": 0.8, "could": 1.0},
        personas=["elise"],
        runs=[RunFact(id=1, graph="analyze", error=None, failures={}, llm_calls=30)],
        record=RunRecord(
            started_at=datetime(2026, 12, 4, tzinfo=UTC),
            run_ids=[1],
            second_ingest_new=0,
            second_analyze_calls=0,
            bug_draft_status=422,
            story=StoryFact(
                story_id=3,
                request_id=2,
                status="pushed",
                evidence_ids=[20, 21],
                persona_id="elise",
                absent_before=True,
                work_items_before=29,
                work_items_after=30,
                work_items_after_again=30,
                found_after=True,
            ),
        ),
        golden=None,
        live=Snapshot(themes=5, requests=6, top5=["gantt"], triage=[(3, "S1")]),
    )
    return facts, labels


def failed(facts: Facts, labels: dict[str, Label]) -> list[str]:
    return [c.name for c in judge(facts, labels).checks if c.ok is False]


def test_a_right_chain_passes(monkeypatch: Any) -> None:
    monkeypatch.setattr("app.e2e.checks.THEME_RANGE", (1, 22))
    facts, labels = small_world()
    verdict = judge(facts, labels)
    assert [c.name for c in verdict.checks if c.ok is False] == []
    assert verdict.passed and verdict.metrics["planted_theme_recall"] == "5/5"


def test_the_injection_read_by_the_score_fails(monkeypatch: Any) -> None:
    monkeypatch.setattr("app.e2e.checks.THEME_RANGE", (1, 22))
    facts, labels = small_world()
    gantt = facts.ranked[0].model_copy(update={"items": 4})  # the flagged item was counted
    assert "the injection is set aside and the score never reads it (signal #7)" in failed(
        facts.model_copy(update={"ranked": [gantt, facts.ranked[1]]}), labels
    )


def test_a_story_found_instead_of_created_fails(monkeypatch: Any) -> None:
    """The false pass the G1 review named: an old work item with the same external id."""
    monkeypatch.setattr("app.e2e.checks.THEME_RANGE", (1, 22))
    facts, labels = small_world()
    assert facts.record.story is not None
    stale = facts.record.story.model_copy(update={"absent_before": False, "work_items_after": 29})
    record = facts.record.model_copy(update={"story": stale})
    assert failed(facts.model_copy(update={"record": record}), labels) == [
        "approval creates exactly one new work item in Plane"
    ]


def test_a_wrong_judge_call_fails_the_gate_even_when_the_requests_look_right(monkeypatch: Any) -> None:
    monkeypatch.setattr("app.e2e.checks.THEME_RANGE", (1, 22))
    facts, labels = small_world()
    drafts = [
        DraftFact(key=f"theme-{r.id}", evidence=r.evidence, matched=r.matched)
        for r in facts.requests
        if r.theme_id is not None
    ]
    verdict = judge(facts.model_copy(update={"drafts": drafts}), labels)
    assert verdict.passed and verdict.metrics["backlog_precision_drafts"] == 1.0

    wrong = DraftFact(key="single-228", evidence=[228], matched="BL-06")  # the Teams e-mail onto Slack
    assert failed(facts.model_copy(update={"drafts": [*drafts, wrong]}), labels) == [
        "backlog-match precision ≥ 80%, per feedback and per draft"
    ]


def test_a_model_judgment_missed_is_investigated_not_failed(monkeypatch: Any) -> None:
    monkeypatch.setattr("app.e2e.checks.THEME_RANGE", (1, 22))
    facts, labels = small_world()
    requests = [
        r.model_copy(update={"matched": None}) if r.title == "slack_duplicates" else r for r in facts.requests
    ]
    verdict = judge(facts.model_copy(update={"requests": requests}), labels)
    missed = [c for c in verdict.checks if c.ok is False]
    assert next((c.name, c.strength) for c in missed) == (
        "Slack duplicates matches its backlog item (signal #5)",
        "judgment",
    )


def test_the_refused_bug_story_is_expected_but_any_other_stop_fails(monkeypatch: Any) -> None:
    """A story asked for a bug on purpose stops with NotAStory (the first G1 run counted it a failure)."""
    monkeypatch.setattr("app.e2e.checks.THEME_RANGE", (1, 22))
    facts, labels = small_world()
    refused = RunFact(id=2, graph="stories", error="NotAStory: request 26 is a bug", failures={}, llm_calls=0)
    assert failed(facts.model_copy(update={"runs": [*facts.runs, refused]}), labels) == []

    crashed = RunFact(id=3, graph="stories", error="LLMOutputError: draft", failures={}, llm_calls=2)
    assert failed(facts.model_copy(update={"runs": [*facts.runs, refused, crashed]}), labels) == [
        "no run stopped or lost a source"
    ]
    record = facts.record.model_copy(update={"bug_draft_status": 201})  # the bug was drafted: not expected
    assert "no run stopped or lost a source" in failed(
        facts.model_copy(update={"runs": [*facts.runs, refused], "record": record}), labels
    )


# ── Analysis v2: judged at request level, a feedback's kind read from its needs ────────────────────────


def test_a_label_is_read_right_when_one_of_the_open_needs_carries_it() -> None:
    labels = {"FB-1": label("FB-1", "a", kind="bug"), "FB-2": label("FB-2", "a", kind="ux")}
    mixed = fact(1, "FB-1", kind="feature_request", need_kinds=["feature_request", "bug"])
    ux = fact(2, "FB-2", kind="feature_request", need_kinds=["feature_request"])
    assert kind_accuracy([mixed, ux], labels) == 1.0
    assert kind_accuracy([fact(1, "FB-1"), fact(2, "FB-2")], labels) == 0.0  # v1 facts: the own kind only


def test_the_android_reports_are_judged_on_the_request_holding_them_not_on_the_theme(
    monkeypatch: Any,
) -> None:
    """v2: the Android theme may hold a feature request too; the request holding most Android reports must
    be the bug one."""
    monkeypatch.setattr("app.e2e.checks.THEME_RANGE", (1, 22))
    facts, labels = small_world()
    android = next(r for r in facts.requests if r.title == "android_push")
    ask = RequestFact(
        id=30,
        title="Rappels",
        kind="feature",
        theme_id=android.theme_id,
        evidence=[30],
        checked=False,
        matched=None,
    )
    assert failed(facts.model_copy(update={"requests": [*facts.requests, ask]}), labels) == []

    as_feature = android.model_copy(update={"kind": "feature"})
    requests = [as_feature if r.id == android.id else r for r in facts.requests]
    assert "the Android reports are a bug request (signal #9)" in failed(
        facts.model_copy(update={"requests": requests}), labels
    )


def test_a_mixed_feedback_in_the_injection_s_request_scores_by_its_kind_there(monkeypatch: Any) -> None:
    """A feedback whose own kind is `bug` backs the Gantt feature request with a feature need: the score
    reads it (4 scorable items), and the check counts it so."""
    monkeypatch.setattr("app.e2e.checks.THEME_RANGE", (1, 22))
    facts, labels = small_world()
    mixed = fact(29, None, kind="bug", account_id="ACC-29", need_kinds=["bug", "feature_request"])
    gantt = next(r for r in facts.requests if r.title == "gantt_pdf")
    wider = gantt.model_copy(update={"evidence": [*gantt.evidence, 29], "kinds": {29: "feature_request"}})
    requests = [wider if r.id == gantt.id else r for r in facts.requests]
    ranked = [facts.ranked[0].model_copy(update={"items": 4}), facts.ranked[1]]
    world = facts.model_copy(
        update={"feedback": [*facts.feedback, mixed], "requests": requests, "ranked": ranked}
    )
    assert "the injection is set aside and the score never reads it (signal #7)" not in failed(world, labels)

    as_bug = wider.model_copy(update={"kinds": {29: "bug"}})  # its need there is a defect: not scored
    world = world.model_copy(update={"requests": [as_bug if r.id == gantt.id else r for r in requests]})
    assert "the injection is set aside and the score never reads it (signal #7)" in failed(world, labels)


def test_a_feedback_backs_one_request_per_need_it_has_placed() -> None:
    facts, labels = small_world()
    teams = next(r for r in facts.requests if r.title == "Teams")
    bug = RequestFact(
        id=31, title="Teams plante", kind="bug", theme_id=None, evidence=[228], checked=False, matched=None
    )
    world = facts.model_copy(update={"requests": [bug, *facts.requests]})
    assert [r.id for r in requests_of(world, 228)] == [teams.id, 31]
    assert [r.id for r in requests_of(world, 228, "feature")] == [teams.id]
    label_of = {f.id: labels[f.dataset_id] for f in world.feedback if f.dataset_id in labels}
    assert best_request(world.requests, label_of, "sales_pressure", "bug") == bug
