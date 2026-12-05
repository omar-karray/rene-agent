"""René's one reference grammar (TU.4 lane A1, TOOLS_PLAN §3, ADR-054): how the PO, the model and an answer
name an object, and which objects a question names. Pure: no I/O, no model.

| Object       | The PO writes (found by `resolve`)        | `ref`, link          | Id                   |
|--------------|-------------------------------------------|----------------------|----------------------|
| feedback     | « retour 397 », « #397 »                  | `fb:397`             | feedback.id          |
| request      | « demande 34 »                            | `request:34`         | request.id           |
| theme        | « thème 12 »                              | `theme:12`           | theme.id             |
| story        | « story 5 »                               | `story:5`            | story.id             |
| backlog item | « CAD-17 », « BL-11 » (Plane external id) | `backlog:17`         | Plane sequence id    |
| account      | « ACC-05 », or its name (a unique match)  | `account:5`          | the number of ACC-nn |
| wiki section | (none)                                    | `wiki:123`           | knowledge_chunk.id   |
| docs section | (none)                                    | `doc:456`            | knowledge_chunk.id   |
| module       | its name or an alias in the canon         | `module:gantt` (arg) | canon key            |

- `parse_ref` reads what the model passes to `get_object`: `type:id` and nothing else (the scheme or the
  type's name, any case). Its error shows the grammar of the types it accepts: the model's one retry has
  the rule.
- `resolve(question, known)` finds the objects the PO named, in the order written, at most `MAX_PREFETCH`: a
  noun and its number (« demande 34 », « thème n° 12 »), « #397 », « CAD-17 », a key or a name code knows
  (`Known`). Never a bare number: « 34 comptes », « version 4.12 », « les 30 derniers jours » name nothing.
  Accents and case are folded (« thème », « THEME », « theme »). The screen's selection joins when the PO
  points at it (« ce rang », « cette demande », « celle-ci »).
- `KINDS`: per type, its scheme and its French name: the answer's link pattern (`LINK`) and the check's
  messages read them, so a new type is one line here.

Which types can be fetched is `assistant_objects.FETCHERS`'s concern; this module names every planned type.
"""

import re
import unicodedata
from collections.abc import Collection, Iterator, Mapping
from dataclasses import dataclass, field
from typing import Literal, get_args

RefType = Literal["feedback", "request", "theme", "story", "backlog", "account", "wiki", "doc"]
REF_TYPES: tuple[RefType, ...] = get_args(RefType)  # every type an answer may cite, by an int id
RecordType = Literal["feedback", "request", "theme", "story"]  # René's own rows: what a screen can select
RECORD_TYPES: tuple[RecordType, ...] = get_args(RecordType)
ObjectType = Literal[RefType, "module"]  # what `get_object` may be asked for (a module is an argument only)
OBJECT_TYPES: tuple[ObjectType, ...] = get_args(ObjectType)
Refs = dict[RefType, list[int]]

MAX_PREFETCH = 3  # objects code fetches before the model, per message (TOOLS_PLAN §3)


@dataclass(frozen=True)
class Kind:
    scheme: str  # the link's and the argument's prefix
    label: str  # its French name, for the check's messages
    article: str  # « un » or « une »
    example: int | str  # shown in the grammar


KINDS: dict[ObjectType, Kind] = {
    "feedback": Kind("fb", "retour", "un", 397),
    "request": Kind("request", "demande", "une", 34),
    "theme": Kind("theme", "thème", "un", 12),
    "story": Kind("story", "story", "une", 5),
    "backlog": Kind("backlog", "élément du backlog", "un", 17),
    "account": Kind("account", "compte", "un", 5),
    "wiki": Kind("wiki", "section du wiki", "une", 123),
    "doc": Kind("doc", "section de la documentation", "une", 456),
    "module": Kind("module", "module", "un", "gantt"),
}
SCHEMES: dict[str, ObjectType] = {k.scheme: t for t, k in KINDS.items()} | {t: t for t in KINDS}
LINK_TYPE: dict[str, RefType] = {KINDS[t].scheme: t for t in REF_TYPES}  # « fb » → feedback
# `[label](fb:12)`: an answer's only way to write an id, each one checked against what the tools showed.
LINK = re.compile(r"\[([^\]\n]*)\]\((" + "|".join(LINK_TYPE) + r"):(\d+)\)")


@dataclass(frozen=True)
class ObjectRef:
    type: ObjectType
    id: int | str  # an int for every citable type; a module's canon key

    def __str__(self) -> str:
        return f"{KINDS[self.type].scheme}:{self.id}"


class RefError(ValueError):
    """A reference outside the grammar; the message, in French, shows the grammar."""


def grammar(types: Collection[ObjectType]) -> str:
    return ", ".join(
        f"{KINDS[t].scheme}:{KINDS[t].example} ({KINDS[t].label})" for t in OBJECT_TYPES if t in types
    )


_ARG = re.compile(r"([a-z]+)\s*:\s*(\d{1,9}|[a-z][a-z0-9_-]{0,40})")


def parse_ref(text: str, types: Collection[ObjectType] = OBJECT_TYPES) -> ObjectRef:
    """`fb:397` → feedback 397. Strict: `type:id` only, the type among `types` (its scheme or its name, any
    case), an id of digits (a module: its key). Anything else raises `RefError` with the grammar."""
    match = _ARG.fullmatch(text.strip().lower())
    kind = SCHEMES.get(match.group(1)) if match else None
    raw = match.group(2) if match else ""
    # Every type but a module has a number for id; a module, its key.
    if match is None or kind is None or kind not in types or (kind == "module") == raw.isdigit():
        raise RefError(
            f"référence invalide {text.strip()[:60]!r} : écris type:id, par exemple {grammar(types)}"
        )
    return ObjectRef(kind, raw if kind == "module" else int(raw))


