"""The sets' actions (owner, 2026-12-11, rounds 4 and 6), on a target that is not René: folders (any
language's letters: round 6's root cause), a set saved whole by « Edit set », moved, deleted, a question
removed, drafts (a conversation, a file, a generation: shown first, written only by « Save set », or
discarded), and the generator (the prompt shown as it will be sent, the model and its parameters, the folder).
Offline: the scripted target, a scripted source and model, a temp folder."""

import time
import unicodedata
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
        for bad in ("../up", ".hidden", "a/b", "", "x" * 41, "_x", "a.b"):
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


def test_a_folder_takes_a_french_name_and_finds_it_back_decomposed(tmp_path: Path) -> None:
    """Round 6's root cause: « Thèmes clés » was refused (ASCII only) and the web greyed « Create » silently.
    macOS may give a name back decomposed (NFD): the folder is still found by its composed name."""
    for bench in bench_client(tmp_path):
        c = bench.client
        assert _json(c.post(f"{SETS}/folders", json={"name": "Thèmes clés"}), 201)["name"] == "Thèmes clés"
        assert _json(c.post(f"{SETS}/folders", json={"name": "Tests d'Omar"}), 201)["name"] == "Tests d'Omar"
        assert c.post(f"{SETS}/folders", json={"name": "THÈMES CLÉS"}).status_code == 409
        decomposed = unicodedata.normalize("NFD", "Équipe")
        (tmp_path / decomposed).mkdir()
        names = [f["name"] for f in _json(c.get(f"{SETS}/folders"))]
        assert names == ["Équipe", "Tests d'Omar", "Thèmes clés"]
        moved = _json(c.put(f"{SETS}/sets/{SET_ID}/folder", json={"folder": "Équipe"}))
        assert moved["folder"] == "Équipe" and folder_of(tmp_path, SET_ID) == "Équipe"
        assert [s["folder"] for s in _json(c.get(f"{SETS}/sets"))] == ["Équipe"]


def test_a_set_is_deleted_unless_the_lead_s_or_in_use(tmp_path: Path) -> None:
    for bench in bench_client(tmp_path):
        c = bench.client
        write_set(tmp_path, question_set(set_id=GOLD, provider="golden"))
        assert c.delete(f"{SETS}/sets/{GOLD}").status_code == 409
        sid = bench.session()
        used = c.delete(f"{SETS}/sets/{SET_ID}")
        assert used.status_code == 409 and "1 session(s)" in used.json()["detail"]
        c.post(f"{BENCH}/sessions/{sid}/stop")
        bench.settle(sid)
        assert c.delete(f"{BENCH}/sessions/{sid}").status_code == 204
        assert c.delete(f"{SETS}/sets/{SET_ID}").status_code == 204
        assert not list(tmp_path.rglob(f"{SET_ID}.yaml"))
        assert c.delete(f"{SETS}/sets/{SET_ID}").status_code == 404


def test_the_lead_s_sets_keep_their_place(tmp_path: Path) -> None:
    for bench in bench_client(tmp_path):
        write_set(tmp_path, question_set(set_id=GOLD, provider="golden"))
        bench.client.post(f"{SETS}/folders", json={"name": "Mine"})
        refused = bench.client.put(f"{SETS}/sets/{GOLD}/folder", json={"folder": "Mine"})
        assert refused.status_code == 409 and "golden" in refused.json()["detail"]
        assert folder_of(tmp_path, GOLD) is None


# ── Several sets at once (round 7: the manager's drag and drop, « 3 selected · Move to… · Delete ») ──

OTHER = "qs-20261207-090000-EF01"
THIRD = "qs-20261207-090000-EF02"


def _three_sets(tmp_path: Path) -> None:
    write_set(tmp_path, question_set(set_id=OTHER))
    write_set(tmp_path, question_set(set_id=THIRD))


