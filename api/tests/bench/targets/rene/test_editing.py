"""« Duplicate » and a copy's edits, and the console's routes on the bench's sets (TC.32, ADR-094).

Pure first: a copy of any set is the owner's (provider `copy`, `copy_of`, thread notes cleared); a question's
words become literal, its expected facts are checked as code reads them; a question is added numbered after
the last, removed unless another follows it; the lead's sets (golden, resolved) refuse every edit with why.
Then the routes, on a temp sets dir and the repository's sources read-only: the sources and their versions,
« Resolve on today's state » (201, 409 while a pipeline runs, 422 for a bad source), the sets list marking a
superseded version, « Duplicate », and the edits (409 on a lead set, 422 refused, 404 unknown). Offline.
"""

from collections.abc import Iterator
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.assistant.checks.oracles import Facts
from app.bench.routes.deps import get_sets_dir
from app.bench.sets import (
    COPY_PROVIDER,
    GOLDEN_PROVIDER,
    Expected,
    ExpectedCite,
    ExpectedFigure,
    QuestionSet,
    read_set,
    write_set,
)
from app.bench.targets.rene.editing import (
    CUSTOM_ANGLE,
    EditRefused,
    NewQuestion,
    QuestionEdit,
    add_question,
    duplicate,
    edit_question,
    refusal,
    remove_question,
)
from app.bench.targets.rene.resolve import resolve_sources
from app.bench.targets.rene.set_routes import get_repo_dir
from app.bench.targets.rene.wiring import get_facts_reader, get_pipeline_runners
from app.main import app
from app.runtime.graph_runs import GraphRunner
from tests.bench.support.sets import SET_ID, T0, question, question_set
from tests.bench.targets.rene.support import OFFLINE_RENE
from tests.support.oracle_facts import REPO, facts

COPY_ID = "qs-20261208-100000-C0P1"


def two() -> QuestionSet:
    qs = question_set(question("q01", "Combien de retours au thème 72 ?"), question("q02", "Et le 73 ?"))
    qs.questions[1] = qs.questions[1].model_copy(update={"follows": "q01", "conversation": True})
    qs.questions[0] = qs.questions[0].model_copy(update={"thread_id": "chat-" + "a" * 32})
    return qs


def copy_of(qs: QuestionSet) -> QuestionSet:
    return duplicate(qs, COPY_ID, T0 + timedelta(hours=1))


# ── Pure ────────────────────────────────────────────────────────────────────────────────────────────


def test_a_copy_is_the_owner_s_with_the_same_questions_and_no_thread_note() -> None:
    golden = two().model_copy(update={"provider": GOLDEN_PROVIDER, "title": "Golden · ranking"})
    assert refusal(golden) is not None
    copy = copy_of(golden)
    assert (copy.set, copy.provider, copy.copy_of, copy.title) == (
        COPY_ID,
        COPY_PROVIDER,
        SET_ID,
        "Copy of Golden · ranking",
    )
    assert not copy.read_only and refusal(copy) is None and copy.source is None
    assert [q.id for q in copy.questions] == ["q01", "q02"] and all(
        q.thread_id is None for q in copy.questions
    )
    assert copy.questions[1].follows == "q01"


def test_an_edited_question_is_literal_and_its_figures_are_read_as_code_reads_them() -> None:
    expected = Expected(
        figures=[ExpectedFigure(label="retours", value="16.0")],
        cites=[ExpectedCite(type="theme", ids=[72], label="thème 72")],
    )
    out = edit_question(
        copy_of(two()), "q01", QuestionEdit(text="  Combien au thème 72 ? ", expected=expected)
    )
    q = out.questions[0]
    assert (q.question, q.text) == ("Combien au thème 72 ?", "Combien au thème 72 ?")
    assert q.expected.figures == [ExpectedFigure(label="retours", value="16")]
    kept = edit_question(out, "q01", QuestionEdit(text="Autre ?"))
    assert kept.questions[0].expected == q.expected  # no `expected`: kept


