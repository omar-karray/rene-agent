"""One model per graph, chosen in the console (René v2 P2, ADR-062), and the model, not only the provider
(TC.14, ADR-066): offline, on fake models and stores.

The rule: a graph asks the router for its model by name when its run starts (`for_graph`), and keeps it for
the whole run. Precedence: the PO's chat choice > the console's assignment > the environment default; for the
model, the PO's chosen model > the console's model when its provider is the one pinned > the provider's
default. A provider lists the models that may be chosen (`MISTRAL_MODELS`; the self-hosted server: its one
model); a model outside the list is refused, by the routes before anything starts and by the router before
any call. The gate stays the provider's, the PII masker is shared by every Mistral model, and `run.model`
records the model that answered.
"""

import asyncio
import re
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.analysis.graphs import pipeline
from app.analysis.graphs.runner import run_analysis
from app.assistant.memory.budget import ContextBudget
from app.assistant.turn import run_turn
from app.console.eval_scores import latest_scores
from app.console.graphs import GRAPHS
from app.console.models import MISTRAL_ONLY, MODEL_GRAPHS, get_assignment_store, get_evals_dir
from app.core.llm import LLMRouter, LLMUnavailable, ModelChoice, ModelProvider, ProviderConfig, listed_models
from app.main import app
from app.platform.llm import get_llm_router
from tests.analysis.support.fakes import (
    MemoryReadingStore,
    MemoryRunStore,
    ReadingModel,
    analysis_context,
    need,
    reading,
)
from tests.assistant.support.api import connect, follow
from tests.assistant.support.chat import STOP, WIDE_WINDOW, Chat
from tests.platform.support.models import (
    KEYED_ENV,
    LOCAL_ENV,
    MemoryAssignments,
    NoMasking,
    Row,
    reading_run,
    router,
    write,
)
from tests.support import paths
from tests.support.fakes import ScriptedToolModel, answer_json
from tests.support.llm import ScriptedModel, Verdict, ok

pytestmark = pytest.mark.anyio

APP_DIR = paths.API / "app"
ANSWER = "La demande 999 n'existe pas."
MEDIUM, SMALL, LARGE = "mistral-medium-2604", "mistral-small-2603", "mistral-large-2512"
LISTED_ENV = {**KEYED_ENV, "MISTRAL_MODEL": MEDIUM, "MISTRAL_MODELS": f"{MEDIUM}, {SMALL}"}


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def listed(rows: dict[str, Row] | None = None, **models: Any) -> LLMRouter:
    return router(rows, LISTED_ENV, **models)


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


async def test_the_process_router_stays_on_the_environment_default() -> None:
    llm = router({"analyze": "mistral"})

    assert (await llm.for_graph("analyze")).provider == "mistral"
    assert llm.active == "local"  # the process's router: the environment default, whatever the console says


def test_mistral_is_refused_without_its_key() -> None:
    without = LLMRouter(LOCAL_ENV)
    assert without.refusal("mistral") == "no Mistral API key is set (MISTRAL_API_KEY)"
    assert without.refusal("local") is None
    assert LLMRouter(KEYED_ENV).refusal("mistral") is None  # and its client masks (ADR-058)
    assert LLMRouter(KEYED_ENV).client("mistral")._masker is not None
    unset = LLMRouter({"LLM_PROVIDER": "local"})
    assert unset.refusal("local") is not None and "LOCAL_LLM_URL" in str(unset.refusal("local"))


async def test_a_run_keeps_its_provider_when_the_console_changes_mid_run() -> None:
    local, cloud = ScriptedModel([ok("bug"), ok("bug")]), ScriptedModel([ok("bug")])
    rows: dict[str, Row] = {"analyze": "mistral"}
    llm = router(rows, local=local, mistral=cloud)

    run = await llm.for_graph("analyze")  # the run starts on Mistral
    rows["analyze"] = "local"  # the admin changes it mid-run
    await run.structured(Verdict, [])

    assert run.provider == "mistral" and len(cloud.calls) == 1 and local.calls == []
    assert (await llm.for_graph("analyze")).provider == "local"  # the next run sees the change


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
        for folder in ("ingest", "runtime", "changes", "analysis")  # where `app/graphs/` went (TC.39)
        for path in sorted((APP_DIR / folder).rglob("*.py"))
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1)
        if re.search(r"router\.active\b", line)
    ]
    assert offenders == []


