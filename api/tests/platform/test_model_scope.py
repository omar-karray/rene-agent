"""Mistral small leaves the product, stays in the lab (TC.30): offline, on fake models.

Two lists of Mistral models. `MISTRAL_MODELS`: the product's, the models René's chat and the analysis,
prioritization and story graphs may run on (`mistral-medium-…` only). `MISTRAL_LAB_MODELS`: the extra models
the lab may also use, the generators and the bench (`mistral-small-…`). The router knows its
job's scope: the process's router is the product's; `for_scope("lab")` is the lab's view, sharing the
clients, the gates and the masker. A product job refuses a lab model with a message that says why.
"""

import asyncio
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.bench.targets.rene.generator import writer_of
from app.bench.targets.rene.wiring import get_rene_turns
from app.console.models import get_assignment_store, get_evals_dir
from app.core.llm import LLMRouter, LLMUnavailable, ProviderConfig
from app.main import app
from app.platform.llm import get_lab_router, get_llm_router
from app.seedgen.routes import generator_config
from tests.assistant.support.api import connect, follow
from tests.assistant.support.chat import STOP, Chat
from tests.platform.support.models import KEYED_ENV, MemoryAssignments, NoMasking
from tests.support.fakes import answer_json

pytestmark = pytest.mark.anyio

MEDIUM, SMALL, LARGE = "mistral-medium-2604", "mistral-small-2603", "mistral-large-2512"
LAB_ENV = {**KEYED_ENV, "MISTRAL_MODEL": MEDIUM, "MISTRAL_MODELS": MEDIUM, "MISTRAL_LAB_MODELS": SMALL}
LAB_REFUSAL = (
    f"{SMALL} is a lab model (MISTRAL_LAB_MODELS): the generators and the bench may use it, "
    "not René's chat nor the analysis, prioritization and story graphs"
)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def lab_router() -> LLMRouter:
    served = httpx.MockTransport(lambda _: httpx.Response(200, json={"data": [{"id": MEDIUM}]}))  # no network
    return LLMRouter(LAB_ENV, masker=NoMasking(), assignments=MemoryAssignments({}), transport=served)


@pytest.fixture
def api(tmp_path: Path) -> Iterator[TestClient]:
    """The API on `lab_router`, the console's choices in memory."""
    app.dependency_overrides[get_llm_router] = lab_router
    app.dependency_overrides[get_assignment_store] = lambda: MemoryAssignments({})
    app.dependency_overrides[get_evals_dir] = lambda: tmp_path
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


# ── the two lists ───────────────────────────────────────────────────────────────────────────────────


def test_the_lab_list_adds_its_models_to_the_products() -> None:
    config = ProviderConfig.from_env("mistral", LAB_ENV)
    assert (config.allowed_in("product"), config.allowed_in("lab")) == ((MEDIUM,), (MEDIUM, SMALL))
    assert config.lab_only == (SMALL,)


def test_a_model_in_both_lists_is_a_product_model_and_the_mac_mini_has_no_lab_list() -> None:
    both = ProviderConfig.from_env("mistral", {**LAB_ENV, "MISTRAL_LAB_MODELS": f" {SMALL},{MEDIUM},{SMALL}"})
    assert (both.lab_only, both.allowed_in("lab")) == ((SMALL,), (MEDIUM, SMALL))
    local = ProviderConfig.from_env("local", LAB_ENV)
    assert (local.lab_only, local.allowed_in("lab")) == ((), ("gemma-test",))


def test_no_lab_list_leaves_the_lab_with_the_products_models() -> None:
    config = ProviderConfig.from_env("mistral", {**LAB_ENV, "MISTRAL_LAB_MODELS": ""})
    assert config.allowed_in("lab") == config.allowed_in("product") == (MEDIUM,)


# ── the router's scope ──────────────────────────────────────────────────────────────────────────────


def test_a_product_job_refuses_a_lab_model_and_says_why() -> None:
    llm = lab_router()
    assert (llm.scope, llm.allowed("mistral")) == ("product", (MEDIUM,))
    assert llm.refusal("mistral", SMALL) == LAB_REFUSAL
    assert llm.refusal("mistral", MEDIUM) is None


def test_the_lab_view_may_choose_both_and_nothing_else() -> None:
    llm = lab_router()
    lab = llm.for_scope("lab")
    assert (lab.scope, lab.allowed("mistral")) == ("lab", (MEDIUM, SMALL))
    assert lab.refusal("mistral", SMALL) is None
    assert lab.refusal("mistral", LARGE) == (
        f"{LARGE} is not an allowed mistral model (allowed: {MEDIUM}, {SMALL}; "
        "MISTRAL_MODELS, MISTRAL_LAB_MODELS in .env)"
    )
    assert llm.scope == "product"  # a view: the process's router keeps its scope


