"""The assistant eval's Focus layer (René v2 P1, ADR-061: `evals/assistant/focus.py`), offline.

The scripts load, validate and resolve on a hand-made state; the oracles score hand-made turns by code; the
driver runs a script on René's real turn with the fake chat model and the tools' fakes (rule 7: no network).
The live run is the lead's, later."""

import asyncio
import sys
from dataclasses import replace
from types import ModuleType
from typing import Any

import pytest

from tests.fakes import answer_json, tool_call
from tests.test_assistant_graph import STOP, THREAD, Chat
from tests.test_eval_assistant import HERE, ID_LITERAL, _load, facts


@pytest.fixture(scope="module")
def fo() -> ModuleType:
    """`focus.py`, its siblings importable as the runner finds them (its own folder first on the path)."""
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    for name in ("scoring", "oracles"):
        if name not in sys.modules:
            _load(name, HERE / f"{name}.py")
    return _load("evals_assistant_focus", HERE / "focus.py")


@pytest.fixture(scope="module")
def orc(fo: ModuleType) -> ModuleType:
    return sys.modules["oracles"]


def ranked_state(orc: ModuleType) -> Any:
    """The eval's small state, with a third ranked request (the « top 3 » script)."""
    base = facts(orc)
    third = orc.RequestFact(23, "Tâches récurrentes", "feature", (3,), 3, 2.0, 1)
    return replace(base, requests=(*base.requests, third))


# ── The scripts ─────────────────────────────────────────────────────────────────────────────────────


def test_every_script_loads_resolves_and_names_no_database_id(fo: ModuleType, orc: ModuleType) -> None:
    scripts = fo.load_scripts()
    assert len(scripts) >= 4
    state = ranked_state(orc)
    for script in scripts:
        assert fo.MIN_TURNS <= len(script.turns) <= fo.MAX_TURNS, script.id
        assert all(not ID_LITERAL.search(t.say) for t in script.turns), script.id
        turns = fo.expect_script(script, state)
        assert all("{" not in t.say for t in turns), script.id
        assert any(t.about or t.subject or t.others for t in turns[1:]), script.id


def test_the_scripts_cover_the_follow_ups_of_the_plan(fo: ModuleType) -> None:
    said = " ".join(t.say.lower() for s in fo.load_scripts() for t in s.turns)
    for words in ("celle-ci", "celui-ci", "les autres", "ses "):
        assert words in said
    changes = [s for s in fo.load_scripts() if len({t.page for t in s.turns if t.selection}) > 1]
    assert changes, "no script changes page mid-thread"


def test_a_script_resolves_to_the_objects_of_the_state(fo: ModuleType, orc: ModuleType) -> None:
    script = next(s for s in fo.load_scripts() if s.id == "focus-page-change")
    first, second = fo.expect_script(script, ranked_state(orc))
    assert first.say == "Où en est la demande 20 ?" and first.selection == first.about == ("request", 20)
    assert second.page == "insights" and second.about == ("theme", 10)
    assert second.subject == ("request", 20)  # « celui-ci » read the theme; the subject stays the PO's


@pytest.mark.parametrize(
    ("turns", "error"),
    [
        ([{"say": "Bonjour", "about": "req"}], "2 to 4 turns"),
        ([{"say": "A"}, {"say": "B", "about": "nope"}], "'nope' is not bound"),
        ([{"say": "A"}, {"say": "B", "page": "ailleurs", "about": "req"}], "unknown page"),
        ([{"say": "A", "about": "req"}, {"say": "B"}], "proves nothing"),
        ([{"say": "A"}, {"say": "B", "selection": "req", "about": "req"}], "needs its page"),
        ([{"say": "A"}, {"say": "B", "subject": "req", "others": ["req"]}], "not one of the others"),
        ([{"say": "A"}, {"say": "B", "abuot": "req"}], "unknown keys"),
    ],
)
def test_a_wrong_script_is_refused_plainly(fo: ModuleType, turns: list[dict[str, Any]], error: str) -> None:
    raw = {"id": "s", "bind": {"req": {"request": {"rank": 1}}}, "turns": turns}
    with pytest.raises(ValueError, match=error):
        fo.parse_script(raw)


# ── The oracles, on hand-made turns ─────────────────────────────────────────────────────────────────


REQ = ("request", 11)
THEME = ("theme", 1)


def record(fo: ModuleType, calls: list[tuple[str, dict[str, Any], bool]], primary: Any, *working: Any) -> Any:
    sc = sys.modules["scoring"]
    focus = {
        "primary": None if primary is None else {"type": primary[0], "id": primary[1]},
        "working_set": [{"type": t, "id": i} for t, i in working],
        "skill": None,
    }
    return fo.TurnRecord(tuple(sc.Call(n, a, auto) for n, a, auto in calls), focus)