# ── what lands in the run row ───────────────────────────────────────────────────────────────────────


async def test_an_analysis_run_records_and_uses_the_consoles_model() -> None:
    """The console's row picks the provider, and its model when it names one, else the provider's default."""
    text = "Il nous faut le Gantt complet en PDF pour le comité."
    for row, model in (("mistral", MEDIUM), (ModelChoice("mistral", SMALL), SMALL)):
        reader = ReadingModel(
            lambda _: reading(need("Export PDF du Gantt complet", "le Gantt complet en PDF"))
        )
        runs = MemoryRunStore()
        context = analysis_context(MemoryReadingStore.of(text), reader, runs=runs)
        context = replace(context, router=listed({"analyze": row}, mistral=reader))

        report = await run_analysis(context, pipeline.GRAPH)

        assert (runs.runs[1]["provider"], runs.runs[1]["model"]) == ("mistral", model)
        assert (report.provider, report.extracted) == ("mistral", 1)


def test_a_chat_turn_runs_on_the_pos_choice_else_the_console_default() -> None:
    """The PO's provider and model win over the console's row; the run and the answer record the model."""

    def chat_on(
        rows: dict[str, Row], chosen: ModelProvider | None, model: str | None = None
    ) -> tuple[Chat, ScriptedToolModel]:
        chat = Chat(STOP, answer_json(ANSWER))
        other = ScriptedToolModel(script=[STOP, answer_json(ANSWER)])
        router = listed(rows, local=chat.model, mistral=other)  # its models declare no window: the settings'
        context = replace(chat.context(), router=router, budget=ContextBudget(window=WIDE_WINDOW))

        question = "Où en est la demande 999 ?"
        asyncio.run(run_turn(context, "chat-test", question, chosen=chosen, chosen_model=model))
        return chat, other

    console, cloud = chat_on({"assistant": "mistral"}, None)
    assert console.runs.runs[1]["provider"] == "mistral" and console.model.seen == [] and cloud.seen
    po, cloud = chat_on({"assistant": "mistral"}, "local")
    assert po.runs.runs[1]["provider"] == "local" and po.model.seen and cloud.seen == []
    small, cloud = chat_on({}, "mistral", SMALL)
    assert (small.runs.runs[1]["provider"], small.runs.runs[1]["model"]) == ("mistral", SMALL)
    assert [(e["provider"], e["model"]) for e in small.answers()] == [("mistral", SMALL)]
    assert cloud.seen and small.model.seen == []


# ── the console's API ───────────────────────────────────────────────────────────────────────────────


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

    assert view["default"] == "local" and set(view) == {"default", "providers", "graphs"}
    assert {p["provider"]: p["refusal"] for p in view["providers"]} == {
        "local": None,
        "mistral": "no Mistral API key is set (MISTRAL_API_KEY)",
    }
    graphs = {g["graph"]: g for g in view["graphs"]}
    assert list(graphs) == [*MODEL_GRAPHS, *MISTRAL_ONLY]
    assert graphs["seedgen"]["provider"] == "mistral" and graphs["analyze"]["only"] is None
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
    fixed = client.put("/console/models/ingest", json={"provider": "local"})
    keyless = client.put("/console/models/analyze", json={"provider": "mistral"})
    bad = client.put("/console/models/analyze", json={"provider": "claude"})

    # a provider is any catalog id since ADR-121: one the router does not know is refused by name
    assert [r.status_code for r in (unknown, fixed, keyless, bad)] == [409, 409, 409, 409]
    assert "unknown provider 'claude'" in bad.json()["detail"]
    assert "unknown graph 'billing'" in unknown.json()["detail"]
    assert "ingest makes no model call" in fixed.json()["detail"]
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
    assert set(MODEL_GRAPHS) | set(MISTRAL_ONLY) <= set(GRAPHS)


