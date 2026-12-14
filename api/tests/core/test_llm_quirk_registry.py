"""The quirk registry (ADR-121): one source for every quirk, and stages instead of names.

The `Quirk` type equals the registry's names; each quirk has a stage, a help line and its code; the stages
apply a model's quirks in the registry's order; and neither the adapter nor the client names a quirk.
"""

import re
from pathlib import Path
from typing import get_args

from langchain_core.messages import AIMessage

from app.core.llm.config import Quirk
from app.core.llm.quirks import (
    REGISTRY,
    AnswerQuirk,
    ExchangeQuirk,
    RequestQuirk,
    StreamQuirk,
    ThoughtFilter,
    answer_stage,
    exchange_stage,
    known_quirks,
    recover_tool_calls,
    request_omits,
    stream_stage,
    strip_thought,
)
from app.core.llm.quirks.signatures import KeepThoughtSignature

LLM_DIR = Path(__file__).parents[2] / "app" / "core" / "llm"
Q = '<|"|>'  # Gemma's string mark


def test_the_quirk_type_is_the_registry_s_names() -> None:
    names = [q.name for q in REGISTRY]
    assert len(set(names)) == len(names)
    assert set(get_args(Quirk)) == set(names)


def test_each_quirk_has_a_stage_a_help_line_and_its_code() -> None:
    for q in REGISTRY:
        assert q.stage in ("stream", "answer", "request", "exchange")
        assert q.help.strip() and q.help == q.help.strip()
        if isinstance(q, RequestQuirk):
            assert q.omit  # a request quirk leaves at least one parameter out
            continue
        if isinstance(q, ExchangeQuirk):
            assert callable(q.exchange().incoming) and callable(q.exchange().outgoing)
            continue
        code = q.filter if isinstance(q, StreamQuirk) else q.repair
        assert callable(code)
    assert {q.name: q.stage for q in REGISTRY} == {
        "strip_thought": "stream",
        "recover_tool_calls": "answer",
        "no_thinking_switch": "request",
        "keep_thought_signature": "exchange",
    }
    assert [q.name for q in REGISTRY if isinstance(q, StreamQuirk)] == ["strip_thought"]
    assert [q.name for q in REGISTRY if isinstance(q, AnswerQuirk)] == ["recover_tool_calls"]


def test_a_stage_holds_only_the_model_s_quirks_of_that_stage() -> None:
    assert stream_stage([]) is None and answer_stage([]) is None and exchange_stage([]) is None
    assert exchange_stage(["strip_thought", "no_thinking_switch"]) is None
    exchange = exchange_stage(["keep_thought_signature", "strip_thought"])
    assert exchange is not None and [q.name for q in exchange.quirks] == ["keep_thought_signature"]
    assert stream_stage(["recover_tool_calls"]) is None
    assert answer_stage(["strip_thought"]) is None
    both = ["recover_tool_calls", "strip_thought"]
    stream, answer = stream_stage(both), answer_stage(both)
    assert stream is not None and [q.name for q in stream.quirks] == ["strip_thought"]
    assert answer is not None and [q.name for q in answer.quirks] == ["recover_tool_calls"]


def test_the_stream_stage_filters_as_the_quirk_alone_does() -> None:
    stage = stream_stage(["strip_thought"])
    assert stage is not None
    answer = '<thought>The PO asks.</thought>\n\n{"time": "06:42"} <thought>cut'
    assert stage.text(answer) == strip_thought(answer)
    one, alone = stage.filter(), ThoughtFilter()
    pieces = [answer[i : i + 3] for i in range(0, len(answer), 3)]
    assert [one.feed(p) for p in pieces] == [alone.feed(p) for p in pieces]
    assert one.flush() == alone.flush()


def test_the_answer_stage_repairs_as_the_quirk_alone_does_and_leaves_the_rest() -> None:
    stage = answer_stage(["recover_tool_calls"])
    assert stage is not None
    leaked = AIMessage(f"search{{query:{Q}export{Q}}}<tool_call|>")
    repaired, alone = stage.repair(leaked, {"search"}), recover_tool_calls(leaked, {"search"})
    assert repaired is not None and alone is not None
    assert [(c["name"], c["args"]) for c in repaired.tool_calls] == [
        (c["name"], c["args"]) for c in alone.tool_calls
    ]
    assert stage.repair(AIMessage("Bonjour."), {"search"}) is None


def test_known_quirks_reads_the_families_of_the_registry() -> None:
    assert known_quirks("google/gemma-4-26b-a4b-qat", "self_hosted") == ("recover_tool_calls",)
    assert known_quirks("google/gemma-4-26b-a4b-qat", "third_party") == ()
    # Gemma 4 as Google AI Studio serves it: its <thought> text removed, no thinking switch sent (a 400)
    assert known_quirks("gemma-4-26b-a4b-it", "third_party") == ("strip_thought", "no_thinking_switch")
    assert known_quirks("gemma-4-26b-a4b-it", "self_hosted") == ()
    # Gemini 3 there, and the aliases of Google's latest: no thinking switch (a 400), signatures given back
    gemini = ("no_thinking_switch", "keep_thought_signature")
    assert known_quirks("gemini-3.5-flash-lite", "third_party") == gemini
    assert known_quirks("gemini-flash-lite-latest", "third_party") == gemini
    families = {(q.name, f.starts, f.privacy) for q in REGISTRY for f in q.families}
    google = ("gemini-3", "gemini-flash-latest", "gemini-flash-lite-latest", "gemini-pro-latest")
    assert families == {
        ("recover_tool_calls", "google/gemma-4-", "self_hosted"),
        ("strip_thought", "gemma-4-", "third_party"),
        ("no_thinking_switch", "gemma-4-", "third_party"),
        *(("no_thinking_switch", starts, "third_party") for starts in google),
        *(("keep_thought_signature", starts, "third_party") for starts in google),
    }


def test_the_request_stage_names_the_parameters_to_leave_out() -> None:
    assert request_omits([]) == frozenset()
    assert request_omits(["strip_thought", "recover_tool_calls"]) == frozenset()
    assert request_omits(["no_thinking_switch"]) == {"reasoning_effort"}
    assert request_omits(["keep_thought_signature"]) == frozenset()


def test_neither_the_adapter_nor_the_client_names_a_quirk() -> None:
    """They ask the registry for a stage (`stream_stage`, `answer_stage`, `request_omits`,
    `exchange_stage`): a new quirk touches neither."""
    names = {q.name for q in REGISTRY}
    code = {
        ThoughtFilter.__name__,
        strip_thought.__name__,
        recover_tool_calls.__name__,
        "leaked_calls",
        KeepThoughtSignature.__name__,
        "SignatureBook",
    }
    pattern = re.compile(r"\b(" + "|".join(sorted(names | code)) + r")\b")
    files = [LLM_DIR / "client.py", *(LLM_DIR / "adapters").glob("*.py")]
    offenders = {
        f"{p.name}: {m.group()}" for p in files for m in pattern.finditer(p.read_text(encoding="utf-8"))
    }
    assert offenders == set()
