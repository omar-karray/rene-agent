"""The one place the bench core learns which system it tests (ADR-120): this app plugs René in.

The core's routes depend on `get_target` and nothing else of a target; the core's tests override it with a
scripted fake. Another project copies the core and plugs its own target here.
"""

from typing import Annotated

from fastapi import Depends

from app.bench.target import BenchTarget
from app.bench.targets.rene.target import ReneTarget
from app.bench.targets.rene.wiring import get_rene_target


def get_target(rene: Annotated[ReneTarget, Depends(get_rene_target)]) -> BenchTarget:
    return rene
