"""The two read tool sets René can bind (René v2 P5, ADR-068), chosen by `ASSISTANT_TOOLS` (`classic` by
default): the classic thirteen (`assistant_tools.TOOLS`) or the six general tools (`assistant_six.SIX`).

A set says, besides its tools, how code reads an object the PO named before the model's first turn (the
prefetch, ADR-054): `reader`, the tool, and `read_args`, its arguments for one key; the system prompt names
the same tool (`prompt_slots`). The write tool (`propose_rename`) is the same in both sets, bound only when
`ASSISTANT_WRITES` is on (D7). What the tools' schemas weigh, estimated once per set (fixed text), is the
budget's `tools` block (ADR-061).
"""

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from functools import cached_property
from typing import Any, Literal

from app.graphs.assistant_budget import estimate_tokens
from app.graphs.assistant_refs import ObjectRef
from app.graphs.assistant_six import SIX
from app.graphs.assistant_tools import TOOLS, WRITE_TOOLS, Tool

ToolSetName = Literal["classic", "six"]


@dataclass(frozen=True)
class ToolSet:
    name: ToolSetName
    reads: Mapping[str, Tool]
    reader: str  # the tool code reads a named object with (the prefetch)
    read_args: Callable[[ObjectRef], dict[str, Any]]  # its arguments for one object
    # The system prompt's words for that tool (`assistant_system` v12): its name, its argument, what it holds.
    prompt_slots: Mapping[str, str]

    def bound(self, writes: bool) -> Mapping[str, Tool]:
        """The tools a turn binds: the read tools always; the write tool only when writes are on (D7)."""
        return {**self.reads, **WRITE_TOOLS} if writes else self.reads

    @property
    def read_tool(self) -> Tool:
        return self.reads[self.reader]

    def tokens(self, writes: bool) -> int:
        """The tool specs as the model server receives them, estimated: the budget's `tools`."""
        return self._tokens[writes]

    @cached_property
    def _tokens(self) -> dict[bool, int]:
        return {
            writes: estimate_tokens(json.dumps([t.spec.schema() for t in self.bound(writes).values()]))
            for writes in (False, True)
        }


CLASSIC = ToolSet(
    "classic",
    TOOLS,
    reader="get_object",
    read_args=lambda ref: {"ref": str(ref)},
    prompt_slots={"lecture": "get_object", "argument_lecture": "ref", "forme_cle": "une clé"},
)
SIX_TOOLS = ToolSet(
    "six",
    SIX,
    reader="get_items",
    read_args=lambda ref: {"refs": [str(ref)]},
    prompt_slots={"lecture": "get_items", "argument_lecture": "refs", "forme_cle": "une liste de clés"},
)
TOOLSETS: dict[ToolSetName, ToolSet] = {s.name: s for s in (CLASSIC, SIX_TOOLS)}
