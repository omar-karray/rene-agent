"""The sets card's actions (owner, 2026-12-11, round 4), on a target that is not René: folders, a set saved
whole by « Edit set », a question removed, a conversation previewed then made, and the generator's dialog (the
prompt shown as it will be sent, the model and its parameters, the folder). Offline: the scripted target, a
scripted source and model, a temp folder."""

import time
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.bench.sets import folder_of, read_set, write_set
from app.bench.sets.generate import ParamSpec, Writer, WriterChoice, checked_params
from tests.bench.support.client import BENCH, bench_client
from tests.bench.support.sets import SET_ID, question, question_set
from tests.bench.support.target import FakeRecordings, FakeTarget
from tests.bench.test_generate import Fruits, Model

SETS = "/console/question-sets"
GOLD = "qs-20261207-090000-601D"


def _json(response: Any, status: int = 200) -> Any:
    assert response.status_code == status, response.text
    return response.json()


# ── Folders ─────────────────────────────────────────────────────────────────────────────────────────


def test_folders_are_made_renamed_with_their_sets_and_removed_only_when_empty(tmp_path: Path) -> None:
    for bench in bench_client(tmp_path):
        c = bench.client
        assert _json(c.post(f"{SETS}/folders", json={"name": " Ranking  tests "}), 201) == {
            "name": "Ranking tests",
            "sets": 0,
        }
        assert c.post(f"{SETS}/folders", json={"name": "ranking TESTS"}).status_code == 409
        for bad in ("../up", ".hidden", "a/b", "", "x" * 41):
            assert c.post(f"{SETS}/folders", json={"name": bad}).status_code == 422, bad

        moved = _json(c.put(f"{SETS}/sets/{SET_ID}/folder", json={"folder": "Ranking tests"}))
        assert moved["folder"] == "Ranking tests"
        assert (tmp_path / "Ranking tests" / f"{SET_ID}.yaml").is_file()
        assert [s["folder"] for s in _json(c.get(f"{SETS}/sets"))] == ["Ranking tests"]
        assert _json(c.get(f"{SETS}/sets/{SET_ID}"))["set"] == SET_ID  # found by its id, wherever it sits

        assert c.delete(f"{SETS}/folders/Ranking tests").status_code == 409  # not empty
        assert _json(c.put(f"{SETS}/folders/Ranking tests", json={"name": "Ranking"})) == {
            "name": "Ranking",
            "sets": 1,
        }
        assert folder_of(tmp_path, SET_ID) == "Ranking"
        assert c.put(f"{SETS}/sets/{SET_ID}/folder", json={"folder": "Nowhere"}).status_code == 404
        assert _json(c.put(f"{SETS}/sets/{SET_ID}/folder", json={"folder": None}))["folder"] is None
        assert c.delete(f"{SETS}/folders/Ranking").status_code == 204
        assert _json(c.get(f"{SETS}/folders")) == []
        assert c.delete(f"{SETS}/folders/Ranking").status_code == 404


def test_the_lead_s_sets_keep_their_place(tmp_path: Path) -> None:
    for bench in bench_client(tmp_path):
        write_set(tmp_path, question_set(set_id=GOLD, provider="golden"))
        bench.client.post(f"{SETS}/folders", json={"name": "Mine"})
        refused = bench.client.put(f"{SETS}/sets/{GOLD}/folder", json={"folder": "Mine"})
        assert refused.status_code == 409 and "golden" in refused.json()["detail"]
        assert folder_of(tmp_path, GOLD) is None


# ── « Edit set », saved once ────────────────────────────────────────────────────────────────────────


def _three() -> Any:
    return question_set(
        question("q01", "Combien de retours ?", question="Combien de retours au thème {th.id} ?"),
        question("q02", "Et le 73 ?"),
        question("q03", "Et après ?", follows="q02", conversation=True),
    )


