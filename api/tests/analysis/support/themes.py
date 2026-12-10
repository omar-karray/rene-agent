"""Helpers other test files import, first written for `tests/analysis/themes/test_graph.py`."""

import math
import re
from typing import Any

from langchain_core.messages import BaseMessage
from pydantic import BaseModel

from app.analysis.requests.model import OpenNeed, RequestPlan
from app.analysis.themes.model import ThemeName
from app.core.embeddings import Vector
from app.domain.vocabulary import NeedKind
from tests.analysis.support.fakes import (
    MemoryReadingStore,
    MemoryRequestStore,
    MemoryRunStore,
    MemoryThemeStore,
    SchemaModel,
    analysis_context,
)


def at(degrees: float) -> Vector:
    return [math.cos(math.radians(degrees)), math.sin(math.radians(degrees)), 0.0]


def need(
    id: int,
    feedback_id: int,
    degrees: float,
    request_id: int | None,
    *,
    kind: NeedKind = "feature",
    suspicious: bool = False,
    quote: str | None = None,
) -> OpenNeed:
    return OpenNeed(
        id=id,
        feedback_id=feedback_id,
        position=0,
        kind=kind,
        statement=f"besoin {id}",
        quotes=(quote or f"citation {id}",),
        module=None,
        vector=at(degrees),
        suspicious=suspicious,
        account_id=f"acct-{feedback_id}",
        request_id=request_id,
    )


def feedback_vectors(requests: MemoryRequestStore) -> dict[int, Vector]:
    return {n.feedback_id: n.vector for n in requests.needs}


_TITLE = re.compile(r"Titre : ([^\n]+)")


class Namer:
    """A sensible model: the theme is named after its first request's title; the requests stage's call (in the
    pipeline test) writes one request per bucket from its first statement."""

    def __init__(self) -> None:
        self.named = 0

    def __call__(self, schema: type[BaseModel], messages: list[BaseMessage]) -> dict[str, Any] | Exception:
        text = str(messages[1].content)
        if schema is RequestPlan:
            buckets = re.findall(r"^\[(B\d+)\][^\n]*\n- ([^\n]+)", text, re.MULTILINE)
            return {
                "requests": [
                    {"title": t, "description": f"Les clients demandent : {t.lower()}.", "buckets": [k]}
                    for k, t in buckets
                ]
            }
        assert schema is ThemeName
        self.named += 1
        first = _TITLE.findall(text)[0]
        return {
            "label": f"Thème {first}"[:80],
            "summary": f"Les clients parlent de : {first.lower()}.",
            "user_problems": [f"Les clients ne peuvent pas : {first.lower()}."],
        }


def context(
    requests: MemoryRequestStore,
    model: Namer | SchemaModel,
    *,
    themes: MemoryThemeStore | None = None,
    runs: MemoryRunStore | None = None,
) -> Any:
    return analysis_context(
        MemoryReadingStore(),
        model if isinstance(model, SchemaModel) else SchemaModel(model),
        requests=requests,
        themes=themes or MemoryThemeStore(requests, feedback_vectors(requests)),
        runs=runs,
    )