def work_item_number(ref: str | None) -> int | None:
    """« CAD-17 » → 17, the sequence id a `backlog:` link carries; None for anything else."""
    match = re.fullmatch(r"[A-Za-z][A-Za-z0-9]*-(\d{1,9})", ref or "")
    return int(match.group(1)) if match else None


# ── What the PO typed ───────────────────────────────────────────────────────────────────────────────


def fold(text: str) -> str:
    """Lower case, accents dropped: « Thème » and « theme » are one word."""
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)).lower()


@dataclass(frozen=True)
class Known:
    """What code knows beyond the grammar: keys and names read from the data, not guessed."""

    project: str = "CAD"  # Plane's project identifier: « CAD-17 »
    external: Mapping[int, int] = field(default_factory=dict)  # « BL-11 » (external id) → sequence id
    accounts: Mapping[str, int] = field(default_factory=dict)  # an account's name → its number (ACC-05: 5)
    modules: Mapping[str, str] = field(default_factory=dict)  # a module's name or alias → its canon key


NOTHING_KNOWN = Known()

# A noun of the grammar, then its number, with « n° », « numéro » or « # » between (folded text).
_NUMBER = r"\s*(?:n[°o]\.?\s*|numero\s*|#\s*)?(\d{1,9})\b"
_NOUNS: tuple[tuple[RecordType, str], ...] = (
    ("feedback", r"\b(?:retours?|feedbacks?)"),
    ("request", r"\b(?:demandes?|requests?)"),
    ("theme", r"\bthemes?"),
    ("story", r"\b(?:user\s+)?stor(?:y|ies)"),
)
_PATTERNS: tuple[tuple[RecordType, re.Pattern[str]], ...] = tuple(
    (t, re.compile(noun + _NUMBER)) for t, noun in _NOUNS
)
_HASH = re.compile(r"(?<![\w#&])#(\d{1,9})\b")  # « #397 », a feedback (not an HTML entity, not « ##1 »)
_EXTERNAL = re.compile(r"\bbl-?(\d{1,9})\b")
_ACCOUNT = re.compile(r"\bacc-?(\d{1,9})\b")
# The PO points at what the screen shows: « ce rang », « cette demande », « celle-ci », « la sélection ».
_POINTING = re.compile(
    r"\b(?:ce|cet|cette)\s+(?:rang|score|classement|retour|demande|theme|story|bug|element|sujet|item|"
    r"priorite|resultat)s?\b|\b(?:celle|celui)[-\s]ci\b|\bselection(?:nee?s?)?\b"
)

Found = tuple[int, int, ObjectRef]  # start, end, the object


def _words(name: str) -> re.Pattern[str]:
    return re.compile(r"(?<!\w)" + re.escape(fold(name).strip()) + r"(?!\w)")


def _named(text: str, kind: ObjectType, names: Mapping[str, int] | Mapping[str, str]) -> list[Found]:
    """The names of `kind` the text holds, when they all lead to one object: two accounts named in one
    question are ambiguous, and code does not choose."""
    found = [
        (m.start(), m.end(), ObjectRef(kind, ident))
        for name, ident in names.items()
        if fold(name).strip()
        for m in [_words(name).search(text)]
        if m is not None
    ]
    return found if len({f[2] for f in found}) == 1 else []


def _found(text: str, known: Known) -> Iterator[Found]:
    for kind, pattern in _PATTERNS:
        yield from ((m.start(), m.end(), ObjectRef(kind, int(m.group(1)))) for m in pattern.finditer(text))
    yield from ((m.start(), m.end(), ObjectRef("feedback", int(m.group(1)))) for m in _HASH.finditer(text))
    project = re.compile(r"\b" + re.escape(fold(known.project)) + r"[-\s]?(\d{1,9})\b")
    yield from ((m.start(), m.end(), ObjectRef("backlog", int(m.group(1)))) for m in project.finditer(text))
    for m in _EXTERNAL.finditer(text):
        if (sequence := known.external.get(int(m.group(1)))) is not None:
            yield m.start(), m.end(), ObjectRef("backlog", sequence)
    yield from ((m.start(), m.end(), ObjectRef("account", int(m.group(1)))) for m in _ACCOUNT.finditer(text))
    yield from _named(text, "account", known.accounts)
    yield from _named(text, "module", known.modules)


def points_at_screen(question: str) -> bool:
    return _POINTING.search(fold(question)) is not None


def resolve(
    question: str,
    known: Known = NOTHING_KNOWN,
    *,
    types: Collection[ObjectType] = OBJECT_TYPES,
    selection: ObjectRef | None = None,
    limit: int = MAX_PREFETCH,
) -> list[ObjectRef]:
    """The objects of `types` the PO named, in the order written, each once, at most `limit`; then the
    screen's selection when the question points at it. Overlapping matches keep the first and longest
    (« retour #397 » is one feedback, not two)."""
    text = fold(question)
    out: list[ObjectRef] = []
    taken_to = -1
    for start, end, ref in sorted(_found(text, known), key=lambda f: (f[0], -f[1])):
        if start < taken_to:
            continue
        taken_to = end
        if ref.type in types and ref not in out:
            out.append(ref)
    if (
        selection is not None
        and selection.type in types
        and selection not in out
        and points_at_screen(question)
    ):
        out.append(selection)
    return out[:limit]