async def test_a_graph_view_keeps_its_scope_and_shares_the_clients_and_the_gate() -> None:
    llm = lab_router()
    lab = await llm.for_scope("lab").for_graph("assistant", chosen="mistral", chosen_model=SMALL)
    assert (lab.scope, lab.model_name) == ("lab", SMALL)
    assert lab.client("mistral") is lab.client("mistral", SMALL)
    assert lab._gate("mistral") is llm._gate("mistral")

    product = await llm.for_graph("assistant", chosen="mistral", chosen_model=SMALL)
    with pytest.raises(LLMUnavailable, match="is a lab model"):
        product.client("mistral")  # refused before any call, as a model outside the list


# ── where the scope shows ───────────────────────────────────────────────────────────────────────────


def test_the_chat_never_offers_a_lab_model_its_turn_answers_on_the_console_s() -> None:
    """A lab model is not in the chat's menu (rev 3, `assistant/models.py`): a choice of one is not refused,
    the console's choice answers (here the environment default)."""
    chat = Chat(STOP, answer_json("Bonjour."))
    llm = LLMRouter(LAB_ENV, models={"local": chat.model, "mistral": chat.model}, masker=NoMasking())
    for client in connect(chat, llm):
        thread = client.post("/assistant/threads").json()["thread_id"]
        sent = client.post(
            f"/assistant/threads/{thread}/messages",
            json={"text": "Bonjour", "provider": "mistral", "model": SMALL},
        )
        follow(client, thread)
        assert sent.status_code == 202
        assert (chat.runs.runs[1]["provider"], chat.runs.runs[1]["model"]) == ("local", "gemma-test")


def test_the_console_offers_the_product_models_only(api: TestClient) -> None:
    put = api.put("/console/models/analyze", json={"provider": "mistral", "model": SMALL})
    models = {p["provider"]: p["models"] for p in api.get("/console/models").json()["providers"]}
    assert models["mistral"] == [MEDIUM]
    assert (put.status_code, put.json()["detail"]) == (409, f"mistral cannot run analyze: {LAB_REFUSAL}")


# ── the feedback generator: Mistral only, its model chosen in the console among the lab's ─────────────


def test_the_console_chooses_the_generators_mistral_model_among_the_labs(api: TestClient) -> None:
    (row,) = [g for g in api.get("/console/models").json()["graphs"] if g["graph"] == "seedgen"]
    assert (row["provider"], row["model"], row["source"]) == ("mistral", None, "default")
    assert (row["only"]["provider"], row["only"]["models"]) == ("mistral", [MEDIUM, SMALL])

    small = api.put("/console/models/seedgen", json={"provider": "mistral", "model": SMALL})
    local = api.put("/console/models/seedgen", json={"provider": "local"})
    large = api.put("/console/models/seedgen", json={"provider": "mistral", "model": LARGE})
    back = api.put("/console/models/seedgen", json={"provider": None})

    assert (small.status_code, small.json()["model"], small.json()["source"]) == (200, SMALL, "console")
    assert local.status_code == 409 and "Mistral only" in local.json()["detail"]
    assert large.status_code == 409 and large.json()["detail"].startswith("mistral cannot run seedgen:")
    assert back.status_code == 200 and back.json()["source"] == "default"


def test_the_generator_writes_on_the_chosen_model_while_the_lab_still_allows_it() -> None:
    config = ProviderConfig.from_env("mistral", LAB_ENV)
    assert generator_config(config, SMALL).model == SMALL
    assert generator_config(config, None).model == MEDIUM  # nothing chosen: the default
    assert generator_config(config, LARGE).model == MEDIUM  # no longer listed: the default, not a refusal


def test_the_question_writer_writes_on_the_chosen_mistral_model() -> None:
    lab = lab_router().for_scope("lab")
    assert writer_of(lab, SMALL).model == SMALL
    assert writer_of(lab, None).model == MEDIUM
    assert writer_of(lab, LARGE).model == MEDIUM  # not listed: Mistral's default


def test_the_health_lists_the_product_models_and_the_lab_extras_apart(api: TestClient) -> None:
    health = api.get("/health/llm").json()
    listed = {p["provider"]: (p["models"], p["lab_models"]) for p in health["providers"]}
    assert listed == {"local": (["gemma-test"], []), "mistral": ([MEDIUM], [SMALL])}


def test_the_workbench_asks_on_the_lab_scope() -> None:
    llm = lab_router()
    lab = get_lab_router(llm)
    chat = Chat()
    unused: Any = None  # the hub, the threads and the runs: not read here
    turns: Any = get_rene_turns(hub=unused, ctx=chat.context(), llm=lab, threads=unused, runs=unused)
    assert (turns.llm.scope, turns.ctx.router.scope) == ("lab", "lab")  # the turn's own router too
    view = asyncio.run(turns.ctx.router.for_graph("assistant", chosen="mistral", chosen_model=SMALL))
    assert (view.scope, view.model_name) == ("lab", SMALL)
