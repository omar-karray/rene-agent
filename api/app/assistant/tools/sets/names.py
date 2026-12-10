"""Names René's tool set, and reads the names older records and choices hold (ADR-084, ADR-110).

René has one read tool set since TC.35: `v2`, the six general tools (`sets/v2.py`). Two kinds of stored
names are read differently:

- **a choice of what to run** (the `ASSISTANT_TOOLS` setting, the chat API's `tools`, the workbench's
  launch and the browser's stored chat choices): `v1`, `classic` and `six` were sets one could pick; each now
  resolves to `v2`, silently (`ToolSetChoice`). An unknown name is still refused.
- **a record of what ran** (a run row's `stats.toolset`, a bench answer, an eval run's `meta.toolset`):
  history, never rewritten. `classic` reads as `v1`, `six` as `v2` (`stored_toolset`), so an old answer is
  still scored against the tools it had (`RecordedToolSet`, `checks/scoring.py`).

The module has no dependencies, so the settings can use it.
"""

from typing import Annotated, Literal

from pydantic import BeforeValidator

ToolSetName = Literal["v2"]  # the sets that exist, the ones a choice may name
TOOLSET_NAMES: tuple[ToolSetName, ...] = ("v2",)
RecordedToolSet = Literal["v1", "v2"]  # the sets a record may say ran
RECORDED_TOOLSETS: tuple[RecordedToolSet, ...] = ("v1", "v2")
# Older stored names, read as the ones they meant.
ALIASES: dict[str, RecordedToolSet] = {"classic": "v1", "six": "v2"}
# A set one could choose, and no longer can: chosen, it runs today's.
RETIRED: frozenset[str] = frozenset({"v1", "classic", "six"})


def chosen_toolset(value: object) -> object:
    """A chosen set's name: a retired one (`v1`, `classic`, `six`) resolves to `v2`; anything else unchanged,
    so a `ToolSetName` field still refuses it."""
    return "v2" if isinstance(value, str) and value in RETIRED else value


def stored_toolset(value: object) -> str | None:
    """A set's name as a record holds it (a run's stats, a set file): an older name read as the one it meant
    (`classic` → `v1`), an unknown text kept as written (it is shown, never reinterpreted), anything else
    None."""
    if not isinstance(value, str) or not value:
        return None
    return ALIASES.get(value, value)


# A field that chooses a set: `v2`, or a retired name resolved to it on validation.
ToolSetChoice = Annotated[ToolSetName, BeforeValidator(chosen_toolset)]