def test_several_sets_move_to_a_folder_in_one_call_and_out_of_it(tmp_path: Path) -> None:
    for bench in bench_client(tmp_path):
        c = bench.client
        _three_sets(tmp_path)
        c.post(f"{SETS}/folders", json={"name": "Gemma"})
        moved = _json(c.post(f"{SETS}/sets/move", json={"sets": [SET_ID, OTHER], "folder": "Gemma"}))
        assert [(s["set"], s["folder"]) for s in moved] == [(SET_ID, "Gemma"), (OTHER, "Gemma")]
        assert folder_of(tmp_path, SET_ID) == folder_of(tmp_path, OTHER) == "Gemma"
        assert folder_of(tmp_path, THIRD) is None
        assert _json(c.get(f"{SETS}/folders")) == [{"name": "Gemma", "sets": 2}]
        out = _json(c.post(f"{SETS}/sets/move", json={"sets": [OTHER], "folder": None}))
        assert out[0]["folder"] is None and folder_of(tmp_path, OTHER) is None


def test_a_move_any_set_refuses_moves_none(tmp_path: Path) -> None:
    """Every check runs before a file moves: a lead set, an unknown set or folder, and nothing moves."""
    for bench in bench_client(tmp_path):
        c = bench.client
        _three_sets(tmp_path)
        write_set(tmp_path, question_set(set_id=GOLD, provider="golden"))
        c.post(f"{SETS}/folders", json={"name": "Gemma"})
        lead = c.post(f"{SETS}/sets/move", json={"sets": [SET_ID, GOLD], "folder": "Gemma"})
        assert lead.status_code == 409 and GOLD in lead.json()["detail"]
        unknown = c.post(
            f"{SETS}/sets/move", json={"sets": [SET_ID, "qs-20261207-090000-0000"], "folder": "Gemma"}
        )
        assert unknown.status_code == 404
        nowhere = c.post(f"{SETS}/sets/move", json={"sets": [SET_ID], "folder": "Nowhere"})
        assert nowhere.status_code == 404
        assert c.post(f"{SETS}/sets/move", json={"sets": [], "folder": "Gemma"}).status_code == 422
        assert (
            c.post(f"{SETS}/sets/move", json={"sets": [SET_ID, SET_ID], "folder": "Gemma"}).status_code == 422
        )
        assert all(folder_of(tmp_path, s) is None for s in (SET_ID, OTHER, THIRD, GOLD))


def test_several_sets_are_deleted_in_one_call_or_none_when_one_is_in_use(tmp_path: Path) -> None:
    for bench in bench_client(tmp_path):
        c = bench.client
        _three_sets(tmp_path)
        bench.session()  # on SET_ID
        used = c.post(f"{SETS}/sets/delete", json={"sets": [OTHER, SET_ID]})
        assert used.status_code == 409 and SET_ID in used.json()["detail"]
        assert read_set(tmp_path, OTHER).set == OTHER  # nothing deleted
        write_set(tmp_path, question_set(set_id=GOLD, provider="golden"))
        assert c.post(f"{SETS}/sets/delete", json={"sets": [OTHER, GOLD]}).status_code == 409
        assert c.post(f"{SETS}/sets/delete", json={"sets": []}).status_code == 422
        assert c.post(f"{SETS}/sets/delete", json={"sets": [OTHER, THIRD]}).status_code == 204
        assert not list(tmp_path.rglob(f"{OTHER}.yaml")) and not list(tmp_path.rglob(f"{THIRD}.yaml"))
        assert c.post(f"{SETS}/sets/delete", json={"sets": [OTHER]}).status_code == 404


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


# ── Drafts: shown first, written by « Save set » ────────────────────────────────────────────────────


