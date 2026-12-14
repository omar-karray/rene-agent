"""The router eval's own logic (evals/intent/run.py, TC.36): its cases, their checks and the scoring are code,
so they are tested too, offline, on the scripted chat model. The measurement itself calls the model and is run
by the lead (`make eval-intent`)."""

import asyncio
import importlib.util
import json
import sys
from collections import Counter
from types import ModuleType
from typing import Any, cast

import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage

from app.assistant.intent import PROMPT, Reading, read_by_code
from app.assistant.tools.readers.simulate import SimulateRankingArgs
from app.core.llm import LLMRouter
from app.evalruns.kinds import kind_of
from tests.assistant.support.chat import ENV
from tests.support import paths
from tests.support.fakes import ScriptedToolModel

ROOT = paths.REPO
RUN_PY = ROOT / "evals" / "intent" / "run.py"


@pytest.fixture(scope="module")
def run() -> ModuleType:
    spec = importlib.util.spec_from_file_location("evals_intent_run", RUN_PY)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["evals_intent_run"] = module  # dataclasses resolve their module by name
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def cases(run: ModuleType) -> dict[str, Any]:
    return {c.id: c for c in run.load_cases()}


def test_the_set_covers_each_intent_with_the_brief_s_cases(cases: dict[str, Any]) -> None:
    assert len(cases) == 80
    assert Counter(c.kind for c in cases.values()) == {
        "what_if": 17,
        "docs": 7,
        # three a story asked by the skill's word, no slash (René logic 2); two of read_intent v10
        "change": 17,
        "question": 34,
        "acknowledge": 5,  # René logic 1, and a typed « oui » / « non » (René logic 2)
    }
    messages = {c.message: c for c in cases.values()}
    q12 = messages["Si l'effort de REQ-240 tombait à 2 points, passerait-elle dans le prochain sprint ?"]
    assert q12.simulation == {"changes": [{"request": "REQ-240", "effort_points": 2.0}]}
    assert messages["Avec REQ-127 en Must, à quoi ressemblerait le plan ?"].kind == "what_if"
    assert messages["Je voudrais savoir si REQ-127 est classée en Must."].kind == "question"
    relative = [c for c in cases.values() if c.kind == "what_if" and c.simulation is None]
    assert sorted(c.id for c in relative) == ["wi-relatif-effort", "wi-relatif-impact"]
    assert all(len(c.why) > 30 for c in cases.values())


def test_a_typed_decision_and_a_bare_command_are_read_by_code_with_their_label(cases: dict[str, Any]) -> None:
    """René logic 2 (bench session 230, set C16B): no model reads them; a command followed by a change does
    go to the model."""
    read = ("ack-oui-tape-carte-appliquee", "ack-non-tape-carte-ignoree", "cmd-organiser-seul")
    for id in (*read, "cmd-organiser-deux-cles", "cmd-oui-apres-offre"):
        reading = read_by_code(cases[id].asked())
        assert reading is not None and reading.source == "code", id
        assert (reading.kind, reading.action) == (cases[id].kind, cases[id].expected_action), id
    assert read_by_code(cases["cmd-organiser-avec-changement"].asked()) is None


def test_a_case_gets_its_keys_from_her_words_unless_it_names_them(cases: dict[str, Any]) -> None:
    two = cases["wi-two-changes"]
    assert [str(r) for r in two.designated] == ["REQ-127", "REQ-240"] and two.allowed() == [127, 240]
    selected = cases["wi-selection"]
    assert selected.designated == () and selected.allowed() == [133]
    asked = selected.asked()
    assert list(asked.screen) == [
        "page affichée : Priorisation (classement RICE, MoSCoW)",
        "sélection à l'écran : demande REQ-133",
    ]
    follow = cases["wi-follow-up"].asked()
    assert follow.before == "Et si REQ-127 passait en Must ?" and [str(r) for r in follow.designated] == [
        "REQ-127"
    ]


def test_the_set_labels_what_a_question_is_about_with_its_look_alikes(cases: dict[str, Any]) -> None:
    """read_intent v5 (rev 2 layer 3): at least six ranking phrasings, four of the bugs' triage, six
    look-alikes that must read null; every other case expects null too."""
    about = Counter(c.about for c in cases.values())
    assert (about["ranking"], about["bug_triage"]) == (6, 4)
    look_alikes = [c for c in cases.values() if c.id.startswith("ab-not-")]
    assert len(look_alikes) >= 6 and all(c.about is None and c.kind == "question" for c in look_alikes)
    assert all(c.kind == "question" for c in cases.values() if c.about is not None)
    follow_up = cases["ab-rank-derriere"]
    assert follow_up.before is not None and [str(r) for r in follow_up.designated] == ["REQ-240"]