def test_a_set_is_saved_whole_reordered_reworded_trimmed_and_moved_in_one_write(tmp_path: Path) -> None:
    for bench in bench_client(tmp_path, qs=_three()):
        c = bench.client
        c.post(f"{SETS}/folders", json={"name": "Drafts"})
        whole = _json(c.get(f"{SETS}/sets/{SET_ID}"))
        q1, q2, q3 = whole["questions"]
        q1["text"] = "  Combien de retours au thème 72 ?  "
        q1["expected"]["figures"][0]["value"] = "16.0"
        body = {"title": " Mes  questions ", "questions": [q2, q3, q1], "folder": "Drafts"}
        saved = _json(c.put(f"{SETS}/sets/{SET_ID}", json=body))
        assert (saved["title"], saved["questions"], saved["folder"]) == ("Mes questions", 3, "Drafts")

        qs = read_set(tmp_path, SET_ID)
        assert [x.id for x in qs.questions] == ["q02", "q03", "q01"] and qs.title_edited
        edited = qs.questions[2]
        assert edited.text == edited.question == "Combien de retours au thème 72 ?"  # literal now
        assert edited.expected.figures[0].value == "16"  # as code writes a number
        assert qs.questions[0].question == "Et le 73 ?"  # untouched
        assert folder_of(tmp_path, SET_ID) == "Drafts" and not (tmp_path / f"{SET_ID}.yaml").exists()


def test_a_save_the_format_or_the_target_refuses_writes_nothing_and_says_why(tmp_path: Path) -> None:
    for bench in bench_client(tmp_path, FakeTarget(words=["objects"]), qs=_three()):
        c = bench.client
        q1, q2, q3 = _json(c.get(f"{SETS}/sets/{SET_ID}"))["questions"]
        before = read_set(tmp_path, SET_ID)
        cases = {
            "follows q02, which is not a question asked before it": [q3, q2, q1],
            "two questions share an id": [q1, q1, q2, q3],
            "a question needs words": [{**q1, "text": " "}, q2, q3],
            "is not a number": [{**q1, "expected": {"figures": [{"label": "x", "value": "seize"}]}}, q2, q3],
            "not a layer of the fake target": [{**q1, "layer": "weather"}, q2, q3],
            "e-mail": [{**q1, "text": "écrire à po@example.com"}, q2, q3],
        }
        for why, questions in cases.items():
            refused = c.put(f"{SETS}/sets/{SET_ID}", json={"title": None, "questions": questions})
            assert refused.status_code == 422 and why in refused.text, (why, refused.text)
        assert c.put(f"{SETS}/sets/{SET_ID}", json={"title": None, "questions": []}).status_code == 422
        assert read_set(tmp_path, SET_ID) == before

        write_set(tmp_path, question_set(set_id=GOLD, provider="golden"))
        gold = _json(c.get(f"{SETS}/sets/{GOLD}"))
        locked = c.put(f"{SETS}/sets/{GOLD}", json={"title": "x", "questions": gold["questions"]})
        assert locked.status_code == 409


def test_a_question_is_removed_unless_another_follows_it_or_it_is_the_last(tmp_path: Path) -> None:
    for bench in bench_client(tmp_path, qs=_three()):
        url = f"{SETS}/sets/{SET_ID}/questions"
        refused = bench.client.delete(f"{url}/q02")
        assert refused.status_code == 422 and "q03 follow q02" in refused.json()["detail"]
        assert bench.client.delete(f"{url}/q09").status_code == 404
        assert bench.client.delete(f"{url}/q01").status_code == 204
        assert [q.id for q in read_set(tmp_path, SET_ID).questions] == ["q02", "q03"]


# ── From a conversation ─────────────────────────────────────────────────────────────────────────────


def test_a_conversation_is_previewed_without_a_write_then_made_with_its_title_in_its_folder(
    tmp_path: Path,
) -> None:
    thread = "chat-" + "b" * 32
    for bench in bench_client(tmp_path, FakeTarget(recordings=FakeRecordings())):
        c = bench.client
        shown = _json(c.post(f"{BENCH}/thread-sets/preview", json={"thread_id": thread}))
        assert [q["text"] for q in shown["set"]["questions"]] == ["Combien de retours ?", "Et le suivant ?"]
        assert not list(tmp_path.rglob("qs-20261207-090000-BEEF.yaml")) and bench.store.rows == {}

        c.post(f"{SETS}/folders", json={"name": "Talks"})
        body = {"thread_id": thread, "title": "Une  vraie conversation", "folder": "Talks"}
        made = _json(c.post(f"{BENCH}/thread-sets", json=body), 201)
        assert (made["set"]["title"], made["set"]["folder"]) == ("Une vraie conversation", "Talks")
        assert folder_of(tmp_path, made["set"]["set"]) == "Talks" and made["session"]["recorded"]


