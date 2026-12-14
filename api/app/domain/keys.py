"""Typed keys (René v2 P0, ADR-060): one name per object, the same for the PO, the model and the links.

| Type     | Key     | Id                                                              |
|----------|---------|-----------------------------------------------------------------|
| feedback | FB-382  | feedback.id                                                     |
| need     | BES-412 | feedback_need.id (« besoin », rev 2, ADR-118)                   |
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
`doc:456`, a module `module:<key>` (`assistant/refs.py`): they are not rows the PO numbers.

Pure: no I/O. The web's twin is `web/lib/keys.ts`, every type but `need`: a need has no panel nor chip of its
own, so the web writes its key where it needs one (`BES-<n>`, `lib/po-edits.ts`, `lib/cleanup.ts`).
"""

import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from typing import Literal, get_args

KeyType = Literal["feedback", "request", "theme", "story", "backlog", "account", "run", "need"]
KEY_TYPES: tuple[KeyType, ...] = get_args(KeyType)

PLANE_PROJECT = "CAD"  # the Plane project René reads (`Settings.plane_project`, created by `make seed`)
PREFIXES: dict[KeyType, str] = {
    "feedback": "FB",
    "request": "REQ",
    "theme": "TH",
    "story": "US",
    "account": "ACC",
    "run": "RUN",
    "need": "BES",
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


def linked_names(text: str, labels: Mapping[Key, str], project: str = PLANE_PROJECT) -> str:
    """« Talvenda(ACC-27) » → « [Talvenda](ACC-27) »: a key in brackets glued to its object's name, with no
    link brackets (half a chip on the screen), made the link it means (lane E3a, ADR-075). Code knows the
    name: `labels`, each key's label in the tools' data; the text before the brackets must end with it, in
    any case, at a word's start. Anything else is left as written (a key alone is still a chip)."""
    out = text
    for start, end, key in reversed(list(find_keys(text, project))):
        name = labels.get(key)
        if not name or start == 0 or text[start - 1] != "(" or text[end : end + 1] != ")":
            continue
        before = text[: start - 1]
        at = len(before) - len(name)
        if at < 0 or before[at:].lower() != name.lower() or (at > 0 and before[at - 1].isalnum()):
            continue
        out = f"{out[:at]}[{before[at:]}]({key}){out[end + 1 :]}"
    return out


def parse_key(text: str, project: str = PLANE_PROJECT) -> Key | None:
    """One whole key (« REQ-34 », « fb382 ») → the key; anything else → None."""
    match = _pattern(project).fullmatch(text.strip())
    return None if match is None else Key(_kinds(project)[match.group(1).upper()], int(match.group(2)))


ACCOUNT_ID = re.compile(r"ACC-(\d{1,9})")
FIRST_GENERATED_ACCOUNT = 57  # the first number a generated account gets (ADR-076): after the canon's ids


def account_number(account_id: str) -> int | None:
    """An account row's id (« ACC-05 ») → its number (5), the one its key renders; None for an id that is
    not an account key (a generated batch's `GACC-<TAG>-n` before it is loaded, ADR-076): never a number
    read off the end of another id, which made `GACC-98BA-1` and `ACC-01` the same key."""
    match = ACCOUNT_ID.fullmatch(account_id)
    return None if match is None else int(match.group(1))
