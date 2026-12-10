"""An answer's trace (TC.34a): what René did on his way to an answer and what code refused, read from what
the run already records.

Pure, offline: the run's facts read from a run of today and from older shapes (a key missing, a value of
another shape reads as none); each refusal of the answer check grouped into its named check, on the check's
own refusals (`check_answer` run here, so a change of its words breaks this test, not the console); the
trace of one answer (the calls in order with their outcomes, the refused calls, the steered round, the
refused attempts, the links, the fallback); the score's view of it; and « Results », code's gates counted
per model and per area over the turns René had.
"""

from decimal import Decimal
from typing import Any

import pytest

from app.assistant.answers.answer import Answer
from app.assistant.answers.check import Refused, check_answer
from app.assistant.answers.fallback import FALLBACK
from app.assistant.refs import ObjectRef
from app.bench.model import AnswerView, RunFacts
from app.bench.results import SessionInput, results
from app.bench.score import score_answer
from app.bench.store import RUN_STATS, run_facts
from app.bench.trace import REFUSAL_CHECKS, RefusalCheck, refusal_checks, shown_reason, trace_of
from app.db.models import BenchErrorKind, BenchSlot, BenchStatus
from tests.bench.support.results import (
    GEMMA,
    GEMMA_KEY,
    MEDIUM,
    MEDIUM_KEY,
    QS,
    SELECTION,
    row,
    session_input,
)
from tests.bench.support.score import answer, q

A, B = BenchSlot.A, BenchSlot.B

SEEN = {"request": [3], "wiki": [5]}
ALLOWED = {Decimal(3)}
SECTIONS = {ObjectRef("wiki", 5): ["Exports planifiés"]}
ASKS_TO_COMPUTE = "Multiplie le RICE de REQ-3 par deux"
PLAIN = "Où en est REQ-3 ?"


def refusal(text: str, refs: list[str] | None = None, *, story_shown: bool = False) -> str:
    """The answer check's own refusal of `text`, as the run records it (`stats.refused`)."""
    with pytest.raises(Refused) as refused:
        check_answer(Answer(reponse=text, refs=refs or []), SEEN, ALLOWED, SECTIONS, story_shown=story_shown)
    return str(refused.value)


def with_facts(done: AnswerView, **stats: Any) -> AnswerView:
    return done.model_copy(update={"ran": RunFacts.model_validate(stats)})


# ── The run's facts, old and new ────────────────────────────────────────────────────────────────────


TODAY = {
    "prompts": {"assistant_system": "19"},
    "clarified": False,
    "invalid_calls": 1,
    "focus": {"primary": "REQ-3"},
    "refused_calls": [{"name": "simulate_ranking", "args": {"ref": "REQ-3"}, "error": "champ manquant"}],
    "refused": ["chiffres absents des données : 4,5 ; recopie"],
    "steered": "simulate_ranking",
    "dropped_links": ["RUN-2"],
    "reworded": ["wiki:5"],
    "rounds": 2,
    "tool_turns": 3,
    "fallback": False,
    "intent": {"kind": "question", "source": "model", "confidence": "high", "route": "agent"},  # TC.36
}


def test_a_run_of_today_reads_every_fact_the_trace_needs() -> None:
    facts = RunFacts.model_validate(TODAY)
    assert facts.refused == ["chiffres absents des données : 4,5 ; recopie"]
    assert facts.steered == "simulate_ranking"
    assert (facts.dropped_links, facts.reworded) == (["RUN-2"], ["wiki:5"])
    assert (facts.rounds, facts.tool_turns, facts.fallback, facts.invalid_calls) == (2, 3, False, 1)
    assert facts.refused_calls[0]["name"] == "simulate_ranking"


def test_an_older_run_reads_as_none_and_says_it_did_not_record_the_attempts() -> None:
    facts = RunFacts.model_validate({"prompts": {"assistant_system": "12"}, "invalid_calls": 0})
    assert facts.refused is None  # not recorded then: never read as « no attempt refused »
    assert (facts.steered, facts.rounds, facts.tool_turns, facts.fallback) == (None, None, None, None)
    assert (facts.refused_calls, facts.dropped_links, facts.reworded) == ([], [], [])