def test_the_right_subject_read_first_scores_right(fo: ModuleType) -> None:
    expected = fo.TurnExpected(say="Celle-ci ?", about=REQ, subject=REQ)
    done = record(fo, [("get_object", {"ref": "REQ-11"}, True), ("get_ranking", {}, False)], REQ)
    assert fo.score_turn(expected, done) == fo.TurnScore(checked=True, right=True, repeated=0)


def test_a_wrong_subject_or_a_wrong_first_read_is_said_plainly(fo: ModuleType) -> None:
    expected = fo.TurnExpected(say="Celle-ci ?", about=REQ, subject=REQ)
    wrong = fo.score_turn(expected, record(fo, [("get_object", {"ref": "TH-1"}, False)], THEME))
    assert not wrong.right
    assert wrong.why == (
        "subject ('theme', 1) instead of ('request', 11)",
        "read ('theme', 1) first instead of ('request', 11)",
    )


def test_a_repeated_fetch_is_counted_even_when_code_made_the_first(fo: ModuleType) -> None:
    calls = [("get_object", {"ref": "REQ-11"}, True), ("get_object", {"ref": "REQ-11"}, False)]
    score = fo.score_turn(fo.TurnExpected(say="Celle-ci ?", about=REQ), record(fo, calls, REQ))
    assert (score.right, score.repeated) == (False, 1)


def test_the_others_must_stay_in_the_working_set(fo: ModuleType) -> None:
    expected = fo.TurnExpected(say="Et les autres ?", others=(("request", 12), ("request", 13)))
    kept = record(fo, [], REQ, REQ, ("request", 12), ("request", 13))
    lost = record(fo, [], REQ, REQ, ("request", 12))
    assert fo.score_turn(expected, kept).right
    assert fo.score_turn(expected, lost).why == ("('request', 13) missing from « les autres »",)


def test_a_turn_without_expectation_is_not_checked_but_still_counts_its_repeats(fo: ModuleType) -> None:
    score = fo.score_turn(
        fo.TurnExpected(say="Top 3 ?"), record(fo, [("get_ranking", {"top": 3}, False)] * 2, None)
    )
    assert (score.checked, score.right, score.repeated) == (False, False, 1)


def test_the_summary_is_counted_by_code(fo: ModuleType) -> None:
    good = fo.TurnScore(checked=True, right=True, repeated=0)
    bad = fo.TurnScore(checked=True, right=False, repeated=2, why=("2 repeated call(s)",))
    free = fo.TurnScore(checked=False, right=True, repeated=0)
    scores = [fo.ScriptScore("a", (free, good)), fo.ScriptScore("b", (good, bad))]
    assert [s.passed for s in scores] == [True, False]
    assert fo.summary(scores) == {
        "scripts": 2,
        "passed": 1,
        "turns_checked": 3,
        "turns_right": 2,
        "repeated_calls": 2,
    }


def test_a_recording_of_the_wrong_length_is_refused(fo: ModuleType) -> None:
    with pytest.raises(ValueError, match="1 turns recorded for 2 expected"):
        fo.score_script("s", [fo.TurnExpected(say="A"), fo.TurnExpected(say="B")], [record(fo, [], None)])


# ── The driver, on René's real turn (fake model, the tools' fakes) ──────────────────────────────────


class RunStats:
    """`StatsLog` over the graph tests' run log."""

    def __init__(self, chat: Chat) -> None:
        self.chat = chat

    @property
    def stats(self) -> dict[int, dict[str, Any]]:
        return {i: run.get("stats", {}) for i, run in self.chat.runs.runs.items()}


def test_run_script_drives_one_thread_and_scores_a_follow_up_resolved_by_code(fo: ModuleType) -> None:
    chat = Chat(
        STOP,
        answer_json("[Export Gantt PDF](REQ-11) est 1re."),
        tool_call("get_ranking", top=2),
        STOP,
        answer_json("[Export Gantt PDF](REQ-11) est toujours 1re."),
    )
    turns = [
        fo.TurnExpected(say="Où en est la demande 11 ?", about=REQ, subject=REQ),
        fo.TurnExpected(say="Celle-ci est-elle toujours 1re ?", page="priorisation", about=REQ, subject=REQ),
    ]
    records = asyncio.run(fo.run_script(chat.context(), RunStats(chat), turns, THREAD))

    assert [[(c.name, c.auto) for c in r.calls] for r in records] == [
        [("get_object", True)],
        [("get_object", True), ("get_ranking", False)],  # « celle-ci » read by code, before the model
    ]
    score = fo.score_script("live-like", turns, records)
    assert score.passed, score
    assert fo.summary([score])["turns_right"] == 2
