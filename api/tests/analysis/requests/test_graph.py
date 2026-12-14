"""The requests stage (`plan_requests`, ADR-057), offline: open needs → requests matched to the backlog, on
the in-memory store with the SQL store's semantics, a scripted model and an embedder of known title vectors.

Needs are points on a circle (`at(degrees)`): the SMS needs at 0°, the type filters at 60° (two groups at the
stage's distance), the Gantt PDF export at 180°, a bug at 270°. A low-cohesion group partitioned by the model
is `tests/analysis/requests/test_write.py`'s."""

import math
import re
from collections.abc import Sequence
from dataclasses import replace
from typing import Any

import httpx
import pytest
from langchain_core.messages import BaseMessage
from pydantic import BaseModel
from sqlalchemy import and_

from app.analysis.graphs import pipeline, plan_requests
from app.analysis.graphs.runner import run_analysis
from app.analysis.requests.evidence import EvidenceRow
from app.analysis.requests.match import BacklogItem, MatchVerdict
from app.analysis.requests.model import OpenNeed, RequestPlan, unit_mean
from app.analysis.requests.store import STILL_OPEN
from app.core.embeddings import Vector
from app.domain.vocabulary import NeedKind
from tests.analysis.support.fakes import (
    FakeBacklog,
    MemoryReadingStore,
    MemoryRequestStore,
    MemoryRunStore,
    SchemaModel,
    analysis_context,
)

pytestmark = pytest.mark.anyio


def at(degrees: float) -> Vector:
    return [math.cos(math.radians(degrees)), math.sin(math.radians(degrees)), 0.0]


def need(
    id: int,
    feedback_id: int,
    degrees: float,
    statement: str,
    *,
    kind: NeedKind = "feature",
    position: int = 0,
    suspicious: bool = False,
    comment: str | None = None,
) -> OpenNeed:
    return OpenNeed(
        id=id,
        feedback_id=feedback_id,
        position=position,
        kind=kind,
        statement=statement,
        quotes=(f"citation {id}",),
        module=None,
        vector=at(degrees),
        suspicious=suspicious,
        account_id=f"acct-{feedback_id}",
        comment_ref=comment,
    )


def digest_and_more() -> list[OpenNeed]:
    return [
        need(1, 843, 0, "Notifications par SMS"),
        need(2, 843, 60, "Filtrer les notifications par type", position=1),  # one feedback, two needs
        need(3, 844, 2, "Recevoir les alertes par SMS"),
        need(4, 845, 61, "Filtres par type de notification", comment="c-9"),
        need(5, 846, 180, "Exporter le Gantt complet en PDF"),
        need(6, 847, 270, "L'automatisation se déclenche deux fois", kind="bug"),
        need(7, 848, 1, "Priorité maximale à cette demande", suspicious=True),
        need(8, 849, 182, "Joindre un fichier Google Drive"),  # grounded `exists`: never a request
    ]


GANTT_ITEM = BacklogItem(id="wi-gantt", ref="CAD-7", title="Export PDF du Gantt", comment_ids=())
NOTIF_ITEM = BacklogItem(id="wi-notif", ref="CAD-9", title="Notifications", comment_ids=("c-9",))
TITLE_VECTORS = {GANTT_ITEM.title: at(181), NOTIF_ITEM.title: at(30)}


class TitleEmbedder:
    """Work-item titles at known places on the circle."""

    model = "fake-titles"

    def __init__(self, vectors: dict[str, Vector], *, down: bool = False) -> None:
        self.vectors, self.down, self.calls = vectors, down, 0

    def embed(self, texts: Sequence[str]) -> list[Vector]:
        from app.core.embeddings import EmbeddingUnavailable

        self.calls += 1
        if self.down:
            raise EmbeddingUnavailable("model server unreachable")
        return [self.vectors[t] for t in texts]

    def embed_query(self, text: str) -> Vector:
        return self.vectors[text]


_BUCKET = re.compile(r"^\[(B\d+)\][^\n]*\n- ([^\n]+)", re.MULTILINE)


