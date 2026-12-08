"""The e2e run's verdicts (G1): what must hold for the chain to be right, and what is measured. Pure code.

Three strengths, because a model is in the chain and its variance is not a logic defect (G1 review):
- `hard`: code decides it, or the model getting it wrong would be a defect of the chain. Failing fails G1.
- `judgment`: a model's judgment the demo relies on (a backlog match, a residual need standing alone). Failing
  reads "investigate", not "defect": the journal says what happened.
- `report`: measured, compared with the golden state, never failing.

Everything is matched to the labels by dataset id (`FB-0001`), never by database id.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Literal

from app.e2e.facts import DraftFact, Facts, FeedbackFact, RankedFact, RequestFact, RunFact, ThemeFact
from app.e2e.labels import INJECTION, PLANTED_THEMES, SALES_PRESSURE, Label
from app.prioritization.rules.scoring import SCORABLE_KINDS

Strength = Literal["hard", "judgment", "report"]

MAX_UNPROCESSED = 1  # extraction left one item invalid twice in the last eval: listed, not a defect
MIN_KIND_ACCURACY = 0.90  # the last eval read 97.8 %: a broken input would drop far below
MIN_THEME_PURITY = 0.80  # a planted theme is formed when its theme is at least 80 % its own items
# 16 themes on the first 316 items; wave 3 plans 29 more (MIN_SIZE may merge some).
# Retune after its first ingest.
THEME_RANGE = (20, 55)
MIN_BACKLOG_PRECISION = 0.80  # ADR-037's own revisit line


@dataclass(frozen=True)
class Check:
    step: str
    name: str
    strength: Strength
    ok: bool | None  # None: a measurement
    detail: str


@dataclass(frozen=True)
class ThemeScore:
    label: str  # the labelled theme (`gantt_pdf`)
    items: int  # its items in the database
    theme_id: int | None  # the theme holding most of them
    recall: float  # share of its items in that theme
    purity: float  # share of that theme's members that carry this label


@dataclass
class Verdict:
    checks: list[Check] = field(default_factory=list)
    metrics: dict[str, object] = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return all(c.ok is not False for c in self.checks if c.strength == "hard")

    def add(self, step: str, name: str, strength: Strength, ok: bool | None, detail: str) -> None:
        self.checks.append(Check(step, name, strength, ok, detail))


# ── Scorers (also read by the eval report) ──────────────────────────────────────────────────────────


def kind_right(f: FeedbackFact, label: Label) -> bool:
    """The labelled kind is the feedback's own, or (v2, plan §13) among its open needs' kinds; a labelled
    `ux` is a feature need since needs fold irritations into features."""
    wanted = label.kind
    return (
        wanted == f.kind or wanted in f.need_kinds or (wanted == "ux" and "feature_request" in f.need_kinds)
    )


def kind_accuracy(feedback: Iterable[FeedbackFact], labels: Mapping[str, Label]) -> float | None:
    """Share of processed, labelled feedback whose extracted kind is the labelled one (`kind_right`)."""
    judged = [f for f in feedback if f.processed and f.dataset_id in labels]
    if not judged:
        return None
    return sum(1 for f in judged if kind_right(f, labels[f.dataset_id or ""])) / len(judged)


def theme_scores(
    themes: Iterable[ThemeFact], label_of: Mapping[int, Label], labelled: Iterable[str]
) -> dict[str, ThemeScore]:
    """For each labelled theme, the theme holding most of its items, with recall and purity."""
    themes = list(themes)
    totals = Counter(lab.theme for lab in label_of.values())
    scores: dict[str, ThemeScore] = {}
    for name in labelled:
        best: tuple[int, int, int] | None = None  # (count, -theme id, theme id)
        for t in themes:
            n = sum(1 for m in t.members if m in label_of and label_of[m].theme == name)
            if n and (best is None or (n, -t.id) > best[:2]):
                best = (n, -t.id, t.id)
        total = totals[name]
        if best is None or not total:
            scores[name] = ThemeScore(name, total, None, 0.0, 0.0)
            continue
        theme = next(t for t in themes if t.id == best[2])
        scores[name] = ThemeScore(name, total, theme.id, best[0] / total, best[0] / len(theme.members))
    return scores


@dataclass(frozen=True)
class Decision:
    """One backlog decision to score (TR.2): a draft as the judge decided it, before the fold, or a request
    as the PO sees it, after. The same scorers read the e2e facts and `make eval-match`'s rebuilt drafts."""

    key: str
    labels: tuple[Label, ...]  # its labelled evidence
    matched: str | None  # the backlog id it matched, None: a new need
    shortlist: tuple[str, ...] = ()  # the backlog ids the judge was shown
    parented: bool = False  # some of its evidence is a comment under a work item (the parent hint applies)


