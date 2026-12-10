"""Helpers other test files import, first written for `tests/platform/test_models.py`."""

import json
from pathlib import Path
from typing import Any, cast

from langchain_core.language_models.chat_models import BaseChatModel

from app.core.llm import LLMRouter, ModelChoice, ModelProvider
from app.core.redaction import NO_MASKING, Masking

LOCAL_ENV = {
    "LMSTUDIO_URL": "http://mac-mini.test:1234/v1",
    "LMSTUDIO_MODEL": "gemma-test",
    "LLM_PROVIDER": "local",
}


KEYED_ENV = {**LOCAL_ENV, "MISTRAL_API_KEY": "test-key"}


class NoMasking:
    """A masker that changes nothing: these tests are about routing, `tests/core/test_llm_masking.py` about
    masking."""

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
