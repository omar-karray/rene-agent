"""One model per graph, chosen in the console (René v2 P2, ADR-062): offline, on fake models and stores.

The rule: a graph asks the router for its model by name when its run starts (`for_graph`), and keeps it for
the whole run. Precedence: replay > the PO's chat choice > the console's assignment > the environment default.
"""

import asyncio
import json
import re
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models.chat_models import BaseChatModel

from app.analysis.graphs import pipeline
from app.analysis.graphs.runner import run_analysis
from app.console_graphs import GRAPHS
from app.console_models import MODEL_GRAPHS, get_assignment_store, get_evals_dir
from app.core.llm import LLMRouter, ModelChoice, ModelProvider
from app.core.redaction import NO_MASKING, Masking
from app.eval_scores import latest_scores
from app.graphs.assistant import run_turn
from app.llm_routes import get_llm_router
from app.main import app
from tests.analysis_fakes import (
    MemoryReadingStore,
    MemoryRunStore,
    ReadingModel,
    analysis_context,
    need,
    reading,
)
from tests.fakes import ScriptedToolModel, answer_json
from tests.test_assistant_graph import STOP, Chat
from tests.test_assistant_routes import connect
from tests.test_llm import ScriptedModel, Verdict, ok

pytestmark = pytest.mark.anyio

APP_DIR = Path(__file__).resolve().parents[1] / "app"
LOCAL_ENV = {
    "LMSTUDIO_URL": "http://mac-mini.test:1234/v1",
    "LMSTUDIO_MODEL": "gemma-test",
    "LLM_PROVIDER": "local",
}
KEYED_ENV = {**LOCAL_ENV, "MISTRAL_API_KEY": "test-key"}
ANSWER = "La demande 999 n'existe pas."


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


class NoMasking:
    """A masker that changes nothing: these tests are about routing, `test_llm_masking.py` about masking."""

    async def begin(self) -> Masking:
        return NO_MASKING


type Row = ModelProvider | ModelChoice  # a bare provider: a row whose model is NULL (the default)


def choice(row: Row) -> ModelChoice:
    return ModelChoice(row) if isinstance(row, str) else row


class MemoryAssignments:
    """`model_assignment` in memory: the console's rows."""

    def __init__(self, rows: dict[str, Row] | None = None) -> None:
        self.rows: dict[str, Row] = rows if rows is not None else {}  # the caller's, live

    async def choice_of(self, graph: str) -> ModelChoice | None:
        row = self.rows.get(graph)
        return None if row is None else choice(row)

    async def all(self) -> dict[str, ModelChoice]:
        return {graph: choice(row) for graph, row in self.rows.items()}

    async def assign(self, graph: str, chosen: ModelChoice | None) -> None:
        if chosen is None:
            self.rows.pop(graph, None)
        else:
            self.rows[graph] = chosen


def router(rows: dict[str, Row] | None = None, env: dict[str, str] | None = None, **models: Any) -> LLMRouter:
    return LLMRouter(
        env or KEYED_ENV,
        models={name: cast(BaseChatModel, m) for name, m in models.items()},
        masker=NoMasking(),
        assignments=MemoryAssignments(rows),
    )


# ── the rule: for_graph ─────────────────────────────────────────────────────────────────────────────


async def test_an_assignment_row_wins_over_the_environment_default() -> None:
    llm = router({"analyze": "mistral"})

    analyze, prioritize = await llm.for_graph("analyze"), await llm.for_graph("prioritize")

    assert (analyze.provider, analyze.model_name) == ("mistral", "mistral-medium-2604")
    assert (prioritize.provider, prioritize.model_name) == ("local", "gemma-test")  # no row: the default


async def test_without_assignments_every_graph_uses_the_default() -> None:
    llm = LLMRouter({**KEYED_ENV, "LLM_PROVIDER": "mistral"}, masker=NoMasking())  # the evals, the host
    assert (await llm.for_graph("analyze")).provider == "mistral"
    assert await llm.assigned("analyze") is None


async def test_the_pos_chat_choice_wins_over_the_console() -> None:
    llm = router({"assistant": "mistral"})
    assert (await llm.for_graph("assistant")).provider == "mistral"
    assert (await llm.for_graph("assistant", chosen="local")).provider == "local"


async def test_replay_overrides_every_graph_and_the_pos_choice() -> None:
    llm = router({"analyze": "mistral"})
    llm.set_replay(True)

    assert (await llm.for_graph("analyze")).provider == "replay"
    assert (await llm.for_graph("assistant", chosen="mistral")).model_name == "replay"
    assert llm.active == "replay"
    llm.set_replay(False)
    assert llm.active == "local"  # the process's router: the environment default


def test_replay_as_the_startup_provider_is_the_switch_over_the_local_default() -> None:
    llm = LLMRouter({**LOCAL_ENV, "LLM_PROVIDER": "replay"})
    assert (llm.replaying, llm.default, llm.active) == (True, "local", "replay")


