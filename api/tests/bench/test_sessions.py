"""A session is one model asked a question set (ADR-120), through the API, on the scripted target and the
store in memory: the models offered, a creation (the model fixed, its name, `repeat`, every refusal before
anything is written), the list and its filters, one session read with the PO's notes, a rename, a delete,
the PO's grade. No René, no model, no database."""

import asyncio
from collections.abc import Iterator
from pathlib import Path

import pytest

from app.bench.model import INTERRUPTED, NewAnswer
from app.bench.sets import ThreadSource
from app.db.models import Base
from tests.bench.support.client import BENCH, Bench, bench_client
from tests.bench.support.sets import SET_ID, question, question_set
from tests.bench.support.target import FakeTarget

OTHER_SET = "qs-20261207-100000-EEEE"


@pytest.fixture
def bench(tmp_path: Path) -> Iterator[Bench]:
    yield from bench_client(tmp_path)


def names(bench: Bench, **params: str) -> list[str]:
    return [s["name"] for s in bench.client.get(f"{BENCH}/sessions", params=params).json()]


# ── The models ──────────────────────────────────────────────────────────────────────────────────────


def test_the_models_are_the_target_s_each_with_why_it_cannot_answer(bench: Bench) -> None:
    listed = bench.client.get(f"{BENCH}/models").json()
    assert [(m["provider"], m["model"], m["default"]) for m in listed][:2] == [
        ("local", "gemma-test", True),
        ("mistral", "mistral-medium-test", True),
    ]
    assert listed[-1]["refused"] == "no key in .env"


# ── Creating a session ──────────────────────────────────────────────────────────────────────────────


def test_a_session_runs_on_one_model_its_provider_s_default_unless_named(bench: Bench) -> None:
    made = bench.create()
    assert made.status_code == 201
    (session,) = made.json()["sessions"]
    assert (session["provider"], session["model"], session["mode"]) == ("local", "gemma-test", "alone")
    assert session["name"].startswith("gemma-test-") and len(session["name"]) == len("gemma-test-") + 4
    assert made.json()["queued"] == 2

    bench.settle(session["id"])
    assert {(a.provider, a.model) for a in bench.store.answers_.values()} == {("local", "gemma-test")}

    small = bench.create(provider="mistral", model="mistral-small-test").json()["sessions"][0]
    assert (small["provider"], small["model"]) == ("mistral", "mistral-small-test")


def test_repeat_makes_one_session_per_pass_named_2_and_3(bench: Bench) -> None:
    made = bench.create(repeat=3, name="Gemma tools v1")
    assert made.status_code == 201
    assert [s["name"] for s in made.json()["sessions"]] == [
        "gemma-tools-v1",
        "gemma-tools-v1-2",
        "gemma-tools-v1-3",
    ]
    assert made.json()["queued"] == 6
    generated = [s["name"] for s in bench.create(repeat=2).json()["sessions"]]
    assert generated[1] == generated[0] + "-2"


@pytest.mark.parametrize(
    ("body", "status", "said"),
    [
        ({"set_id": "qs-20990101-000000-0000"}, 404, "no question set"),
        ({"provider": "elsewhere"}, 422, "not a provider this bench offers"),
        ({"model": "gemma-unknown"}, 422, "local:gemma-unknown is not a model this bench offers"),
        ({"provider": "mistral", "model": "mistral-large-test"}, 409, "cannot answer: no key in .env"),
        ({"questions": ["q01", "q99"]}, 422, "not in"),
        ({"name": "  ---  "}, 422, "at least one letter or digit"),
        ({"name": "x" * 59, "repeat": 2}, 422, "shorten the name"),
        ({"repeat": 11}, 422, ""),
        ({"chats": {"a": {"provider": "local"}}}, 422, ""),  # the two chats are gone
    ],
)
def test_a_refused_creation_writes_nothing(
    bench: Bench, body: dict[str, object], status: int, said: str
) -> None:
    refused = bench.create(**body)
    assert refused.status_code == status
    assert said in str(refused.json()["detail"])
    assert bench.store.rows == {} and bench.target.started == []