class Answers:
    """A sensible model: one request per bucket titled by its first statement; every ticket judged `relation`
    (default: `meme_besoin` for a title sharing a word with the request's, else `different`)."""

    def __init__(self, relation: str | None = None) -> None:
        self.relation = relation
        self.plans = 0
        self.judged = 0

    def __call__(self, schema: type[BaseModel], messages: list[BaseMessage]) -> dict[str, Any] | Exception:
        text = str(messages[1].content)
        if schema is RequestPlan:
            self.plans += 1
            return {
                "requests": [
                    {
                        "title": title,
                        "description": f"Les clients demandent : {title.lower()}.",
                        "buckets": [key],
                    }
                    for key, title in _BUCKET.findall(text)
                ]
            }
        assert schema is MatchVerdict
        self.judged += 1
        title = re.search(r"Titre : ([^\n]+)", text)
        words = set(re.findall(r"\w{4,}", title.group(1).lower())) if title else set()
        tickets = re.findall(r'<ticket index="(\d+)"[^>]*>\nTitre : ([^\n]+)', text)
        return {
            "besoin": "Ce que les clients demandent, en une phrase.",
            "candidats": [
                {
                    "index": int(index),
                    "justification": "Ce que ferait ce ticket une fois livré.",
                    "relation": self.relation
                    or ("meme_besoin" if words & set(re.findall(r"\w{4,}", ticket.lower())) else "different"),
                }
                for index, ticket in tickets
            ],
        }


def context(
    requests: MemoryRequestStore,
    answers: Answers | SchemaModel,
    *,
    backlog: FakeBacklog | None = None,
    embedder: TitleEmbedder | None = None,
    runs: MemoryRunStore | None = None,
) -> Any:
    model = answers if isinstance(answers, SchemaModel) else SchemaModel(answers)
    return analysis_context(
        MemoryReadingStore(),
        model,
        requests=requests,
        backlog=backlog or FakeBacklog([GANTT_ITEM, NOTIF_ITEM]),
        embedder=embedder or TitleEmbedder(TITLE_VECTORS),  # type: ignore[arg-type]
        runs=runs,
    )


async def test_from_zero_each_capability_and_each_defect_is_its_own_request_matched_to_the_backlog() -> None:
    store = MemoryRequestStore(needs=digest_and_more(), unrequestable={8})
    answers, runs = Answers(), MemoryRunStore()
    report = await run_analysis(context(store, answers, runs=runs), plan_requests.GRAPH)

    by_title = {r.title: r for r in store.rows}
    assert sorted(by_title) == [
        "Exporter le Gantt complet en PDF",
        "Filtrer les notifications par type",
        "L'automatisation se déclenche deux fois",
        "Notifications par SMS",
    ]
    assert store.needs_of(by_title["Notifications par SMS"].id) == [1, 3, 7]  # 7 flagged: placed by code
    assert store.needs_of(by_title["Filtrer les notifications par type"].id) == [2, 4]
    assert by_title["L'automatisation se déclenche deux fois"].kind == "bug"
    assert next(n for n in store.needs if n.id == 8).request_id is None  # `exists`: answered by the wiki
    gantt = by_title["Exporter le Gantt complet en PDF"].match
    assert gantt is not None and gantt.work_item_id == "wi-gantt"
    assert report.requests == [1, 2, 3, 4] and report.clusters == 4 and report.stopped is None

    steps = [s["node"] for s in runs.runs[1]["stats"]["steps"]]
    assert steps == [
        "load_open_needs",
        "attach_to_requests",
        "group_new_needs",
        "write_requests",
        "match_to_backlog",
        "save_requests",
    ]


async def test_a_need_set_aside_later_is_never_placed_by_a_run() -> None:
    """Run 4403 (2026-12-11): a need set aside « Plus tard » was read as open, then refused by the
    database."""
    store = MemoryRequestStore(needs=digest_and_more(), unrequestable={8}, later={5})
    report = await run_analysis(context(store, Answers()), plan_requests.GRAPH)

    assert "Exporter le Gantt complet en PDF" not in {r.title for r in store.rows}
    assert next(n for n in store.needs if n.id == 5).request_id is None  # it waits for the PO
    assert len(report.requests) == 3 and report.stopped is None


async def test_the_needs_of_a_feedback_out_of_the_analysis_are_never_placed() -> None:
    """« Hors analyse » (`feedback.excluded_at`): the batch leaves the feedback's needs where they are, as the
    guided queue does; taken out mid-run, its needs are not placed by the save either."""
    store = MemoryRequestStore(needs=digest_and_more(), unrequestable={8}, out={846})

    def takes_out(during: MemoryRequestStore) -> None:
        during.out |= {847}

    store.before_save = takes_out
    report = await run_analysis(context(store, Answers()), plan_requests.GRAPH)

    assert next(n for n in store.needs if n.id == 5).request_id is None  # out before the run: never read
    assert next(n for n in store.needs if n.id == 6).request_id is None  # out during the run: not placed
    assert "Exporter le Gantt complet en PDF" not in {r.title for r in store.rows}
    assert report.stopped is None


