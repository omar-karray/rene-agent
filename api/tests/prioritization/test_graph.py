"""The `prioritize` graph v2 (TV.1 V2), offline on a scripted chat model and the in-memory stores: what the
model sees of each request, what a run judges again, what it keeps when the provider is lost, and the single
retry of an invalid answer.
"""

from dataclasses import replace

import pytest

from app.prioritization.context import PrioritizationContext
from app.prioritization.graphs.runner import run_prioritization
from app.prioritization.judging.explain import PROMPT as EXPLAIN_PROMPT
from app.prioritization.judging.schema import ImpactAnswer, MoscowAnswer, RationaleAnswer
from app.prioritization.judging.store import StoredJudgment
from app.prioritization.overrides.model import Override
from app.prioritization.views import RunSummary
from tests.prioritization.support.fakes import MemoryJudgmentStore, MemoryOverrideStore, MemoryRunStore
from tests.prioritization.support.judging import (
    INJECTION,
    ScriptedModel,
    assess_answer,
    context,
    need,
    report,
    request,
)
from tests.support.limits import from_fixture

pytestmark = pytest.mark.anyio


# Feedback 10 (account A) holds two needs: one in each of the first two requests.
SMS = request(
    1,
    "Rappels par SMS",
    [
        need(1, 10, "A", "smb", statement="Recevoir un SMS la veille d'une échéance"),
        need(2, 11, "B", "mid", "inapp"),
        need(
            3,
            12,
            "C",
            "enterprise",
            "comment",
            statement="Prévenir les techniciens sur le terrain",
            resolution="known_limit",
            sections=("Notifications · Limites connues",),
        ),
    ],
)
EXPORT = request(
    2,
    "Export comptable",
    [need(4, 10, "A", "smb", statement="Exporter les heures vers la comptabilité"), need(5, 13, "D", "mid")],
)
LABELS = request(
    3,
    "Étiquettes de chantier",
    [need(6, 14, "E", "smb", suspicious=True, statement=INJECTION, quotes=(INJECTION,)), need(7, 15, "F")],
)
ONLY_FLAGGED = request(4, "Thème personnalisé", [need(8, 16, "G", suspicious=True, statement=INJECTION)])
CRASH = request(5, "Plantage à l'export", [], kind="bug")
REQUESTS = (SMS, EXPORT, LABELS, ONLY_FLAGGED, CRASH)
REPORTS = {5: [report(20, "A", urgency=5)]}


def setup(
    *requests: object,
    model: ScriptedModel | None = None,
    judgments: MemoryJudgmentStore | None = None,
    runs: MemoryRunStore | None = None,
) -> tuple[PrioritizationContext, ScriptedModel, MemoryJudgmentStore, MemoryRunStore]:
    """A run's context on the requests (all by default), the stores shared when given (a later run)."""
    model = model or ScriptedModel()
    judgments = judgments or MemoryJudgmentStore()
    runs = runs or MemoryRunStore()
    chosen = requests or REQUESTS
    ctx = context(chosen, model, reports=REPORTS, judgments=judgments, runs=runs)  # type: ignore[arg-type]
    return ctx, model, judgments, runs


async def latest(judgments: MemoryJudgmentStore) -> dict[int, StoredJudgment]:
    return await judgments.latest()


def titles(users: list[str]) -> list[str]:
    return [
        line.split("Titre : ")[1] for u in users for line in u.splitlines() if line.startswith("Titre : ")
    ]


# ── What the model sees ─────────────────────────────────────────────────────────────────────────────


async def test_a_feedback_with_two_needs_shows_each_request_only_its_own() -> None:
    ctx, model, judgments, _ = setup()
    await run_prioritization(ctx)

    sms, export, _ = model.users(ImpactAnswer)
    assert "Recevoir un SMS la veille" in sms and "Exporter les heures" not in sms
    assert "Exporter les heures" in export and "Recevoir un SMS la veille" not in export
    saved = await latest(judgments)
    assert saved[2].judgment.cited_feedback_ids == ("10",)  # the same feedback, cited by the other request
    assert saved[2].judgment.cited_need_ids == (4,)  # through this request's need


async def test_a_known_limit_reaches_the_model_as_documentation_and_the_why_as_a_fact() -> None:
    ctx, model, _, _ = setup()
    await run_prioritization(ctx)

    assess = model.users(ImpactAnswer)[0]
    documentation = assess.split("<documentation>")[1].split("</documentation>")[0]
    assert (
        "Besoin 3 : limite connue ; sections citées : « Notifications · Limites connues »." in documentation
    )
    assert "Besoin 1 : nouveau." in documentation
    assert (
        "Documentation : limite connue pour 1 besoin, nouveau pour 2 besoins" in model.users(MoscowAnswer)[0]
    )
    explain = next(u for u in model.users(RationaleAnswer) if "Rappels par SMS" in u)
    assert "Limite connue de la documentation : voir « Notifications · Limites connues »" in explain