def test_a_taken_name_is_refused_and_writes_nothing(bench: Bench) -> None:
    bench.session(name="baseline")
    before = dict(bench.store.rows)
    refused = bench.create(name="Baseline")  # normalised to the same name
    assert refused.status_code == 422 and "taken" in refused.json()["detail"]
    clash = bench.create(name="other", repeat=2)
    assert clash.status_code == 201  # other, other-2
    assert bench.create(name="other-2").status_code == 422
    assert len(bench.store.rows) == len(before) + 2


def test_the_questions_chosen_or_the_first_ones_are_asked_in_the_set_s_order(bench: Bench) -> None:
    sid = bench.session(questions=["q02", "q01"])
    bench.settle(sid)
    assert [t for _, t in bench.target.started] == ["Combien de retours au thème 72 ?", "Et le 73 ?"]
    first = bench.session(limit=1)
    bench.settle(first)
    assert [a.question_id for a in bench.store.answers_.values() if a.session_id == first] == ["q01"]


def test_questions_that_write_are_skipped_without_the_opt_in(tmp_path: Path) -> None:
    qs = question_set(question("q01", "Combien ?"), question("w01", "/organiser REQ-35", writes=True))
    for bench in bench_client(tmp_path, FakeTarget(allow_writes=True), qs=qs):
        made = bench.create().json()
        assert (made["queued"], made["skipped"]) == (1, ["w01"])
        opted = bench.create(writes=True).json()
        assert (opted["queued"], opted["skipped"]) == (2, [])


def test_a_target_that_may_not_write_refuses_the_opt_in(tmp_path: Path) -> None:
    qs = question_set(question("w01", "/organiser REQ-35", writes=True))
    for bench in bench_client(tmp_path, qs=qs):
        refused = bench.create(writes=True)
        assert refused.status_code == 409 and bench.store.rows == {}


def test_a_recorded_conversation_is_replayed_in_conversation_mode_only(tmp_path: Path) -> None:
    qs = question_set(
        question("t01", "Combien ?"),
        question("t02", "Et le suivant ?", follows="t01"),
        from_thread=ThreadSource(thread_id="chat-" + "a" * 32, title="A real talk"),
    )
    for bench in bench_client(tmp_path, qs=qs):
        refused = bench.create()
        assert refused.status_code == 422 and "conversation mode" in refused.json()["detail"]
        assert bench.create(mode="conversation").status_code == 201


# ── The list, one session, a rename, a delete ───────────────────────────────────────────────────────


def test_the_list_filters_by_set_provider_model_and_text(bench: Bench) -> None:
    gemma = bench.session(name="gemma-baseline", description="tool set v1")
    medium = bench.session(provider="mistral", name="medium-baseline")
    bench.settle(gemma)
    bench.settle(medium)

    assert names(bench) == ["medium-baseline", "gemma-baseline"]  # the latest worked on first
    assert names(bench, provider="local") == ["gemma-baseline"]
    assert names(bench, model="mistral-medium-test") == ["medium-baseline"]
    assert names(bench, text="v1") == ["gemma-baseline"]  # the description too
    assert names(bench, set_id=OTHER_SET) == []
    row = bench.client.get(f"{BENCH}/sessions", params={"provider": "local"}).json()[0]
    assert (row["state"], row["questions"], row["totals"]["passed"]) == ("done", 2, 2)
    assert row["grades"]["graded"] == 0


def test_a_session_whose_set_file_is_gone_is_left_out_of_the_list(bench: Bench) -> None:
    bench.settle(bench.session(name="kept"))
    (bench.sets / f"{SET_ID}.yaml").unlink()
    assert names(bench) == []


