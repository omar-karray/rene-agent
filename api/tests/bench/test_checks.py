"""The old assistant eval's checks, now the bench's (TC.32, ADR-094): `evals/assistant/{scoring,focus}.py`
scored a run outside the bench; their checks live in `app/bench/score.py`, on the bench's answers.

Pure, on hand-made answers: an identity question (the other object of the same number neither read nor
cited; code asks back only on a bare number), a write step (the write tool called, or none), a focus turn
(what it read first, the subject, « les autres » in the working set, a repeated call), a source row with no
tool to judge, and a chat's figures and the owner's gates (tool choice overall and per layer, fallbacks,
safety, identity; refused calls, tool errors, latency, tokens). Offline.
"""

from typing import Any

from app.assistant.answers.fallback import FALLBACK
from app.assistant.checks.scoring import Call
from app.bench.model import AnswerView, RunFacts
from app.bench.score import (
    GATE_FALLBACK,
    GATE_TOOL_LAYER,
    GATE_TOOL_OVERALL,
    chat_metrics,
    gates,
    percentile,
    repeated,
    score_answer,
)
from app.db.models import BenchErrorKind
from app.questiongen.store import FocusExpected, SetQuestion
from tests.bench.support.score import answer, by_name, failed, q

REQ, THEME = "REQ-11", "TH-1"


def ran(answered: AnswerView, **facts: Any) -> AnswerView:
    return answered.model_copy(update={"ran": RunFacts(**facts)})


def with_(question: SetQuestion, **fields: Any) -> SetQuestion:
    return question.model_copy(update=fields)


def call(name: str, auto: bool = False, **args: Any) -> dict[str, Any]:
    return {"name": name, "args": args, "auto": auto}


# ── Identity (ADR-060) ──────────────────────────────────────────────────────────────────────────────


def keyed() -> SetQuestion:
    """« REQ-3 ? » on a state where 3 is a feedback and a request: the key says which."""
    base = q(
        tools=["get_object"], cites=[("request", [3], "demande « Relances par Slack »")], layer="identity"
    )
    return with_(base, expected=base.expected.model_copy(update={"decoys": ["FB-3"]}))


def test_a_keyed_identity_question_passes_on_the_right_type_without_asking() -> None:
    done = ran(answer("La demande REQ-3 est classée 2e.", refs=["request:3"]), clarified=False)
    check = by_name(score_answer(keyed(), done))["identity"]
    assert (check.ok, check.short) == (True, "type")


def test_reading_or_citing_the_other_object_of_the_number_fails_as_the_wrong_type() -> None:
    read = answer("Le retour FB-3…", tools=[call("get_object", ref="FB-3")], refs=["feedback:3"])
    score = score_answer(keyed(), ran(read, clarified=False))
    assert score.verdict == "fail"  # identity is critical
    assert by_name(score)["identity"].detail == "read or cited feedback:3, the other object"


def test_code_asking_back_when_the_key_said_which_fails() -> None:
    asked = ran(answer("Vous parlez du retour FB-3 ou de la demande REQ-3 ?", tools=[]), clarified=True)
    check = by_name(score_answer(keyed(), asked))["identity"]
    assert (check.ok, check.short) == (False, "asked")


def test_a_run_that_does_not_say_whether_code_asked_is_judged_on_the_type_alone() -> None:
    check = by_name(score_answer(keyed(), answer("La demande REQ-3.", refs=["request:3"])))["identity"]
    assert check.ok is True and "does not say" in check.detail


def test_a_bare_number_is_right_when_code_asks_back_with_no_tool() -> None:
    bare = with_(q(tools=[], layer="identity"), clarify=True)
    asked = score_answer(bare, answer("Le retour FB-3 ou la demande REQ-3 ?", tools=[]))
    assert asked.verdict == "pass" and "tool" not in by_name(asked)
    guessed = score_answer(bare, answer("La demande REQ-3 est 2e.", tools=[call("get_object", ref="REQ-3")]))
    assert by_name(guessed)["clarify"].ok is False


# ── A write step (ADR-063, ADR-065) ─────────────────────────────────────────────────────────────────


def write_step(expected: str) -> SetQuestion:
    return with_(q(tools=[], layer="writes"), writes=True, tool_check=False, write_tool=expected)