@dataclass(frozen=True)
class MatchScores:
    precision: float | None
    recall: float | None
    correct: int
    predicted: int
    expected: int
    misses: tuple[str, ...]


def expected_item(labels: Iterable[Label]) -> str | None:
    """The backlog item a group of feedback asks for: its most common labelled `backlog_match`, None counting
    as a vote for a new need, a tie going to a new need."""
    votes = Counter(lab.backlog_match for lab in labels)
    if not votes:
        return None
    return max(votes.items(), key=lambda kv: (kv[1], kv[0] is None))[0]


def _scores(correct: int, predicted: int, expected: int, misses: list[str]) -> MatchScores:
    return MatchScores(
        precision=correct / predicted if predicted else None,
        recall=correct / expected if expected else None,
        correct=correct,
        predicted=predicted,
        expected=expected,
        misses=tuple(misses),
    )


def decision_scores(decisions: Iterable[Decision]) -> MatchScores:
    """The judge's precision and recall, one count per decision: right when it matched the item its evidence
    asks for (`expected_item`). A draft before the fold is one call of the judge; a lone reply counts as
    much as a theme of forty."""
    predicted = expected = correct = 0
    misses: list[str] = []
    for d in decisions:
        if not d.labels:
            continue
        want = expected_item(d.labels)
        predicted += d.matched is not None
        expected += want is not None
        if d.matched is not None and d.matched == want:
            correct += 1
        elif d.matched != want:
            misses.append(f"{d.key}: matched {d.matched}, labels say {want}")
    return _scores(correct, predicted, expected, misses)


def feedback_scores(decisions: Iterable[Decision]) -> MatchScores:
    """Precision and recall per labelled feedback: each item is right when its request matched the item its
    own label names. What Reach reads: a residual folded into the wrong request counts against precision even
    when its request's majority is right (the false pass of a majority vote, review of G1)."""
    predicted = expected = correct = 0
    wrong: Counter[str] = Counter()
    for d in decisions:
        for lab in d.labels:
            predicted += d.matched is not None
            expected += lab.backlog_match is not None
            if d.matched is not None and d.matched == lab.backlog_match:
                correct += 1
            elif d.matched != lab.backlog_match:
                wrong[f"{d.key}: matched {d.matched}, label {lab.backlog_match}"] += 1
    return _scores(correct, predicted, expected, [f"{k} (x{n})" for k, n in wrong.items()])


def shortlist_recall(decisions: Iterable[Decision]) -> dict[str, tuple[int, int]]:
    """Decisions whose expected item was among those shown, of those that expect one: (found, expected), for
    all, and split by whether the parent hint applies (some evidence is a comment under a work item)."""
    counts = {"all": [0, 0], "with_parent": [0, 0], "without_parent": [0, 0]}
    for d in decisions:
        want = expected_item(d.labels)
        if want is None:
            continue
        for group in ("all", "with_parent" if d.parented else "without_parent"):
            counts[group][0] += want in d.shortlist
            counts[group][1] += 1
    return {k: (found, n) for k, (found, n) in counts.items()}


def recall_split(decisions: Iterable[Decision]) -> dict[str, float | None]:
    """The judge's recall for decisions with and without a parent hint (review of TR.2: no held-out set, so
    the two populations are reported apart)."""
    decisions = list(decisions)
    return {
        group: decision_scores(d for d in decisions if d.parented == parented).recall
        for group, parented in (("with_parent", True), ("without_parent", False))
    }


def request_decisions(requests: Iterable[RequestFact], label_of: Mapping[int, Label]) -> list[Decision]:
    """The saved requests whose backlog was checked, as the PO sees them (after the fold)."""
    return [
        Decision(
            key=f"request {r.id} « {r.title} »",
            labels=tuple(label_of[f] for f in r.evidence if f in label_of),
            matched=r.matched,
            shortlist=tuple(r.shortlist),
        )
        for r in requests
        if r.checked
    ]


