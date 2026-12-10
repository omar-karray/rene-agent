"""The template boundary (ADR-120): the bench core knows nothing of René.

The core (`app/bench/`, minus `targets/`) is what another project copies; everything specific to the system
under test goes through the port (`app/bench/target.py`). This walk reads every import of every core module
(top-level or inside a function, `import x` or `from x import y`) and fails on any of René's modules, and on
any part of the adapter but its plug. The core's own tests run on a fake target (`tests/bench/support/`), so
they prove it works without René.

The question sets' file format (`app.questiongen.store`) is shared by the core and the generator: allowed.
"""

import ast
from collections.abc import Iterator
from pathlib import Path

from tests.support.paths import API

CORE = API / "app" / "bench"
RENE = ("app.assistant", "app.analysis", "app.stories", "app.prioritization", "app.changes")
GENERATOR = "app.questiongen"  # René's generator: only its set format is the core's
SHARED = ("app.questiongen.store",)
ADAPTER = "app.bench.targets"
PLUG = "app.bench.targets.plug"  # the one name the core reads of the adapter: which target this app benches


def _core_modules() -> Iterator[Path]:
    for path in sorted(CORE.rglob("*.py")):
        if "targets" not in path.relative_to(CORE).parts:
            yield path


def _imports(path: Path) -> Iterator[str]:
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None and node.level == 0:
            yield node.module


def _within(module: str, package: str) -> bool:
    return module == package or module.startswith(f"{package}.")


def _refused(module: str) -> bool:
    if any(_within(module, p) for p in RENE):
        return True
    if _within(module, GENERATOR):
        return module not in SHARED
    return _within(module, ADAPTER) and module != PLUG


def test_the_core_imports_no_rene_module() -> None:
    found = {
        f"{path.relative_to(API)}: {module}"
        for path in _core_modules()
        for module in _imports(path)
        if _refused(module)
    }
    assert not found, "the bench core reaches into René:\n" + "\n".join(sorted(found))


def test_the_walk_sees_the_core_and_would_catch_a_leak() -> None:
    """Not a blind walk: it reads the core's modules, and it refuses what it should."""
    names = {p.relative_to(CORE).as_posix() for p in _core_modules()}
    assert {"target.py", "runner.py", "store.py", "results.py", "routes/sessions.py"} <= names
    assert _refused("app.assistant.refs")
    assert _refused("app.bench.targets.rene.checks")
    assert _refused("app.questiongen.graph")
    assert not _refused(PLUG)
    assert not _refused("app.questiongen.store")
    assert not _refused("app.core.llm")
