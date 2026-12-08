"""The names of René's two read tool sets (lane v2.2, ADR-084): `v1`, the classic thirteen named tools, and
`v2`, the six general tools (`app/graphs/assistant_toolsets.py` builds them, with their revisions).

The sets were called `classic` and `six` until lane v2.2. Those names stay accepted everywhere a set is named
(the `ASSISTANT_TOOLS` setting, the chat API's `tools`, a run row's `stats.toolset`, the workbench's stored
choices, the eval's `--tools` and its runs' `meta.toolset`) and are read as `v1` and `v2`: nothing already
stored is rewritten, every reader normalises. A dependency-free module, so the settings can use it.
"""

from typing import Annotated, Literal

from pydantic import BeforeValidator

ToolSetName = Literal["v1", "v2"]
TOOLSET_NAMES: tuple[ToolSetName, ...] = ("v1", "v2")
# The names before lane v2.2, read as today's.
ALIASES: dict[str, ToolSetName] = {"classic": "v1", "six": "v2"}


def toolset_name(value: object) -> object:
    """A set's name as given, with an old name read as today's (`six` → `v2`); anything else unchanged, so a
    `ToolSetName` field still refuses it."""
    return ALIASES.get(value, value) if isinstance(value, str) else value


def stored_toolset(value: object) -> str | None:
    """A set's name as a stored record holds it (a run's stats, a set file): an old name read as today's, an
    unknown text kept as written (it is shown, never reinterpreted), anything else None."""
    if not isinstance(value, str) or not value:
        return None
    return ALIASES.get(value, value)


# A field that names a set: `v1` | `v2`, or an old name, normalised on validation.
ToolSetChoice = Annotated[ToolSetName, BeforeValidator(toolset_name)]