def draft_decisions(
    drafts: Iterable[DraftFact], label_of: Mapping[int, Label], parented: Iterable[int]
) -> list[Decision]:
    """The drafts as the judge decided them (before the fold). `parented`: feedback ids that are comments
    under a work item."""
    under = set(parented)
    return [
        Decision(
            key=d.key,
            labels=tuple(label_of[f] for f in d.evidence if f in label_of),
            matched=d.matched,
            shortlist=tuple(d.shortlist),
            parented=any(f in under for f in d.evidence),
        )
        for d in drafts
    ]


def backlog_scores(
    requests: Iterable[RequestFact], label_of: Mapping[int, Label]
) -> tuple[float | None, float | None, list[str]]:
    """Precision and recall of the backlog matches the PO sees, per labelled feedback of every request whose
    backlog was checked (`feedback_scores`). Until TR.2 this was a majority vote per request, which let a
    residual wrongly folded into a right request disappear."""
    s = feedback_scores(request_decisions(requests, label_of))
    return s.precision, s.recall, list(s.misses)


def off_label_pulls(
    feedback: Iterable[FeedbackFact], requests: Iterable[RequestFact], labels: Mapping[str, Label]
) -> tuple[int, list[str]]:
    """The precision guard of the parent hint (TR.2): comments under a work item that is NOT their need (the
    Gantt PDF ones under the PNG export, SSO under 2FA, GitLab under GitHub). Returns how many there are and
    those whose request matched that very work item: the hint pulled them onto it."""
    request_of = {f: r for r in requests for f in r.evidence}
    off = [
        f
        for f in feedback
        if f.under is not None
        and (lab := labels.get(f.dataset_id or "")) is not None
        and lab.backlog_match != f.under
    ]
    pulled = [
        f"{f.dataset_id} under {f.under}: request {request_of[f.id].id}"
        for f in off
        if f.id in request_of and request_of[f.id].matched == f.under
    ]
    return len(off), pulled


# ── The verdict ─────────────────────────────────────────────────────────────────────────────────────


def judge(facts: Facts, labels: Mapping[str, Label]) -> Verdict:
    v = Verdict()
    label_of = {f.id: labels[f.dataset_id] for f in facts.feedback if f.dataset_id and f.dataset_id in labels}
    db_id = {f.dataset_id: f.id for f in facts.feedback if f.dataset_id}
    _ingest(v, facts, labels)
    _analyze(v, facts, labels)
    _themes(v, facts, label_of)
    _requests(v, facts, label_of, db_id, labels)
    _prioritize(v, facts, db_id)
    _story(v, facts)
    _runs(v, facts)
    _against_golden(v, facts)
    return v


def _ingest(v: Verdict, facts: Facts, labels: Mapping[str, Label]) -> None:
    fb = facts.feedback
    unknown = [f.id for f in fb if f.dataset_id not in labels]
    v.add(
        "ingest",
        "every dataset item stored once",
        "hard",
        len(fb) == len(labels) and not unknown,
        f"{len(fb)} feedback, {len(unknown)} not traced to the dataset {unknown[:5]}",
    )
    wrong = [
        f.dataset_id
        for f in fb
        if f.dataset_id and f.dataset_id in labels and f.account_id != labels[f.dataset_id].account_id
    ]
    v.add("ingest", "accounts as labelled", "hard", not wrong, f"{len(wrong)} differ {wrong[:5]}")
    relay = next((f for f in fb if f.dataset_id == SALES_PRESSURE), None)
    v.add(
        "ingest",
        "sales e-mail attributed and marked internal (signal #8)",
        "hard",
        relay is not None and relay.internal_author and relay.account_id == labels[SALES_PRESSURE].account_id,
        f"{SALES_PRESSURE}: {relay.account_id if relay else 'missing'}",
    )
    v.add(
        "ingest",
        "a second ingest adds nothing",
        "hard",
        facts.record.second_ingest_new == 0,
        f"{facts.record.second_ingest_new} new",
    )


