"""A session's name (ADR-120): the model it runs on plus four hex digits, unique, renamable. Pure.

The name is what the PO reads in every list and comparison, so it says the one thing a session is: its model
(`gemma-4-26b-a4b-3f9a`). What the session tests beyond that (a tool set, a prompt) the PO writes in the name
or the description (`gemma4-testing-toolv1`): the bench never guesses it. A name is a label, never an address:
the URLs use the session's id, so a rename breaks no link.

- **The slug** of a model id is its last path segment (`google/gemma-4-26b-a4b` → `gemma-4-26b-a4b`), in
  lowercase; every run of characters outside `a-z 0-9 .` becomes one `-`, and it is cut to `SLUG_CHARS`.
- **A new name** is the slug, `-` and four random hex digits, drawn again while the name is taken.
- **A rename** is normalised the same way (so spaces become `-`), and refused when it is empty or longer
  than `NAME_CHARS`; whether it is taken is the store's to say (the column is unique).
- **Repeated passes** of one launch are `name`, `name-2`, `name-3`…
"""

import random
import re
from collections.abc import Callable

NAME_CHARS = 60  # `bench_session.name`
SLUG_CHARS = 50  # leaves room for « -3f9a » and a pass number
HEX_DIGITS = 4
FALLBACK = "model"  # the slug of an id with nothing usable in it
_OTHER = re.compile(r"[^a-z0-9.]+")


class NameRefused(ValueError):
    """A name the bench cannot take, said plainly (422)."""


def _normal(text: str) -> str:
    """Lowercase, every run of other characters one `-`, no `-` or `.` at either end."""
    return _OTHER.sub("-", text.lower()).strip("-.")


def slug(model: str) -> str:
    """The model's part of a name: `google/gemma-4-26b-a4b` → `gemma-4-26b-a4b`."""
    cut = _normal(model.rsplit("/", 1)[-1])[:SLUG_CHARS].strip("-.")
    return cut or FALLBACK


def new_name(model: str, taken: Callable[[str], bool], rng: random.Random | None = None) -> str:
    """The model's slug and four random hex digits, drawn again while `taken` says the name is used."""
    draw = rng or random.Random()
    base = slug(model)
    while True:
        name = f"{base}-{draw.getrandbits(4 * HEX_DIGITS):0{HEX_DIGITS}x}"
        if not taken(name):
            return name


def normalised(name: str) -> str:
    """A name the PO typed, in the bench's form; `NameRefused` when nothing is left or it is too long."""
    found = _normal(name)
    if not found:
        raise NameRefused("a name needs at least one letter or digit")
    if len(found) > NAME_CHARS:
        raise NameRefused(f"a name holds at most {NAME_CHARS} characters, this one {len(found)}")
    return found


def passes(base: str, repeat: int) -> list[str]:
    """The names of a launch's passes: `base`, then `base-2`, `base-3`…; `NameRefused` when the last one would
    be too long."""
    names = [base, *(f"{base}-{n}" for n in range(2, repeat + 1))]
    if len(names[-1]) > NAME_CHARS:
        raise NameRefused(f"{names[-1]!r} is longer than {NAME_CHARS} characters: shorten the name")
    return names