def test_the_intent_read_first_reaches_the_trace_and_an_older_run_has_none() -> None:
    """TC.36 (ADR-106): `stats.intent` as the turn records it, read leniently into the trace."""
    intent = {
        "kind": "what_if",
        "source": "model",
        "confidence": "medium",
        "route": "agent",
        "fallback": "simulate_ranking refused: un bug",
        "simulation": {"changes": [{"request": "REQ-3", "moscow": "must"}]},
        "seconds": 1.42,
        "attempts": 1,
    }
    shown = trace_of([], RunFacts.model_validate({**TODAY, "intent": intent}), PLAIN, "ok").intent
    assert shown is not None
    assert (shown.kind, shown.source, shown.confidence, shown.route) == (
        "what_if",
        "model",
        "medium",
        "agent",
    )
    assert (shown.fallback, shown.seconds) == ("simulate_ranking refused: un bug", 1.42)
    before = {k: v for k, v in TODAY.items() if k != "intent"}  # a run before TC.36
    assert trace_of([], RunFacts.model_validate(before), PLAIN, "ok").intent is None
    odd = trace_of(
        [], RunFacts.model_validate({**TODAY, "intent": {"kind": 3, "seconds": True}}), PLAIN, "ok"
    )
    assert odd.intent is not None and (odd.intent.kind, odd.intent.seconds) == (None, None)
    assert "intent" in RUN_STATS


def test_a_value_of_another_shape_reads_as_none() -> None:
    facts = RunFacts.model_validate(
        {
            "prompts": ["assistant_system"],
            "clarified": "no",
            "invalid_calls": True,  # a bool is not a count
            "focus": "REQ-3",
            "refused_calls": [{"name": "search"}, "search"],
            "refused": "chiffres absents",
            "steered": 3,
            "dropped_links": ["RUN-2", 7],
            "reworded": None,
            "rounds": "2",
            "tool_turns": 1.5,
            "fallback": 1,
        }
    )
    assert facts.prompts == {} and facts.clarified is None and facts.invalid_calls is None
    assert facts.focus is None and facts.refused_calls == [{"name": "search"}]
    assert facts.refused is None and facts.steered is None and facts.dropped_links == ["RUN-2"]
    assert facts.reworded == [] and facts.rounds is None and facts.tool_turns is None
    assert facts.fallback is None


def test_the_store_reads_the_joined_values_in_their_order_and_fewer_as_none() -> None:
    assert run_facts(*(TODAY[k] for k in RUN_STATS)) == RunFacts.model_validate(TODAY)
    assert run_facts() == RunFacts()  # no run: nothing joined
    assert run_facts({"assistant_system": "19"}).prompts == {"assistant_system": "19"}


# ── A refusal, grouped into its check ───────────────────────────────────────────────────────────────


def test_an_invented_figure_is_its_own_check_unless_the_po_asked_to_compute() -> None:
    said = refusal("REQ-3 passe à 7 points.", ["REQ-3"])
    assert refusal_checks(said, PLAIN) == ["invented_figure"]
    assert refusal_checks(said, ASKS_TO_COMPUTE) == ["computing"]


@pytest.mark.parametrize(
    ("text", "refs"),
    [
        ("Voir [la demande](REQ-9).", ["REQ-9"]),  # a ref no tool showed (kept in the refs)
        ("Voir REQ-3.", ["propose_priority:3"]),  # a ref outside the grammar
        ("Voir [REQ-3](wiki:5).", []),  # a link whose words name another key
        ("Voir [la facturation](wiki:5).", []),  # a section link worded unlike its heading
    ],
)
def test_every_link_refusal_is_the_link_check(text: str, refs: list[str]) -> None:
    assert refusal_checks(refusal(text, refs), PLAIN) == ["link"]


def test_a_story_written_out_is_the_story_form_check() -> None:
    said = refusal("En tant que PO, je veux exporter.", story_shown=True)
    assert refusal_checks(said, PLAIN) == ["story_form"]


def test_one_refusal_may_name_several_checks_in_their_order() -> None:
    said = refusal("En tant que PO, [REQ-9](REQ-3) vaut 7.", ["REQ-3"], story_shown=True)
    assert refusal_checks(said, PLAIN) == ["invented_figure", "link", "story_form"]


def test_a_refusal_code_does_not_name_is_other() -> None:
    schema = "1 validation error for Answer\nreponse\n  Field required [type=missing]"
    assert refusal_checks(schema, PLAIN) == ["other"]