def test_a_case_the_tool_would_refuse_or_a_kind_off_the_list_stops_the_load(run: ModuleType) -> None:
    base = {"id": "x", "why": "a case", "message": "Et si REQ-1 passait en Must ?", "kind": "what_if"}
    with pytest.raises(ValueError, match="a what-if, and only a what-if"):
        run._case(base)
    with pytest.raises(ValueError, match="a what-if, and only a what-if"):
        run._case(base | {"kind": "question", "simulation": None})
    with pytest.raises(ValueError):
        run._case(base | {"simulation": {"changes": [{"request": "REQ-1", "effort_points": 500}]}})
    with pytest.raises(ValueError, match="not one of"):
        run._case(base | {"kind": "plan"})
    with pytest.raises(ValueError, match="says why"):
        run._case({**base, "why": " ", "kind": "question"})
    with pytest.raises(ValueError, match="for a question only"):
        run._case(base | {"kind": "change", "about": "ranking"})
    with pytest.raises(ValueError, match="for a question only"):
        run._case(base | {"kind": "question", "about": "backlog"})


def _reading(kind: str, simulation: dict[str, Any] | None = None, **more: Any) -> Reading:
    args = None if simulation is None else SimulateRankingArgs.model_validate(simulation)
    return Reading(kind, more.pop("source", "model"), simulation=args, **more)  # type: ignore[arg-type]


def test_a_what_if_scores_its_intent_its_slots_and_its_route(run: ModuleType, cases: dict[str, Any]) -> None:
    case = cases["wi-ressemblerait"]
    right = run.score(case, _reading("what_if", case.simulation, confidence="high", seconds=1.2, attempts=1))
    assert (right["kind_ok"], right["slots_ok"], right["route"], right["passed"]) == (
        True,
        True,
        "simulation",
        True,
    )

    other = {"changes": [{"request": "REQ-127", "moscow": "should"}]}
    slot = run.score(case, _reading("what_if", other, confidence="high"))
    assert (slot["kind_ok"], slot["slots_ok"], slot["route_ok"], slot["passed"]) == (True, False, True, False)

    low = run.score(case, _reading("what_if", case.simulation, confidence="low"))
    assert (low["route"], low["fallback"], low["passed"]) == ("agent", "low confidence", False)

    wrong = run.score(case, _reading("question", confidence="high"))
    assert (wrong["kind_ok"], wrong["slots_ok"], wrong["passed"]) == (False, False, False)


def test_a_relative_value_expects_no_simulation_and_the_agent_loop(
    run: ModuleType, cases: dict[str, Any]
) -> None:
    """A what-if labelled `simulation: null` (a relative value, never computed: rule 1) passes on a read that
    supposes nothing, routed to the agent loop; a read that computed a value fails its slots."""
    case = cases["wi-relatif-effort"]
    right = run.score(case, _reading("what_if", None, confidence="high"))
    assert (right["slots_ok"], right["route"], right["route_ok"], right["passed"]) == (
        True,
        "agent",
        True,
        True,
    )
    empty = run.score(case, _reading("what_if", {"changes": []}, confidence="high"))
    assert empty["passed"] is True  # no change, lens nor horizon: supposes nothing, as null
    computed = {"changes": [{"request": "REQ-240", "effort_points": 2.5}]}
    wrong = run.score(case, _reading("what_if", computed, confidence="high"))
    assert (wrong["slots_ok"], wrong["route"], wrong["passed"]) == (False, "simulation", False)
    mixed = cases["wi-relatif-mixte"]
    assert mixed.simulation == {"changes": [{"request": "REQ-127", "moscow": "must"}]}


def test_a_change_routes_to_the_agent_and_has_no_slots(run: ModuleType, cases: dict[str, Any]) -> None:
    item = run.score(cases["ch-bascule-must"], _reading("change", confidence="high", action="unclear"))
    assert (item["slots_ok"], item["route"], item["fallback"], item["passed"]) == (None, "agent", None, True)


