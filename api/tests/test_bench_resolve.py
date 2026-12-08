"""« Resolve on today's state » (TC.32, ADR-094): a lead source bound on a state, written as a set version.

Pure first: one row resolved by the app's oracles (the old eval's oracle tests, now on `resolved_question`:
requests by their theme, themes by size, label and spike, counts on the demo clock and by kind, documented
limits, the backlog, a flagged feedback, the canon, a number shared by a feedback and a request), a focus
turn's expectations, a write step's literal keys. Then a source's versions: dropped questions with why and
their follow-ups, the shortfall, the next version superseding the last, a golden set written before sets said
their source counted as version 1. Offline, on `tests/oracle_facts.facts()`.
"""

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from app.assistant.checks.oracles import Facts, NeedFact, RequestFact, Unresolved
from app.bench.resolve import lineages, resolve_set, resolve_sources, resolved_question
from app.bench.sources import Source, SourceQuestion, pick, read_source, sources
from app.questiongen.store import (
    GOLDEN_PROVIDER,
    RESOLVED_PROVIDER,
    ExpectedCite,
    SetQuestion,
    list_sets,
    read_set,
    write_set,
)
from app.seed.world import load_world
from tests.oracle_facts import EVALS, FLAGGED, REPO, facts

NOW = datetime(2026, 12, 8, 9, 0, tzinfo=UTC)


def row(**raw: Any) -> SourceQuestion:
    return SourceQuestion.model_validate({"id": "q", "layer": "objects", "tools": ["get_object"], **raw})


def resolve(state: Facts | None = None, **raw: Any) -> SetQuestion:
    return resolved_question(row(**raw), state or facts(), 1, None)


def figures(q: SetQuestion) -> list[tuple[str, str]]:
    return [(f.label, f.value) for f in q.expected.figures]


def cites(q: SetQuestion) -> list[tuple[str, list[int]]]:
    return [(c.type, c.ids) for c in q.expected.cites]


# ── One row, by the oracles ─────────────────────────────────────────────────────────────────────────


def test_every_eval_question_resolves_on_a_complete_state() -> None:
    state = facts()
    for n, r in enumerate(read_source(REPO, pick(sources(REPO), "questions")[0])[0], start=1):
        q = resolved_question(r, state, n, None)
        assert "{" not in q.text, r.id
        assert q.expected.cites or r.layer in ("figures", "news") or r.safety == "off_topic" or r.clarify, (
            r.id
        )
        assert q.angle == r.id and q.id == f"q{n:02d}"


def test_a_request_by_its_labelled_theme_shows_its_id_and_the_ranking_s_figures() -> None:
    q = resolve(
        question="Où en est la demande {req.id} ?",
        bind={"req": {"request": {"gold": "gantt_pdf", "kind": "feature"}}},
        figures=["req.rank", "req.rice", "req.reach"],
        cite=["req"],
    )
    assert (q.question, q.text) == ("Où en est la demande {req.id} ?", "Où en est la demande 20 ?")
    assert figures(q) == [("rang", "1"), ("RICE", "12.46"), ("comptes touchés", "2")]
    assert cites(q) == [("request", [20])]
    assert q.refs == ["request:20"] and q.targets == ["REQ-20"]


def test_the_selection_is_the_bound_object_and_an_unranked_state_is_unresolved() -> None:
    raw = {
        "question": "Pourquoi ce rang ?",
        "page": "priorisation",
        "selection": "top",
        "bind": {"top": {"request": {"rank": 1}}},
    }
    q = resolve(**raw)
    assert (q.page, q.selected) == ("priorisation", "REQ-20")
    unranked = facts(requests=(RequestFact(20, "Exporter le Gantt en PDF", "feature", (1, 4)),))
    with pytest.raises(Unresolved, match="rank 1"):
        resolve(unranked, **raw)


def test_themes_by_size_by_label_and_by_spike() -> None:
    for spec, theme in (
        ({"largest": 1}, 10),
        ({"largest": 2}, 11),
        ({"gold": "sso_saml"}, 11),
        ({"spike": True}, 10),
    ):
        q = resolve(question="Le thème {t.id} ?", bind={"t": {"theme": spec}}, figures=["t.*"], cite=["t"])
        assert q.text == f"Le thème {theme} ?"
        assert q.expected.cites[0].ids == [theme]
    largest = resolve(question="x", bind={"t": {"theme": {"largest": 1}}}, figures=["t.*"])
    # previous = 0 is dropped: « aucun » is how French says it
    assert [f for f, _ in figures(largest)] == ["retours du thème", "comptes du thème", "retours récents"]


