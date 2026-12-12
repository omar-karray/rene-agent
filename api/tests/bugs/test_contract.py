"""The bug lane's stores keep their Protocols, as `tests/stories/test_packages_contract.py` checks the
stories': the in-memory fakes of `tests/bugs/support.py` and the real ones have the same methods, parameters
and async-ness; every module of `app/bugs/` imports and says what it is."""

import importlib
import pkgutil

import app.bugs
from app.assistant.tools.writes.bug_sheet import BugSheets, ChatBugSheets
from app.bugs.facts_store import FactsReader, SqlBugFacts
from app.bugs.store import SheetStore, SqlSheetStore
from tests.bugs.support import FakeBugSheets, MemoryFacts, MemorySheetStore
from tests.stories.test_packages_contract import members, same_call

PROTOCOLS = [
    (SheetStore, MemorySheetStore, SqlSheetStore),
    (FactsReader, MemoryFacts, SqlBugFacts),
    (BugSheets, FakeBugSheets, ChatBugSheets),
]


def test_fakes_and_real_stores_keep_their_protocols_methods() -> None:
    broken = [
        f"{protocol.__name__}: {implementation.__name__}.{name}"
        for protocol, fake, real in PROTOCOLS
        for name in members(protocol)
        for implementation in (fake, real)
        if not same_call(getattr(protocol, name), getattr(implementation, name, None))
    ]
    assert broken == []


def test_every_module_imports_and_says_what_it_is() -> None:
    names = [m.name for m in pkgutil.walk_packages(app.bugs.__path__, "app.bugs.")]
    silent = [name for name in names if not (importlib.import_module(name).__doc__ or "").strip()]
    assert len(names) >= 14 and silent == []
