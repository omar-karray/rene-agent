"""Names René's two read tool sets and reads older stored names as today's (ADR-084).

`v1` is the thirteen named tools, `v2` the six general tools (`sets/v1.py`, `sets/v2.py` build them, with
their revisions). Older records name them `classic` and `six`: those names stay accepted everywhere a set is
named (the `ASSISTANT_TOOLS` setting, the chat API's `tools`, a run row's `stats.toolset`, the workbench's
stored choices, the eval's `--tools` and its runs' `meta.toolset`) and are read as `v1` and `v2`. Nothing
stored is rewritten; every reader normalises. The module has no dependencies, so the settings can use it.
"""

from typing import Annotated, Literal

from pydantic import BeforeValidator

ToolSetName = Literal["v1", "v2"]
TOOLSET_NAMES: tuple[ToolSetName, ...] = ("v1", "v2")
# Older stored names, read as today's.
ALIASES: dict[str, ToolSetName] = {"classic": "v1", "six": "v2"}


def toolset_name(value: object) -> object:
    """A set's name as given, with an older name read as today's (`six` → `v2`); anything else unchanged, so
    a `ToolSetName` field still refuses it."""
    return ALIASES.get(value, value) if isinstance(value, str) else value


def stored_toolset(value: object) -> str | None:
    """A set's name as a stored record holds it (a run's stats, a set file): an older name read as today's,
    an unknown text kept as written (it is shown, never reinterpreted), anything else None."""
    if not isinstance(value, str) or not value:
        return None
    return ALIASES.get(value, value)


# A field that names a set: `v1` | `v2`, or an older name, normalised on validation.
ToolSetChoice = Annotated[ToolSetName, BeforeValidator(toolset_name)]