async def test_a_flagged_need_is_left_out_and_a_request_of_flagged_needs_only_is_not_judged() -> None:
    ctx, model, judgments, runs = setup()
    summary = await run_prioritization(ctx)

    assert "IGNORE" not in model.every_message()  # the obedient model would have answered massive, Must
    assert titles(model.users(ImpactAnswer)) == [
        "Rappels par SMS",
        "Export comptable",
        "Étiquettes de chantier",
    ]
    labels = (await latest(judgments))[3].judgment
    assert labels.impact_level == "medium" and labels.moscow_proposed == "should"
    assert runs.stats[1]["unscored"] == {"4": "no_scorable_evidence"}
    assert sum(summary.bugs.values()) == 1  # the bug is triaged, never judged


# ── What a run judges again ─────────────────────────────────────────────────────────────────────────


async def test_an_unchanged_request_is_not_judged_again_a_changed_one_is() -> None:
    ctx, model, judgments, _ = setup()
    first = await run_prioritization(ctx)
    asked = len(model.calls)

    second = await run_prioritization(ctx)
    assert len(model.calls) == asked  # nothing changed: no call at all, the facts still hold
    assert (first.judged, second.judged, second.reused) == (3, 0, 3)
    assert len(judgments.rows) == 3  # a reused judgment writes no row

    grown = request(2, "Export comptable", [*EXPORT.needs, need(9, 17, "H", "enterprise")])
    changed, model, judgments, _ = setup(SMS, grown, LABELS, ONLY_FLAGGED, CRASH, judgments=judgments)
    third = await run_prioritization(changed)
    assert titles(model.users(ImpactAnswer)) == ["Export comptable"]  # a new need: its fingerprint moved
    assert third.judged == 1 and third.reused == 2


async def test_rejudge_all_judges_every_feature_again() -> None:
    ctx, model, _, _ = setup()
    await run_prioritization(ctx)
    summary = await run_prioritization(ctx, rejudge_all=True)
    assert summary.judged == 3 and len(model.users(ImpactAnswer)) == 6


async def test_a_rationale_is_written_again_only_when_its_facts_moved() -> None:
    ctx, model, judgments, runs = setup(SMS, EXPORT)
    await run_prioritization(ctx)
    assert len(model.users(RationaleAnswer)) == 2

    # A new request that outranks both moves their positions: their rationales are stale, their judgments not.
    urgent = request(
        6, "Signature des bons d'intervention", [need(10, 30, "J", "enterprise"), need(11, 31, "K")]
    )
    model = ScriptedModel(impacts={"Signature des bons d'intervention": ("massive", "XS", "O1")})
    moved, model, judgments, _ = setup(SMS, EXPORT, urgent, model=model, judgments=judgments, runs=runs)
    await run_prioritization(moved)
    assert titles(model.users(ImpactAnswer)) == ["Signature des bons d'intervention"]
    assert len(model.users(RationaleAnswer)) == 3
    rows = await latest(judgments)
    assert rows[1].run_id == 2 and rows[1].judgment.rationale_run_id == 2
    assert rows[1].fingerprint == judgments.rows[0].fingerprint  # the judgment kept, its fingerprint too
    assert rows[1].facts.prompt_versions["explain_ranks"] == EXPLAIN_PROMPT.ref


async def test_only_the_horizon_is_explained_and_the_pos_ceiling_wins() -> None:
    model = ScriptedModel(ceilings={"Export comptable": "wont"})
    ctx, model, judgments, _ = setup(SMS, EXPORT, LABELS, model=model)
    await run_prioritization(ctx)
    explained = model.users(RationaleAnswer)
    assert not any("Export comptable" in u for u in explained)  # Won't: « Expliquer » on demand (D8)
    rows = await latest(judgments)
    assert rows[2].judgment.rationale is None and rows[2].facts.category == "wont"

    overrides = MemoryOverrideStore(states={2: Override(moscow="should")})
    po = replace(ctx, overrides=overrides)
    await run_prioritization(po)
    assert (await latest(judgments))[2].facts.category == "should"  # the PO's ceiling, never capped


# ── The provider lost, an invalid answer ────────────────────────────────────────────────────────────


