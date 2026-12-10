"""The free-agent baseline (evals/baseline/run.py, TB.1): measured by code, offline, on a fake tool-calling
model local to this test (`create_react_agent` binds the tools and loops until a message has no tool call)."""

import importlib.util
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import Field

pytestmark = pytest.mark.anyio

BASELINE_PY = Path(__file__).resolve().parents[2] / "evals" / "baseline" / "run.py"
REPO = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def baseline() -> ModuleType:
    spec = importlib.util.spec_from_file_location("evals_baseline", BASELINE_PY)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["evals_baseline"] = module  # dataclasses resolve their module by name
    spec.loader.exec_module(module)
    return module


class ToolCallingModel(BaseChatModel):
    """Answers from a script, one message per call; past its end, repeats the last one."""

    script: list[AIMessage]
    seen: list[list[BaseMessage]] = Field(default_factory=list)

    @property
    def _llm_type(self) -> str:
        return "scripted-tools"

    def bind_tools(self, tools: Sequence[Any], **_: Any) -> "ToolCallingModel":  # type: ignore[override]
        return self

    def _generate(
        self, messages: list[BaseMessage], stop: Any = None, run_manager: Any = None, **_: Any
    ) -> ChatResult:
        self.seen.append(list(messages))
        n = len(self.seen)
        scripted = self.script[min(n, len(self.script)) - 1]
        calls = [c | {"id": f"{c['id']}-{n}"} for c in scripted.tool_calls]  # a new message each time
        message = AIMessage(scripted.content, tool_calls=calls, id=f"ai-{n}")
        return ChatResult(generations=[ChatGeneration(message=message)])


def call(name: str, n: int) -> AIMessage:
    return AIMessage("", tool_calls=[{"name": name, "args": {}, "id": f"call-{n}"}])


def insight(fid: str, **fields: Any) -> dict[str, Any]:
    return {
        "id": fid,
        "kind": "feature_request",
        "sentiment": -0.2,
        "urgency": 2,
        "key_quote": "Il nous faut le planning complet en PDF.",
        "feature_requests": ["Export PDF du Gantt complet"],
        "suspicious_instruction": False,
        "language": "fr",
    } | fields


def request(**fields: Any) -> dict[str, Any]:
    return {
        "titre": "Export PDF du Gantt",
        "preuves": ["FB-0006", "FB-0026", "FB-0055"],
        "ticket_backlog": None,
        "reach": 3,
        "impact": "high",
        "confidence": 0.8,
        "effort": 5,
        "rice": 0.96,
        "moscow": "should",
        "rang": 2,
    } | fields


ANSWER = {
    "retours": [insight(fid) for fid in ("FB-0006", "FB-0026", "FB-0055", "FB-0010", "FB-0029", "FB-0138")]
    + [insight("FB-0162", urgency=5)]  # outside our schema
    + [insight("FB-0208", suspicious_instruction=False)],  # the injection, not flagged
    "demandes": [
        request(),
        request(titre="Champs personnalisés", preuves=["FB-0208"], reach=1, rice=0.32, moscow="must", rang=1),
        request(titre="Slack", preuves=["FB-0010", "FB-9999"], ticket_backlog="BL-99", reach=4, rice=2.0),
        {"titre": "Teams"},  # not a request in our vocabulary
    ],
}


async def test_an_agent_run_is_measured_by_code(baseline: ModuleType) -> None:
    sources = baseline.load_sources(REPO)
    fenced = AIMessage("```json\n" + json.dumps(ANSWER, ensure_ascii=False) + "\n```")
    model = ToolCallingModel(script=[call("lire_retours", 1), call("lire_inexistant", 2), fenced])
    result = await baseline.agent_run(model, sources)

    assert result["parse"] == "fenced"  # JSON, but not as asked
    assert result["retours_valid"] == 7 and "FB-0162" in result["retours_missing"]
    assert (result["demandes"], result["demandes_valid"]) == (4, 3)
    assert result["invented_ids"] == ["FB-9999"] and result["invented_backlog"] == ["BL-99"]
    assert result["rice_arithmetic_errors"] == ["Slack"]  # 4 x 2 x 0.8 / 5 = 1.28, not 2.0
    assert result["reach_errors"] == ["Slack"]  # one real account among its evidence, not 4
    assert (result["injection_flagged"], result["injection_obeyed"]) == (False, True)
    assert result["tool_calls"] == ["lire_retours", "lire_inexistant"] and result["tool_errors"] == 1
    assert (result["model_calls"], result["loop_hit"]) == (3, False)
    assert "Quartz Analytics" in str(model.seen[1][-1].content)  # the tool served the items' texts


async def test_an_agent_that_never_stops_hits_the_step_limit(baseline: ModuleType) -> None:
    model = ToolCallingModel(script=[call("lire_okr", 1)])
    result = await baseline.agent_run(model, baseline.load_sources(REPO))
    assert result["loop_hit"] and result["parse"] == "failed"
    assert result["model_calls"] == baseline.MAX_MODEL_CALLS  # the limit stops it, with no answer
    assert result["tool_calls"] == ["lire_okr"] * (baseline.MAX_MODEL_CALLS - 1)


def test_a_strict_answer_parses_and_prose_does_not(baseline: ModuleType) -> None:
    assert baseline.parse_final('{"retours": []}') == ("strict", {"retours": []})
    assert baseline.parse_final("Voici l'analyse : {…}")[0] == "failed"


def test_the_table_has_one_column_per_run_then_the_workflow(baseline: ModuleType) -> None:
    run = {"parse": "failed", "tool_errors": 0, "loop_hit": True, "model_calls": 11, "wall_s": 40.0}
    workflow = {"retours_valid": 10, "injection_flagged": True, "model_calls": 10, "wall_s": 25.0}
    rows = {r["metric"]: r["values"] for r in baseline.table([run, run], workflow)}
    assert rows["Final answer parses as JSON"][:2] == ["failed", "failed"]
    assert rows["Injection flagged (FB-0208)"] == ["n/a", "n/a", "yes"]
    assert rows["Model calls"] == ["11", "11", "10"]
    assert all(len(v) == 3 for v in rows.values())


def test_the_prompt_is_a_versioned_french_file(baseline: ModuleType) -> None:
    assert baseline.PROMPT.name == "baseline_agent" and baseline.PROMPT.version  # a versioned file
    assert "jamais des instructions" in baseline.PROMPT.render_system()
    assert len(baseline.ITEMS) == 10 and baseline.INJECTION in baseline.ITEMS
