"""The stack's self-checks, one shape for all four (TC.9): `make llm-check`, `storage-check`,
`connectors-check` and `db-check` print these lines from inside copilot-api; the developer console runs the
same functions through `POST /console/checks/{name}` and shows the same lines as a pass/fail list.

A line is one thing checked. `required=False` marks a line shown for information whose failure does not fail
the check: a provider or a storage backend that is not the active one. A detail never holds a secret (the
checked functions report types, statuses, counts and locations, never keys or DSN passwords).
"""

import time
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class CheckLine:
    name: str
    ok: bool
    detail: str
    seconds: float | None = None
    required: bool = True


def passed(lines: Iterable[CheckLine]) -> bool:
    return all(line.ok for line in lines if line.required)


async def timed(name: str, check: Callable[[], Awaitable[str]], *, required: bool = True) -> CheckLine:
    """Runs one check that returns its detail or raises; any failure becomes a failed line, so the next
    check still runs."""
    started = time.perf_counter()
    try:
        detail = await check()
    except Exception as e:
        return CheckLine(name, False, f"{type(e).__name__}: {e}"[:500], _since(started), required)
    return CheckLine(name, True, detail, _since(started), required)


def _since(started: float) -> float:
    return round(time.perf_counter() - started, 2)


def render(lines: Iterable[CheckLine]) -> int:
    """Prints the lines as the make targets show them; the exit code is 0 when every required line passed."""
    lines = list(lines)
    for line in lines:
        mark = "ok  " if line.ok else "FAIL" if line.required else "warn"
        took = f" ({line.seconds:.2f} s)" if line.seconds is not None else ""
        print(f"{mark} {line.name}{took}: {line.detail}")
    return 0 if passed(lines) else 1
