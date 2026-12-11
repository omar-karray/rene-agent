"""What a model call takes and gives back: the structured answer, the tool turn, the stream's events, the
tokens spent, and the json_schema response format.

Every call the product makes is structured (hard rule 2): one retry that feeds the validation error back
(`prompts/retry_invalid_output.md`). Each structured attempt carries its number in the run's metadata
(`ATTEMPT`, 1 then 2 for the retry): a callback handler reads it as a fact instead of recognising the retry
prompt's text (the live trace, TC.10).

Token usage (`Tokens`): what the provider reported in `usage_metadata`, per call, never estimated. A streamed
call reports it in its last chunk: the OpenAI-compatible client asks for it (`stream_usage=True`); Mistral
sends it unasked. A server that ignores the option reports nothing, and the call's tokens stay None.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol, TypedDict, TypeVar

from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableConfig
from pydantic import BaseModel

from app.core.redaction import Masking

PROMPTS_DIR = Path(__file__).resolve().parents[2] / "prompts"
# Sent as is (no header, no sections), formatted with the error; the console's Prompts page reads the file.
RETRY_PROMPT_FILE = PROMPTS_DIR / "retry_invalid_output.md"
RETRY_PROMPT = RETRY_PROMPT_FILE.read_text(encoding="utf-8")
ATTEMPT = "llm_attempt"  # metadata key of a structured call's attempt: 1, then 2 for the retry

T = TypeVar("T", bound=BaseModel)
Redactor = Callable[[str], str]
type Check[V: BaseModel] = Callable[[V], V]  # code-side validation of an answer, see LLMClient.structured


class Masker(Protocol):
    """Gives each call its masking (`redaction.Pseudonymizer`). Raises when it cannot: nothing is sent."""

    async def begin(self) -> Masking: ...


class Tokens(TypedDict):
    """What one model call spent, as its provider reported it: never estimated, never counted by us."""

    input_tokens: int
    output_tokens: int


def tokens_of(message: object) -> Tokens | None:
    """A message's (or a streamed chunk's) `usage_metadata`; None when the provider reported none."""
    usage = getattr(message, "usage_metadata", None) or {}
    spent_in, spent_out = usage.get("input_tokens"), usage.get("output_tokens")
    if not (isinstance(spent_in, int) and isinstance(spent_out, int)):
        return None
    return {"input_tokens": spent_in, "output_tokens": spent_out}


def total_tokens(parts: Iterable[Tokens | None]) -> Tokens | None:
    """The sum of several calls' tokens. None when there is no call, or when one did not report its tokens:
    a partial sum would understate what was spent."""
    total: Tokens | None = None
    for part in parts:
        if part is None:
            return None
        if total is None:
            total = part
        else:
            total = {
                "input_tokens": total["input_tokens"] + part["input_tokens"],
                "output_tokens": total["output_tokens"] + part["output_tokens"],
            }
    return total


@dataclass(frozen=True)
class Structured[V: BaseModel]:
    """A validated answer plus the run metrics the evals and the UI report. Its tokens are the answering
    attempt's: a refused first attempt reports its own (`Retry.tokens` when streamed)."""

    value: V
    provider: str
    model: str
    attempts: int
    seconds: float
    input_tokens: int | None = None
    output_tokens: int | None = None

    @property
    def tokens(self) -> Tokens | None:
        if self.input_tokens is None or self.output_tokens is None:
            return None
        return {"input_tokens": self.input_tokens, "output_tokens": self.output_tokens}


@dataclass(frozen=True)
class ToolSpec:
    """A tool the model may call: its name, what it is for (read by the model) and its arguments' model."""

    name: str
    description: str
    args: type[BaseModel]

    def schema(self) -> dict[str, Any]:
        """The OpenAI tool format, which both providers' `bind_tools` accept."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.args.model_json_schema(),
            },
        }


@dataclass(frozen=True)
class ToolTurn:
    """What the model answered to a tool turn: a message that may hold tool calls, plus its metrics."""

    message: AIMessage
    provider: str
    model: str
    seconds: float
    tokens: Tokens | None = None
    # tool calls the model wrote as text, recovered by code (`recover_tool_calls`, ADR-121)
    recovered: int = 0


@dataclass(frozen=True)
class Partial:
    """The streamed answer parsed so far (partial JSON): fields appear and grow as the model writes."""

    data: dict[str, Any]


@dataclass(frozen=True)
class Retry:
    """The attempt was refused (schema or check); the next one starts from an empty answer. `tokens`: what the
    refused attempt spent."""

    error: str
    tokens: Tokens | None = None


@dataclass(frozen=True)
class Final[V: BaseModel]:
    result: Structured[V]


type StreamEvent[V: BaseModel] = Partial | Retry | Final[V]


def attempt_config(attempt: int) -> RunnableConfig:
    """The config of one structured attempt: its number as metadata, for the callback handlers. LangGraph's
    own metadata (the node) still reaches them through the inherited callback manager
    (`tests/runtime/test_trace.py`)."""
    return {"metadata": {ATTEMPT: attempt}}


def response_format(schema: type[BaseModel]) -> dict[str, Any]:
    """The json_schema response format, strict, as spike S3 and the chat probe used it on LM Studio."""
    return {
        "type": "json_schema",
        "json_schema": {"name": schema.__name__, "strict": True, "schema": schema.model_json_schema()},
    }