@pytest.mark.parametrize(
    ("case_id", "read", "expected", "ok"),
    [
        ("ch-renomme-theme", "rename", "rename", True),
        ("ch-renomme-theme", "unclear", "rename", False),
        ("ch-bascule-must", "unclear", "unclear", True),  # a priority: no action of the router's list
        ("ch-bascule-must", "move", "unclear", False),
        ("ch-story", "draft_story", "draft_story", True),  # reserved: read and scored, no skill loads
        ("q-bonjour", None, None, True),  # any other kind names none
    ],
)
def test_a_change_scores_the_action_it_names_beside_its_kind(
    run: ModuleType, cases: dict[str, Any], case_id: str, read: str | None, expected: str | None, ok: bool
) -> None:
    case = cases[case_id]
    item = run.score(case, _reading(case.kind, confidence="high", action=read))
    assert (item["read_action"], item["expected_action"], item["action_ok"]) == (read, expected, ok)
    assert item["passed"] is ok


def test_the_phrasing_labels_map_to_the_router_s_actions(run: ModuleType) -> None:
    """The set's finer labels: `create` is `create_request`; a need corrected is `correct_need`, a bug's
    decision `change_bug` (read_intent v10); a priority, a placement are `unclear` (no action of the router's
    list); a question or a what-if, none."""
    expected = {c.id: c.expected_action for c in run.load_cases(run.PHRASING)}
    assert expected["cr-nouvelle-demande"] == "create_request"
    assert expected["an-lance"] == "analyse" and expected["an-re-analyse-espace"] == "reanalyse"
    assert expected["or-fusione"] == "merge" and expected["th-supprime-vide"] == "delete_theme"
    assert {expected[i] for i in ("pr-must-promesse", "pl-range-besoin")} == {"unclear"}
    assert {expected[i] for i in ("nd-oubli", "nd-meme-chose", "nd-hors-analyse")} == {"correct_need"}
    assert {expected[i] for i in ("bg-severite", "bg-pas-un-bug", "bg-pas-corrige", "bg-vrai-bug")} == {
        "change_bug"
    }
    assert expected["pt-depuis-hier"] is None and expected["wi-could-sans-accent"] is None
    # a bug's sheet is drafted in the story skill (ADR-123); René never sends it, so a send asked is `unclear`
    assert expected["bs-fiche-du-bug"] == "draft_story" and expected["bs-envoie-dans-plane"] == "unclear"


def test_a_change_without_its_action_stops_the_load(run: ModuleType) -> None:
    with pytest.raises(ValueError, match="says its action"):
        run._case({"id": "x", "why": "a reason", "message": "Passe REQ-1 en Must.", "kind": "change"})


def test_the_summary_scores_the_action_over_the_change_cases(run: ModuleType) -> None:
    def item(case_id: str, expected: str, read: str | None, kind: str = "change") -> dict[str, Any]:
        return {
            "round": 1,
            "id": case_id,
            "expected": kind,
            "kind": kind,
            "kind_ok": True,
            "source": "model",
            "simulation": None,
            "slots_ok": None,
            "about": None,
            "about_ok": True,
            "read_action": read,
            "expected_action": expected if kind == "change" else None,
            "action_ok": read == (expected if kind == "change" else None),
            "route_ok": True,
            "fallback": None,
            "passed": True,
            "seconds": 1.0,
            "attempts": 1,
            "refused": None,
        }

    items = [
        item("a", "analyse", "analyse"),
        item("b", "analyse", "unclear"),
        item("c", "merge", "merge"),
        item("q", "none", None, kind="question"),  # not counted: a question names no action
    ]
    summary = run.summarize(items, [None])

    assert summary["action_exact"] == 0.667
    assert summary["per_intent_action"] == {
        "analyse": {"found": 1, "total": 2, "rate": 0.5},
        "merge": {"found": 1, "total": 1, "rate": 1.0},
    }
    assert summary["action_misses"] == [{"id": "b", "round": 1, "expected": "analyse", "read": "unclear"}]
    # a case read with another action on another round is unstable
    again = [*items, item("a", "analyse", "reanalyse") | {"round": 2}]
    assert run.stability(again)["unstable"] == ["a"]


def test_both_intent_kinds_show_the_action_column(run: ModuleType) -> None:
    for kind_id in ("assistant.intent", "assistant.phrasing"):
        assert "action_exact" in [h.key for h in kind_of(kind_id).headlines]


