"""The objects behind a key (`app/assistant/tools/readers/objects.py`): the plan a request reads
(position, cut line, « Pas cet horizon », the bug lane), a merged request followed to its new key, a
theme's customer problems."""

import asyncio
from typing import Any

import pytest

from app.assistant.refs import ObjectRef
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.ports import RequestFate
from app.assistant.tools.readers.objects import fetch_object
from app.assistant.tools.result import ToolError
from tests.assistant.support.plans import EMPTY_PLAN, PLAN
from tests.assistant.support.turn_tools import run
from tests.assistant.support.world import FakeData, FakeDrafts


# ── The plan: position, RICE rank, cut line, « Pas cet horizon », the bug lane ───────────────────────
def test_requests_by_rank_read_the_plan_its_cut_line_and_the_bug_lane_aside() -> None:
    data = run(
        "list_items", {"type": "request", "sort": "rank"}, ToolEnv(data=FakeData(), drafts=FakeDrafts())
    )
    head = data.data
    assert (
        head["ligne_de_coupe"],
        head["horizon"]["sprints"],
        head["horizon"]["prochain_sprint_points"],
    ) == (
        1,
        3,
        32,
    )
    first, second = head["items"]
    assert (first["facts"]["position"], first["facts"]["prochain_sprint"]) == (1, True)
    assert (second["facts"]["position"], second["facts"]["prochain_sprint"]) == (2, False)


def test_a_wont_request_reads_pas_cet_horizon() -> None:
    wont = PLAN.features[1].model_copy(
        update={"moscow": PLAN.features[1].moscow.model_copy(update={"category": "wont", "proposed": "wont"})}
    )

    class Wont(FakeData):
        async def plan(self, lens: str | None) -> Any:
            return PLAN.model_copy(update={"features": [PLAN.features[0], wont]})

    result = run("get_items", {"refs": ["REQ-12"]}, ToolEnv(data=Wont(), drafts=FakeDrafts()))
    priority = result.data["items"][0]["priority"]
    assert priority["moscow"]["categorie"] == "Pas cet horizon"
    assert priority["pourquoi"]["ce_qui_le_porte"]  # why it holds its place: code's lines, never the model's


def test_with_no_plan_yet_the_ranking_says_so() -> None:
    class Empty(FakeData):
        async def plan(self, lens: str | None) -> Any:
            return EMPTY_PLAN

    result = run(
        "list_items", {"type": "request", "sort": "rank"}, ToolEnv(data=Empty(), drafts=FakeDrafts())
    )
    assert result.data["items"] == [] and any("priorisation" in n for n in result.data["notes"])


def test_a_merged_request_says_where_it_went() -> None:
    class Merged(FakeData):
        async def fates(self, refs: Any) -> dict[ObjectRef, RequestFate]:
            return {r: RequestFate(operation="merge", into=11) for r in refs if r == ObjectRef("request", 99)}

        async def request_detail(self, request_id: int, lens: str | None) -> Any:
            return None if request_id == 99 else await super().request_detail(request_id, lens)

    tool_env = ToolEnv(data=Merged(), drafts=FakeDrafts())
    data = run("get_items", {"refs": ["REQ-99"]}, tool_env).data  # René follows the merge
    assert data["redirected"] == [{"from": "REQ-99", "to": "REQ-11", "comment": "fusionnée par la PO"}]
    assert [item["ref"] for item in data["items"]] == ["REQ-11"] and data["missing"] == []
    with pytest.raises(ToolError, match="fusionnée dans REQ-11"):  # the reader underneath says it in words
        asyncio.run(fetch_object(ObjectRef("request", 99), tool_env))


def test_a_theme_reads_every_customer_problem_of_the_analysis() -> None:
    tool_env = ToolEnv(data=FakeData(), drafts=FakeDrafts())
    [theme] = run("get_items", {"refs": ["TH-1"]}, tool_env).data["items"]
    assert theme["problemes"] and all("probleme" in p for p in theme["problemes"])
