"""Typed keys (René v2 P0, ADR-060): one name per object, the same for the PO, the model and the links.

| Type     | Key     | Id                                                              |
|----------|---------|-----------------------------------------------------------------|
| feedback | FB-382  | feedback.id                                                     |
| request  | REQ-34  | customer_request.id                                             |
| theme    | TH-12   | theme.id                                                        |
| story    | US-5    | story.id                                                        |
| backlog  | CAD-17  | Plane's sequence id; the prefix is Plane's project identifier   |
| account  | ACC-05  | the account's number (two digits at least, as its row writes it) |
| run      | RUN-281 | run.id                                                          |

Why: a bare number named two objects. The chat printed a request as « #34 », the PO typed « #34 », and the
resolver read every « #N » as a feedback. A key carries its type, as Linear (ENG-123), Jira (PROJ-123) and
Plane (CAD-17) do; GitHub's « #123 » works there only because issues and pull requests share one counter.

Prefixes are the same in French and English. Written in upper case with a hyphen; read in any case, with a
hyphen, a space or nothing between (« fb382 », « REQ 34 »). Wiki and docs sections keep `wiki:123` and
`doc:456`, a module `module:<key>` (`graphs/assistant_refs.py`): they are not rows the PO numbers.

Pure: no I/O. The web's twin is `web/lib/keys.ts`; both read this table.
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Literal, get_args

KeyType = Literal["feedback", "request", "theme", "story", "backlog", "account", "run"]
KEY_TYPES: tuple[KeyType, ...] = get_args(KeyType)

PLANE_PROJECT = "CAD"  # the Plane project René reads (`Settings.plane_project`, created by `make seed`)
PREFIXES: dict[KeyType, str] = {
    "feedback": "FB",
    "request": "REQ",
    "theme": "TH",
    "story": "US",
    "account": "ACC",
    "run": "RUN",
}  # a backlog item's prefix is its Plane project's identifier
PADDING: dict[KeyType, int] = {"account": 2}  # ACC-05


@dataclass(frozen=True)
class Key:
    type: KeyType
    id: int

    def __str__(self) -> str:
        return format_key(self.type, self.id)


def prefix(kind: KeyType, project: str = PLANE_PROJECT) -> str:
    return project.upper() if kind == "backlog" else PREFIXES[kind]


def format_key(kind: KeyType, ident: int, project: str = PLANE_PROJECT) -> str:
    """`("request", 34)` → « REQ-34 »."""
    return f"{prefix(kind, project)}-{ident:0{PADDING.get(kind, 1)}d}"


def _pattern(project: str) -> re.Pattern[str]:
    by_prefix = "|".join(re.escape(prefix(k, project)) for k in KEY_TYPES)
    return re.compile(rf"\b({by_prefix})[-\s]?(\d{{1,9}})\b", re.IGNORECASE)


def _kinds(project: str) -> dict[str, KeyType]:
    return {prefix(k, project): k for k in KEY_TYPES}


def find_keys(text: str, project: str = PLANE_PROJECT) -> Iterator[tuple[int, int, Key]]:
    """Every key in a text, in order: its start, its end, the key."""
    kinds = _kinds(project)
    for m in _pattern(project).finditer(text):
        yield m.start(), m.end(), Key(kinds[m.group(1).upper()], int(m.group(2)))


def parse_key(text: str, project: str = PLANE_PROJECT) -> Key | None:
    """One whole key (« REQ-34 », « fb382 ») → the key; anything else → None."""
    match = _pattern(project).fullmatch(text.strip())
    return None if match is None else Key(_kinds(project)[match.group(1).upper()], int(match.group(2)))