def test_a_choice_that_cannot_answer_falls_back_to_the_console_s() -> None:
    """Never refused (rev 3, `assistant/models.py`): a provider without its key, a model outside the list,
    each answers on the console's choice (here the environment default); 422: a model without its provider."""
    keyless = Chat(STOP, answer_json("Bonjour."))
    for client in connect(keyless, LLMRouter(LOCAL_ENV, models={"local": keyless.model})):
        thread = client.post("/assistant/threads").json()["thread_id"]
        sent = client.post(
            f"/assistant/threads/{thread}/messages", json={"text": "Bonjour", "provider": "mistral"}
        )
        follow(client, thread)
        assert sent.status_code == 202 and keyless.runs.runs[1]["provider"] == "local"

    chat = Chat(STOP, answer_json("Bonjour."))
    llm = LLMRouter(LISTED_ENV, models={"local": chat.model, "mistral": chat.model}, masker=NoMasking())
    for client in connect(chat, llm):
        thread = client.post("/assistant/threads").json()["thread_id"]
        url = f"/assistant/threads/{thread}/messages"
        orphan = client.post(url, json={"text": "Bonjour", "model": SMALL})
        unknown = client.post(url, json={"text": "Bonjour", "provider": "mistral", "model": LARGE})
        follow(client, thread)

        assert orphan.status_code == 422 and "a model needs its provider" in orphan.text
        assert unknown.status_code == 202
        assert (chat.runs.runs[1]["provider"], chat.runs.runs[1]["model"]) == ("local", "gemma-test")


# ── the allowed models ──────────────────────────────────────────────────────────────────────────────


def test_the_list_is_read_from_env_trimmed_without_repeats() -> None:
    assert listed_models(f" {MEDIUM}, {SMALL},,{MEDIUM} ") == (MEDIUM, SMALL)
    assert listed_models("") == ()


def test_an_empty_list_is_the_default_alone_and_the_mac_mini_has_its_one_model() -> None:
    assert ProviderConfig.from_env("mistral", {"MISTRAL_MODEL": MEDIUM}).allowed == (MEDIUM,)
    assert ProviderConfig.from_env("mistral", LISTED_ENV).allowed == (MEDIUM, SMALL)
    assert ProviderConfig.from_env("local", {**LISTED_ENV, "LOCAL_LLM_MODELS": "a,b"}).allowed == (
        "gemma-test",
    )


def test_a_default_missing_from_its_list_makes_the_provider_refused_not_the_api_crash() -> None:
    llm = LLMRouter({**LISTED_ENV, "MISTRAL_MODELS": SMALL}, masker=NoMasking())
    why = llm.refusal("mistral")
    assert why is not None and f"the default model {MEDIUM} is not in MISTRAL_MODELS ({SMALL})" in why
    assert llm.refusal("local") is None


def test_a_model_outside_the_list_is_refused_with_the_list_and_where_it_is_set() -> None:
    llm = listed()
    assert llm.refusal("mistral", SMALL) is None
    assert llm.refusal("mistral", LARGE) == (
        f"{LARGE} is not an allowed mistral model (allowed: {MEDIUM}, {SMALL}; MISTRAL_MODELS in .env)"
    )
    assert llm.refusal("local", SMALL) == (
        f"{SMALL} is not an allowed local model (allowed: gemma-test; LOCAL_LLM_MODEL in .env)"
    )


# ── the precedence of the model ─────────────────────────────────────────────────────────────────────

CONSOLE_SMALL: dict[str, Row] = {"assistant": ModelChoice("mistral", SMALL)}