# ── The generator's dialog ──────────────────────────────────────────────────────────────────────────

SPECS = (
    ParamSpec(name="temperature", label="T", help="", min=0, max=1, step=0.1, default=0),
    ParamSpec(name="max_tokens", label="M", help="", min=100, max=2000, step=100, default=2000, integer=True),
)


@dataclass
class Picked(Fruits):
    """The basket, with the writer's parameters and the writer the PO picks (recorded)."""

    chosen: list[WriterChoice | None] = field(default_factory=list)

    def parameters(self) -> Sequence[ParamSpec]:
        return SPECS

    async def writer(self, choice: WriterChoice | None = None) -> Writer:
        self.chosen.append(choice)
        return Writer(
            Model(), *(("local", "gemma-test") if choice is None else (choice.provider, choice.model))
        )


def test_parameters_take_their_default_their_bounds_and_only_declared_names() -> None:
    assert checked_params(SPECS, {"max_tokens": 512.4}) == {"temperature": 0.0, "max_tokens": 512.0}
    for wrong in ({"temperature": 2}, {"top_p": 0.5}):
        try:
            checked_params(SPECS, wrong)
        except ValueError:
            continue
        raise AssertionError(wrong)


def test_the_prompt_is_shown_as_it_will_be_sent_with_no_model_called(tmp_path: Path) -> None:
    source = Picked(["apple", "plum"])
    for bench in bench_client(tmp_path, FakeTarget(source=source)):
        view = _json(bench.client.get(f"{SETS}/generator"))
        assert (view["provider"], view["model"]) == ("local", "gemma-test")
        assert [p["name"] for p in view["params"]] == ["temperature", "max_tokens"]
        assert {m["model"] for m in view["models"]} >= {"gemma-test", "mistral-large-test"}

        shown = _json(bench.client.post(f"{SETS}/preview", json={"settings": {"size": 2}}))
        assert [(c["index"], c["messages"]) for c in shown["questions"]] == [
            (1, [{"role": "user", "content": "apple"}]),
            (2, [{"role": "user", "content": "plum"}]),
            (3, [{"role": "user", "content": "apple"}]),
        ]
        assert shown["questions"][2]["follows"] == 1 and shown["title"]["schema_name"] == "Name"
        assert source.chosen == [None]  # the view's default writer only: the preview built none
        assert bench.client.post(f"{SETS}/preview", json={"settings": {"size": 0}}).status_code == 422


def test_a_set_is_written_by_the_model_picked_with_its_parameters_in_its_folder(tmp_path: Path) -> None:
    source = Picked(["apple", "plum"])
    for bench in bench_client(tmp_path, FakeTarget(source=source)):
        c = bench.client
        c.post(f"{SETS}/folders", json={"name": "Fruit"})
        writer = {"provider": "mistral", "model": "mistral-small-test", "params": {"temperature": 0.3}}
        refused = {
            "mistral-large-test": "no key in .env",
            "nope": "not a model of the bench",
        }
        for model, why in refused.items():
            body = {"settings": {"size": 2}, "writer": {**writer, "model": model}}
            assert why in c.post(SETS, json=body).text
        assert (
            c.post(
                SETS, json={"settings": {"size": 2}, "writer": {**writer, "params": {"top_p": 1}}}
            ).status_code
            == 422
        )
        assert c.post(SETS, json={"settings": {"size": 2}, "folder": "Nowhere"}).status_code == 422

        set_id = _json(
            c.post(SETS, json={"settings": {"size": 2}, "writer": writer, "folder": "Fruit"}), 202
        )["set"]
        for _ in range(200):
            job = _json(c.get(f"{SETS}/job"))
            if not job["running"]:
                break
            time.sleep(0.02)
        assert job["error"] is None and (job["provider"], job["model"], job["folder"]) == (
            "mistral",
            "mistral-small-test",
            "Fruit",
        )
        assert job["params"] == {"temperature": 0.3, "max_tokens": 2000.0}
        qs = read_set(tmp_path, set_id)
        assert (qs.provider, qs.model, qs.params) == ("mistral", "mistral-small-test", job["params"])
        assert folder_of(tmp_path, set_id) == "Fruit"
        assert source.chosen[-1] == WriterChoice(
            provider="mistral", model="mistral-small-test", params=job["params"]
        )
