"""« Verify this model » (ADR-121): the probe's three steps on scripted models, and the guard they feed: a
model that failed tools cannot be assigned a graph that needs tools."""

from datetime import UTC, datetime

import pytest
from langchain_core.messages import AIMessage, ToolMessage

from app.core.llm import LLMClient, ProviderConfig
from app.kit.llm.catalog import ModelEntry, ProviderEntry, StepResult
from app.kit.llm.needs import GraphNeeds, unmet
from app.kit.llm.probe import BUSY_WAIT_S, HARBOUR, HIGH_TIDE, probe
from tests.support.fakes import ScriptedToolModel
from tests.support.limits import from_fixture, openai_error

pytestmark = pytest.mark.anyio

AT = datetime(2026, 12, 11, 9, 0, tzinfo=UTC)
CONFIG = ProviderConfig(
    name="box",
    base_url="http://box.test/v1",
    api_key="bx-key-0123456789",
    model="m",
    cloud=False,
    concurrency=1,
)
CALL = AIMessage("", tool_calls=[{"name": "tide_time", "args": {"harbour": HARBOUR}, "id": "c1"}])
ANSWER = AIMessage(f"La prochaine pleine mer est à {HIGH_TIDE}.")
JSON = AIMessage(f'{{"harbour": "{HARBOUR}", "high_tide": "{HIGH_TIDE}"}}')
TOOLS = GraphNeeds(tools=True, json=True)
JSON_ONLY = GraphNeeds(tools=False, json=True)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


async def verify(*script: object) -> tuple[ModelEntry, ScriptedToolModel]:
    model = ScriptedToolModel(script=list(script))
    verification = await probe(LLMClient(CONFIG, model), now=lambda: AT)
    return ModelEntry("box", "m", verification=verification), model


async def test_a_model_that_calls_loops_and_answers_in_json_passes_every_step() -> None:
    entry, model = await verify(CALL, ANSWER, JSON)

    assert entry.verification is not None and entry.verification.at == AT
    assert [(s.name, s.passed) for s in entry.verification.steps] == [
        ("tool_call", True),
        ("tool_loop", True),
        ("json_schema", True),
    ]
    assert entry.status == "passed"
    given_back = model.seen[1][-1]  # the second round received the tool's result for the first call
    assert isinstance(given_back, ToolMessage) and given_back.tool_call_id == "c1"
    assert HIGH_TIDE in str(given_back.content)
    assert unmet(TOOLS, entry, entry.id) is None


async def test_a_model_that_answers_instead_of_calling_fails_tools_and_cannot_take_a_tool_graph() -> None:
    entry, _ = await verify(AIMessage("Je ne sais pas."), JSON)

    assert entry.verification is not None
    steps = {s.name: s for s in entry.verification.steps}
    assert not steps["tool_call"].passed and steps["tool_call"].detail == "no call to tide_time"
    assert not steps["tool_loop"].passed and steps["tool_loop"].detail.startswith("skipped")
    assert steps["json_schema"].passed and entry.status == "failed"
    assert unmet(TOOLS, entry, entry.id) == (
        "box/m did not pass a tool call, the two-round tool loop at its last verification "
        "(needs tools and JSON)"
    )
    assert unmet(JSON_ONLY, entry, entry.id) is None


async def test_a_model_that_calls_the_tool_again_fails_the_loop() -> None:
    entry, _ = await verify(CALL, CALL, JSON)

    assert entry.verification is not None
    assert [s.passed for s in entry.verification.steps] == [True, False, True]
    assert entry.verification.steps[1].detail == "it called a tool again instead of answering"


async def test_a_provider_failure_fails_the_step_without_the_key() -> None:
    leak = RuntimeError("401: Incorrect API key provided: bx-key-0123456789")
    entry, _ = await verify(leak, leak, leak, leak)

    assert entry.verification is not None
    assert [s.passed for s in entry.verification.steps] == [False, False, False]
    assert "bx-key" not in str(entry.verification.to_json()) and "0123456789" not in str(
        entry.verification.to_json()
    )