@pytest.mark.parametrize(
    ("rows", "chosen", "chosen_model", "expected"),
    [
        ({}, None, None, ("local", "gemma-test")),  # nothing chosen: the environment default
        ({"assistant": "mistral"}, None, None, ("mistral", MEDIUM)),  # a row without a model: its default
        (CONSOLE_SMALL, None, None, ("mistral", SMALL)),  # the console's model
        (CONSOLE_SMALL, "mistral", None, ("mistral", SMALL)),  # the PO chose the console's provider
        (CONSOLE_SMALL, "mistral", MEDIUM, ("mistral", MEDIUM)),  # the PO's model wins
        (CONSOLE_SMALL, "local", None, ("local", "gemma-test")),  # the console's model is another provider's
        ({"assistant": "local"}, "mistral", SMALL, ("mistral", SMALL)),
        ({}, "mistral", None, ("mistral", MEDIUM)),  # the PO's provider, its default
    ],
)
async def test_the_model_precedence(
    rows: dict[str, Row],
    chosen: ModelProvider | None,
    chosen_model: str | None,
    expected: tuple[str, str],
) -> None:
    view = await listed(rows).for_graph("assistant", chosen=chosen, chosen_model=chosen_model)
    assert (view.provider, view.model_name) == expected


async def test_a_model_without_its_provider_is_a_programming_error() -> None:
    with pytest.raises(ValueError, match="comes with its provider"):
        await listed().for_graph("assistant", chosen_model=SMALL)


# ── clients, gates, masking ─────────────────────────────────────────────────────────────────────────


async def test_one_client_per_model_one_gate_per_provider_one_masker_for_every_mistral_model() -> None:
    llm = LLMRouter(LISTED_ENV, masker=NoMasking())
    medium, small = llm.client("mistral"), llm.client("mistral", SMALL)

    assert medium is not small and (medium.config.model, small.config.model) == (MEDIUM, SMALL)
    assert medium._gate is small._gate is llm._gate("mistral") is not llm._gate("local")
    assert medium._masker is small._masker is not None  # every Mistral model is masked (rule 12)
    view = await llm.for_graph("analyze", chosen="mistral", chosen_model=SMALL)
    assert view.client("mistral") is small  # a view shares the process's clients


async def test_the_router_refuses_a_model_outside_the_list_before_any_call() -> None:
    cloud = ScriptedModel([ok("bug")])
    llm = listed({"analyze": ModelChoice("mistral", LARGE)}, mistral=cloud)  # a row the .env no longer allows

    run = await llm.for_graph("analyze")
    with pytest.raises(LLMUnavailable, match=f"{LARGE} is not an allowed mistral model"):
        await run.structured(Verdict, [])
    assert run.model_name == LARGE and cloud.calls == []  # the run says what it tried; nothing was sent


async def test_a_call_answers_with_the_pinned_model() -> None:
    cloud = ScriptedModel([ok("bug")])
    run = await listed(CONSOLE_SMALL, mistral=cloud).for_graph("assistant")
    result = await run.structured(Verdict, [])
    assert (result.provider, result.model) == ("mistral", SMALL)


# ── the console, with a model list ──────────────────────────────────────────────────────────────────


@pytest.fixture
def listed_console(tmp_path: Path) -> Any:
    store = MemoryAssignments({"assistant": ModelChoice("mistral", SMALL)})
    served = httpx.MockTransport(lambda _: httpx.Response(200, json={"data": [{"id": MEDIUM}]}))
    llm = LLMRouter(LISTED_ENV, masker=NoMasking(), assignments=store, transport=served)
    app.dependency_overrides[get_llm_router] = lambda: llm
    app.dependency_overrides[get_assignment_store] = lambda: store
    app.dependency_overrides[get_evals_dir] = lambda: tmp_path
    try:
        yield TestClient(app), store
    finally:
        app.dependency_overrides.clear()


def test_the_console_lists_each_providers_models_and_each_graphs_model(listed_console: Any) -> None:
    client, _ = listed_console
    view = client.get("/console/models").json()

    providers = {p["provider"]: p for p in view["providers"]}
    assert (providers["mistral"]["model"], providers["mistral"]["models"]) == (MEDIUM, [MEDIUM, SMALL])
    assert providers["local"]["models"] == ["gemma-test"]
    assert (providers["local"]["label"], providers["mistral"]["label"]) == ("Mac mini", "Mistral")  # TC.21
    graphs = {g["graph"]: g for g in view["graphs"]}
    assert (graphs["assistant"]["provider"], graphs["assistant"]["model"]) == ("mistral", SMALL)
    assert (graphs["analyze"]["provider"], graphs["analyze"]["model"]) == ("local", None)


