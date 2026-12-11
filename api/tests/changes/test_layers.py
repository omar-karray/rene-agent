"""The change service's layer (rev 2 layer 4a): the guided analysis sits on top of it, never under it.

`app/changes/` reads the analysis's stores (a request recentred, a reading checked), but it never reaches the
guided analysis, directly or through another module: who is told of a card the PO decided
(`ChangesContext.after`) is registered where the app is assembled (`main.py`). The walk is the kit boundary's
(`tests/kit/test_boundary.py`): every import of every module, at the top or inside a function, followed.
"""

from collections import deque

from app.analysis.guided.routes import get_guided_follow
from app.changes.routes import get_changes_after
from app.main import LISTENERS
from tests.kit.test_boundary import APP, _file, _imports, _module, _within

CHANGES = APP / "changes"
ABOVE = "app.analysis.guided"


def reach(roots: list[str]) -> dict[str, list[str]]:
    """Every `app.*` module the roots reach, with the shortest chain that reaches it (root first)."""
    chains: dict[str, list[str]] = {root: [root] for root in roots}
    todo = deque(roots)
    while todo:
        module = todo.popleft()
        path = _file(module)
        if path is None or _within(module, ABOVE):
            continue  # reported, not followed
        for found in _imports(path):
            if found not in chains:
                chains[found] = [*chains[module], found]
                todo.append(found)
    return chains


def test_the_change_service_never_reaches_the_guided_analysis() -> None:
    roots = sorted(_module(p) for p in CHANGES.rglob("*.py"))
    leaks = {m: " → ".join(chain) for m, chain in reach(roots).items() if _within(m, ABOVE)}
    assert leaks == {}


def test_the_app_registers_the_guided_follow_up_where_it_is_assembled() -> None:
    assert get_changes_after() is None  # the change service alone tells no one
    assert LISTENERS[get_changes_after] is get_guided_follow and len(LISTENERS) == 1