@pytest.mark.parametrize(
    ("expected", "error"),
    [
        (Expected(figures=[ExpectedFigure(label="x", value="seize")]), "is not a number"),
        (Expected(cites=[ExpectedCite(type="planet", ids=[1], label="x")]), "not a type an answer cites"),
        (Expected(cites=[ExpectedCite(type="theme", ids=[], label="x")]), "name at least one id"),
        (Expected(cites=[ExpectedCite(type="account", ids=[1], label="po@example.test")]), "e-mail"),
    ],
)
def test_an_expected_fact_code_cannot_read_is_refused(expected: Expected, error: str) -> None:
    with pytest.raises(EditRefused, match=error):
        edit_question(copy_of(two()), "q01", QuestionEdit(text="?", expected=expected))


def test_a_question_added_is_numbered_after_the_last_and_judges_a_tool_only_when_named() -> None:
    out, added = add_question(copy_of(two()), NewQuestion(text="Le top 3 ?", follows="q02"))
    assert (added.id, added.angle, added.follows, added.conversation, added.tool_check) == (
        "q03",
        CUSTOM_ANGLE,
        "q02",
        True,
        False,
    )
    _, tooled = add_question(out, NewQuestion(text="Le top ?", tools=["get_ranking"]))
    assert (tooled.id, tooled.tool_check) == ("q04", True)
    with pytest.raises(EditRefused, match="not a question of the set"):
        add_question(out, NewQuestion(text="?", follows="q09"))


def test_a_question_another_follows_or_the_last_one_cannot_be_removed() -> None:
    copy = copy_of(two())
    with pytest.raises(EditRefused, match="q02 follow q01"):
        remove_question(copy, "q01")
    alone = remove_question(copy, "q02")
    assert [q.id for q in alone.questions] == ["q01"]
    with pytest.raises(EditRefused, match="at least one question"):
        remove_question(alone, "q01")
    with pytest.raises(KeyError):
        remove_question(copy, "q09")


def test_the_lead_s_sets_refuse_every_edit(tmp_path: Path) -> None:
    golden = two().model_copy(update={"provider": GOLDEN_PROVIDER})
    resolved = resolve_sources(REPO, tmp_path, facts(), "questions", T0)[0].qs
    for qs, why in ((golden, "golden set: read-only"), (resolved, "version 1 of questions, resolved")):
        for change in (
            lambda s: edit_question(s, "q01", QuestionEdit(text="?")),
            lambda s: add_question(s, NewQuestion(text="?")),
            lambda s: remove_question(s, "q02"),
        ):
            with pytest.raises(EditRefused, match=why):
                change(qs)


# ── The routes ──────────────────────────────────────────────────────────────────────────────────────


class Busy(GraphRunner):
    busy = True  # type: ignore[assignment]


@pytest.fixture
def client(tmp_path: Path) -> Iterator[tuple[TestClient, Path, dict[str, Any]]]:
    async def read() -> Facts:
        return knobs["state"]  # type: ignore[no-any-return]

    knobs: dict[str, Any] = {"runners": [], "state": facts()}
    write_set(tmp_path, two())
    app.dependency_overrides.update(
        {
            get_sets_dir: lambda: tmp_path,
            get_repo_dir: lambda: REPO,
            get_facts_reader: lambda: read,
            get_pipeline_runners: lambda: knobs["runners"],
            **OFFLINE_RENE,
        }
    )
    try:
        with TestClient(app) as test_client:
            yield test_client, tmp_path, knobs
    finally:
        app.dependency_overrides.clear()


