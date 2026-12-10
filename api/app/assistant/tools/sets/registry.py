"""Maps the tool set's name to the set: what `ASSISTANT_TOOLS` and the chat API's `tools` choose, once a
retired name has resolved to today's (`names.py`, ADR-110).
"""

from app.assistant.tools.sets.names import ToolSetName
from app.assistant.tools.sets.toolset import ToolSet
from app.assistant.tools.sets.v2 import V2

TOOLSETS: dict[ToolSetName, ToolSet] = {V2.name: V2}
