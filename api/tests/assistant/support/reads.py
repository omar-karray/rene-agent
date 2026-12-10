"""One tool of René's set run on a fake world, and the refusal it raises: for the reader tests."""

import asyncio
from typing import Any

import pytest

from app.assistant.tools.env import ToolEnv
from app.assistant.tools.result import ToolError, ToolResult
from app.assistant.tools.sets.v2 import V2_TOOLS
from tests.assistant.support.world import FakeData, FakeDrafts


def run(name: str, args: dict[str, Any], data: FakeData | None = None) -> ToolResult:
    tool = V2_TOOLS[name]
    tool_env = ToolEnv(data=data or FakeData(), drafts=FakeDrafts())
    return asyncio.run(tool.run(tool.spec.args.model_validate(args), tool_env))


def refused(name: str, args: dict[str, Any]) -> str:
    with pytest.raises(ToolError) as e:
        run(name, args)
    return str(e.value)
