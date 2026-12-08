"""Requests in the `analyze` graph (T4.4, TU.8): gather → match → write → save, offline.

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
from app.graphs.request_match import NO_CANDIDATE
from tests.test_analyze_graph import (
    ANDROID,
    GANTT,
    INJECTION,
    NOW,
    TEAMS,
    TWO_NAMES,
    DownEmbedder,
    FakeBacklog,
    MemoryStore,
    Row,
    ScriptedModel,
    context,
    judged,
    pick,
    read_as_extraction,
    work_item,
    written,
)

pytestmark = pytest.mark.anyio

PNG = work_item(2, "Exporter la vue Gantt en image PNG", "La zone affichée, en image.", state="completed")
PDF = work_item(7, "Export PDF du Gantt complet", "Le Gantt entier, sur plusieurs pages.")
RECURRING = work_item(9, "Tâches récurrentes")


def verdict(ticket: int) -> Any:
    """The judge says ticket `ticket` (1-based) is the same need, every other one different; 0: none."""
    return pick(ticket)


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


# ── A theme's two requests (TU.8) ───────────────────────────────────────────────────────────────────

# Bug reports that cluster with the Gantt asks (same words), read as bugs by the scripted extraction.
GANTT_BUGS = [
    "Export PDF du Gantt complet pour le comité de pilotage, il plante",
    "Il nous faut le Gantt complet en PDF pour le comité, il plante",
]


def gantt_with_bugs(*accounts: str) -> MemoryStore:
    store = MemoryStore.of(*GANTT, *GANTT_BUGS)
    store.accounts = {"5": accounts[0], "6": accounts[-1]}
    return store


async def test_a_theme_s_bug_reports_from_two_accounts_become_a_bug_request_of_their_own() -> None:
    store = gantt_with_bugs("ACC-01", "ACC-02")
    bug_text = {
        "title": "Corriger le plantage de l'export PDF du Gantt",
        "description": "L'export PDF du Gantt plante pour les clients.",
    }
    model = ScriptedModel(
        names=list(TWO_NAMES), texts=[written("Thème : Export PDF du Gantt complet"), bug_text]
    )
    report = await run_analyze(context(store, model))

    assert len(store.themes) == 1  # one theme: the asks and the reports are about the same Gantt export
    saved = [(r.request.kind, r.request.theme_id, r.evidence) for r in store.requests]
    assert saved == [("feature", 1, ["1", "2", "3", "4"]), ("bug", 1, ["5", "6"])]
    assert store.requests[1].request.title == "Corriger le plantage de l'export PDF du Gantt"
    assert report.requests == [1, 2] and len(model.write_calls) == 2
    # each is written knowing its kind, from its own evidence only
    feature_brief, bug_brief = (str(call[1].content) for call in model.write_calls)
    assert "Type : demande de fonctionnalité" in feature_brief and "Besoins exprimés" in feature_brief
    assert "Type : bug" in bug_brief and "Besoins exprimés" not in bug_brief  # bug reports list no need


async def test_bug_reports_of_one_account_stay_with_the_feature_kind_request() -> None:
    store = gantt_with_bugs("ACC-01")
    await run_analyze(context(store, ScriptedModel(names=list(TWO_NAMES))))

    saved = [(r.request.kind, r.request.theme_id, r.evidence) for r in store.requests]
    assert saved == [("feature", 1, ["1", "2", "3", "4", "5", "6"])]  # set aside by scoring (reason `bug`)


async def test_the_threshold_is_read_from_the_context() -> None:
    store = gantt_with_bugs("ACC-01", "ACC-02")
    await run_analyze(replace(context(store, ScriptedModel(names=list(TWO_NAMES))), bug_min_accounts=3))
    assert [r.request.kind for r in store.requests] == ["feature"]


# ── Backlog matching ────────────────────────────────────────────────────────────────────────────────


async def test_a_need_already_in_the_backlog_is_matched_once_the_judge_has_read_the_shortlist() -> None:
    store = MemoryStore.of(*GANTT, INJECTION, *ANDROID)
    model = ScriptedModel(names=list(TWO_NAMES), verdicts=[verdict(1)])
    report = await run_analyze(context(store, model, backlog=FakeBacklog([PNG, PDF, RECURRING])))

    gantt = store.requests[0]
    assert gantt.match is not None and gantt.match.work_item_id == "wi-7"
    assert [(s.ref, s.external_id) for s in gantt.match.shortlist] == [("CAD-7", "BL-07")]  # PNG: too far
    assert gantt.match.shortlist[0].similarity >= gantt.match.floor
    assert gantt.match.reason == "Le ticket 1 livré, au regard du besoin."  # the matched ticket's reason
    assert [(j.id, j.relation) for j in gantt.match.relations] == [("wi-7", "meme_besoin")]
    assert gantt.match.prompt == "match_to_backlog v3" and gantt.match.need
    assert report.matched == 1
    assert len(model.match_calls) == 1  # Android: no work item close enough, no call
    judge = contents(model.match_calls)
    assert '<ticket index="1" etat="à faire">' in judge and "Le Gantt entier, sur plusieurs pages." in judge
    # the flagged item is evidence, but neither the judge nor the writer ever read it
    assert "5" in gantt.evidence
    assert "IGNORE" not in judge and "IGNORE" not in contents(model.write_calls)


async def test_the_judge_must_judge_every_ticket_it_was_shown_once() -> None:
    store = MemoryStore.of(*GANTT)
    wrong = judged("meme_besoin", "different", "different")  # three verdicts for the one ticket shown
    model = ScriptedModel(names=list(TWO_NAMES), verdicts=[wrong, verdict(1)])
    await run_analyze(context(store, model, backlog=FakeBacklog([PDF])))

    assert store.requests[0].match is not None and store.requests[0].match.work_item_id == "wi-7"
    retry = str(model.match_calls[1][-1].content)
    assert "il faut un avis par ticket reçu, index 1 à 1" in retry and "inconnus [2, 3]" in retry


async def test_a_ticket_covering_the_need_is_a_match_a_tie_is_left_to_the_po() -> None:
    other = work_item(8, "Export PDF du Gantt complet et du calendrier")
    store = MemoryStore.of(*GANTT)
    model = ScriptedModel(names=list(TWO_NAMES), verdicts=[judged("couvre", "voisin")])
    await run_analyze(context(store, model, backlog=FakeBacklog([PDF, other])))
    match = store.requests[0].match
    assert match is not None and match.work_item_id == match.shortlist[0].id  # « couvre » counts (owner)

    store = MemoryStore.of(*GANTT)
    model = ScriptedModel(names=list(TWO_NAMES), verdicts=[judged("meme_besoin", "meme_besoin")])
    await run_analyze(context(store, model, backlog=FakeBacklog([PDF, other])))
    match = store.requests[0].match
    assert match is not None and match.work_item_id is None  # two same needs: code does not choose
    assert "c'est à la PO de choisir" in match.reason and "CAD-7" in match.reason


# ── The parent hint (TR.2) ──────────────────────────────────────────────────────────────────────────


async def test_a_reply_under_a_ticket_far_from_its_title_shows_that_ticket_with_the_count() -> None:
    reply = "Pareil chez nous, toujours d'actualité ?"
    store = MemoryStore.of(*GANTT)
    model = ScriptedModel(names=list(TWO_NAMES), verdicts=[verdict(1), verdict(1)])
    backlog = FakeBacklog([PDF, work_item(9, "Tâches récurrentes", comments=["10"])])
    await run_analyze(context(store, model, backlog=backlog))  # the Gantt theme: no comment, no hint
    assert "Indice :" not in str(model.match_calls[0][1].content)

    insight = FeedbackInsight.model_validate(
        read_as_extraction(reply) | {"feature_requests": ["Même besoin que le ticket"]}
    )
    far = [0.0] * 255 + [
        1.0
    ]  # far from the Gantt theme and from every title: only the hint can show a ticket
    store.rows["10"] = Row(FeedbackItem(id="10", channel="comment", text=reply), insight, far, NOW)
    await run_analyze(replace(context(store, model, backlog=backlog), threshold=0.25))

    judge = str(model.match_calls[-1][1].content)
    assert '<ticket index="1" etat="à faire">\nTitre : Tâches récurrentes' in judge
    assert "Indice : 1 des 1 retours de cette demande sont des commentaires sous ce ticket." in judge
    lone = store.requests[-1]
    assert lone.match is not None and lone.match.work_item_id == "wi-9"  # the judge read it as a « +1 »
    assert [(s.ref, s.under, s.hinted) for s in lone.match.shortlist] == [("CAD-9", 1, True)]


async def test_off_label_comments_in_a_theme_show_their_ticket_but_the_judge_still_decides() -> None:
    # Two of the four Gantt PDF items are comments under the PNG export, to say it is not enough (the seed's
    # Gantt PDF comments under BL-02): the hint is shown, the judge calls it a neighbour, the request is new.
    store = MemoryStore.of(*GANTT)
    for fid in ("1", "2"):
        row = store.rows[fid]
        store.rows[fid] = replace(row, item=row.item.model_copy(update={"channel": "comment"}))
    png = work_item(2, "Exporter la vue Gantt en image PNG", state="completed", comments=["1", "2"])
    model = ScriptedModel(names=list(TWO_NAMES), verdicts=[pick(1, "voisin")])
    await run_analyze(context(store, model, backlog=FakeBacklog([png, RECURRING])))

    assert "Indice : 2 des 4 retours de cette demande sont des commentaires sous ce ticket." in contents(
        model.match_calls
    )
    match = store.requests[0].match
    assert match is not None and match.work_item_id is None
    assert [(s.ref, s.under) for s in match.shortlist] == [("CAD-2", 2)]
    assert match.reason.startswith("Aucun ticket ne répond à ce besoin. CAD-2 : ")


async def test_the_run_reports_each_draft_s_decision_before_the_fold() -> None:
    store = MemoryStore.of(*GANTT, TEAMS)
    model = ScriptedModel(names=list(TWO_NAMES), verdicts=[verdict(1)])
    report = await run_analyze(context(store, model, backlog=FakeBacklog([PDF])))
    assert [(d.key, d.evidence, d.work_item_id, d.shortlist) for d in report.drafts] == [
        ("theme-1", ["1", "2", "3", "4"], "wi-7", ["wi-7"]),
        ("single-5", ["5"], None, []),
    ]
    assert store.runs[report.run_id]["stats"]["drafts"][0]["key"] == "theme-1"  # kept in the run's stats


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


async def test_the_model_server_off_while_matching_saves_requests_unchecked() -> None:
    store = MemoryStore.of(*GANTT)
    model = ScriptedModel(names=list(TWO_NAMES), verdicts=[verdict(1)])
    embedder = DownEmbedder(works_for=2)  # the feedback's text and need, then the backlog titles refused
    report = await run_analyze(replace(context(store, model, backlog=FakeBacklog([PDF])), embedder=embedder))

    assert report.backlog_error == "embeddings: the model server is unreachable (ConnectError)"
    assert [r.match for r in store.requests] == [None]  # unchecked: the next run checks it
    assert model.match_calls == []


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
