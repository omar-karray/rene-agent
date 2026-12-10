"""The template boundary (ADR-120): the bench core knows nothing of René, directly or through another module.

The core (`app/bench/`, minus `targets/`) is what another project copies; everything specific to the system
under test goes through the port (`app/bench/target.py`). The walk follows the import graph: it reads every
import of every core module (top-level or inside a function, `import x` or `from x import y`, `y` a
submodule or a name), then every import of each `app.*` module those reach, and so on. Every module it
reaches must be the core's, the app's generic infrastructure (`app.core`, `app.db`), or the plug, where the
walk stops: the plug is the one place the app says which target it benches. Anything else (René's packages,
the adapter, any other part of the app) fails, with the chain that reached it. The core's own tests run on a
fake target (`tests/bench/support/`), so they prove it works without René.
"""

import ast
from collections import deque
from collections.abc import Iterator
from pathlib import Path

from tests.support.paths import API

APP = API / "app"
CORE = APP / "bench"
PLUG = "app.bench.targets.plug"  # which target this app benches
# The host's own modules, where the walk stops: the plug, and the app's settings (they name the host's
# options, René's tool set among them; another project brings its own).
HOST = (PLUG, "app.core.settings")
ADAPTER = "app.bench.targets"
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


def is_core(module: str) -> bool:
    return _within(module, "app.bench") and not _within(module, ADAPTER)


def refused(module: str) -> bool:
    """A module the core may not reach: anything but the core, the generic infrastructure and the plug."""
    if module in ("app", "app.bench", ADAPTER, *HOST):  # the packages on the way, and the host's
        return False
    return not (is_core(module) or any(_within(module, p) for p in ALLOWED))


def core_modules() -> list[str]:
    return sorted(_module(p) for p in CORE.rglob("*.py") if "targets" not in p.relative_to(CORE).parts)


def walk(roots: list[str]) -> dict[str, list[str]]:
    """Every `app.*` module the roots reach, with the shortest chain that reaches it (root first). The host's
    modules are reached, not followed."""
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


def test_the_core_reaches_no_rene_module_directly_or_not() -> None:
    found = leaks(core_modules())
    assert not found, "the bench core reaches beyond its boundary:\n" + "\n".join(found)


def test_the_walk_sees_the_core_follows_the_graph_and_would_catch_a_leak() -> None:
    """Not a blind walk: it reads the core's modules, follows them into the infrastructure, and refuses what
    it should."""
    names = set(core_modules())
    assert {
        "app.bench.target",
        "app.bench.runner",
        "app.bench.sets.model",
        "app.bench.routes.sessions",
    } <= names
    reached = walk(core_modules())
    assert "app.core.llm" in reached and "app.db.models" in reached  # followed past the core
    assert PLUG in reached
    assert refused("app.assistant.refs") and refused("app.bench.targets.rene.checks")
    assert refused("app.domain.keys") and refused("app.runtime.graph_runs")
    assert not refused(PLUG) and not refused("app.core.llm") and not refused("app.bench.sets.files")
