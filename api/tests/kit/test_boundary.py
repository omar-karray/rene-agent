"""The template boundary (ADR-121, the bench's pattern of ADR-120): the kit knows nothing of René, directly or
through another module.

The kit (`app/kit/`) is what another project copies. The walk follows the import graph: it reads every import
of every kit module (top-level or inside a function, `import x` or `from x import y`, `y` a submodule or a
name), then every import of each `app.*` module those reach, and so on. Every module it reaches must be the
kit's or the app's generic infrastructure (`app.core`, `app.db`); the app's settings are the host's own (they
name the host's options; another project brings its own), so the walk stops there. Anything else (René's
graphs, his console, his activity feed) fails, with the chain that reached it.
"""

import ast
from collections import deque
from collections.abc import Iterator
from pathlib import Path

from tests.support.paths import API

APP = API / "app"
KIT = APP / "kit"
HOST = ("app.core.settings",)  # the host's own module, where the walk stops
ALLOWED = ("app.core", "app.db")  # generic infrastructure another project has its own of


def _within(module: str, package: str) -> bool:
    return module == package or module.startswith(f"{package}.")


def _file(module: str) -> Path | None:
    """The source of an `app.*` module (a file, or a package's `__init__.py`); None: not a module."""
    base = API.joinpath(*module.split("."))
    for path in (base.with_suffix(".py"), base / "__init__.py"):
        if path.is_file():
            return path
    return None


def _module(path: Path) -> str:
    parts = path.relative_to(API).with_suffix("").parts
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def _imports(path: Path) -> Iterator[str]:
    """The `app.*` modules a file imports: `from app.x import y` is `app.x.y` when `y` is a submodule."""
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module is not None and node.level == 0:
            names = [node.module]
            names += [f"{node.module}.{a.name}" for a in node.names if _file(f"{node.module}.{a.name}")]
        else:
            continue
        yield from (name for name in names if _within(name, "app"))


def refused(module: str) -> bool:
    """A module the kit may not reach: anything but the kit and the generic infrastructure."""
    if module in ("app", *HOST):
        return False
    return not any(_within(module, p) for p in ("app.kit", *ALLOWED))


def kit_modules() -> list[str]:
    return sorted(_module(p) for p in KIT.rglob("*.py"))


def walk(roots: list[str]) -> dict[str, list[str]]:
    """Every `app.*` module the roots reach, with the shortest chain that reaches it (root first)."""
    chains: dict[str, list[str]] = {root: [root] for root in roots}
    todo = deque(roots)
    while todo:
        module = todo.popleft()
        path = _file(module)
        if path is None or module in HOST or refused(module):
            continue  # a refused module is reported, not followed: one link per leak is enough
        for found in _imports(path):
            if found not in chains:
                chains[found] = [*chains[module], found]
                todo.append(found)
    return chains


def leaks(roots: list[str]) -> list[str]:
    return sorted(" → ".join(chain) for module, chain in walk(roots).items() if refused(module))


def test_the_kit_reaches_no_rene_module_directly_or_not() -> None:
    found = leaks(kit_modules())
    assert not found, "the kit reaches beyond its boundary:\n" + "\n".join(found)


def test_the_walk_sees_the_kit_follows_the_graph_and_would_catch_a_leak() -> None:
    """Not a blind walk: it reads the kit's modules, follows them into the infrastructure, and refuses what
    it should."""
    names = set(kit_modules())
    assert {"app.kit", "app.kit.llm.secrets", "app.kit.llm.catalog", "app.kit.console.routes"} <= names
    reached = walk(kit_modules())
    assert "app.core.llm" in reached and "app.db.models" in reached  # followed past the kit
    assert refused("app.console.models") and refused("app.activity.log") and refused("app.assistant.graph")
    assert not refused("app.core.llm.router") and not refused("app.kit.llm.probe")