def test_mistral_is_refused_without_its_key() -> None:
    without = LLMRouter(LOCAL_ENV)
    assert without.refusal("mistral") == "no Mistral API key is set (MISTRAL_API_KEY)"
    assert without.refusal("local") is None
    assert LLMRouter(KEYED_ENV).refusal("mistral") is None  # and its client masks (ADR-058)
    assert LLMRouter(KEYED_ENV).client("mistral")._masker is not None
    unset = LLMRouter({"LLM_PROVIDER": "local"})
    assert unset.refusal("local") is not None and "LOCAL_LLM_URL" in str(unset.refusal("local"))


async def test_a_run_keeps_its_provider_when_the_console_or_replay_changes_mid_run() -> None:
    local, cloud = ScriptedModel([ok("bug"), ok("bug")]), ScriptedModel([ok("bug")])
    rows: dict[str, Row] = {"analyze": "mistral"}
    llm = router(rows, local=local, mistral=cloud)

    run = await llm.for_graph("analyze")  # the run starts on Mistral
    rows["analyze"] = "local"  # the admin changes it mid-run…
    llm.set_replay(True)  # …and the presenter switches replay on
    await run.structured(Verdict, [])

    assert run.provider == "mistral" and len(cloud.calls) == 1 and local.calls == []
    assert (await llm.for_graph("analyze")).provider == "replay"  # the next run sees both changes
    llm.set_replay(False)
    assert (await llm.for_graph("analyze")).provider == "local"


async def test_a_graphs_view_shares_the_providers_gate_so_the_chat_still_queues() -> None:
    llm = router()
    batch, chat = await llm.for_graph("analyze"), await llm.for_graph("assistant")
    assert batch.client("local") is chat.client("local") is llm.client("local")
    gate = llm._gate("local")
    async with gate:  # a batch's call holds the Mac mini
        assert chat.busy  # the chat says « en file », as today: no priority (ADR-062)


def test_no_graph_reads_the_process_provider() -> None:
    """Graphs ask `for_graph`; none reads `router.active` (they would follow a switch mid-run)."""
    offenders = [
        f"{path.relative_to(APP_DIR)}:{n}"
        for folder in ("graphs", "analysis")
        for path in sorted((APP_DIR / folder).rglob("*.py"))
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1)
        if re.search(r"router\.active\b", line)
    ]
    assert offenders == []


# ── what lands in the run row ───────────────────────────────────────────────────────────────────────


async def test_an_analysis_run_records_and_uses_the_consoles_choice() -> None:
    text = "Il nous faut le Gantt complet en PDF pour le comité."
    model = ReadingModel(lambda _: reading(need("Export PDF du Gantt complet", "le Gantt complet en PDF")))
    runs = MemoryRunStore()
    context = analysis_context(MemoryReadingStore.of(text), model, runs=runs)
    context = replace(context, router=router({"analyze": "mistral"}, mistral=model))

    report = await run_analysis(context, pipeline.GRAPH)

    assert runs.runs[1]["provider"] == "mistral" and runs.runs[1]["model"] == "mistral-medium-2604"
    assert (report.provider, report.extracted) == ("mistral", 1)


def test_a_chat_turn_runs_on_the_pos_choice_else_the_console_default() -> None:
    def chat_on(rows: dict[str, Row], chosen: ModelProvider | None) -> tuple[Chat, ScriptedToolModel]:
        chat = Chat(STOP, answer_json(ANSWER))
        other = ScriptedToolModel(script=[STOP, answer_json(ANSWER)])
        context = replace(chat.context(), router=router(rows, local=chat.model, mistral=other))

        asyncio.run(run_turn(context, "chat-test", "Où en est la demande 999 ?", chosen=chosen))
        return chat, other

    console, cloud = chat_on({"assistant": "mistral"}, None)
    assert console.runs.runs[1]["provider"] == "mistral" and console.model.seen == [] and cloud.seen
    po, cloud = chat_on({"assistant": "mistral"}, "local")
    assert po.runs.runs[1]["provider"] == "local" and po.model.seen and cloud.seen == []


# ── the console's API ───────────────────────────────────────────────────────────────────────────────


def write(path: Path, body: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(body), encoding="utf-8")


def reading_run(provider: str, date: str, accuracy: float) -> dict[str, Any]:
    return {
        "meta": {
            "provider": provider,
            "model": f"{provider}-model",
            "prompt": "read_feedback v4",
            "date": date,
        },
        "metrics": {"items": 40, "kind_accuracy": accuracy},
    }