def test_the_last_attempt_s_refusal_reads_without_the_router_s_prefix() -> None:
    said = refusal("REQ-3 passe à 7 points.", ["REQ-3"])
    last = f"local: invalid structured output after one retry: {said}"
    assert shown_reason(last) == said
    assert refusal_checks(last, PLAIN) == ["invented_figure"]


def test_the_checks_are_a_fixed_list() -> None:
    assert REFUSAL_CHECKS == ("invented_figure", "computing", "link", "story_form", "other")


# ── One answer's trace ──────────────────────────────────────────────────────────────────────────────


def chip(name: str, count: int = 2, **more: Any) -> dict[str, Any]:
    ids = {"request": [3]} if count else {}
    return {"name": name, "args": {"ref": "REQ-3"}, "summary": {"count": count, "ids": ids}, "ms": 40, **more}


def test_the_calls_ran_in_order_with_their_outcomes_then_those_code_refused() -> None:
    tools = [
        chip("get_object", auto=True),
        chip("list_items", count=0),
        chip("get_ranking", error="plan indisponible"),
        chip("simulate_ranking"),
    ]
    refused = [
        {"name": "simulate_ranking", "args": {"ref": "REQ-3"}, "error": "arguments invalides : request"}
    ]
    done = with_facts(answer("ok", tools=tools), refused_calls=refused, invalid_calls=1)
    calls = done.trace.calls
    assert [(c.name, c.outcome, c.rows, c.by_code) for c in calls] == [
        ("get_object", "ran", 2, True),
        ("list_items", "empty", 0, False),
        ("get_ranking", "failed", None, False),
        ("simulate_ranking", "ran", 2, False),
        ("simulate_ranking", "refused", None, False),
    ]
    assert calls[2].detail == "plan indisponible"
    assert calls[4].detail == "arguments invalides : request" and calls[4].args == {"ref": "REQ-3"}
    assert done.trace.unlisted_refused == 0


def test_an_older_run_counts_refused_calls_it_does_not_name() -> None:
    done = with_facts(answer("ok"), invalid_calls=2)
    assert done.trace.unlisted_refused == 2
    assert not [c for c in done.trace.calls if c.outcome == "refused"]


def test_the_trace_says_the_steered_round_the_attempts_the_links_and_the_fallback() -> None:
    first = refusal("REQ-3 passe à 7 points.", ["REQ-3"])
    done = with_facts(
        answer("REQ-3 est 3e."),
        refused=[first],
        steered="simulate_ranking",
        dropped_links=["RUN-2"],
        reworded=["wiki:5"],
        fallback=False,
        rounds=1,
    )
    trace = done.trace
    assert trace.steered == "simulate_ranking" and trace.rounds == 1
    assert [(a.attempt, a.checks) for a in trace.attempts] == [(1, ["invented_figure"])]
    assert trace.attempts[0].reason == first
    assert trace.retried and trace.fallback is False and trace.attempts_recorded
    assert (trace.dropped_links, trace.reworded) == (["RUN-2"], ["wiki:5"])
    assert trace.checks == ["invented_figure"]


def test_both_attempts_refused_end_on_the_fallback() -> None:
    said = refusal("REQ-3 passe à 7 points.", ["REQ-3"])
    asked = answer(FALLBACK + " Laquelle ?").model_copy(update={"question": ASKS_TO_COMPUTE})
    done = with_facts(asked, refused=[said, f"mistral: invalid structured output after one retry: {said}"])
    trace = done.trace
    assert [(a.attempt, a.checks) for a in trace.attempts] == [(1, ["computing"]), (2, ["computing"])]
    assert trace.fallback is True and not trace.retried  # the run did not say: the text does


def test_an_older_run_says_its_attempts_were_not_recorded() -> None:
    trace = answer("REQ-3 est 3e.").trace
    assert not trace.attempts_recorded and trace.attempts == [] and trace.fallback is False


def test_a_running_answer_has_an_empty_trace() -> None:
    trace = answer("", status=BenchStatus.RUNNING, tools=[]).trace
    assert trace.calls == [] and trace.fallback is None


def test_the_score_names_the_checks_that_refused_an_attempt() -> None:
    said = refusal("REQ-3 passe à 7 points.", ["REQ-3"])
    done = with_facts(answer("rang 3 [REQ-3](REQ-3)", refs=["REQ-3"]), refused=[said], fallback=False)
    checks: list[RefusalCheck] = score_answer(q(figures=[("rang", "3")]), done).refused_by
    assert checks == ["invented_figure"]


