"""YAML reads for the whole app: libyaml's C loader when PyYAML has it, the pure-Python one otherwise.

`yaml.CSafeLoader` is `yaml.SafeLoader` written in C: the same safe subset (plain data only, never a Python
object), several times faster on the world, the scenario and the question sets, which the API and the tests
read often. A loader with a hook of its own (the set import's refusal of aliases, `bench.sets.importing`)
stays a subclass of `yaml.SafeLoader`: the C loader does not run Python hooks.
"""

from typing import Any

import yaml

# `CSafeLoader` exists only when PyYAML was built against libyaml; the wheels for our platforms ship it.
LOADER: Any = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


def safe_load(text: str) -> Any:
    """`yaml.safe_load(text)`, on the C loader when there is one."""
    return yaml.load(text, Loader=LOADER)