def test_resolve_writes_each_source_s_next_version_and_the_list_shows_the_latest(
    client: tuple[TestClient, Path, dict[str, Any]],
) -> None:
    http, directory, knobs = client
    first = http.post("/console/question-sets/resolve", json={"source": "questions"})
    assert first.status_code == 201, first.text
    (made,) = first.json()
    assert (made["source"], made["version"], made["supersedes"], made["unchanged"]) == (
        "questions",
        1,
        None,
        False,
    )
    assert made["set"]["read_only"] and made["set"]["questions"] + len(made["dropped"]) == 38
    same = http.post("/console/question-sets/resolve", json={"source": "questions"}).json()[0]
    assert (same["unchanged"], same["version"], same["set"]["set"]) == (True, 1, made["set"]["set"])
    knobs["state"] = facts(runs={"analyze": 91, "prioritize": 47}, stories=())  # a reset: no story left
    again = http.post("/console/question-sets/resolve", json={"source": "questions"}).json()[0]
    assert (again["version"], again["supersedes"], again["unchanged"]) == (2, made["set"]["set"], False)

    listed = {s["set"]: s for s in http.get("/console/question-sets/sets").json()}
    assert listed[made["set"]["set"]]["superseded"] and not listed[again["set"]["set"]]["superseded"]
    assert not listed[SET_ID]["superseded"]  # a generated set has no source
    sources = {s["key"]: s for s in http.get("/console/question-sets/sources").json()}
    assert [v["version"] for v in sources["questions"]["versions"]] == [1, 2]
    assert sources["questions"]["questions"] == 38 and sources["focus"]["error"] is None
    assert read_set(directory, again["set"]["set"]).source is not None


def test_resolve_waits_for_a_pipeline_run_and_refuses_an_unknown_source(
    client: tuple[TestClient, Path, dict[str, Any]],
) -> None:
    http, directory, knobs = client
    knobs["runners"] = [Busy("analyze")]
    busy = http.post("/console/question-sets/resolve", json={})
    assert busy.status_code == 409 and "analyze" in busy.json()["detail"]
    knobs["runners"] = []
    bad = http.post("/console/question-sets/resolve", json={"source": "nope"})
    assert bad.status_code == 422 and "no source 'nope'" in bad.json()["detail"]
    assert [p.name for p in directory.glob("qs-*.yaml")] == [f"{SET_ID}.yaml"]  # nothing written


def test_a_duplicate_takes_edits_and_its_lead_set_refuses_them(
    client: tuple[TestClient, Path, dict[str, Any]],
) -> None:
    http, directory, _ = client
    lead = http.post("/console/question-sets/resolve", json={"source": "questions"}).json()[0]["set"]["set"]
    refused = http.put(f"/console/question-sets/sets/{lead}/questions/q01/content", json={"text": "?"})
    assert refused.status_code == 409 and "duplicate it to edit" in refused.json()["detail"]
    renamed = http.put(f"/console/question-sets/sets/{lead}/title", json={"title": "Mine"})
    assert renamed.status_code == 409

    made = http.post(f"/console/question-sets/sets/{lead}/duplicate")
    assert made.status_code == 201
    copy = made.json()
    assert (copy["copy_of"], copy["read_only"], copy["source"]) == (lead, False, None)
    assert read_set(directory, copy["set"]).provider == COPY_PROVIDER
    base = f"/console/question-sets/sets/{copy['set']}/questions"
    edited = http.put(f"{base}/q01/content", json={"text": "Combien de retours au total ?"})
    assert edited.status_code == 200 and edited.json()["text"] == "Combien de retours au total ?"
    added = http.post(base, json={"text": "Et la semaine dernière ?", "follows": "q01"})
    assert added.status_code == 201 and added.json()["follows"] == "q01"
    assert http.delete(f"{base}/q01").status_code == 422  # the added question follows it
    assert http.delete(f"{base}/{added.json()['id']}").status_code == 204
    assert http.delete(f"{base}/q99").status_code == 404
    bad = http.put(
        f"{base}/q01/content",
        json={"text": "?", "expected": {"figures": [{"label": "x", "value": "beaucoup"}], "cites": []}},
    )
    assert bad.status_code == 422 and "is not a number" in bad.json()["detail"]
    assert (
        http.put(f"/console/question-sets/sets/{copy['set']}/title", json={"title": "Mine"}).status_code
        == 200
    )
    assert read_set(directory, copy["set"]).title == "Mine"