def test_a_model_never_verified_disabled_or_missing_is_refused_with_why() -> None:
    assert unmet(TOOLS, None, "x/y") == "x/y is not in the catalog: add it in Models"
    assert unmet(TOOLS, ModelEntry("x", "y", enabled=False), "x/y") == "x/y is disabled in Models"
    assert unmet(JSON_ONLY, ModelEntry("x", "y"), "x/y") == (
        "x/y was never verified: verify it in Models (needs JSON)"
    )
    assert unmet(GraphNeeds(tools=False, json=False), ModelEntry("x", "y"), "x/y") is None


ENV = ProviderEntry("local", "LM Studio", "openai_compatible", "http://models.invalid/v1", source="env")
CONSOLE = ProviderEntry("box", "Box", "openai_compatible", "http://box.invalid/v1")


def test_an_environment_models_never_verified_passes_until_verified() -> None:
    """The `.env` models ran the product before the catalog (owner, 2026-12-11): they keep passing, shown
    « never » verified; a console provider's unverified model is still refused."""
    assert unmet(TOOLS, ModelEntry("local", "m"), "local/m", ENV) is None
    assert unmet(TOOLS, ModelEntry("box", "m"), "box/m", CONSOLE) == (
        "box/m was never verified: verify it in Models (needs tools and JSON)"
    )
    disabled = ModelEntry("local", "m", enabled=False)
    assert unmet(TOOLS, disabled, "local/m", ENV) == "local/m is disabled in Models"


async def test_an_environment_model_that_failed_its_verification_is_refused() -> None:
    entry, _ = await verify(AIMessage("Je ne sais pas."), JSON)

    assert unmet(TOOLS, entry, entry.id, ENV) is not None


# ── A busy provider (rev 3): the step is tried once more after a pause, nothing else is ──────────────


class FakeSleep:
    def __init__(self) -> None:
        self.waits: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.waits.append(seconds)


async def verify_busy(*script: object) -> tuple[list[StepResult], FakeSleep]:
    sleep = FakeSleep()
    model = ScriptedToolModel(script=list(script))
    verification = await probe(LLMClient(CONFIG, model), now=lambda: AT, sleep=sleep)
    return list(verification.steps), sleep


async def test_a_step_the_provider_was_busy_for_is_retried_once_and_passes() -> None:
    steps, sleep = await verify_busy(from_fixture("error_503"), CALL, ANSWER, JSON)

    assert [s.passed for s in steps] == [True, True, True]
    assert sleep.waits == [BUSY_WAIT_S] == [5.0]
    assert (
        steps[0].detail
        == "called tide_time with valid arguments (the provider was busy, retried once after 5 s)"
    )
    assert "retried" not in steps[1].detail


async def test_a_step_busy_twice_fails_with_both_noted() -> None:
    steps, sleep = await verify_busy(CALL, ANSWER, from_fixture("error_503"), from_fixture("error_503"))

    assert [s.passed for s in steps] == [True, True, False]
    assert sleep.waits == [5.0]
    detail = steps[2].detail
    assert detail.startswith("the provider was busy, retried once after 5 s: first ")
    assert detail.count("high demand") == 2 and "; again " in detail


@pytest.mark.parametrize(
    "refusal",
    [
        openai_error(400, [{"error": {"code": 400, "message": "Thinking budget is not supported."}}]),
        from_fixture("limit_minute"),  # a quota: waiting 5 s does not help
        openai_error(503, "Service Unavailable"),  # a bare 503: not the provider's capacity
    ],
)
async def test_nothing_but_a_busy_provider_is_retried(refusal: Exception) -> None:
    steps, sleep = await verify_busy(refusal, JSON)

    assert sleep.waits == []
    assert not steps[0].passed and "retried" not in steps[0].detail
    assert steps[2].passed
