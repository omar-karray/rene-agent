"""A provider's key never reaches an error text, nor a traceback a log would print (ADR-121): a provider's 401
quotes part of it, and the client's `LLMUnavailable` is all a run, a log line or a page ever sees."""

import traceback

import pytest

from app.core.llm import LLMClient, LLMUnavailable, ProviderConfig
from app.core.llm.errors import HIDDEN, scrubbed
from tests.support.fakes import ScriptedToolModel
from tests.support.llm import Verdict

pytestmark = pytest.mark.anyio

KEY = "AIzaSy-test-0123456789-abcdef"
CONFIG = ProviderConfig(
    name="g", base_url="https://g.test/v1", api_key=KEY, model="m", cloud=False, concurrency=1
)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.parametrize(
    "said",
    [
        f"401 Unauthorized: invalid key {KEY}",
        "Incorrect API key provided: AIza****cdef",  # the first and last four, as OpenAI-style servers quote
        "key ending in 3456789-ab was refused",
    ],
)
async def test_a_providers_error_reaches_the_caller_without_any_piece_of_the_key(said: str) -> None:
    client = LLMClient(CONFIG, ScriptedToolModel(script=[RuntimeError(said)]))

    with pytest.raises(LLMUnavailable) as raised:
        await client.structured(Verdict, [])

    shown = "".join(traceback.format_exception(raised.value))
    assert HIDDEN in str(raised.value)
    assert not [piece for piece in ("AIza", "cdef", "0123456789", "3456789-ab", KEY) if piece in shown]


async def test_an_error_without_the_key_keeps_its_cause() -> None:
    client = LLMClient(CONFIG, ScriptedToolModel(script=[TimeoutError("slow")]))

    with pytest.raises(LLMUnavailable, match="TimeoutError: slow") as raised:
        await client.structured(Verdict, [])

    assert isinstance(raised.value.__cause__, TimeoutError)


def test_a_short_placeholder_bearer_is_hidden_whole_only() -> None:
    assert scrubbed("bearer lm-studio refused", "lm-studio") == f"bearer {HIDDEN} refused"
    assert scrubbed("the studio answered", "lm-studio") == "the studio answered"