def test_what_a_question_is_about_is_scored_and_a_look_alike_read_as_a_list_fails(
    run: ModuleType, cases: dict[str, Any]
) -> None:
    ranking = cases["ab-rank-sous-ligne"]
    right = run.score(ranking, _reading("question", confidence="high", about="ranking"))
    assert (right["about"], right["expected_about"], right["about_ok"], right["passed"]) == (
        "ranking",
        "ranking",
        True,
        True,
    )
    missed = run.score(ranking, _reading("question", confidence="high"))
    assert (missed["about_ok"], missed["kind_ok"], missed["passed"]) == (False, True, False)
    triage = run.score(cases["ab-bug-corriger"], _reading("question", confidence="high", about="ranking"))
    assert triage["about_ok"] is False  # the ranking read for the bugs' triage: the wrong list
    counted = _reading("question", confidence="high", about="bug_triage")
    look_alike = run.score(cases["ab-not-compte-bugs"], counted)
    assert (look_alike["about_ok"], look_alike["passed"]) == (False, False)
    other = run.score(cases["ch-bascule-must"], _reading("change", confidence="high"))
    assert (other["about"], other["about_ok"]) == (None, True)  # every other case expects null


def test_the_summary_counts_what_questions_are_about_per_label(run: ModuleType) -> None:
    def item(case_id: str, expected: str | None, read: str | None) -> dict[str, Any]:
        return {
            "round": 1,
            "id": case_id,
            "expected": "question",
            "kind": "question",
            "kind_ok": True,
            "source": "model",
            "simulation": None,
            "slots_ok": None,
            "about": read,
            "expected_about": expected,
            "about_ok": read == expected,
            "route_ok": True,
            "fallback": None,
            "passed": read == expected,
            "seconds": 1.0,
            "attempts": 1,
            "refused": None,
        }

    items = [
        item("r", "ranking", "ranking"),
        item("b", "bug_triage", None),
        item("n", None, "ranking"),
        item("m", None, None),
    ]
    summary = run.summarize(items, [None])

    assert summary["about_exact"] == 0.5
    assert summary["per_about"] == {
        "ranking": {"found": 1, "total": 1, "rate": 1.0},
        "bug_triage": {"found": 0, "total": 1, "rate": 0.0},
        "none": {"found": 1, "total": 2, "rate": 0.5},
    }
    assert summary["about_misses"] == [
        {"id": "b", "round": 1, "expected": "bug_triage", "read": None},
        {"id": "n", "round": 1, "expected": None, "read": "ranking"},
    ]


def test_the_summary_counts_per_kind_the_fallbacks_the_latency_and_the_stability(run: ModuleType) -> None:
    def item(case_id: str, expected: str, read: str, round_no: int = 1, **more: Any) -> dict[str, Any]:
        return {
            "round": round_no,
            "id": case_id,
            "expected": expected,
            "kind": read,
            "kind_ok": expected == read,
            "source": "model",
            "simulation": None,
            "slots_ok": None,
            "route_ok": expected == read,
            "fallback": None,
            "passed": expected == read,
            "seconds": 1.0,
            "attempts": 1,
            "refused": None,
        } | more

    items = [
        item("a", "what_if", "what_if", slots_ok=True, simulation={"changes": []}, seconds=2.0),
        item("b", "docs", "docs", source="code", seconds=None, attempts=None),
        item("c", "change", "question", fallback="low confidence", attempts=2),
        item("a", "what_if", "what_if", 2, slots_ok=True, simulation={"changes": [{"request": "REQ-1"}]}),
        item("b", "docs", "docs", 2, source="code", seconds=None, attempts=None),
        item("c", "change", "question", 2),
        {"round": 2, "id": "d", "expected": "question", "error": "local: timeout"},
    ]
    summary = run.summarize(items, [None])

    assert (summary["cases"], summary["answered"], summary["failed"]) == (4, 6, 1)
    assert summary["accuracy"] == 0.667 and summary["per_kind"]["change"] == {
        "found": 0,
        "total": 2,
        "rate": 0.0,
    }
    assert summary["confusions"][0] == {"id": "c", "round": 1, "expected": "change", "read": "question"}
    assert summary["slots_exact"] == 1.0 and summary["fallback_rate"] == 0.167
    assert summary["read_by_code"] == 0.333 and summary["model_accuracy"] == 0.5
    assert summary["latency"] == {"model_reads": 4, "mean_s": 1.25, "median_s": 1.0, "max_s": 2.0}
    assert summary["stability"] == {"rate": 0.667, "unstable": ["a"]}  # a's slots differ between rounds
    assert summary["cost"]["calls"] == 5 and summary["cost"]["retries"] == 1


