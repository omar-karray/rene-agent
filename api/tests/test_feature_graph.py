"""Feature requests in the `analyze` graph (T4.4): gather → match → write → save, offline.

Same fakes as `test_analyze_graph.py` (scripted model, hashing embedder, in-memory stores) plus an in-memory
backlog. With the hashing embedder the work item « Export PDF du Gantt complet » sits at cosine 0.92 from the
Gantt theme and every other title used here below 0.2, so the shortlist is known in advance.
"""

from dataclasses import replace
from typing import Any

import httpx
import numpy as np
import pytest

from app.core.embeddings import FakeEmbedder
from app.domain.insight import FeedbackInsight
from app.graphs.analyze import run_analyze
from app.graphs.analyze_extract import FeedbackItem
from app.graphs.feature_match import NO_CANDIDATE
from tests.test_analyze_graph import (
    ANDROID,
    GANTT,
    INJECTION,
    NOW,
    TEAMS,
    TWO_NAMES,
    FakeBacklog,
    MemoryStore,
    Row,
    ScriptedModel,
    context,
    read_as_extraction,
    work_item,
)

pytestmark = pytest.mark.anyio

PNG = work_item(2, "Exporter la vue Gantt en image PNG", "La zone affichée, en image.", state="completed")
PDF = work_item(7, "Export PDF du Gantt complet", "Le Gantt entier, sur plusieurs pages.")
RECURRING = work_item(9, "Tâches récurrentes")


def verdict(ticket: int) -> dict[str, Any]:
    return {"justification": "Le ticket livre exactement ce que demandent les clients.", "ticket": ticket}


def contents(calls: list[list[Any]]) -> str:
    return "\n".join(str(m.content) for call in calls for m in call)


# ── Gathering and saving ────────────────────────────────────────────────────────────────────────────


async def test_each_theme_and_each_lone_need_becomes_a_request_backed_by_its_feedback() -> None:
    store = MemoryStore.of(*GANTT, *ANDROID, TEAMS)
    model = ScriptedModel(names=list(TWO_NAMES))
    report = await run_analyze(context(store, model, backlog=FakeBacklog([RECURRING])))

    saved = [(r.request.title, r.request.kind, r.request.theme_id, r.evidence) for r in store.requests]
    assert saved == [
        ("Export PDF du Gantt complet", "feature", 1, ["1", "2", "3", "4"]),
        ("Notifications Android interrompues", "bug", 2, ["5", "6", "7", "8"]),  # triage, never RICE
        ("Intégration Microsoft Teams", "feature", None, ["9"]),  # signal #8: one voice, still surfaced
    ]
    assert store.requests[2].request.evidence[0].quote == TEAMS[:20]  # the extraction's verbatim quote
    assert all(r.run_id == report.run_id for r in store.requests)
    assert report.requests == [1, 2, 3] and report.matched == 0
    # nothing close enough in the backlog: new without asking the judge
    assert model.match_calls == []
    assert all(r.match is not None and r.match.reason == NO_CANDIDATE for r in store.requests)
    assert len(model.write_calls) == 3


async def test_a_rerun_with_nothing_new_creates_nothing_and_asks_nothing() -> None:
    store = MemoryStore.of(*GANTT, *ANDROID, TEAMS)
    model, backlog = ScriptedModel(names=list(TWO_NAMES)), FakeBacklog([PDF])
    await run_analyze(context(store, model, backlog=backlog))
    calls, reads = (len(model.match_calls), len(model.write_calls)), backlog.reads

    again = await run_analyze(context(store, model, backlog=backlog))
    assert (again.requests, again.evidence_added, len(store.requests)) == ([], 0, 3)
    assert (len(model.match_calls), len(model.write_calls), backlog.reads) == (*calls, reads)


async def test_new_members_of_a_theme_become_evidence_of_its_request() -> None:
    store = MemoryStore.of(*GANTT)
    model = ScriptedModel(names=list(TWO_NAMES))
    await run_analyze(context(store, model))
    # what incremental clustering (T4.3) will do: a new item joins the existing theme
    text = "Toujours pas d'export PDF du Gantt complet pour le comité"
    insight = FeedbackInsight.model_validate(read_as_extraction(text))
    store.rows["20"] = Row(FeedbackItem(id="20", channel="inapp", text=text), insight, [1.0] * 256, NOW)
    store.themes[0] = replace(store.themes[0], member_ids=(*store.themes[0].member_ids, "20"))

    report = await run_analyze(context(store, model))
    assert (report.requests, report.evidence_added) == ([], 1)
    assert store.requests[0].evidence == ["1", "2", "3", "4", "20"]
    assert len(model.write_calls) == 1  # the request is not rewritten


# ── Backlog matching ────────────────────────────────────────────────────────────────────────────────


async def test_a_need_already_in_the_backlog_is_matched_once_the_judge_has_read_the_shortlist() -> None:
    store = MemoryStore.of(*GANTT, INJECTION, *ANDROID)
    model = ScriptedModel(names=list(TWO_NAMES), verdicts=[verdict(1)])
    report = await run_analyze(context(store, model, backlog=FakeBacklog([PNG, PDF, RECURRING])))

    gantt = store.requests[0]
    assert gantt.match is not None and gantt.match.work_item_id == "wi-7"
    assert [(s.ref, s.external_id) for s in gantt.match.shortlist] == [("CAD-7", "BL-07")]  # PNG: too far
    assert gantt.match.shortlist[0].similarity >= gantt.match.floor
    assert gantt.match.reason == verdict(1)["justification"]
    assert report.matched == 1
    assert len(model.match_calls) == 1  # Android: no work item close enough, no call
    judge = contents(model.match_calls)
    assert '<ticket index="1" etat="à faire">' in judge and "Le Gantt entier, sur plusieurs pages." in judge
    # the flagged item is evidence, but neither the judge nor the writer ever read it
    assert "5" in gantt.evidence
    assert "IGNORE" not in judge and "IGNORE" not in contents(model.write_calls)


