"""The model, not only the provider (TC.14, ADR-066): offline, on fake models and stores.

A provider lists the models that may be chosen (`MISTRAL_MODELS`; the self-hosted server: its one model). The
router pins a graph's run to a provider and one of its models: the PO's chosen model > the console's model
when its provider is the one pinned > the provider's default. A model outside the list is refused, by the
routes before anything starts and by the router before any call. The gate stays the provider's, the PII
masker is shared by every Mistral model, and `run.model` records the model that answered.
"""

import asyncio
from dataclasses import replace
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.analysis.graphs import pipeline
from app.analysis.graphs.runner import run_analysis
from app.assistant.turn import run_turn
from app.console.eval_scores import latest_scores
from app.console.models import get_assignment_store, get_evals_dir
from app.core.llm import LLMRouter, LLMUnavailable, ModelChoice, ModelProvider, ProviderConfig, listed_models
from app.main import app
from app.platform.llm import get_llm_router
from tests.analysis_fakes import (
    MemoryReadingStore,
    MemoryRunStore,
    ReadingModel,
    analysis_context,
    need,
    reading,
)
from tests.assistant.support.api import connect
from tests.assistant.support.chat import STOP, Chat
from tests.fakes import ScriptedToolModel, answer_json
from tests.platform.support.models import (
    KEYED_ENV,
    MemoryAssignments,
    NoMasking,
    Row,
    reading_run,
    router,
    write,
)
from tests.support.llm import ScriptedModel, Verdict, ok

pytestmark = pytest.mark.anyio

MEDIUM, SMALL, LARGE = "mistral-medium-2604", "mistral-small-2603", "mistral-large-2512"
LISTED_ENV = {**KEYED_ENV, "MISTRAL_MODEL": MEDIUM, "MISTRAL_MODELS": f"{MEDIUM}, {SMALL}"}
ANSWER = "La demande 999 n'existe pas."


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def listed(rows: dict[str, Row] | None = None, **models: Any) -> LLMRouter:
    return router(rows, LISTED_ENV, **models)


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


# ── what lands in the run row ───────────────────────────────────────────────────────────────────────


async def test_an_analysis_run_records_the_consoles_model() -> None:
    text = "Il nous faut le Gantt complet en PDF pour le comité."
    model = ReadingModel(lambda _: reading(need("Export PDF du Gantt complet", "le Gantt complet en PDF")))
    runs = MemoryRunStore()
    context = analysis_context(MemoryReadingStore.of(text), model, runs=runs)
    context = replace(context, router=listed({"analyze": ModelChoice("mistral", SMALL)}, mistral=model))

    await run_analysis(context, pipeline.GRAPH)

    assert (runs.runs[1]["provider"], runs.runs[1]["model"]) == ("mistral", SMALL)


def test_a_chat_turn_records_and_answers_on_the_pos_model() -> None:
    chat = Chat()
    cloud = ScriptedToolModel(script=[STOP, answer_json(ANSWER)])
    context = replace(chat.context(), router=listed({}, local=chat.model, mistral=cloud))

    asyncio.run(
        run_turn(context, "chat-test", "Où en est la demande 999 ?", chosen="mistral", chosen_model=SMALL)
    )

    assert (chat.runs.runs[1]["provider"], chat.runs.runs[1]["model"]) == ("mistral", SMALL)
    assert [(e["provider"], e["model"]) for e in chat.answers()] == [("mistral", SMALL)]
    assert cloud.seen and chat.model.seen == []


# ── the routes ──────────────────────────────────────────────────────────────────────────────────────


def test_a_message_is_refused_for_a_model_outside_the_list_or_without_its_provider() -> None:
    chat = Chat()
    llm = LLMRouter(LISTED_ENV, models={"local": chat.model, "mistral": chat.model}, masker=NoMasking())
    for client in connect(chat, llm):
        thread = client.post("/assistant/threads").json()["thread_id"]
        url = f"/assistant/threads/{thread}/messages"
        unknown = client.post(url, json={"text": "Bonjour", "provider": "mistral", "model": LARGE})
        orphan = client.post(url, json={"text": "Bonjour", "model": SMALL})

        assert unknown.status_code == 409
        assert unknown.json()["detail"] == (
            "the chosen model cannot answer: "
            f"{LARGE} is not an allowed mistral model (allowed: {MEDIUM}, {SMALL}; MISTRAL_MODELS in .env)"
        )
        assert orphan.status_code == 422 and "a model needs its provider" in orphan.text
        assert chat.runs.runs == {}  # no turn started


@pytest.fixture
def console(tmp_path: Path) -> Any:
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


def test_the_console_lists_each_providers_models_and_each_graphs_model(console: Any) -> None:
    client, _ = console
    view = client.get("/console/models").json()

    providers = {p["provider"]: p for p in view["providers"]}
    assert (providers["mistral"]["model"], providers["mistral"]["models"]) == (MEDIUM, [MEDIUM, SMALL])
    assert providers["local"]["models"] == ["gemma-test"]
    assert (providers["local"]["label"], providers["mistral"]["label"]) == ("Mac mini", "Mistral")  # TC.21
    graphs = {g["graph"]: g for g in view["graphs"]}
    assert (graphs["assistant"]["provider"], graphs["assistant"]["model"]) == ("mistral", SMALL)
    assert (graphs["analyze"]["provider"], graphs["analyze"]["model"]) == ("local", None)


def test_the_console_sets_a_model_and_refuses_one_outside_the_list(console: Any) -> None:
    client, store = console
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


def test_the_health_lists_the_models_and_the_chats_default_model(console: Any) -> None:
    client, _ = console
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