@pytest.fixture
def evals(tmp_path: Path) -> Path:
    write(
        tmp_path / "runs/20261203T1714+0000_local_read_feedback-v3_n40_b1.json",
        reading_run("local", "2026-12-03T17:14:00+00:00", 0.9),
    )
    write(
        tmp_path / "runs/20261205T1714+0000_local_read_feedback-v4_n40_b1.json",
        reading_run("local", "2026-12-05T17:14:00+00:00", 0.95),
    )
    (tmp_path / "runs/20261206T0000+0000_local_read_feedback-v4_broken.json").write_text(
        "{", encoding="utf-8"
    )
    write(
        tmp_path / "assistant/report.json",
        {
            "meta": {
                "provider": "local",
                "model": "gemma",
                "date": "2026-12-05T20:08:42+00:00",
                "prompts": ["a v1"],
            },
            "metrics": {"overall": {"n": 31, "tool_choice": 0.5161}},
        },
    )
    return tmp_path


def test_latest_scores_keep_the_newest_run_per_provider_and_skip_what_cannot_be_read(evals: Path) -> None:
    (score,) = latest_scores(evals, "analyze")
    assert (score.provider, score.value, score.n, score.prompt) == ("local", 0.95, 40, "read_feedback v4")
    assert score.source == "runs/20261205T1714+0000_local_read_feedback-v4_n40_b1.json"
    assert latest_scores(evals, "prioritize") == []  # no eval covers it: the console shows nothing
    assert [s.value for s in latest_scores(evals, "assistant")] == [0.5161]


@pytest.fixture
def console(evals: Path) -> Iterator[tuple[TestClient, MemoryAssignments]]:
    store = MemoryAssignments({"analyze": "local"})
    llm = LLMRouter(LOCAL_ENV, assignments=store)  # no Mistral key
    app.dependency_overrides[get_llm_router] = lambda: llm
    app.dependency_overrides[get_assignment_store] = lambda: store
    app.dependency_overrides[get_evals_dir] = lambda: evals
    try:
        yield TestClient(app), store
    finally:
        app.dependency_overrides.clear()


def test_the_console_lists_each_graphs_model_its_source_and_its_scores(
    console: tuple[TestClient, MemoryAssignments],
) -> None:
    client, _ = console
    view = client.get("/console/models").json()

    assert (view["default"], view["replay"]) == ("local", False)
    assert {p["provider"]: p["refusal"] for p in view["providers"]} == {
        "local": None,
        "mistral": "no Mistral API key is set (MISTRAL_API_KEY)",
    }
    graphs = {g["graph"]: g for g in view["graphs"]}
    assert list(graphs) == list(MODEL_GRAPHS)
    assert (graphs["analyze"]["provider"], graphs["analyze"]["source"]) == ("local", "console")
    assert (graphs["prioritize"]["provider"], graphs["prioritize"]["source"]) == ("local", "default")
    assert graphs["analyze"]["metrics"] == ["reading: kind accuracy"]
    assert [s["provider"] for s in graphs["analyze"]["scores"]] == ["local"]  # Mistral: not measured
    assert graphs["prioritize"]["metrics"] == [] and graphs["prioritize"]["scores"] == []


def test_the_console_refuses_an_unknown_graph_a_fixed_one_and_mistral_without_its_key(
    console: tuple[TestClient, MemoryAssignments],
) -> None:
    client, store = console
    unknown = client.put("/console/models/billing", json={"provider": "local"})
    fixed = client.put("/console/models/seedgen", json={"provider": "local"})
    keyless = client.put("/console/models/analyze", json={"provider": "mistral"})
    bad = client.put("/console/models/analyze", json={"provider": "claude"})

    assert [r.status_code for r in (unknown, fixed, keyless, bad)] == [409, 409, 409, 422]
    assert "unknown graph 'billing'" in unknown.json()["detail"]
    assert "stays on Mistral" in fixed.json()["detail"]
    assert (
        keyless.json()["detail"] == "mistral cannot run analyze: no Mistral API key is set (MISTRAL_API_KEY)"
    )
    assert store.rows == {"analyze": "local"}  # nothing written


def test_the_console_sets_a_graph_and_puts_it_back_on_the_default(
    console: tuple[TestClient, MemoryAssignments],
) -> None:
    client, store = console
    set_ = client.put("/console/models/stories", json={"provider": "local"})
    back = client.put("/console/models/analyze", json={"provider": None})

    assert set_.status_code == 200 and set_.json()["source"] == "console"
    assert back.json()["source"] == "default"
    assert store.rows == {"stories": ModelChoice("local")}


def test_the_console_chooses_only_graphs_of_its_registry() -> None:
    assert set(MODEL_GRAPHS) <= set(GRAPHS)


def test_the_chat_refuses_a_chosen_model_that_cannot_answer() -> None:

    chat = Chat()
    for client in connect(chat, LLMRouter(LOCAL_ENV, models={"local": chat.model})):
        thread = client.post("/assistant/threads").json()["thread_id"]
        refused = client.post(
            f"/assistant/threads/{thread}/messages", json={"text": "Bonjour", "provider": "mistral"}
        )
        assert refused.status_code == 409
        assert "no Mistral API key" in refused.json()["detail"]
