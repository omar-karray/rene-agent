"""A provider's 429 as the SDKs raise it, for the limit tests (rev 3): the OpenAI SDK's `RateLimitError` from
a fixture or a body, the Mistral client's from its raw text. Google's fixtures are its documented shape, not
yet recorded live (`tests/fixtures/google_ai_studio/limit_*.json`)."""

import json
from pathlib import Path
from typing import Any

import httpx
import httpx2
import openai
from langchain_mistralai.chat_models import MistralAIRateLimitError

FIXTURES = Path(__file__).parents[1] / "fixtures" / "google_ai_studio"
URL = "https://generativelanguage.test/v1beta/openai/chat/completions"


def fixture(name: str) -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads((FIXTURES / f"{name}.json").read_text())
    return loaded


def openai_error(status: int, body: Any, headers: dict[str, str] | None = None) -> openai.APIStatusError:
    """As the OpenAI SDK raises it (`_make_status_error_from_response`, `_make_status_error`): its text is
    « Error code: 429 », with the body's `error.message` only when the body is an object (a list, Google's
    shape, leaves it out); a mapping body is kept unwrapped to its `error`."""
    request = httpx2.Request("POST", URL)
    response = httpx2.Response(status, headers=headers or {}, request=request, json=body)
    error = body.get("error", body) if isinstance(body, dict) else None
    message = error.get("message") if isinstance(error, dict) else None
    text = f"Error code: {status}" + (f" - {message}" if isinstance(message, str) and message else "")
    data = body.get("error", body) if isinstance(body, dict) else body
    kind = openai.RateLimitError if status == 429 else openai.APIStatusError
    return kind(text, response=response, body=data)


def from_fixture(name: str) -> openai.APIStatusError:
    f = fixture(name)
    return openai_error(f["status"], f["body"], f["headers"])


def mistral_error(status: int, text: str, headers: dict[str, str] | None = None) -> httpx.HTTPStatusError:
    """As `langchain-mistralai` raises it: the raw body quoted in the message."""
    request = httpx.Request("POST", "https://api.mistral.test/v1/chat/completions")
    response = httpx.Response(status, headers=headers or {}, text=text, request=request)
    message = f"Error response {status} while fetching {request.url}: {text}"
    return MistralAIRateLimitError(message, request=request, response=response)
