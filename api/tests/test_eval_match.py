"""`make eval-match` (evals/match.py, TR.2): the variants and their scoring on a tiny world, offline.

The runner's I/O (database, Plane, embedder) is `load_world`, run by the lead in copilot-api; everything after
it is code over a `World`, tested here with a fake model."""

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType
from typing import Any, cast

import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.runnables import RunnableLambda
from pydantic import BaseModel

from app.core.llm import LLMRouter
from app.domain.feature_requests import Draft, ThemeGroup, Voice
from app.e2e.labels import Label
from app.graphs.feature_match import BacklogItem, MatchVerdict

pytestmark = pytest.mark.anyio

MATCH_PY = Path(__file__).resolve().parents[2] / "evals" / "match.py"
LOCAL_ENV = {"LMSTUDIO_URL": "http://mac-mini.test:1234/v1", "LMSTUDIO_MODEL": "gemma-test"}


@pytest.fixture(scope="module")
def match() -> ModuleType:
    spec = importlib.util.spec_from_file_location("evals_match", MATCH_PY)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["evals_match"] = module  # dataclasses resolve their module by name
    spec.loader.exec_module(module)
    return module


TIME, PNG_AXIS, FAR = [1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]


def voice(fid: str, vector: list[float], comment: str | None = None) -> Voice:
    return Voice(
        fid, "feature_request", ("Saisir le temps",), f"citation {fid}", tuple(vector), False, comment
    )


def label(fid: str, backlog: str | None) -> Label:
    return Label(fid, "email", "t", None, "feature_request", "ACC-01", False, backlog, ())


def tiny_world(match: ModuleType) -> Any:
    time_theme = (voice("1", TIME), voice("2", TIME))
    drafts = [
        Draft("theme-1", "feature", ThemeGroup(1, "Temps passé", "S", "P", time_theme), time_theme),
        Draft("single-3", "feature", None, (voice("3", FAR, "c-3"),)),  # « Pareil chez nous » under BL-10
        Draft("single-5", "feature", None, (voice("5", FAR, "c-5"),)),  # « Merci, mais… » under BL-02
    ]
    items = [
        BacklogItem(
            id="wi-10", ref="CAD-10", external_id="BL-10", title="Suivi du temps", comment_ids=("c-3",)
        ),
        BacklogItem(id="wi-2", ref="CAD-2", external_id="BL-02", title="Export PNG", comment_ids=("c-5",)),
    ]
    dataset = {"1": "FB-0001", "2": "FB-0002", "3": "FB-0003", "5": "FB-0005"}
    labels = {
        "FB-0001": label("FB-0001", "BL-10"),
        "FB-0002": label("FB-0002", "BL-10"),
        "FB-0003": label("FB-0003", "BL-10"),
        "FB-0005": label("FB-0005", None),
    }
    return match.World(drafts, items, [TIME, PNG_AXIS], dataset, labels)


def test_the_parent_hint_puts_the_reply_s_ticket_in_the_shortlist_at_zero_calls(match: ModuleType) -> None:
    result = match.shortlists(tiny_world(match))
    recall = result["metrics"]["shortlist_recall"]
    assert result["calls"] == 0
    assert recall["top3 (v1)"] == {"all": [1, 2], "with_parent": [0, 1], "without_parent": [1, 1]}
    assert recall["top5+parent (v2)"] == {"all": [2, 2], "with_parent": [1, 1], "without_parent": [1, 1]}
    single = next(r for r in result["rows"] if r["key"] == "single-3")
    assert (single["shortlist"], single["hinted"], single["parented"]) == (["BL-10"], ["BL-10"], True)
    off = next(r for r in result["rows"] if r["key"] == "single-5")
    assert off["off_label"] == [{"feedback": "FB-0005", "under": "BL-02"}]


class Judge:
    """A fake model: v2, the ticket about time is the same need and any other a neighbour; v1, ticket 0."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    def with_structured_output(self, schema: type[BaseModel], **_: Any) -> RunnableLambda[Any, Any]:
        async def call(messages: list[BaseMessage]) -> dict[str, Any]:
            user = str(messages[1].content)
            self.calls.append(user)
            if schema is MatchVerdict:
                tickets = user.split("<ticket index=")[1:]
                out: dict[str, Any] = {
                    "besoin": "Les clients veulent saisir le temps passé.",
                    "candidats": [
                        {
                            "index": n,
                            "justification": "Ce ticket livré, au regard du besoin.",
                            "relation": "meme_besoin" if "temps" in t else "voisin",
                        }
                        for n, t in enumerate(tickets, start=1)
                    ],
                }
            else:
                out = {"justification": "Aucun ticket ne répond à ce besoin précis.", "ticket": 0}
            return {"parsed": schema.model_validate(out), "raw": AIMessage(json.dumps(out))}

        return RunnableLambda(call)


def router(model: Judge) -> LLMRouter:
    return LLMRouter(LOCAL_ENV, models={"local": cast(BaseChatModel, model)})


async def test_v2_is_scored_per_draft_per_feedback_and_on_the_off_label_guard(match: ModuleType) -> None:
    world, model = tiny_world(match), Judge()
    result = await match.judge_v2(router(model), world)
    assert result["calls"] == 3
    assert [(r["key"], r["matched"]) for r in result["rows"]] == [
        ("theme-1", "BL-10"),
        ("single-3", "BL-10"),  # the reply, read with its ticket
        ("single-5", None),  # the off-label comment: its ticket shown, judged a neighbour
    ]
    metrics = match.judge_metrics(world, result["rows"])
    assert metrics["per_draft"] == {"precision": 1.0, "recall": 1.0, "misses": []}
    assert metrics["per_feedback"] == {"precision": 1.0, "recall": 1.0}
    assert metrics["recall_split"] == {"with_parent": 1.0, "without_parent": 1.0}
    assert metrics["off_label"] == {"comments": 1, "pulled": []}
    assert "Indice : 1 des 1 retours" in model.calls[1]


async def test_v1_is_the_frozen_judge_on_three_items_without_any_hint(match: ModuleType) -> None:
    world, model = tiny_world(match), Judge()
    assert match.V1_PROMPT.ref == "match_backlog v1"
    result = await match.judge_v1(router(model), world)
    assert result["calls"] == 1  # only the theme has a title above the floor: the replies are new, uncalled
    assert all("Indice" not in call for call in model.calls)
    metrics = match.judge_metrics(world, result["rows"])
    assert metrics["per_draft"]["recall"] == 0.0 and metrics["per_draft"]["precision"] is None
    with pytest.raises(ValueError, match="tickets d'index 1 à 2"):
        match.v1_check(2)(match.V1Verdict(justification="Le troisième, sans doute.", ticket=3))
