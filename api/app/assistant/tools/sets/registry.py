"""Maps each tool set's name to the set: what `ASSISTANT_TOOLS`, the chat API's `tools` and a run's
`stats.toolset` name (`names.py`).
"""

from app.assistant.tools.sets.names import ToolSetName
from app.assistant.tools.sets.toolset import ToolSet
from app.assistant.tools.sets.v1 import V1
from app.assistant.tools.sets.v2 import V2

TOOLSETS: dict[ToolSetName, ToolSet] = {s.name: s for s in (V1, V2)}
