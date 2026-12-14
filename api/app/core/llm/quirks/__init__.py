"""A model's quirks (ADR-121): what a catalog model does that its protocol does not expect, undone in code.

`registry.py` holds every quirk (name, stage, help, families, code) and the stage entry points; one module
per quirk holds its code (`thought.py`, `tool_calls.py`, `signatures.py`). The adapter and the client ask the
registry for a model's quirks at their stage and name none.
"""

from app.core.llm.quirks.registry import (
    REGISTRY,
    AnswerQuirk,
    AnswerRepair,
    AnswerStage,
    Exchange,
    ExchangeQuirk,
    ExchangeStage,
    Family,
    QuirkSpec,
    RequestQuirk,
    Stage,
    StreamQuirk,
    StreamStage,
    TextFilter,
    answer_stage,
    exchange_stage,
    known_quirks,
    request_omits,
    stream_stage,
)
from app.core.llm.quirks.thought import ThoughtFilter, strip_thought
from app.core.llm.quirks.tool_calls import LeakedCall, leaked_calls, recover_tool_calls

__all__ = [
    "REGISTRY",
    "AnswerQuirk",
    "AnswerRepair",
    "AnswerStage",
    "Exchange",
    "ExchangeQuirk",
    "ExchangeStage",
    "Family",
    "LeakedCall",
    "QuirkSpec",
    "RequestQuirk",
    "Stage",
    "StreamQuirk",
    "StreamStage",
    "TextFilter",
    "ThoughtFilter",
    "answer_stage",
    "exchange_stage",
    "known_quirks",
    "leaked_calls",
    "recover_tool_calls",
    "request_omits",
    "stream_stage",
    "strip_thought",
]