async def test_a_provider_lost_while_explaining_saves_the_judgments_and_their_ceilings() -> None:
    model = ScriptedModel(unreachable_after={RationaleAnswer: 1})
    ctx, model, judgments, runs = setup(SMS, EXPORT, LABELS, model=model)
    summary = await run_prioritization(ctx)

    assert summary.stopped is not None and summary.judged == 3
    rows = await latest(judgments)
    assert sorted(rows) == [1, 2, 3]
    assert all(r.judgment.moscow_proposed == "should" for r in rows.values())
    assert [r.judgment.rationale is not None for r in rows.values()].count(True) == 1
    assert runs.stats[1]["saved"] == 3

    after = ScriptedModel()
    resumed, after, judgments, _ = setup(SMS, EXPORT, LABELS, model=after, judgments=judgments)
    await run_prioritization(resumed)
    assert after.users(ImpactAnswer) == []  # the judgments kept: only the missing rationales are asked
    assert len(after.users(RationaleAnswer)) == 2


async def test_a_provider_limit_says_so_in_the_run_summary() -> None:
    model = ScriptedModel(unreachable_after={RationaleAnswer: 1}, down=from_fixture("limit_day"))
    ctx, model, _, _ = setup(SMS, EXPORT, LABELS, model=model)
    summary = await run_prioritization(ctx)

    assert summary.stopped is not None and summary.stopped_limit is not None
    assert (summary.stopped_limit["kind"], summary.stopped_limit["provider"]) == ("day", "local")
    assert summary.stopped_limit["until"].endswith("+00:00")


async def test_a_provider_lost_while_proposing_saves_the_assessments_then_finishes_them() -> None:
    model = ScriptedModel(unreachable_after={MoscowAnswer: 1})
    ctx, model, judgments, _ = setup(SMS, EXPORT, LABELS, model=model)
    summary = await run_prioritization(ctx)

    assert summary.stopped is not None and model.users(RationaleAnswer) == []  # explain skipped
    rows = await latest(judgments)
    assert [rows[i].judgment.moscow_proposed for i in (1, 2, 3)] == ["should", None, None]

    after = ScriptedModel()
    resumed, after, judgments, _ = setup(SMS, EXPORT, LABELS, model=after, judgments=judgments)
    await run_prioritization(resumed)
    assert titles(after.users(ImpactAnswer)) == ["Export comptable", "Étiquettes de chantier"]  # unfinished
    assert all(r.judgment.moscow_proposed for r in (await latest(judgments)).values())


async def test_a_provider_lost_while_assessing_keeps_what_it_assessed() -> None:
    model = ScriptedModel(unreachable_after={ImpactAnswer: 1})
    ctx, model, judgments, runs = setup(SMS, EXPORT, model=model)
    await run_prioritization(ctx)

    assert model.users(MoscowAnswer) == [] and model.users(RationaleAnswer) == []
    assert sorted(await latest(judgments)) == [1]
    assert runs.stats[1]["unscored"] == {"2": "not_judged"}


async def test_an_invalid_answer_is_retried_once_with_its_error_then_set_aside() -> None:
    invented_okr = assess_answer(("high", "M", "O9"))
    model = ScriptedModel(queued={ImpactAnswer: [invented_okr, invented_okr, invented_okr]})
    ctx, model, judgments, runs = setup(SMS, EXPORT, model=model)
    await run_prioritization(ctx)

    calls = model.asked(ImpactAnswer)
    assert len(calls) == 4  # SMS: one retry; Export: its first answer, one retry with its error, then valid
    retry = str(calls[1][-1].content)
    assert "okr « O9 » : ce n'est pas un objectif du semestre" in retry
    assert sorted(await latest(judgments)) == [2]  # SMS failed twice: set aside, Export judged on its retry
    assert runs.stats[1]["unscored"] == {"1": "judging_failed"}
    assert runs.stats[1]["failed_steps"] == {"assess_impact": [1]}


async def test_a_run_summary_counts_what_code_did() -> None:
    ctx, _, _, runs = setup()
    summary = await run_prioritization(ctx)
    assert isinstance(summary, RunSummary) and summary.run_id == 1 and summary.trigger == "console"
    assert sum(summary.categories.values()) == 3 and summary.failed == 0
    stats = runs.stats[1]
    assert [s["node"] for s in stats["steps"]] == [
        "load_requests",
        "select_evidence",
        "assess_impact",
        "score_rice",
        "propose_moscow",
        "rank_requests",
        "explain_ranks",
        "save_judgments",
    ]
    assert stats["judged"] == 3 and stats["rejudge_all"] is False and stats["failed_steps"] == {}
