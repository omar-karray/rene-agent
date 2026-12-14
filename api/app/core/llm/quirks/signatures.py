"""Gemini 3's thought signatures, kept across a tool loop (`keep_thought_signature`, ADR-121).

Through Google AI Studio's OpenAI-compatible endpoint, Gemini 3 hangs an opaque *thought signature* on the
tool calls of its answer, as `extra_content.google.thought_signature` on the call. The next request must give
each call back with its signature, or Google answers 400 « Function call is missing a thought_signature in
functionCall parts » (the owner's Verify of `gemini-3.5-flash-lite`, 2026-12-14). Documented shape:
- Vertex AI, « Using OpenAI libraries », Gemini-specific parameters, `extra_content` features:
  `extra_content.google.thought_signature`, « a bytes field that provides a thought signature to validate
  against thoughts returned by the model »
  (https://docs.cloud.google.com/vertex-ai/generative-ai/docs/migrate/openai/overview);
- Gemini API, « Thought signatures »: Gemini 3 « will always have the signature on the first function call
  part. It is mandatory to return that part »; in a parallel set only the first call carries one; a call the
  client made itself can take the dummy `skip_thought_signature_validator` « to skip validation »; and the
  section « Signatures for OpenAI compatibility »
  (https://ai.google.dev/gemini-api/docs/thought-signatures#openai).

LangChain (langchain-openai 1.8.5) drops `extra_content` both ways: `_convert_dict_to_message` keeps a call's
id, name and arguments only, `_lc_tool_call_to_openai_tool_call` writes only those back. So the quirk works at
the transport, on the JSON: `incoming` reads the signatures off a reply, `outgoing` puts them back on the
assistant tool calls of a request, matched by the call's id (by its name and arguments when it has none).
Between the two a `SignatureBook` shared by the process holds them: the adapter is built anew per call, and a
tool loop's next round is one more request of the same turn, in the same process. A call with no signature
known (one code made: a prefetch, a typed decision; a turn read back after a restart) gets the documented
dummy on the first call of its message: Google takes it, the model reasons a little less well on that call.
"""

from __future__ import annotations

import json
from collections import OrderedDict
from typing import Any

GOOGLE = "google"
SIGNATURE = "thought_signature"
# Google's documented dummy for a function call the model did not make (« Thought signatures », FAQ)
DUMMY_SIGNATURE = "skip_thought_signature_validator"
BOOK_SIZE = 1024  # calls remembered, the oldest forgotten first: a tool loop needs its last few


class SignatureBook:
    """The signatures seen on the model's tool calls, by the call's id (by its name and arguments when it has
    none: never both, so a call with an id never takes another call's signature)."""

    def __init__(self, size: int = BOOK_SIZE) -> None:
        self._size = size
        self._seen: OrderedDict[str, str] = OrderedDict()

    def keep(self, call: dict[str, Any], signature: str) -> None:
        key = _key(call)
        self._seen[key] = signature
        self._seen.move_to_end(key)
        while len(self._seen) > self._size:
            self._seen.popitem(last=False)

    def find(self, call: dict[str, Any]) -> str | None:
        return self._seen.get(_key(call))


BOOK = SignatureBook()


class KeepThoughtSignature:
    """The quirk's code at the `exchange` stage: signatures read off replies, given back on requests."""

    def __init__(self, book: SignatureBook = BOOK) -> None:
        self._book = book

    def incoming(self, body: dict[str, Any]) -> None:
        """A whole chat answer (`chat.completion`): each tool call's signature, kept."""
        for choice in body.get("choices") or []:
            for call in (choice.get("message") or {}).get("tool_calls") or []:
                if (signature := signature_of(call)) is not None:
                    self._book.keep(call, signature)

    def outgoing(self, body: dict[str, Any]) -> dict[str, Any]:
        """A chat request with each assistant tool call's signature put back; the dummy on the first call of a
        message where none is known."""
        for message in body.get("messages") or []:
            calls = message.get("tool_calls") if message.get("role") == "assistant" else None
            if not calls:
                continue
            found = [self._book.find(c) for c in calls]
            if not any(found):  # calls the model did not make here, or signatures lost: Google's dummy
                found[0] = DUMMY_SIGNATURE
            for call, signature in zip(calls, found, strict=True):
                if signature is not None:  # the next calls of a parallel set carry none, as they came
                    _sign(call, signature)
        return body


def signature_of(call: dict[str, Any]) -> str | None:
    """A tool call's thought signature as Google gives it, or None."""
    extra = call.get("extra_content")
    google = extra.get(GOOGLE) if isinstance(extra, dict) else None
    signature = google.get(SIGNATURE) if isinstance(google, dict) else None
    return signature if isinstance(signature, str) and signature else None


def _sign(call: dict[str, Any], signature: str) -> None:
    extra = call.setdefault("extra_content", {})
    extra.setdefault(GOOGLE, {})[SIGNATURE] = signature


def _key(call: dict[str, Any]) -> str:
    """The call's id; its name and arguments (as JSON with sorted keys) when it has none."""
    if call.get("id"):
        return f"id:{call['id']}"
    function = call.get("function") or {}
    try:
        args = json.dumps(json.loads(function.get("arguments") or "{}"), sort_keys=True, ensure_ascii=False)
    except (TypeError, ValueError):
        args = str(function.get("arguments"))
    return f"call:{function.get('name')}:{args}"
