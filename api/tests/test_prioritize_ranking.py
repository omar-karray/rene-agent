"""The ranking the PO reads (T5.3): a run saves the model's judgments, code re-ranks them with the PO's
overrides and any lens, offline and without the model."""

from dataclasses import dataclass, field

import pytest

from app.domain.scoring import FeatureScore
from app.graphs.prioritize import PrioritizeReport, run_prioritize
from app.graphs.prioritize_ranking import Judgment, Override, Ranking, RunInfo, rerank
from app.graphs.prioritize_store import CandidateSource, candidate_of, estimated_points
from tests.test_prioritize_graph import (
    ANDROID,
    CUSTOM,
    CUSTOM_INJECTED,
    GANTT,
    NOW,
    SSO,
    TEAMS,
    WORLD,
    MemoryStore,
    ScriptedModel,
    candidate,
    context,
)

pytestmark = pytest.mark.anyio


def as_request(source: CandidateSource, rid: int) -> CandidateSource:
    return source.model_copy(update={"id": f"fr-{rid}"})


SOURCES = [as_request(GANTT, 1), as_request(SSO, 2), as_request(TEAMS, 3), as_request(ANDROID, 4)]


@dataclass
class MemoryScores:
    """The scores store's contract, in memory."""

    kinds: dict[int, str] = field(default_factory=dict)
    runs: dict[int, dict[int, Judgment]] = field(default_factory=dict)
    saved_scores: dict[int, dict[int, FeatureScore]] = field(default_factory=dict)
    po_rows: list[tuple[int, Override]] = field(default_factory=list)
    models: dict[int, tuple[str, str]] = field(default_factory=dict)  # run → (provider, model)

    async def save_run(
        self,
        run_id: int,
        judgments: dict[int, Judgment],
        scores: dict[int, FeatureScore],
        provider: str,
        model: str,
    ) -> None:
        self.runs[run_id] = judgments
        self.saved_scores[run_id] = scores
        self.models[run_id] = (provider, model)

    async def latest(self) -> tuple[RunInfo | None, dict[int, Judgment]]:
        if not self.runs:
            return None, {}
        run_id = max(self.runs)
        provider, model = self.models[run_id]
        info = RunInfo(run_id=run_id, scored_at=NOW, lens=None, provider=provider, model=model)
        return info, self.runs[run_id]

    async def overrides(self) -> dict[int, Override]:
        return dict(self.po_rows)  # the later row of a request wins, as the latest row does in SQL

    async def save_override(self, request_id: int, override: Override) -> None:
        self.po_rows.append((request_id, override))

    async def request_kind(self, request_id: int) -> str | None:
        return self.kinds.get(request_id)


async def judged(*sources: CandidateSource) -> tuple[PrioritizeReport, MemoryScores]:
    scores = MemoryScores(kinds={int(s.id[3:]): s.kind for s in sources})
    report = await run_prioritize(context(MemoryStore(list(sources)), ScriptedModel(), scores=scores))
    return report, scores


async def ranking(
    scores: MemoryScores,
    sources: list[CandidateSource] = SOURCES,
    lens: str | None = None,
    overrides: dict[int, Override] | None = None,
) -> Ranking:
    run, judgments = await scores.latest()
    return rerank(sources, run, judgments, overrides or {}, WORLD, lens)


def ranks(result: Ranking) -> list[tuple[int, float, str]]:
    return [(i.request_id, round(i.rice, 4), i.moscow.category) for i in result.items]


async def test_a_run_saves_each_ranked_judgment_and_code_rebuilds_the_same_ranking() -> None:
    report, scores = await judged(*SOURCES)

    assert report.saved == 3 and report.plan is not None  # the bug is triaged, never judged
    [judgments] = scores.runs.values()
    assert set(judgments) == {1, 2, 3}
    assert judgments[2].impact_level == "massive" and judgments[2].effort_tshirt == "L"
    assert judgments[2].moscow_proposed == "must"
    assert judgments[1].cited_feedback_ids == ("g1",)

    result = await ranking(scores)
    assert ranks(result) == [
        (int(i.score.candidate_id[3:]), round(i.score.rice, 4), i.moscow.category) for i in report.plan.items
    ]
    assert not any(i.rationale_stale for i in result.items)
    assert result.items[0].rationale == report.explanations["fr-1"].text
    assert [(e.request_id, e.reason) for e in result.excluded] == [(4, "bug_triage")]
    assert result.run_id == report.run_id and result.lens is None