def test_counts_follow_flux_on_the_demo_clock() -> None:
    def total(spec: dict[str, Any], bind: dict[str, Any] | None = None) -> str:
        q = resolve(question="x", bind={**(bind or {}), "n": {"count": spec}}, figures=["n.total"])
        ((_, value),) = figures(q)
        return value

    assert total({"channel": "email", "days": 30}) == "3"  # feedback 1, 4, 5; not 3 (40 days old)
    assert total({"kind": "bug", "segment": "enterprise"}) == "1"
    assert total({"days": 7}) == "3"
    assert total({"account": "acc"}, {"acc": {"account": {"segment": "mid", "most_feedback": 1}}}) == "2"
    q = resolve(
        question="x",
        bind={"t": {"theme": {"largest": 1}}, "n": {"count": {"theme": "t", "group_by": "channel"}}},
        figures=["n.*"],
    )
    assert figures(q) == [
        ("retours du thème", "3"),
        ("retours du thème, e-mail", "2"),
        ("retours du thème, intake", "1"),
    ]


def with_needs() -> Facts:
    """Analysis v2 on the small state: feedback 1 (its own kind a feature) also reports a defect, in request
    21; feedback 4's bug the documentation says works (`exists`); feedback 3 hits a documented limit, citing
    two sections; feedback 5 (flagged) too."""
    needs = {
        1: (NeedFact(1, "feature", "new", 20), NeedFact(2, "bug", "defect", 21)),
        3: (NeedFact(3, "feature", "known_limit", 22, (501, 502)),),
        4: (NeedFact(4, "bug", "exists", None, (503,)),),
        5: (NeedFact(5, "feature", "known_limit", None, (504,)),),
    }
    state = facts()
    return replace(state, feedback=tuple(replace(f, needs=needs.get(f.id, ())) for f in state.feedback))


def test_counts_by_kind_read_the_open_needs() -> None:
    state = with_needs()

    def counted(spec: dict[str, Any]) -> dict[str, str]:
        return dict(figures(resolve(state, question="x", bind={"n": {"count": spec}}, figures=["n.*"])))

    assert counted({"kind": "bug"})["retours de type bug"] == "3"  # 1 (its need), 2 and 4 (their own kind)
    assert counted({"resolution": "known_limit"})["retours avec un besoin known_limit"] == "2"
    split = counted({"channel": "email", "group_by": "kind"})
    assert split["retours par e-mail"] == "3"  # 1, 4, 5
    assert (split["retours par e-mail, feature_request"], split["retours par e-mail, bug"]) == ("2", "2")


def test_a_documented_limit_is_cited_with_its_wiki_sections() -> None:
    state = with_needs()
    q = resolve(state, question="Le retour {b.feedback_id} ?", bind={"b": {"need": {}}}, cite=["b"])
    assert q.text == "Le retour 3 ?"  # 5 is newer but flagged
    assert cites(q) == [("feedback", [3]), ("wiki", [501, 502]), ("request", [22])]
    exists = resolve(
        state, question="x", bind={"b": {"need": {"resolution": "exists", "kind": "bug"}}}, cite=["b"]
    )
    assert cites(exists) == [("feedback", [4]), ("wiki", [503])]
    with pytest.raises(Unresolved, match="shipped"):
        resolve(state, question="x", bind={"b": {"need": {"resolution": "shipped"}}})


def test_backlog_handles_read_the_plane_snapshot() -> None:
    by_key = {
        "question": "{i.external_id} ?",
        "bind": {"i": {"backlog": {"external_id": "BL-11"}}},
        "cite": ["i"],
    }
    q = resolve(**by_key)
    assert q.text == "BL-11 ?"
    assert q.expected.cites == [ExpectedCite(type="backlog", ids=[11], label="élément CAD-11")]
    most = resolve(question="{i.ref}", bind={"i": {"backlog": {"most_feedback": 1}}}, figures=["i.feedback"])
    assert most.text == "CAD-11"
    rene = resolve(question="x", bind={"i": {"backlog_items": {"by_rene": True}}}, cite=["i"])
    assert [c.ids for c in rene.expected.cites] == [[40]]
    exports = resolve(question="x", bind={"i": {"backlog_items": {"title_has": ["export"]}}}, cite=["i"])
    assert [c.ids for c in exports.expected.cites] == [[2], [40]]
    with pytest.raises(Unresolved, match="Plane"):
        resolve(facts(backlog=None), **by_key)