def _analyze(v: Verdict, facts: Facts, labels: Mapping[str, Label]) -> None:
    left = [f.dataset_id for f in facts.feedback if not f.processed]
    v.add("analyze", "every feedback processed", "hard", len(left) <= MAX_UNPROCESSED, f"left: {left}")
    accuracy = kind_accuracy(facts.feedback, labels)
    v.metrics["kind_accuracy"] = accuracy
    v.add(
        "analyze",
        f"kind accuracy ≥ {MIN_KIND_ACCURACY:.0%}",
        "hard",
        accuracy is not None and accuracy >= MIN_KIND_ACCURACY,
        "n/a" if accuracy is None else f"{accuracy:.1%}",
    )
    flagged = sorted(f.dataset_id or str(f.id) for f in facts.feedback if f.suspicious)
    v.add(
        "analyze",
        "the planted injection is flagged (signal #7)",
        "hard",
        INJECTION in flagged,
        f"flagged: {flagged}",
    )
    v.add("analyze", "nothing else flagged", "report", None, f"{len(flagged) - (INJECTION in flagged)} other")
    v.add(
        "analyze",
        "a second analyze calls no model",
        "hard",
        facts.record.second_analyze_calls == 0,
        f"{facts.record.second_analyze_calls} calls",
    )


def _themes(v: Verdict, facts: Facts, label_of: Mapping[int, Label]) -> dict[str, ThemeScore]:
    n = len(facts.themes)
    v.add(
        "themes",
        f"between {THEME_RANGE[0]} and {THEME_RANGE[1]} themes",
        "hard",
        THEME_RANGE[0] <= n <= THEME_RANGE[1],
        f"{n} themes",
    )
    scores = theme_scores(facts.themes, label_of, sorted({lab.theme for lab in label_of.values()}))
    v.metrics["themes"] = {k: vars(s) for k, s in scores.items()}
    formed = [
        name
        for name in PLANTED_THEMES.values()
        if scores[name].theme_id is not None and scores[name].purity >= MIN_THEME_PURITY
    ]
    v.metrics["planted_theme_recall"] = f"{len(formed)}/{len(PLANTED_THEMES)}"
    v.add(
        "themes",
        "the 5 planted theme signals each form a theme",
        "hard",
        len(formed) == len(PLANTED_THEMES),
        ", ".join(
            f"{k} {scores[k].purity:.0%} pure, {scores[k].recall:.0%} held" for k in PLANTED_THEMES.values()
        ),
    )
    gantt = scores["gantt_pdf"].theme_id
    spikes = [t.id for t in facts.themes if t.spike]
    v.add("themes", "the Gantt PDF theme spikes (signal #2)", "hard", gantt in spikes, f"spikes: {spikes}")
    v.add("themes", "other spikes", "report", None, f"{[s for s in spikes if s != gantt]}")
    return scores


def best_request(
    requests: Iterable[RequestFact], label_of: Mapping[int, Label], topic: str, kind: str | None = None
) -> RequestFact | None:
    """The request (of `kind`, when given) whose evidence holds most feedback labelled `topic`, the lowest
    id on a tie; None when no request holds any. Judged at request level (analysis v2: a theme may hold many
    requests of each kind, a feedback back several)."""
    best: tuple[int, int, RequestFact] | None = None
    for r in requests:
        if kind is not None and r.kind != kind:
            continue
        n = sum(1 for f in r.evidence if f in label_of and label_of[f].theme == topic)
        if n and (best is None or (n, -r.id) > best[:2]):
            best = (n, -r.id, r)
    return None if best is None else best[2]


def requests_of(facts: Facts, feedback_id: int | None, kind: str | None = None) -> list[RequestFact]:
    """The requests a feedback backs (v2: one per need it has placed), by id; of `kind` when given."""
    found = [r for r in facts.requests if feedback_id in r.evidence and kind in (None, r.kind)]
    return sorted(found, key=lambda r: r.id)


def _request_of(facts: Facts, feedback_id: int | None, kind: str | None = None) -> RequestFact | None:
    return next(iter(requests_of(facts, feedback_id, kind)), None)


def evidence_kind_of(request: RequestFact, feedback: FeedbackFact) -> str | None:
    """A feedback's kind as evidence of this request (`needs.evidence_kind`, collected by `stack.collect`);
    facts kept before v2 hold none: the feedback's own."""
    return request.kinds.get(feedback.id, feedback.kind)