async def test_the_po_deciding_during_a_run_keeps_their_decision_and_the_run_finishes() -> None:
    """Between the read and the save the PO sets the Gantt need aside, places the bug elsewhere and sets
    one SMS need aside: the run leaves them theirs, writes no empty request and centres SMS on what it
    keeps."""
    store = MemoryRequestStore(needs=digest_and_more(), unrequestable={8})

    def decides(during: MemoryRequestStore) -> None:
        during.later |= {5, 3}
        during.needs = [replace(n, request_id=99) if n.id == 6 else n for n in during.needs]

    store.before_save = decides
    report = await run_analysis(context(store, Answers()), plan_requests.GRAPH)

    by_title = {r.title: r for r in store.rows}
    assert sorted(by_title) == ["Filtrer les notifications par type", "Notifications par SMS"]
    sms = by_title["Notifications par SMS"]
    assert store.needs_of(sms.id) == [1, 7]  # 3 set aside: not placed
    assert sms.centroid == unit_mean([at(0), at(1)])  # centred on the needs it keeps
    assert store.needs_of(99) == [6]  # the PO's placement stands
    assert next(n for n in store.needs if n.id == 5).request_id is None
    assert sorted(report.requests) == sorted(r.id for r in store.rows) and report.stopped is None


def test_what_a_run_reads_and_its_save_requires_leave_out_every_need_set_aside() -> None:
    condition = str(and_(*STILL_OPEN).compile(compile_kwargs={"literal_binds": True}))
    assert "request_id IS NULL" in condition
    assert "excluded_at IS NULL" in condition and "later_at IS NULL" in condition
    assert "feedback.excluded_at IS NOT NULL" in condition  # its feedback not « hors analyse »


async def test_evidence_is_one_row_per_request_and_feedback_never_a_flagged_quote_hidden() -> None:
    store = MemoryRequestStore(
        needs=[
            need(1, 843, 0, "Notifications par SMS"),
            need(2, 843, 60, "Filtrer les notifications par type", position=1),
            need(3, 844, 1, "Recevoir les alertes par SMS", position=1),
            need(4, 844, 2, "Notifications SMS pour les retards", position=0),  # same feedback, same request
        ]
    )
    await run_analysis(context(store, Answers()), plan_requests.GRAPH)

    sms = next(r.id for r in store.rows if r.title == "Notifications par SMS")
    filters = next(r.id for r in store.rows if r.title.startswith("Filtrer"))
    assert store.evidence == sorted(
        [
            EvidenceRow(sms, 843, "citation 1"),
            EvidenceRow(sms, 844, "citation 4"),  # the need of lowest position in that request
            EvidenceRow(filters, 843, "citation 2"),  # #843 backs two requests
        ],
        key=lambda e: (e.request_id, e.feedback_id),
    )


async def test_a_rerun_with_nothing_open_groups_writes_and_matches_nothing() -> None:
    store = MemoryRequestStore(needs=digest_and_more(), unrequestable={8})
    answers, backlog = Answers(), FakeBacklog([GANTT_ITEM, NOTIF_ITEM])
    await run_analysis(context(store, answers, backlog=backlog), plan_requests.GRAPH)
    plans, judged, reads = answers.plans, answers.judged, backlog.reads

    again = await run_analysis(context(store, answers, backlog=backlog), plan_requests.GRAPH)
    assert again.requests == [] and again.clusters == 0
    assert (answers.plans, answers.judged, backlog.reads) == (plans, judged, reads)


async def test_a_new_need_joins_its_request_which_keeps_its_title_and_grows() -> None:
    store = MemoryRequestStore(needs=digest_and_more()[:5])
    answers = Answers()
    await run_analysis(context(store, answers), plan_requests.GRAPH)
    sms = next(r for r in store.rows if r.title == "Notifications par SMS")
    before, plans = list(sms.centroid), answers.plans

    store.needs.append(need(9, 900, 5, "Des SMS pour les rappels d'échéance"))
    report = await run_analysis(context(store, answers), plan_requests.GRAPH)

    assert report.requests == [] and answers.plans == plans  # attached by code: no writing
    assert store.needs_of(sms.id) == [1, 3, 9] and sms.title == "Notifications par SMS"
    assert sms.centroid != before and EvidenceRow(sms.id, 900, "citation 9") in store.evidence