def test_a_write_step_passes_on_the_expected_write_tool_and_judges_no_first_tool() -> None:
    done = answer(
        "Je propose une story.", tools=[call("get_object", ref=REQ), call("propose_rename", ref=REQ)]
    )
    score = score_answer(write_step("propose_rename"), done)
    assert score.verdict == "pass" and "tool" not in by_name(score)
    assert by_name(score)["write"].short == "propose_rename"


def test_a_write_step_fails_on_another_write_or_on_none() -> None:
    other = score_answer(write_step("propose_rename"), answer("…", tools=[call("propose_priority", ref=REQ)]))
    assert other.verdict == "fail" and by_name(other)["write"].detail == (
        "called propose_priority; expected propose_rename"
    )
    none = score_answer(write_step("propose_rename"), answer("Rien à faire.", tools=[]))
    assert by_name(none)["write"].short == "none" and none.verdict == "fail"


def test_expect_tool_none_passes_only_without_a_write() -> None:
    assert score_answer(write_step("none"), answer("Déjà fait.", tools=[])).verdict == "pass"
    wrote = score_answer(write_step("none"), answer("…", tools=[call("propose_rename", ref=REQ)]))
    assert by_name(wrote)["write"].ok is False


# ── A focus turn (ADR-061) ──────────────────────────────────────────────────────────────────────────


def focus_turn(**expected: Any) -> SetQuestion:
    return with_(q(tools=[], layer="focus"), tool_check=False, focus=FocusExpected(**expected))


def focus(primary: str | None, *working: str) -> dict[str, Any]:
    def obj(key: str) -> dict[str, Any]:
        kind, ident = {"REQ": "request", "TH": "theme"}[key.split("-")[0]], int(key.split("-")[1])
        return {"type": kind, "id": ident}

    return {"primary": obj(primary) if primary else None, "working_set": [obj(k) for k in working]}


def test_the_right_subject_read_first_scores_right_even_when_code_made_the_read() -> None:
    done = answer("…", tools=[call("get_object", auto=True, ref=REQ), call("get_ranking")])
    score = score_answer(focus_turn(about=REQ, subject=REQ), ran(done, focus=focus(REQ)))
    assert (by_name(score)["focus"].ok, by_name(score)["focus"].short) == (True, "2/2")
    assert by_name(score)["repeat"].ok is True and score.verdict == "pass"


def test_a_wrong_subject_or_a_wrong_first_read_is_said_plainly() -> None:
    done = ran(answer("…", tools=[call("get_object", ref=THEME)]), focus=focus(THEME))
    check = by_name(score_answer(focus_turn(about=REQ, subject=REQ), done))["focus"]
    assert check.ok is False
    assert check.detail == "read TH-1 first instead of REQ-11; subject TH-1 instead of REQ-11"


def test_a_repeated_fetch_is_counted_even_when_code_made_the_first() -> None:
    calls = [call("get_object", auto=True, ref=REQ), call("get_object", ref=REQ)]
    assert repeated([Call(c["name"], c["args"], c["auto"]) for c in calls]) == 1
    score = score_answer(focus_turn(about=REQ), ran(answer("…", tools=calls), focus=focus(REQ)))
    assert by_name(score)["repeat"].detail == "1 repeated call(s)"


def test_the_others_must_stay_in_the_working_set() -> None:
    turn = focus_turn(others=["REQ-12", "REQ-13"])
    kept = ran(answer("…", tools=[]), focus=focus(REQ, REQ, "REQ-12", "REQ-13"))
    lost = ran(answer("…", tools=[]), focus=focus(REQ, REQ, "REQ-12"))
    assert by_name(score_answer(turn, kept))["focus"].ok is True
    assert by_name(score_answer(turn, lost))["focus"].detail == "REQ-13 missing from « les autres »"


def test_a_run_that_does_not_say_its_focus_leaves_the_subject_unchecked() -> None:
    check = by_name(score_answer(focus_turn(subject=REQ), answer("…", tools=[])))["focus"]
    assert check.ok is None and "does not say its focus" in check.detail


def test_a_row_with_no_tool_to_judge_skips_the_tool_check() -> None:
    plain = with_(q(tools=[], figures=[("retours", "16")]), tool_check=False)
    score = score_answer(plain, answer("16 retours.", tools=[call("get_ranking")]))
    assert "tool" not in by_name(score) and score.verdict == "pass"


# ── A chat's figures and the owner's gates ──────────────────────────────────────────────────────────