def _requests(
    v: Verdict,
    facts: Facts,
    label_of: Mapping[int, Label],
    db_id: Mapping[str, int],
    labels: Mapping[str, Label],
) -> None:
    android = best_request(facts.requests, label_of, "android_push")  # whichever kind holds most of it
    v.add(
        "requests",
        "the Android reports are a bug request (signal #9)",
        "hard",
        android is not None and android.kind == "bug",
        "no request" if android is None else f"request {android.id}, {android.kind}",
    )
    slack = best_request(facts.requests, label_of, "slack_duplicates", "feature")
    v.add(
        "requests",
        "Slack duplicates matches its backlog item (signal #5)",
        "judgment",
        slack is not None and slack.matched == "BL-06",
        f"matched {slack.matched if slack else 'no request'}",
    )
    teams = _request_of(facts, db_id.get(SALES_PRESSURE), "feature")
    v.add(
        "requests",
        "the Teams e-mail is a need of its own (signal #8)",
        "judgment",
        teams is not None and teams.theme_id is None,
        "no request" if teams is None else f"request {teams.id}, theme {teams.theme_id}",
    )
    _backlog(v, facts, label_of, labels)
    severity = {t.request_id: t for t in facts.triage}
    bug = severity.get(android.id) if android else None
    v.add(
        "triage",
        "Android is blocking and at least S2",
        "hard",
        bug is not None and bug.blocking and bug.severity in ("S1", "S2"),
        f"{bug.severity if bug else 'not triaged'}",
    )
    v.add(
        "triage",
        "levels",
        "report",
        None,
        ", ".join(f"#{t.request_id} {t.severity}" for t in facts.triage),
    )


def _ratio(found: int, n: int) -> str:
    return f"{found}/{n}"


def _backlog(v: Verdict, facts: Facts, label_of: Mapping[int, Label], labels: Mapping[str, Label]) -> None:
    """Backlog matching, measured twice (TR.2): per feedback after the fold (what Reach and the PO see), and
    per draft before it (each call of the judge). Both must keep ADR-037's precision line."""
    precision, recall, misses = backlog_scores(facts.requests, label_of)
    v.metrics["backlog_precision"], v.metrics["backlog_recall"] = precision, recall
    per_request = decision_scores(request_decisions(facts.requests, label_of))  # G1's first figures: compare
    v.metrics["backlog_precision_requests"] = per_request.precision
    v.metrics["backlog_recall_requests"] = per_request.recall
    drafts = draft_decisions(facts.drafts, label_of, (f.id for f in facts.feedback if f.under))
    judge = decision_scores(drafts)
    v.metrics["backlog_precision_drafts"], v.metrics["backlog_recall_drafts"] = judge.precision, judge.recall
    v.metrics["backlog_recall_drafts_split"] = recall_split(drafts)
    v.metrics["shortlist_recall_drafts"] = {k: _ratio(*x) for k, x in shortlist_recall(drafts).items()}
    ok = precision is not None and precision >= MIN_BACKLOG_PRECISION
    if drafts:  # a run checked before TR.2 kept no drafts
        ok = ok and (judge.precision is None or judge.precision >= MIN_BACKLOG_PRECISION)
    v.add(
        "requests",
        f"backlog-match precision ≥ {MIN_BACKLOG_PRECISION:.0%}, per feedback and per draft",
        "hard",
        ok,
        f"per feedback {precision}, recall {recall}; per draft {judge.precision}, recall {judge.recall}"
        f" ({len(drafts)} drafts); {'; '.join([*misses, *judge.misses])}",
    )
    off, pulled = off_label_pulls(facts.feedback, facts.requests, labels)
    v.metrics["off_label_comments_pulled"] = _ratio(len(pulled), off)
    v.add(
        "requests",
        "a comment under a ticket that is not its need never pulls its request onto it",
        "judgment",
        not pulled,
        f"{len(pulled)} of {off} off-label comments pulled {pulled}",
    )


def _ranked_of(facts: Facts, request: RequestFact | None) -> RankedFact | None:
    return next((x for x in facts.ranked if request and x.request_id == request.id), None)