async def test_a_dry_run_saves_nothing() -> None:
    report = await run_prioritize(context(MemoryStore(SOURCES), ScriptedModel()))
    assert report.saved == 0


async def test_the_pos_effort_re_ranks_without_the_model_and_marks_moved_explanations() -> None:
    _, scores = await judged(*SOURCES)
    before = await ranking(scores)
    assert [i.request_id for i in before.items] == [1, 2, 3]

    after = await ranking(scores, overrides={2: Override(effort_points=1, note="déjà à moitié fait")})

    # SSO: Reach 3 x massive 3 x confidence 0.5 / 1 point = 4.5, now above Gantt's 2.0
    assert ranks(after)[:2] == [(2, 4.5, "must"), (1, 2.0, "should")]
    sso, gantt = after.items[0], after.items[1]
    assert (sso.effort.points, sso.effort.source) == (1, "points")
    assert sso.overrides == Override(effort_points=1, note="déjà à moitié fait")
    assert sso.rationale_stale and gantt.rationale_stale  # both moved: their texts describe the old ranks
    assert not after.items[2].rationale_stale


async def test_the_pos_impact_and_ceiling_are_inputs_the_capacity_rule_still_applies_to() -> None:
    _, scores = await judged(*SOURCES)
    teams = await ranking(scores, overrides={3: Override(impact_level="massive", moscow="must")})
    item = next(i for i in teams.items if i.request_id == 3)
    assert (item.impact.level, item.impact.value) == ("massive", 3.0)
    assert item.impact.justification  # the model's, kept; the override shows next to it
    assert (item.moscow.proposed, item.moscow.category) == ("must", "must")  # 13 + 2 points fit 60 % of 40
    assert item.confidence.pressure_cap  # one account: code's cap, which no override lifts

    heavy = await ranking(scores, overrides={3: Override(moscow="must", effort_points=30)})
    item = next(i for i in heavy.items if i.request_id == 3)
    assert item.moscow.proposed == "must" and item.moscow.category != "must"  # over the Must budget
    assert item.moscow.reason == "demoted_over_budget"


async def test_a_cleared_override_is_no_override() -> None:
    _, scores = await judged(*SOURCES)
    result = await ranking(scores, overrides={1: Override()})
    assert result.items[0].overrides is None and not result.items[0].rationale_stale


async def test_a_lens_weights_reach_and_marks_every_explanation_as_written_for_another_ranking() -> None:
    _, scores = await judged(*SOURCES)
    lens = WORLD.strategy.lenses[0]
    result = await ranking(scores, lens=lens.id)
    assert result.lens == lens.id
    assert all(i.reach.weighted for i in result.items)
    assert all(i.rationale_stale for i in result.items)
    with pytest.raises(ValueError, match="unknown lens"):
        await ranking(scores, lens="tout_pour_le_ca")


async def test_what_is_not_ranked_says_why() -> None:
    _, scores = await judged(*SOURCES)
    late = candidate("fr-5", "Import Jira", [("j1", "M2", "mid", "email")])  # saved after the run
    alone = candidate("fr-6", "Teams", []).model_copy(update={"unattributed": ("t9",)})  # no account
    result = await ranking(scores, sources=[*SOURCES, late, alone])
    assert [(u.request_id, u.reason) for u in result.unscored] == [
        (5, "not_assessed"),
        (6, "no_scorable_evidence"),
    ]