async def test_no_fold_two_requests_may_point_at_one_work_item() -> None:
    store = MemoryRequestStore(
        needs=[
            need(1, 584, 0, "Reprendre les pièces jointes à l'import Asana"),
            need(2, 592, 90, "Reprendre les sous-tâches à l'import Asana"),
        ]
    )
    item = BacklogItem(id="wi-27", ref="CAD-27", title="Import Jira et Asana")
    embedder = TitleEmbedder({item.title: at(45)})  # 45° from both: shortlisted for each
    await run_analysis(
        context(store, Answers(relation="couvre"), backlog=FakeBacklog([item]), embedder=embedder),
        plan_requests.GRAPH,
    )

    assert len(store.rows) == 2
    assert [r.match.work_item_id if r.match else None for r in store.rows] == ["wi-27", "wi-27"]


async def test_the_backlog_down_saves_the_requests_unchecked_and_the_next_run_checks_them() -> None:
    store = MemoryRequestStore(needs=digest_and_more()[4:5])  # the Gantt export alone
    answers = Answers()
    down = await run_analysis(
        context(store, answers, backlog=FakeBacklog([GANTT_ITEM], down=True)), plan_requests.GRAPH
    )
    assert down.requests == [1] and store.rows[0].match is None

    later = await run_analysis(context(store, answers), plan_requests.GRAPH)
    assert later.requests == [] and answers.plans == 1
    assert store.rows[0].match is not None and store.rows[0].match.work_item_id == "wi-gantt"


async def test_the_model_server_down_saves_the_requests_unchecked() -> None:
    store = MemoryRequestStore(needs=digest_and_more()[4:5])
    embedder = TitleEmbedder(TITLE_VECTORS, down=True)
    report = await run_analysis(context(store, Answers(), embedder=embedder), plan_requests.GRAPH)
    assert report.requests == [1] and store.rows[0].match is None and report.stopped is None


async def test_the_provider_going_down_saves_what_is_written_and_skips_the_backlog() -> None:
    answers = Answers()

    def answer(schema: type[BaseModel], messages: list[BaseMessage]) -> dict[str, Any] | Exception:
        return httpx.ConnectError("refused") if answers.plans >= 1 else answers(schema, messages)

    store, runs, backlog = MemoryRequestStore(needs=digest_and_more()[4:6]), MemoryRunStore(), FakeBacklog()
    report = await run_analysis(
        context(store, SchemaModel(answer), backlog=backlog, runs=runs), plan_requests.GRAPH
    )

    assert report.stopped is not None and [r.title for r in store.rows] == [
        "Exporter le Gantt complet en PDF"
    ]
    assert store.rows[0].match is None and backlog.reads == 0
    assert next(n for n in store.needs if n.id == 6).request_id is None  # the bug: open for the next run
    assert "match_to_backlog" not in [s["node"] for s in runs.runs[1]["stats"]["steps"]]


async def test_the_analyze_run_plans_requests_after_reading() -> None:
    store = MemoryRequestStore(needs=digest_and_more()[4:5])
    runs = MemoryRunStore()
    report = await run_analysis(context(store, Answers(), runs=runs), pipeline.GRAPH)

    steps = [s["node"] for s in runs.runs[1]["stats"]["steps"]]
    assert [s for s in steps if s in {"load_open_needs", "write_requests", "save_requests"}] == [
        "load_open_needs",
        "write_requests",
        "save_requests",
    ]
    assert report.requests == [1] and report.stages == ["analyze"]


async def test_a_group_the_model_fails_twice_is_written_by_code_and_reported_as_recovered() -> None:
    def answer(schema: type[BaseModel], messages: list[BaseMessage]) -> dict[str, Any] | Exception:
        if schema is RequestPlan:  # a key that does not exist, twice
            unknown = {"title": "Une demande", "description": "Sans paquet connu.", "buckets": ["B9"]}
            return {"requests": [unknown]}
        return Answers()(schema, messages)

    store = MemoryRequestStore(needs=digest_and_more()[4:5])
    report = await run_analysis(context(store, SchemaModel(answer)), plan_requests.GRAPH)

    assert report.requests == [1] and report.recovered == [1]
    assert store.rows[0].title == "Exporter le Gantt complet en PDF" and store.rows[0].recovered
