"""The tool names the API can show on a chip, as the web's fixture holds them
(`web/lib/assistant-tools.json`).

Every name a thread's tool call may carry: the read tools of the set, the base proposals, the skill-only
proposals and drafts, and the code's own chip for a typed decision (`DECIDE_TOOL`). The web's test checks that
each one has its label in both dictionaries (`web/lib/i18n/tool-labels.test.ts`); this test keeps the fixture
equal to the code. After adding or renaming a tool, regenerate it:
`TOOL_NAMES_WRITE=1 uv run pytest tests/assistant/test_tool_names.py`.
"""

import json
import os

from app.assistant.graph.proposals import DECIDE_TOOL
from app.assistant.tools.sets.registry import TOOLSETS
from app.assistant.tools.writes.tools import SKILL_TOOLS, WRITE_TOOLS
from tests.support import paths

FIXTURE = paths.REPO / "web" / "lib" / "assistant-tools.json"


def tool_names() -> list[str]:
    """Every tool name a chip may show, sorted."""
    reads = {name for toolset in TOOLSETS.values() for name in toolset.reads}
    return sorted(reads | set(WRITE_TOOLS) | set(SKILL_TOOLS) | {DECIDE_TOOL})


def test_the_webs_fixture_lists_every_tool_the_api_can_call() -> None:
    expected = tool_names()
    if os.environ.get("TOOL_NAMES_WRITE"):
        FIXTURE.write_text(json.dumps(expected, indent=2) + "\n")
    assert json.loads(FIXTURE.read_text()) == expected