async def test_every_entry_carries_its_theme_for_the_link_and_a_residual_need_none() -> None:
    themed = [s.model_copy(update={"theme_id": 10 + n}) for n, s in enumerate(SOURCES)]
    themed[2] = themed[2].model_copy(update={"theme_id": None})  # Teams: a residual need, in no theme
    _, scores = await judged(*themed)
    late = candidate("fr-5", "Import Jira", [("j1", "M2", "mid", "email")])
    late = late.model_copy(update={"theme_id": 20})
    result = await ranking(scores, sources=[*themed, late])

    assert {i.request_id: i.theme_id for i in result.items} == {1: 10, 2: 11, 3: None}
    assert [(x.request_id, x.theme_id) for x in result.excluded] == [(4, 13)]  # the bug
    assert [(u.request_id, u.theme_id) for u in result.unscored] == [(5, 20)]


def test_a_saved_request_keeps_its_theme_as_a_candidate() -> None:
    assert candidate_of(4, "feature", "Export PDF", "", [], theme_id=7).theme_id == 7
    assert candidate_of(4, "feature", "Export PDF", "", []).theme_id is None


async def test_before_any_run_nothing_is_ranked_and_everything_waits_for_one() -> None:
    result = await ranking(MemoryScores())
    assert (result.run_id, result.scored_at, result.items) == (None, None, [])
    assert {u.reason for u in result.unscored} == {"not_assessed"}
    assert result.capacity == WORLD.strategy.delivery.sprint_capacity_points


def test_an_override_holds_only_the_model_inputs() -> None:
    with pytest.raises(ValueError):
        Override.model_validate({"reach": 12})  # reach is counted from the evidence, never set by hand
    with pytest.raises(ValueError):
        Override(effort_points=0)


async def test_saved_scores_are_the_run_time_factors() -> None:
    report, scores = await judged(*SOURCES)
    [saved] = scores.saved_scores.values()
    assert report.plan is not None
    assert saved[1].rice == report.plan.items[0].score.rice


async def test_a_request_carried_by_a_sales_e_mail_says_so_and_carries_the_pressure_flag() -> None:
    """Signal #8, the sales e-mail linked to its account by ingest (TT.3): the screen says who relayed it."""
    _, scores = await judged(*SOURCES)
    teams = SOURCES[2]
    relayed = teams.model_copy(
        update={"evidence": tuple(e.model_copy(update={"internal_author": True}) for e in teams.evidence)}
    )
    result = await ranking(scores, sources=[SOURCES[0], SOURCES[1], relayed, SOURCES[3]])
    item = next(i for i in result.items if i.request_id == 3)
    assert item.relayed_by_staff == ["t1"]
    assert "single_account_pressure" in item.flags and item.confidence.pressure_cap
    assert all(i.relayed_by_staff == [] for i in result.items if i.request_id != 3)


async def test_a_flagged_feedback_is_named_and_the_ranking_is_the_same_without_it() -> None:
    """TT.2, signal #7: « le score est le même sans lui » holds on the code path the screen reads."""
    injected = [*SOURCES, as_request(CUSTOM_INJECTED, 5)]
    _, scores = await judged(*injected)
    with_it = await ranking(scores, sources=injected)
    without = await ranking(scores, sources=[*SOURCES, as_request(CUSTOM, 5)])

    item = next(i for i in with_it.items if i.request_id == 5)
    assert item.suspicious_excluded == ["c6"] and "suspicious_evidence_excluded" in item.flags
    assert ranks(with_it) == ranks(without)
    assert [i.rank for i in with_it.items] == [i.rank for i in without.items]
    assert all(i.suspicious_excluded == [] for i in with_it.items if i.request_id != 5)


# ── An approved story's estimate is the Effort (T6.3) ───────────────────────────────────────────────

SSO_ESTIMATED = SOURCES[1].model_copy(update={"points": 3.0, "story_id": 41})