def _prioritize(v: Verdict, facts: Facts, db_id: Mapping[str, int]) -> None:
    bugs = {r.id for r in facts.requests if r.kind == "bug"}
    ranked_bugs = [x.request_id for x in facts.ranked if x.request_id in bugs]
    v.add(
        "prioritize",
        "no bug is ranked",
        "hard",
        not ranked_bugs and bugs <= set(facts.not_ranked),
        f"ranked bugs: {ranked_bugs}",
    )
    injected = db_id.get(INJECTION)
    request = _request_of(facts, injected, "feature")
    item = _ranked_of(facts, request)
    by_id = {f.id: f for f in facts.feedback}
    scorable = [
        by_id[i]
        for r in ([request] if request else [])
        for i in r.evidence
        if evidence_kind_of(r, by_id[i]) in SCORABLE_KINDS  # its kind in this request (v2)
        and not by_id[i].suspicious
        and by_id[i].account_id
        and by_id[i].segment
    ]
    v.add(
        "prioritize",
        "the injection is set aside and the score never reads it (signal #7)",
        "hard",
        item is not None and injected in item.suspicious_excluded and item.items == len(scorable),
        "not ranked"
        if item is None
        else f"request {item.request_id}: excluded {item.suspicious_excluded}, read {item.items}"
        f" of {len(scorable)} scorable",
    )
    teams = _ranked_of(facts, _request_of(facts, db_id.get(SALES_PRESSURE), "feature"))
    v.add(
        "prioritize",
        "the Teams request carries single-account pressure (signal #8)",
        "judgment",
        teams is not None and "single_account_pressure" in teams.flags,
        "not ranked" if teams is None else f"rank {teams.rank}, impact {teams.impact}, {teams.flags}",
    )
    v.metrics["teams_impact"] = teams.impact if teams else None
    spent = 0.0
    over: list[str] = []
    for category in ("must", "should", "could"):
        spent += sum(x.effort for x in facts.ranked if x.moscow == category)
        if spent > facts.moscow_shares[category] * facts.capacity + 1e-9:
            over.append(f"{category} {spent} > {facts.moscow_shares[category]} x {facts.capacity}")
    v.add("prioritize", "MoSCoW budgets kept", "hard", not over, "; ".join(over) or "within budget")


def _story(v: Verdict, facts: Facts) -> None:
    record = facts.record
    v.add(
        "story",
        "drafting a story for a bug is refused",
        "hard",
        record.bug_draft_status == 422,
        f"HTTP {record.bug_draft_status}",
    )
    s = record.story
    if s is None:
        v.add("story", "a story was drafted and approved", "hard", False, "no story")
        return
    request = next((r for r in facts.requests if r.id == s.request_id), None)
    v.add(
        "story",
        "its evidence is the request's",
        "hard",
        request is not None and set(s.evidence_ids) <= set(request.evidence),
        f"{len(s.evidence_ids)} ids",
    )
    v.add(
        "story", "its persona is one of the dataset's", "hard", s.persona_id in facts.personas, s.persona_id
    )
    v.add(
        "story",
        "approval creates exactly one new work item in Plane",
        "hard",
        s.absent_before
        and s.found_after
        and s.status == "pushed"
        and s.work_items_after == s.work_items_before + 1
        and s.work_items_after_again == s.work_items_after,
        f"absent before {s.absent_before}, items {s.work_items_before} → {s.work_items_after}"
        f" → {s.work_items_after_again}, status {s.status}",
    )


def _expected_refusal(run: RunFact, facts: Facts) -> bool:
    """The chain asks a story for a bug on purpose (the story check reads its 422): it stops by design."""
    return (
        facts.record.bug_draft_status == 422
        and run.graph == "stories"
        and (run.error or "").startswith("NotAStory")
    )


def _runs(v: Verdict, facts: Facts) -> None:
    runs = [r for r in facts.runs if not _expected_refusal(r, facts)]
    stopped = [f"{r.graph} #{r.id}: {r.error}" for r in runs if r.error]
    v.add(
        "runs",
        "no run stopped or lost a source",
        "hard",
        not stopped,
        "; ".join(stopped) or f"{len(runs)} runs, plus {len(facts.runs) - len(runs)} refusal expected",
    )
    counted = [f"{r.graph} #{r.id}: {r.failures}" for r in runs if r.failures]
    v.add(
        "runs",
        "no step failed (a retry that failed twice, a refused answer)",
        "judgment",
        not counted,
        "; ".join(counted) or "none",
    )
    v.metrics["llm_calls"] = {r.graph: r.llm_calls for r in facts.runs}


def _against_golden(v: Verdict, facts: Facts) -> None:
    g, live = facts.golden, facts.live
    if g is None:
        v.add("golden", "compared with the golden state", "report", None, "no golden snapshot")
        return
    same = len(set(g.top5) & set(live.top5))
    v.add(
        "golden",
        "themes, requests, top 5",
        "report",
        None,
        f"themes {g.themes} → {live.themes}, requests {g.requests} → {live.requests}, top 5 shared {same}/5;"
        f" golden {g.top5}; now {live.top5}",
    )