# ── Results: code's gates per model and per area ────────────────────────────────────────────────────


def gemma_and_medium(sid: int, base: int, gemma: dict[str, Any], **kw: Any) -> SessionInput:
    """Gemma in René A answering q01 with `gemma`'s run facts (and its `tools`), q02 and q03 plainly; Mistral
    medium in René B, plainly. A plain run records that nothing was refused."""
    facts = dict(gemma)
    tools = facts.pop("tools", None)
    plain = RunFacts.model_validate({"refused": [], "fallback": False})
    answers = []
    for i, x in enumerate(QS):
        update: dict[str, Any] = {"ran": RunFacts.model_validate(facts) if x.id == "q01" else plain}
        if x.id == "q01" and tools is not None:
            update["tools"] = tools
        answers.append(row(base + 2 * i, x.id, A, GEMMA).model_copy(update=update))
        answers.append(row(base + 2 * i + 1, x.id, B, MEDIUM).model_copy(update={"ran": plain}))
    return session_input(sid, answers, **kw)


def test_results_count_code_s_gates_per_model_and_per_area() -> None:
    figure = refusal("REQ-3 passe à 7 points.", ["REQ-3"])
    link = refusal("Voir [la demande](REQ-9).", ["REQ-9"])
    first = gemma_and_medium(
        1,
        100,
        {
            "tools": [
                chip("get_object", auto=True),
                chip("list_items", count=0),
                chip("search", error="hors"),
            ],
            "refused_calls": [{"name": "simulate_ranking", "args": {}, "error": "champ manquant"}],
            "invalid_calls": 1,
            "refused": [figure, link],
            "fallback": True,
            "steered": "simulate_ranking",
            "dropped_links": ["RUN-2"],
        },
    )
    second = gemma_and_medium(
        2, 200, {"refused": [figure], "fallback": False, "invalid_calls": 2, "reworded": ["wiki:5"]}
    )
    found = results([first, second], SELECTION)
    gemma, medium = found.code_gates[GEMMA_KEY], found.code_gates[MEDIUM_KEY]
    assert (gemma.answers, gemma.recorded) == (6, 6)
    # three chips in session 1's q01, one (the test row's own) in each of the five other answers
    assert (gemma.calls, gemma.by_code, gemma.empty_calls, gemma.failed_calls) == (8, 1, 1, 1)
    assert (gemma.refused_calls, gemma.answers_with_refused_call) == (3, 2)  # one named, two only counted
    refusals = {r.check: r for r in gemma.refusals}
    assert list(refusals) == list(REFUSAL_CHECKS)  # every check, in order, a row even at zero
    assert (refusals["invented_figure"].attempts, refusals["invented_figure"].answers) == (2, 2)
    assert (refusals["link"].attempts, refusals["link"].answers) == (1, 1)
    assert [(a.session_id, a.question_id) for a in refusals["invented_figure"].questions] == [
        (1, "q01"),
        (2, "q01"),
    ]
    assert refusals["computing"].attempts == 0
    assert (gemma.fallbacks, gemma.retried, gemma.steered) == (1, 1, 1)
    assert (gemma.dropped_links, gemma.reworded) == (1, 1)
    assert (medium.refused_calls, medium.fallbacks, medium.retried, medium.recorded) == (0, 0, 0, 6)
    assert sum(r.attempts for r in medium.refusals) == 0
    by_area = {area.session_id: area.code_gates for area in found.areas}
    assert by_area[1][GEMMA_KEY].fallbacks == 1 and by_area[2][GEMMA_KEY].fallbacks == 0
    assert by_area[2][GEMMA_KEY].retried == 1


def test_results_say_how_many_runs_recorded_the_attempts() -> None:
    older = gemma_and_medium(1, 100, {"invalid_calls": 0})  # q01's run predates `refused`
    gemma = results([older], SELECTION).code_gates[GEMMA_KEY]
    assert (gemma.answers, gemma.recorded) == (3, 2)


def test_a_turn_not_answered_is_out_of_code_s_gates() -> None:
    lost = row(1, "q01", A, GEMMA, kind=BenchErrorKind.PROVIDER)
    lost = lost.model_copy(update={"ran": RunFacts.model_validate({"refused": ["x"], "invalid_calls": 1})})
    gemma = results([session_input(1, [lost])], SELECTION).code_gates[GEMMA_KEY]
    assert (gemma.answers, gemma.refused_calls) == (0, 0)