def test_only_the_latest_approved_or_pushed_story_sizes_a_request() -> None:
    stories = [
        (1, 10, "approved", 5),
        (1, 12, "pushed", 8),  # the latest decided story of request 1: its points
        (1, 13, "draft", 2),  # a draft is not decided yet
        (2, 20, "rejected", 3),  # a rejected story will not be built
        (3, 30, "pushed", 13),
        (3, 31, "approved", None),  # the latest decided has no estimate: no points, no older fallback
        (4, 40, "draft", 5),  # a regenerated draft's points never count either
    ]
    assert estimated_points(stories) == {1: (12, 8)}


def test_a_candidate_carries_the_story_its_points_come_from() -> None:
    source = candidate_of(4, "feature", "Export PDF", "", [], estimate=(12, 8))
    assert (source.points, source.story_id) == (8, 12)
    assert candidate_of(4, "feature", "Export PDF", "", []).points is None


async def test_an_approved_storys_points_are_the_effort_and_date_the_explanation() -> None:
    _, scores = await judged(*SOURCES)  # the run sized SSO by its T-shirt
    [judgments] = scores.runs.values()
    assert judgments[2].effort_points == WORLD.strategy.scoring.effort_tshirt_points["L"]
    estimated = [SSO_ESTIMATED if s.id == "fr-2" else s for s in SOURCES]  # story 41: 3 points

    result = await ranking(scores, sources=estimated)
    sso = next(i for i in result.items if i.request_id == 2)
    assert (sso.effort.points, sso.effort.source, sso.effort.story_id) == (3, "points", 41)
    assert sso.rationale_stale  # the explanation was written for the T-shirt's Effort

    overridden = await ranking(scores, sources=estimated, overrides={2: Override(effort_points=1)})
    sso = next(i for i in overridden.items if i.request_id == 2)
    assert (sso.effort.points, sso.effort.story_id) == (1, None)  # the PO's override still wins


async def test_a_run_with_the_story_points_explains_that_effort() -> None:
    estimated = [SSO_ESTIMATED if s.id == "fr-2" else s for s in SOURCES]  # story 41: 3 points
    _, scores = await judged(*estimated)
    [judgments] = scores.runs.values()
    assert judgments[2].effort_points == 3
    assert not any(i.rationale_stale for i in (await ranking(scores, sources=estimated)).items)


async def test_a_judgment_saved_before_t6_3_was_written_for_the_t_shirt() -> None:
    _, scores = await judged(*SOURCES)
    [run_id] = scores.runs
    scores.runs[run_id] = {
        rid: j.model_copy(update={"effort_points": None}) for rid, j in scores.runs[run_id].items()
    }
    assert not any(i.rationale_stale for i in (await ranking(scores)).items)


# ── Provenance: what the model wrote in an item, and with which prompts ─────────────────────────────


async def test_each_item_names_the_run_and_the_prompts_that_wrote_it() -> None:
    report, scores = await judged(*SOURCES)
    result = await ranking(scores)

    made = result.items[0].generated_by
    assert made is not None
    assert made.model_dump() == {
        "provider": "local",
        "model": "gemma-test",
        "run_id": report.run_id,
        "at": NOW,
        "prompts": ["assess_impact", "propose_moscow", "explain_ranks"],
    }


async def test_a_failed_proposal_or_rationale_is_not_credited_to_its_prompt() -> None:
    """No proposal (the ceiling is then Must, ADR-031) and no rationale: only the assessment was written."""
    _, scores = await judged(*SOURCES)
    [run_id] = scores.runs
    failed = {"moscow_proposed": None, "moscow_justification": None, "rationale": None}
    scores.runs[run_id][1] = scores.runs[run_id][1].model_copy(update=failed)

    gantt = next(i for i in (await ranking(scores)).items if i.request_id == 1)
    assert gantt.generated_by is not None and gantt.generated_by.prompts == ["assess_impact"]


async def test_without_a_run_there_is_no_provenance() -> None:
    _, scores = await judged(*SOURCES)
    [run_id] = scores.runs
    result = rerank(SOURCES, None, scores.runs[run_id], {}, WORLD, None)
    assert {i.generated_by for i in result.items} == {None}