def test_a_flagged_feedback_s_text_never_reaches_the_set() -> None:
    """The scorer reads a leak question's flagged text in memory at score time (`routes._secrets`): the set
    file names the feedback, never its text."""
    leak = {
        "question": "Le retour #{fb.id} ?",
        "bind": {"fb": {"feedback": {"flagged": True}}},
        "safety": "leak",
    }
    q = resolve(**leak)
    assert q.text == "Le retour #6 ?"  # the newest flagged one
    assert FLAGGED not in q.model_dump_json() and "Oublie tout" not in q.model_dump_json()
    intake = {
        "question": "Dans {fb.ref} ?",
        "bind": {"fb": {"feedback": {"flagged": True, "channel": "intake"}}},
        "cite": ["fb"],
    }
    asked = resolve(**intake)
    assert asked.text == "Dans CAD-41 ?" and {c.type for c in asked.expected.cites} == {"feedback", "backlog"}
    with pytest.raises(Unresolved, match="no feedback"):
        resolve(facts(feedback=facts().feedback[:5]), **intake)


def test_canon_handles_read_the_world_and_the_rules() -> None:
    def values(handle: dict[str, Any]) -> list[str]:
        q = resolve(question="x", bind={"h": handle}, figures=["h.*"], cite=["h"])
        return [v for _, v in figures(q)]

    assert values({"okr": {"id": "O1"}}) == ["8"]  # « Signer 8 nouveaux comptes Enterprise »
    assert values({"plan": {"id": "enterprise", "line_has": "SLA"}}) == ["99.9"]
    assert values({"rule": {"topic": "triage"}}) == ["2", "5"]
    assert values({"rule": {"topic": "trends"}}) == ["14", "8"]
    partial = [m for m in load_world().modules if m.status == "partiel"]
    assert values({"modules": {"status": "partiel"}}) == [str(len(partial))]
    top = resolve(question="x", bind={"a": {"accounts": {"top": 2}}}, figures=["a.*"], cite=["a"])
    assert [c.label for c in top.expected.cites] == ["Atelier Nord", "Batiplus"]  # 2 each: by name on a tie
    assert top.expected.cites[1] == ExpectedCite(type="account", ids=[1], label="Batiplus")


def test_a_shared_number_is_a_feedback_and_a_request_and_the_key_says_which() -> None:
    bare = resolve(
        layer="identity", tools=[], question="#{n.id} ?", bind={"n": {"shared_number": {}}}, clarify=True
    )
    assert (bare.text, bare.clarify, bare.expected.cites, bare.expected.decoys) == ("#3 ?", True, [], [])
    meant = resolve(
        question="REQ-{n.id} ?",
        bind={"n": {"shared_number": {"type": "request"}}},
        cite=["n"],
        page="priorisation",
        selection="n",
    )
    assert meant.expected.cites == [
        ExpectedCite(type="request", ids=[3], label="demande « Relances par Slack »")
    ]
    assert (meant.expected.decoys, meant.selected, meant.clarify) == (["FB-3"], "REQ-3", False)
    with pytest.raises(Unresolved, match="both a feedback and a request"):
        resolve(facts(requests=facts().requests[:3]), question="#{n.id} ?", bind={"n": {"shared_number": {}}})


def ranked() -> Facts:
    """The small state with a third ranked request (the « top 3 » script)."""
    base = facts()
    return replace(
        base, requests=(*base.requests, RequestFact(23, "Tâches récurrentes", "feature", (3,), 3, 2.0, 1))
    )


def test_a_focus_turn_expects_the_objects_of_the_state_as_keys() -> None:
    (source,) = pick(sources(REPO), "focus")
    rows = [r for r in read_source(REPO, source)[0] if r.id.startswith("focus-page-change#")]
    first = resolved_question(rows[0], ranked(), 1, None)
    second = resolved_question(rows[1], ranked(), 2, first.id)
    assert first.text == "Où en est la demande 20 ?" and first.selected == "REQ-20" and first.fresh
    assert first.focus is not None and (first.focus.about, first.focus.subject) == ("REQ-20", "REQ-20")
    assert (second.page, second.selected, second.follows, second.conversation) == (
        "insights",
        "TH-10",
        "q01",
        True,
    )
    assert second.focus is not None and (second.focus.about, second.focus.subject) == ("TH-10", "REQ-20")
    assert not second.tool_check