def test_a_conversation_is_a_draft_the_po_edits_then_saves_in_a_folder_and_no_session_is_made(
    tmp_path: Path,
) -> None:
    thread = "chat-" + "b" * 32
    for bench in bench_client(tmp_path, FakeTarget(recordings=FakeRecordings())):
        c = bench.client
        draft = _json(c.post(f"{SETS}/drafts/conversation", json={"thread_id": thread}), 201)
        texts = [q["text"] for q in draft["set"]["questions"]]
        assert texts == ["Combien de retours ?", "Et le suivant ?"] and draft["origin"] == "conversation"
        assert not list(tmp_path.rglob(f"{draft['id']}.yaml")) and bench.store.rows == {}
        assert [d["id"] for d in _json(c.get(f"{SETS}/drafts"))] == [draft["id"]]
        assert draft["id"] not in [s["set"] for s in _json(c.get(f"{SETS}/sets"))]

        c.post(f"{SETS}/folders", json={"name": "Talks"})
        q1, _ = draft["set"]["questions"]
        reworded = {**q1, "text": "Combien de retours, au total ?"}
        body = {"title": "Une  vraie conversation", "questions": [reworded], "folder": "Talks"}
        saved = _json(c.put(f"{SETS}/drafts/{draft['id']}", json=body), 201)
        assert (saved["title"], saved["folder"], saved["questions"]) == ("Une vraie conversation", "Talks", 1)
        qs = read_set(tmp_path, draft["id"])
        assert qs.from_thread is not None and folder_of(tmp_path, qs.set) == "Talks"
        # Its words changed: the conversation's answer answered the old ones, so it is not kept for it.
        assert (
            qs.questions[0].question == "Combien de retours, au total ?" and qs.questions[0].recorded is None
        )
        assert bench.store.rows == {}  # never a session from a paste
        assert c.get(f"{SETS}/drafts/{draft['id']}").status_code == 404  # saved: no longer a draft
        assert c.put(f"{SETS}/drafts/{draft['id']}", json=body).status_code == 404


def test_a_draft_refused_says_why_in_place_and_one_discarded_writes_nothing(tmp_path: Path) -> None:
    for bench in bench_client(tmp_path, FakeTarget(words=["objects"], recordings=FakeRecordings())):
        c = bench.client
        draft = _json(c.post(f"{SETS}/drafts/conversation", json={"thread_id": "chat-" + "c" * 32}), 201)
        q1, q2 = draft["set"]["questions"]
        weather = {"title": None, "questions": [{**q1, "layer": "weather"}, q2]}
        refused = c.put(f"{SETS}/drafts/{draft['id']}", json=weather)
        assert refused.status_code == 422 and "not a layer of the fake target" in refused.text
        nowhere = c.put(
            f"{SETS}/drafts/{draft['id']}", json={"title": None, "questions": [q1], "folder": "Nope"}
        )
        assert nowhere.status_code == 404
        assert c.get(f"{SETS}/drafts/{draft['id']}").status_code == 200  # still held after a refusal
        assert c.delete(f"{SETS}/drafts/{draft['id']}").status_code == 204
        assert c.get(f"{SETS}/drafts").json() == [] and not list(tmp_path.rglob(f"{draft['id']}.yaml"))
        assert c.delete(f"{SETS}/drafts/{draft['id']}").status_code == 404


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
        assert job["params"] == {"temperature": 0.3, "max_tokens": 2000.0} and job["draft"] is True
        assert not list(tmp_path.rglob(f"{set_id}.yaml"))  # a draft: nothing written before « Save set »
        draft = _json(c.get(f"{SETS}/drafts/{set_id}"))
        assert (draft["origin"], draft["folder"]) == ("generated", "Fruit")
        edit = {"title": "Fruits", "questions": draft["set"]["questions"], "folder": draft["folder"]}
        _json(c.put(f"{SETS}/drafts/{set_id}", json=edit), 201)
        qs = read_set(tmp_path, set_id)
        assert (qs.provider, qs.model, qs.params) == ("mistral", "mistral-small-test", job["params"])
        assert folder_of(tmp_path, set_id) == "Fruit"
        assert source.chosen[-1] == WriterChoice(
            provider="mistral", model="mistral-small-test", params=job["params"]
        )