def test_a_session_merges_the_set_s_questions_with_the_po_s_notes(bench: Bench) -> None:
    sid = bench.session(questions=["q02"])
    put = bench.client.put(
        f"{BENCH}/sessions/{sid}/questions/q01",
        json={
            "text": "Combien de retours au thème 72, et de comptes ?",
            "expected": " 16 retours ",
            "observation": "",
        },
    )
    assert put.status_code == 200
    same = bench.client.put(f"{BENCH}/sessions/{sid}/questions/q02", json={"text": "Et le 73 ?"})
    assert same.json()["text"] is None  # the set's own text is no edit
    detail = bench.settle(sid)

    q01, q02 = detail["questions"]
    assert (q01["text"], q01["set_text"], q01["edited"]) == (
        "Combien de retours au thème 72, et de comptes ?",
        "Combien de retours au thème 72 ?",
        True,
    )
    assert (q01["po_expected"], q01["observation"]) == ("16 retours", None)
    assert q01["expected"]["figures"] == [{"label": "retours du thème", "value": "16"}]
    assert (q01["attempts"], q01["latest"], q01["pending"]) == (0, None, None)
    assert (q02["attempts"], q02["latest"]["status"]) == (1, "done")
    assert (detail["state"], detail["progress"], detail["set_title"]) == (
        "done",
        {"queued": 0, "running": 0},
        None,
    )
    assert bench.client.put(f"{BENCH}/sessions/{sid}/questions/q99", json={}).status_code == 404


def test_a_running_answer_no_turn_follows_is_written_failed_when_read(bench: Bench) -> None:
    sid = bench.session(questions=["q02"])
    bench.settle(sid)
    asyncio.run(
        bench.store.add_answer(
            NewAnswer(session_id=sid, question_id="q01", provider="local", model="gemma-test", question="?")
        )
    )
    latest = bench.detail(sid)["questions"][0]["latest"]
    row = bench.store.answers_[latest["answer_id"]]
    assert (latest["status"], row.error, row.error_kind) == ("failed", INTERRUPTED, "interrupted")


def test_a_rename_is_normalised_and_a_blank_description_clears(bench: Bench) -> None:
    sid = bench.session(description="first try")
    other = bench.session(name="taken")
    renamed = bench.client.patch(f"{BENCH}/sessions/{sid}", json={"name": "Gemma 4 Tools V1"})
    assert (renamed.json()["name"], renamed.json()["description"]) == ("gemma-4-tools-v1", "first try")
    cleared = bench.client.patch(f"{BENCH}/sessions/{sid}", json={"description": "  "})
    assert (cleared.json()["name"], cleared.json()["description"]) == ("gemma-4-tools-v1", None)
    assert bench.client.patch(f"{BENCH}/sessions/{sid}", json={"name": "Taken"}).status_code == 422
    assert bench.client.patch(f"{BENCH}/sessions/{sid}", json={"name": "!!"}).status_code == 422
    assert bench.client.patch(f"{BENCH}/sessions/{sid}", json={"model": "x"}).status_code == 422  # fixed
    assert bench.client.patch(f"{BENCH}/sessions/999", json={"name": "x"}).status_code == 404
    bench.settle(sid)
    bench.settle(other)


def test_deleting_a_session_takes_its_notes_and_answers_and_nothing_else(bench: Bench) -> None:
    sid, kept = bench.session(), bench.session()
    bench.client.put(f"{BENCH}/sessions/{sid}/questions/q01", json={"observation": "lent"})
    bench.settle(sid)
    bench.settle(kept)

    assert bench.client.delete(f"{BENCH}/sessions/{sid}").status_code == 204
    assert bench.client.get(f"{BENCH}/sessions/{sid}").status_code == 404
    assert {a.session_id for a in bench.store.answers_.values()} == {kept}
    assert bench.store.notes_ == {}
    assert bench.client.delete(f"{BENCH}/sessions/{sid}").status_code == 404