def test_the_console_sets_a_model_and_refuses_one_outside_the_list(listed_console: Any) -> None:
    client, store = listed_console
    small = client.put("/console/models/analyze", json={"provider": "mistral", "model": SMALL})
    default = client.put("/console/models/stories", json={"provider": "mistral"})
    large = client.put("/console/models/prioritize", json={"provider": "mistral", "model": LARGE})
    orphan = client.put("/console/models/prioritize", json={"provider": None, "model": SMALL})
    other = client.put("/console/models/prioritize", json={"provider": "local", "model": SMALL})

    assert (small.status_code, small.json()["model"], small.json()["source"]) == (200, SMALL, "console")
    assert (default.status_code, default.json()["model"]) == (200, None)
    assert [r.status_code for r in (large, orphan, other)] == [409, 409, 409]
    assert large.json()["detail"].startswith(f"mistral cannot run prioritize: {LARGE} is not an allowed")
    assert orphan.json()["detail"] == f"prioritize: a model needs its provider ({SMALL})"
    assert store.rows == {
        "assistant": ModelChoice("mistral", SMALL),
        "analyze": ModelChoice("mistral", SMALL),
        "stories": ModelChoice("mistral"),
    }


def test_the_health_lists_the_models_and_the_chats_default_model(listed_console: Any) -> None:
    client, _ = listed_console
    health = client.get("/health/llm").json()

    assert {p["provider"]: p["models"] for p in health["providers"]} == {
        "local": ["gemma-test"],
        "mistral": [MEDIUM, SMALL],
    }
    assert (health["chat_default"], health["chat_default_model"]) == ("mistral", SMALL)
    # where each runs, for the app's and the console's model menus (TC.21); never the served list
    assert {p["provider"]: p["label"] for p in health["providers"]} == {
        "local": "Mac mini",
        "mistral": "Mistral",
    }
    assert all("served" not in p for p in health["providers"])


# ── eval scores ─────────────────────────────────────────────────────────────────────────────────────


def test_eval_scores_tell_two_models_of_one_provider_apart(tmp_path: Path) -> None:
    def mistral_run(model: str, date: str, accuracy: float) -> dict[str, Any]:
        body = reading_run("mistral", date, accuracy)
        return {**body, "meta": {**body["meta"], "model": model}}

    write(tmp_path / "runs/a_read_feedback-1.json", mistral_run(MEDIUM, "2026-12-06T10:00:00+00:00", 0.96))
    write(tmp_path / "runs/b_read_feedback-2.json", mistral_run(SMALL, "2026-12-07T10:00:00+00:00", 0.93))
    write(tmp_path / "runs/c_read_feedback-3.json", mistral_run(SMALL, "2026-12-07T11:00:00+00:00", 0.94))

    scores = latest_scores(tmp_path, "analyze")

    assert [(s.provider, s.model, s.value) for s in scores] == [
        ("mistral", MEDIUM, 0.96),
        ("mistral", SMALL, 0.94),
    ]


def test_eval_scores_read_the_runs_make_keeps_since_tc32(tmp_path: Path) -> None:
    """TC.32 (ADR-095): make keeps `<time>_analysis.read_<provider>.json`; it counts like the older names."""
    newer = "runs/20261208T100000Z_analysis.read_local.json"
    write(tmp_path / "runs/a_read_feedback-1.json", reading_run("local", "2026-12-06T10:00:00+00:00", 0.90))
    write(tmp_path / newer, reading_run("local", "2026-12-08T10:00:00+00:00", 0.92))

    (score,) = latest_scores(tmp_path, "analyze")

    assert (score.value, score.source) == (0.92, newer)