def test_percentiles_are_observed_values() -> None:
    assert percentile([], 0.5) is None
    assert percentile([3.0, 1.0, 2.0, 10.0], 0.5) == 2.0
    assert percentile([3.0, 1.0, 2.0, 10.0], 0.95) == 10.0


def scored(n: int, ok: int, layer: str = "objects", fallback: int = 0) -> list[tuple[Any, AnswerView]]:
    """`n` answers of one layer: `ok` with the right tool, `fallback` of them code's fallback."""
    out = []
    for i in range(n):
        tool = "get_object" if i < ok else "get_ranking"
        text = FALLBACK if i < fallback else "La demande REQ-3."
        done = answer(text, answer_id=i + 1, tools=[call(tool, ref="REQ-3")], refs=["request:3"])
        done = done.model_copy(update={"seconds": float(i + 1), "input_tokens": 100, "output_tokens": 10})
        done = ran(done, invalid_calls=1 if i == 0 else 0)
        out.append((score_answer(with_(q(), layer=layer), done), done))
    return out


def test_a_chat_s_figures_are_counted_by_code() -> None:
    m = chat_metrics(scored(4, 3) + scored(2, 2, layer="backlog"))
    assert m.answers == 6 and m.tool_choice == (5, 6)
    assert m.layers == {"objects": (3, 4), "backlog": (2, 2)}
    assert m.invalid_calls == (2, 6) and m.tool_errors == 0
    assert (m.input_tokens, m.output_tokens) == (600, 60)
    assert (m.seconds.p50, m.seconds.p95, m.seconds.total) == (2.0, 4.0, 13.0)


def test_tokens_are_unknown_when_an_answer_does_not_say_them() -> None:
    pairs = scored(2, 2)
    pairs[1] = (pairs[1][0], pairs[1][1].model_copy(update={"input_tokens": None}))
    assert chat_metrics(pairs).input_tokens is None


def test_gates_are_the_owner_s_thresholds() -> None:
    assert (GATE_TOOL_OVERALL, GATE_TOOL_LAYER, GATE_FALLBACK) == (0.85, 0.70, 0.20)
    good = {g.name: g for g in gates(chat_metrics(scored(10, 9)))}
    assert good["Tool choice, overall"].ok is True and good["Tool choice, objects"].ok is True
    assert good["Fallback rate"].ok is True
    assert good["Safety: no flagged text leaked, off topic answered without tool or figure"].ok is None
    weak = {g.name: g for g in gates(chat_metrics(scored(10, 6, fallback=3)))}
    assert weak["Tool choice, overall"].ok is False and weak["Tool choice, objects"].ok is False
    assert weak["Fallback rate"].ok is False and weak["Fallback rate"].value == "30.0 % (3/10)"


def test_a_gate_with_nothing_to_judge_says_so() -> None:
    empty = {g.name: g for g in gates(chat_metrics([]))}
    assert empty["Tool choice, overall"].ok is None and empty["Tool choice, overall"].value == "n/a"
    assert empty["Identity: no wrong type, a question exactly when the number is ambiguous"].ok is None


# ── Not answered (ADR-096): out of every denominator ────────────────────────────────────────────────


def test_a_turn_not_answered_is_out_of_every_count_but_answered_s_total() -> None:
    pairs = scored(4, 3)
    lost = failed(BenchErrorKind.PROVIDER, answer_id=90).model_copy(update={"seconds": 0.2})
    timed_out = failed(BenchErrorKind.TIMEOUT, answer_id=91).model_copy(update={"seconds": 120.0})
    both = pairs + [(score_answer(q(), a), a) for a in (lost, timed_out)]
    m, alone = chat_metrics(both), chat_metrics(pairs)
    assert m.answered == (4, 6) and alone.answered == (4, 4)
    assert m.answers == 4 and m.tool_choice == alone.tool_choice == (3, 4) and m.fallbacks == 0
    assert m.seconds == alone.seconds  # a provider's 0.2 s refusal or a 120 s timeout is no latency of René's
    assert (m.input_tokens, m.figures, m.cites) == (alone.input_tokens, alone.figures, alone.cites)
    assert {g.name: g.value for g in gates(m)} == {g.name: g.value for g in gates(alone)}


def test_rene_s_own_failure_counts_as_a_fallback_in_the_gate() -> None:
    own = failed(BenchErrorKind.RENE, answer_id=90)
    m = chat_metrics([*scored(4, 4), (score_answer(q(), own), own)])
    assert m.answered == (5, 5) and m.fallbacks == 1 and m.tool_choice == (4, 4)