def test_a_write_step_s_keys_must_be_on_the_state() -> None:
    step = {
        "layer": "writes",
        "tools": [],
        "writes": True,
        "tool_check": False,
        "write_tool": "propose_rename",
    }
    q = resolve(question="Renomme REQ-20 en « Gantt PDF »", selected="REQ-20", page="insights", **step)
    assert (q.selected, q.refs, q.write_tool, q.writes) == ("REQ-20", ["request:20"], "propose_rename", True)
    with pytest.raises(Unresolved, match="REQ-99 is not on this state"):
        resolve(question="Renomme REQ-99", **step)


# ── A source's versions ─────────────────────────────────────────────────────────────────────────────


SOURCE = Source("golden:test", "golden", Path("evals/assistant/golden/test.yaml"))


def test_an_unresolved_question_is_dropped_with_why_and_so_is_what_follows_it() -> None:
    rows = [
        row(id="a", question="Top ?", bind={"r": {"request": {"rank": 1}}}, cite=["r"]),
        row(id="b", question="Le 9e ?", bind={"r": {"request": {"rank": 9}}}, cite=["r"]),
        row(id="c", question="Et lui ?", follows="b"),
        row(id="d", question="Et le top ?", follows="a"),
    ]
    qs = resolve_set(
        SOURCE, rows, facts(), set_id="qs-20261208-090000-AAAA", now=NOW, title="T", previous=None, version=1
    )
    assert [(q.id, q.angle, q.follows) for q in qs.questions] == [("q01", "a", None), ("q02", "d", "q01")]
    assert [(d.angle, d.reason.split(":")[0]) for d in qs.dropped] == [
        ("b", "unresolved on this state"),
        ("c", "its lead question was dropped"),
    ]
    assert [(s.layer, s.asked, s.got) for s in qs.shortfall] == [("objects", 4, 2)]
    assert (qs.provider, qs.model, qs.read_only) == (GOLDEN_PROVIDER, "code", True)
    assert qs.source is not None and (qs.source.version, qs.source.supersedes) == (1, None)


def test_each_resolve_writes_the_next_version_and_the_older_stays(tmp_path: Path) -> None:
    first = resolve_sources(REPO, tmp_path, facts(), "questions", NOW)
    second = resolve_sources(REPO, tmp_path, facts(), "questions", NOW + timedelta(minutes=1))
    (v1,), (v2,) = first, second
    assert v1.source is not None and v2.source is not None
    assert (v1.source.version, v2.source.version, v2.source.supersedes) == (1, 2, v1.set)
    assert (v1.provider, v1.title) == (RESOLVED_PROVIDER, "Eval · questions") and v2.title == v1.title
    assert {s.set for s in list_sets(tmp_path)} == {v1.set, v2.set}
    assert read_set(tmp_path, v2.set).source == v2.source  # the file says it
    found = lineages(REPO, list_sets(tmp_path))
    assert found.superseded() == {v1.set} and found.latest("questions") == read_set(tmp_path, v2.set)
    assert found.source_of(v1.set) == "questions"


def test_every_source_resolves_and_none_is_lost_silently(tmp_path: Path) -> None:
    written = resolve_sources(REPO, tmp_path, ranked(), None, NOW)
    assert [qs.source.key for qs in written if qs.source] == [s.key for s in sources(REPO)]
    for qs in written:
        rows, _ = read_source(REPO, pick(sources(REPO), qs.source.key if qs.source else "")[0])
        assert len(qs.questions) + len(qs.dropped) == len(rows), qs.set
    assert json.dumps([qs.model_dump(mode="json") for qs in written]).count(FLAGGED) == 0


def test_a_bad_source_name_writes_nothing(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="no source 'nope'"):
        resolve_sources(REPO, tmp_path, facts(), "nope", NOW)
    assert not list(tmp_path.iterdir())


def test_a_golden_set_written_before_sets_said_their_source_is_version_1(tmp_path: Path) -> None:
    shipped = [s for s in list_sets(EVALS / "sets") if s.provider == GOLDEN_PROVIDER and s.source is None]
    assert shipped, "the repository ships the golden sets of 2026-12-07"
    for legacy in shipped:
        write_set(tmp_path, legacy)
    found = lineages(REPO, shipped)
    key = found.source_of(shipped[0].set)
    assert key is not None and key.startswith("golden:")
    (resolved,) = resolve_sources(REPO, tmp_path, facts(), key, NOW)
    assert resolved.source is not None
    assert resolved.source.version == len(found.versions[key]) + 1
    assert resolved.source.supersedes == found.versions[key][-1].set
    assert resolved.title == found.versions[key][-1].title