def test_a_round_reads_each_case_through_the_production_read(run: ModuleType, cases: dict[str, Any]) -> None:
    """Offline: code reads the q12 question with no call; the model reads the paraphrase."""
    answer = {
        "kind": "what_if",
        "confidence": "high",
        "simulation": {"changes": [{"request": "REQ-127", "moscow": "must"}]},
    }
    model = ScriptedToolModel(script=[AIMessage(json.dumps(answer))])
    router = LLMRouter(ENV, models={"local": cast(BaseChatModel, model)})
    chosen = [cases["wi-q12-effort"], cases["wi-ressemblerait"]]

    items, tokens, stopped = asyncio.run(run.run_cases(router, chosen, 1))

    assert (
        stopped is None and len(model.seen) == 1 and str(model.seen[0][0].content) == PROMPT.render_system()
    )
    assert [(i["id"], i["source"], i["passed"]) for i in items] == [
        ("wi-q12-effort", "code", True),
        ("wi-ressemblerait", "model", True),
    ]
    assert tokens == [None]


def test_a_provider_lost_ends_the_run_with_its_reason(run: ModuleType, cases: dict[str, Any]) -> None:
    model = ScriptedToolModel(script=[ConnectionError("refused")])
    router = LLMRouter(ENV, models={"local": cast(BaseChatModel, model)})

    items, _, stopped = asyncio.run(run.run_cases(router, [cases["wi-ressemblerait"], cases["q-bonjour"]], 1))

    assert stopped is not None and "ConnectionError" in stopped
    assert len(items) == 1 and "error" in items[0]


# ── The phrasing set (rev 2, layer 0's L1.3), run by the same reader ─────────────────────────────────


def test_the_phrasing_set_loads_with_the_action_each_message_asks(run: ModuleType) -> None:
    phrasing = run.load_cases(run.PHRASING)

    assert len(phrasing) >= 40 and all(c.action for c in phrasing)
    assert {c.kind for c in phrasing} <= {"change", "question", "what_if", "docs"}
    intent = run.load_cases()  # the intent set labels its changes only (rev 2 L6.2)
    assert all((c.action is not None) == (c.kind == "change") for c in intent)


def test_the_summary_counts_the_intent_per_action_when_the_cases_name_one(run: ModuleType) -> None:
    def item(case_id: str, action: str | None, read: str) -> dict[str, Any]:
        row = {
            "round": 1,
            "id": case_id,
            "expected": "change",
            "kind": read,
            "kind_ok": read == "change",
            "source": "model",
            "simulation": None,
            "slots_ok": None,
            "route_ok": True,
            "fallback": None,
            "passed": read == "change",
            "seconds": 1.0,
            "attempts": 1,
            "refused": None,
        }
        return row if action is None else row | {"action": action}

    labelled = [
        item("a", "draft_story", "change"),
        item("b", "draft_story", "question"),
        item("c", "rename", "change"),
    ]
    summary = run.summarize(labelled, [None])

    assert summary["per_action"] == {
        "draft_story": {"found": 1, "total": 2, "rate": 0.5},
        "rename": {"found": 1, "total": 1, "rate": 1.0},
    }
    assert "per_action" not in run.summarize([item("a", None, "change")], [None])


def test_the_phrasing_flag_is_a_kind_of_its_own_in_the_catalogue(run: ModuleType) -> None:
    kind = kind_of("assistant.phrasing")
    assert kind.script == "evals/intent/run.py" and kind.args == ("--phrasing",)
    assert kind.cases_file == "evals/intent/phrasing.yaml"
    assert ROOT / kind.cases_file == run.PHRASING


def test_an_acknowledgment_case_carries_the_cards_decided_to_the_reader(cases: dict[str, Any]) -> None:
    """René logic 1: the reader sees the card she just decided, as code writes it, never its title."""
    applied = cases["ack-applique-de-mon-cote"]
    assert applied.decided == ("proposition 87 sur TH-14 : appliquée",)
    assert applied.asked().decided == applied.decided
    assert cases["ack-sans-carte"].decided == ()
    renamed = cases["ack-mais-renomme"]
    assert renamed.kind == "change" and renamed.expected_action == "rename"
