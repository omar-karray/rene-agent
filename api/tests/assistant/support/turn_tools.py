"""One tool of René's set, writes and skill tools included, run in a given tool env; its refusal."""

import asyncio
from typing import Any

import pytest

from app.assistant.tools.env import ToolEnv
from app.assistant.tools.result import ToolError, ToolResult
from app.assistant.tools.sets.toolset import SKILL_TOOLS, WRITE_TOOLS
from app.assistant.tools.sets.v2 import V2_TOOLS


def run(name: str, args: dict[str, Any], tool_env: ToolEnv) -> ToolResult:
    tool = {**V2_TOOLS, **WRITE_TOOLS, **SKILL_TOOLS}[name]
    return asyncio.run(tool.run(tool.spec.args.model_validate(args), tool_env))


def refusal(name: str, args: dict[str, Any], tool_env: ToolEnv) -> str:
    with pytest.raises(ToolError) as refused:
        run(name, args, tool_env)
    return str(refused.value)