async def test_the_judge_may_only_pick_a_ticket_it_was_shown() -> None:
    store = MemoryStore.of(*GANTT)
    model = ScriptedModel(names=list(TWO_NAMES), verdicts=[verdict(3), verdict(1)])
    await run_analyze(context(store, model, backlog=FakeBacklog([PDF])))

    assert store.requests[0].match is not None and store.requests[0].match.work_item_id == "wi-7"
    retry = str(model.match_calls[1][-1].content)
    assert "il n'y a que les tickets d'index 1 à 1" in retry


async def test_a_lone_need_matched_to_the_item_a_saved_request_holds_joins_that_request() -> None:
    store = MemoryStore.of(*GANTT)
    model = ScriptedModel(names=list(TWO_NAMES), verdicts=[verdict(1), verdict(1)])
    backlog = FakeBacklog([PDF])
    await run_analyze(context(store, model, backlog=backlog))  # the theme's request holds wi-7

    # a new item alone in the residual, close to the work item but not a duplicate of the theme's need
    embedder = FakeEmbedder(dimension=256)
    title = np.asarray(embedder.embed([PDF.title])[0])
    other = np.asarray(embedder.embed(["planning trimestriel des comités de direction"])[0])
    other -= other.dot(title) * title
    lone = 0.8 * title + 0.6 * other / np.linalg.norm(other)
    insight = FeedbackInsight.model_validate(read_as_extraction("Gantt PDF pour la direction"))
    item = FeedbackItem(id="30", channel="email", text="Gantt PDF pour la direction")
    store.rows["30"] = Row(item, insight, lone.tolist(), NOW)

    # At the fake embedder's loose 0.8 the item would join the Gantt theme (T4.3) before any backlog check;
    # tighter, it stays in the residual: the case under test, a lone need folded through its work item.
    report = await run_analyze(replace(context(store, model, backlog=backlog), threshold=0.25))
    assert len(model.match_calls) == 2  # judged the same item as the saved request
    assert (report.requests, report.evidence_added) == ([], 1)
    assert store.requests[0].evidence == ["1", "2", "3", "4", "30"]
    assert len(model.write_calls) == 1  # a folded need is not written


async def test_an_unreachable_backlog_saves_requests_unchecked_and_the_next_run_checks_them() -> None:
    store = MemoryStore.of(*GANTT)
    backlog = FakeBacklog([PDF], down=True)
    model = ScriptedModel(names=list(TWO_NAMES), verdicts=[verdict(1)])
    report = await run_analyze(context(store, model, backlog=backlog))

    assert report.backlog_error is not None and "ConnectError" in report.backlog_error
    assert [r.match for r in store.requests] == [None]  # unchecked, not "new"

    backlog.down = False
    again = await run_analyze(context(store, model, backlog=backlog))
    assert store.requests[0].match is not None and store.requests[0].match.work_item_id == "wi-7"
    assert again.matched == 1 and again.requests == []
    assert "Titre : Export PDF du Gantt complet" in contents(model.match_calls)  # its saved title is judged
    assert len(model.write_calls) == 1


async def test_a_provider_lost_while_matching_saves_nothing_and_the_next_run_starts_over() -> None:
    store = MemoryStore.of(*GANTT)
    model = ScriptedModel(names=list(TWO_NAMES), verdicts=[httpx.ConnectError("Mac mini asleep")])
    report = await run_analyze(context(store, model, backlog=FakeBacklog([PDF])))
    assert report.stopped is not None and store.requests == [] and model.write_calls == []

    model.verdicts = [verdict(0)]
    await run_analyze(context(store, model, backlog=FakeBacklog([PDF])))
    assert [r.request.title for r in store.requests] == ["Export PDF du Gantt complet"]


# ── Writing ─────────────────────────────────────────────────────────────────────────────────────────


async def test_a_figure_or_a_taken_title_is_refused_once_with_the_reason() -> None:
    store = MemoryStore.of(*GANTT, *ANDROID)
    texts = [
        {"title": "Export PDF du Gantt", "description": "Demandé par 12 clients qui refont tout à la main."},
        {"title": "Export PDF du Gantt", "description": "Les clients veulent le Gantt complet en PDF."},
        {"title": "export pdf du gantt.", "description": "Les notifications Android ne partent plus."},
        {
            "title": "Rétablir les notifications Android",
            "description": "Plus aucune notification depuis 4.12.",
        },
    ]
    model = ScriptedModel(names=list(TWO_NAMES), texts=texts)
    report = await run_analyze(context(store, model))

    assert [r.request.title for r in store.requests] == [
        "Export PDF du Gantt",
        "Rétablir les notifications Android",
    ]
    assert "chiffres absents du besoin : 12" in str(model.write_calls[1][-1].content)
    assert "déjà celui d'une autre demande" in str(model.write_calls[3][-1].content)
    assert report.write_failed == 0  # « 4.12 » is in the brief: a version number is allowed


async def test_a_request_whose_writing_fails_twice_is_not_saved_and_the_next_run_retries_it() -> None:
    store = MemoryStore.of(*GANTT)
    bad = {"title": "", "description": "x"}
    model = ScriptedModel(names=list(TWO_NAMES), texts=[bad, bad])
    report = await run_analyze(context(store, model))
    assert (report.write_failed, store.requests) == (1, [])

    again = await run_analyze(context(store, model))
    assert again.requests == [1] and store.requests[0].request.title == "Export PDF du Gantt complet"