def test_a_session_with_questions_running_is_not_deleted_until_stopped(tmp_path: Path) -> None:
    for bench in bench_client(tmp_path, FakeTarget(delay=5)):
        sid = bench.session()
        deleted = bench.client.delete(f"{BENCH}/sessions/{sid}")
        assert deleted.status_code == 409 and "stop first" in deleted.json()["detail"]
        assert bench.client.post(f"{BENCH}/sessions/{sid}/stop").json() == {"stopped": 2}
        detail = bench.settle(sid)
        assert detail["state"] == "stopped"
        assert bench.client.delete(f"{BENCH}/sessions/{sid}").status_code == 204


def test_the_schema_cascades_a_session_and_keeps_an_answer_whose_run_is_gone() -> None:
    tables = Base.metadata.tables
    for name in ("bench_question", "bench_answer"):
        (fk,) = [f for f in tables[name].foreign_keys if f.column.table.name == "bench_session"]
        assert fk.ondelete == "CASCADE"
    (run_fk,) = [f for f in tables["bench_answer"].foreign_keys if f.column.table.name == "run"]
    assert run_fk.ondelete == "SET NULL"


# ── The PO's grade ──────────────────────────────────────────────────────────────────────────────────


def test_the_grades_are_1_to_5_each_with_an_emoji(bench: Bench) -> None:
    scale = bench.client.get(f"{BENCH}/grades").json()
    assert [g["value"] for g in scale] == [1, 2, 3, 4, 5] and all(g["emoji"] for g in scale)


def test_the_po_s_grade_and_comment_are_saved_and_cleared(bench: Bench) -> None:
    sid = bench.session(questions=["q01"])
    answer = bench.settle(sid)["questions"][0]["latest"]["answer_id"]
    url = f"{BENCH}/sessions/{sid}/answers/{answer}"

    graded = bench.client.put(url, json={"grade": 4, "comment": " cite TH-72, pas les comptes "}).json()
    assert (graded["grade"], graded["comment"]) == (4, "cite TH-72, pas les comptes")
    assert bench.detail(sid)["questions"][0]["latest"]["grade"] == 4
    for wrong in (0, 6, "4", 2.5):
        assert bench.client.put(url, json={"grade": wrong}).status_code == 422
    cleared = bench.client.put(url, json={"grade": None, "comment": ""}).json()
    assert (cleared["grade"], cleared["comment"]) == (None, None)
    assert bench.client.put(url, json={"verdict": "pass"}).status_code == 422  # the verdict is gone
    assert bench.client.put(f"{BENCH}/sessions/{sid + 1}/answers/{answer}", json={}).status_code == 404


def test_the_grades_reach_the_session_s_score(bench: Bench) -> None:
    sid = bench.session()
    detail = bench.settle(sid)
    for q, grade in zip(detail["questions"], (5, 3), strict=True):
        bench.client.put(f"{BENCH}/sessions/{sid}/answers/{q['latest']['answer_id']}", json={"grade": grade})
    score = bench.client.get(f"{BENCH}/sessions/{sid}/score").json()
    assert (score["grades"]["graded"], score["grades"]["mean"], score["grades"]["good_share"]) == (
        2,
        4.0,
        0.5,
    )
    assert score["totals"]["passed"] == 2 and score["target"] == {"answers": 2}


def test_a_session_made_without_a_launch_asks_nothing(bench: Bench) -> None:
    made = bench.create(launch=False)
    assert made.status_code == 201
    (session,) = made.json()["sessions"]
    assert (made.json()["queued"], made.json()["skipped"]) == (0, [])
    assert bench.target.started == []
    detail = bench.client.get(f"{BENCH}/sessions/{session['id']}").json()
    assert all(q["attempts"] == 0 for q in detail["questions"])
    asked = bench.client.post(f"{BENCH}/sessions/{session['id']}/ask", json={"question_id": "q01"})
    assert asked.status_code == 202 and asked.json()["queued"] == 1
    refused = bench.create(launch=False, limit=1)
    assert refused.status_code == 422 and "asks nothing" in refused.json()["detail"]
