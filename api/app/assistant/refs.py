"""Defines René's reference grammar (ADR-054, ADR-060): how the PO, the model and an answer name an object.

It also finds which objects a question names. Pure: no I/O, no model.

| Object       | The PO writes (found by `resolve`)        | `ref`, link target   | Id                   |
|--------------|-------------------------------------------|----------------------|----------------------|
| feedback     | « FB-397 », « retour 397 »                | `FB-397`             | feedback.id          |
| request      | « REQ-34 », « demande 34 »                | `REQ-34`             | request.id           |
| theme        | « TH-12 », « thème 12 »                   | `TH-12`              | theme.id             |
| story        | « US-5 », « story 5 »                     | `US-5`               | story.id             |
| backlog item | « CAD-17 », « BL-11 » (Plane external id) | `CAD-17`             | Plane sequence id    |
| account      | « ACC-05 », or its name (a unique match)  | `ACC-05`             | the number of ACC-nn |
| wiki section | (none)                                    | `wiki:123`           | knowledge_chunk.id   |
| docs section | (none)                                    | `doc:456`            | knowledge_chunk.id   |
| module       | its name or an alias in the canon         | `module:gantt` (arg) | canon key            |
| run          | (cited, never read)                       | `RUN-746`            | run.id               |

The keys are `app/domain/keys.py`'s: one grammar for the chips the PO reads, what the PO types, the tools'
rows, `get_object`'s argument and an answer's links. The forms of ADR-054 (`fb:397`, `request:34`,
`theme:12`, `story:5`, `backlog:17`, `account:5`) are read as aliases, so a thread's earlier answers keep
their links.

- `parse_ref` reads what the model passes to `get_object`: a key, a section or a module (`wiki:123`,
  `module:gantt`), or an alias form; nothing else. Its error shows the form of the keys of the types it
  accepts, a placeholder for the number (« REQ-<n> »), never a realistic key: a model copies a realistic
  example (« REQ-34 », `doc:456`) into its answers and calls (ADR-072).
- A run (`RUN-746`) is cited, never read: the activity lines and `get_activity` name runs by key, and an
  answer may cite them (ADR-072). `READ_TYPES`, what a tool argument and the PO's words may name, leaves
  it out.
- `resolve(question, known)` finds what the PO named, in the order written, at most `MAX_PREFETCH`: a key, a
  noun and its number (« demande 34 », « thème n° 12 »), « BL-11 », or a name code knows (`Known`). A number
  the PO points at without a type (« #382 », « le 382 ») is a `BareNumber`: code looks it up in every type and
  `pick`s, or asks with `ask_which` (ADR-060); the model never guesses. A count names nothing: « 34
  comptes », « version 4.12 », « les 30 derniers jours », « le 12 décembre ». Accents and case are folded.
  The screen's selection joins when the PO points at it (« ce rang », « cette demande », « celle-ci »).
- `KINDS`: per type, its alias scheme and its French name: the check's messages read them, so a new type is
  one line here.

Which types can be fetched is `tools/readers/objects.py`'s concern (`FETCHERS`); this module names every type.
"""

import re
import unicodedata
from collections.abc import Collection, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Literal, get_args

from app.domain.keys import KEY_TYPES, PLANE_PROJECT, find_keys, format_key, parse_key, prefix

RefType = Literal["feedback", "request", "theme", "story", "backlog", "account", "wiki", "doc", "run"]
REF_TYPES: tuple[RefType, ...] = get_args(RefType)  # every type an answer may cite, by an int id
RecordType = Literal["feedback", "request", "theme", "story"]  # René's own rows: what a screen can select
RECORD_TYPES: tuple[RecordType, ...] = get_args(RecordType)
SectionType = Literal["wiki", "doc"]  # a knowledge section: citable only once a tool rendered it this turn
SECTION_TYPES: tuple[SectionType, ...] = get_args(SectionType)
ObjectType = Literal[RefType, "module"]  # every type the grammar names (a module is an argument only)
OBJECT_TYPES: tuple[ObjectType, ...] = get_args(ObjectType)
# What a tool argument and the PO's words may name: a run is cited (its key in an activity line), never read.
READ_TYPES: tuple[ObjectType, ...] = tuple(t for t in OBJECT_TYPES if t != "run")
KEYED: tuple[RefType, ...] = tuple(t for t in REF_TYPES if t in KEY_TYPES)  # named by a typed key
Refs = dict[RefType, list[int]]

MAX_PREFETCH = 3  # objects code fetches before the model, per message


@dataclass(frozen=True)
class Kind:
    """A type's words: its alias scheme and its French name, with its article."""

    scheme: str  # the alias link and argument prefix (ADR-054); a section's and a module's own form
    label: str  # its French name, for the check's messages
    article: str  # « un » or « une »


KINDS: dict[ObjectType, Kind] = {
    "feedback": Kind("fb", "retour", "un"),
    "request": Kind("request", "demande", "une"),
    "theme": Kind("theme", "thème", "un"),
    "story": Kind("story", "story", "une"),
    "backlog": Kind("backlog", "élément du backlog", "un"),
    "account": Kind("account", "compte", "un"),
    "wiki": Kind("wiki", "section du wiki", "une"),
    "doc": Kind("doc", "section de la documentation", "une"),
    "run": Kind("run", "traitement", "un"),
    "module": Kind("module", "module", "un"),
}
SCHEMES: dict[str, ObjectType] = {k.scheme: t for t, k in KINDS.items()} | {t: t for t in KINDS}
TYPE_LABEL: dict[str, str] = {t: KINDS[t].label for t in REF_TYPES}  # « retour », « demande »…
ARTICLE: dict[str, str] = {t: KINDS[t].article for t in REF_TYPES}


@dataclass(frozen=True)
class ObjectRef:
    """One object of the grammar: its type and its id."""

    type: ObjectType
    id: int | str  # an int for every citable type; a module's canon key

    def __str__(self) -> str:
        """Its key (« REQ-34 »), or a section's and a module's form (« wiki:123 », « module:gantt »)."""
        if self.type in KEYED and isinstance(self.id, int):
            return format_key(self.type, self.id)  # type: ignore[arg-type]  # KEYED ⊂ KeyType
        return f"{KINDS[self.type].scheme}:{self.id}"


class RefError(ValueError):
    """A reference outside the grammar; the message, in French, shows the grammar."""


NUMBER = "<n>"  # the grammar's placeholder for a number: never a realistic key a model could copy (ADR-072)
NUMBER_SAID = f"{NUMBER} : le numéro qu'un outil a rendu"


def form(kind: ObjectType) -> str:
    """A type's key with a placeholder for its number: « REQ-<n> », « wiki:<n> », « module:<clé> »."""
    if kind == "module":
        return "module:<clé>"
    if kind in KEYED:
        return f"{prefix(kind)}-{NUMBER}"  # type: ignore[arg-type]  # KEYED ⊂ KeyType
    return f"{KINDS[kind].scheme}:{NUMBER}"


def grammar(types: Collection[ObjectType]) -> str:
    """The forms of the types' keys, each with its French name: « FB-<n> (retour), REQ-<n> (demande) »."""
    return ", ".join(f"{form(t)} ({KINDS[t].label})" for t in OBJECT_TYPES if t in types)


_ARG = re.compile(r"([a-z]+)\s*:\s*(\d{1,9}|[a-z][a-z0-9_-]{0,40})")


def parse_ref(text: str, types: Collection[ObjectType] = READ_TYPES) -> ObjectRef:
    """`REQ-34` → request 34. A key; or `type:id` (a section, a module, an alias form: the scheme or the
    type's name, any case), with digits for id (a module: its key). The type must be among `types` (by
    default what a tool reads: a run is only cited). Anything else raises `RefError` with the grammar."""
    kind: ObjectType | None = None
    raw = ""
    if (key := parse_key(text)) is not None:
        kind, raw = (key.type, str(key.id)) if key.type in KEYED else (None, "")
    elif (match := _ARG.fullmatch(text.strip().lower())) is not None:
        kind, raw = SCHEMES.get(match.group(1)), match.group(2)
    # Every type but a module has a number for id; a module, its key.
    if kind is None or kind not in types or (kind == "module") == raw.isdigit():
        raise RefError(
            f"référence invalide {text.strip()[:60]!r} : écris la clé qu'un outil a rendue, de la forme "
            f"{grammar(types)} ({NUMBER_SAID})"
        )
    return ObjectRef(kind, raw if kind == "module" else int(raw))


# `[label](REQ-34)`: an answer's only way to write an id, each one checked against what the tools showed. The
# alias targets (`fb:12`, `request:34`) are read too: a thread's earlier answers hold them.
_TARGET = (
    rf"(?:{'|'.join(prefix(t) for t in KEYED)})-\d{{1,9}}"  # type: ignore[arg-type]
    rf"|(?:{'|'.join(KINDS[t].scheme for t in REF_TYPES)}):\d{{1,9}}"
)
LINK = re.compile(rf"\[([^\]\n]*)\]\(({_TARGET})\)", re.IGNORECASE)


def links(text: str) -> list[tuple[str, ObjectRef]]:
    """Each link of an answer to an object: its label and the object, in order."""
    return [(label, parse_ref(target, REF_TYPES)) for label, target in LINK.findall(text)]


def work_item_number(ref: str | None) -> int | None:
    """« CAD-17 » → 17, the sequence id a backlog key carries; None for anything else."""
    match = re.fullmatch(r"[A-Za-z][A-Za-z0-9]*-(\d{1,9})", ref or "")
    return int(match.group(1)) if match else None


# ── What the PO typed ───────────────────────────────────────────────────────────────────────────────


def fold(text: str) -> str:
    """Lower case, accents dropped: « Thème » and « theme » are one word."""
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)).lower()


_NAME_WORD = re.compile(r"\w+")


def name_words(text: str) -> list[str]:
    """The words of a name, folded: « Éditions Pivoine » → editions, pivoine."""
    return _NAME_WORD.findall(fold(text))


def fits_name(asked: Sequence[str], name: str) -> bool:
    """A name a tool argument may mean (`asked`: its `name_words`): every word asked starts a word of the name
    (« hexalis », « atelier » for « Les Ateliers Kaori »), or the whole name is in what was asked (« le Groupe
    Hexalis »). Several names may fit: the caller refuses the ambiguity, code never picks."""
    words = name_words(name)
    if all(any(w.startswith(a) for w in words) for a in asked):
        return True
    return f" {' '.join(words)} " in f" {' '.join(asked)} "


@dataclass(frozen=True)
class Known:
    """What code knows beyond the grammar: keys and names read from the data, not guessed."""

    project: str = PLANE_PROJECT  # Plane's project identifier: « CAD-17 »
    external: Mapping[int, int] = field(default_factory=dict)  # « BL-11 » (external id) → sequence id
    accounts: Mapping[str, int] = field(default_factory=dict)  # an account's name → its number (ACC-05: 5)
    modules: Mapping[str, str] = field(default_factory=dict)  # a module's name or alias → its canon key


NOTHING_KNOWN = Known()


@dataclass(frozen=True)
class BareNumber:
    """A number the PO points at without a type (« #382 », « le 382 »): code resolves it (`pick`)."""

    number: int


Named = ObjectRef | BareNumber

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
_ALIAS_SCHEMES = [s for s, t in SCHEMES.items() if t != "module"]
_ALIAS_FORM = re.compile(r"\b(" + "|".join(_ALIAS_SCHEMES) + r")\s*:\s*(\d{1,9})\b")  # « fb:397 » (ADR-054)
# A number pointed at, with no type: « #382 » (not an HTML entity, not « ##1 »), or « le 382 », « la n° 34 »
# closing a clause (« le 382 ? », « le 382 et le 34 »): never « le 12 décembre », « la 4.12 », « le 3 mai ».
_BARE = re.compile(
    r"(?<![\w#&])#\s?(\d{1,9})\b"
    r"|\b(?:le|la)\s+(?:n[°o]\.?\s*|numero\s*)?(\d{1,9})(?![.,]?\d)(?=\s*(?:$|[?!.,;:)]|(?:et|ou)\b))"
)
_EXTERNAL = re.compile(r"\bbl-?(\d{1,9})\b")
# The PO points at what the screen shows: « ce rang », « cette demande », « celle-ci », « la sélection ».
_POINTING = re.compile(
    r"\b(?:ce|cet|cette)\s+(?:rang|score|classement|retour|demande|theme|story|bug|element|sujet|item|"
    r"priorite|resultat)s?\b|\b(?:celle|celui)[-\s]ci\b|\bselection(?:nee?s?)?\b"
)

Found = tuple[int, int, Named]  # start, end, what was named


def _words(name: str) -> re.Pattern[str]:
    """A name as a whole-word pattern over folded text."""
    return re.compile(r"(?<!\w)" + re.escape(fold(name).strip()) + r"(?!\w)")


def _named(text: str, kind: ObjectType, names: Mapping[str, int] | Mapping[str, str]) -> list[Found]:
    """The names of `kind` the text holds, when they all lead to one object: two accounts named in one
    question are ambiguous, and code does not choose."""
    found: list[Found] = [
        (m.start(), m.end(), ObjectRef(kind, ident))
        for name, ident in names.items()
        if fold(name).strip()
        for m in [_words(name).search(text)]
        if m is not None
    ]
    return found if len({f[2] for f in found}) == 1 else []


def _found(text: str, known: Known) -> Iterator[Found]:
    """Every match in the folded text, of every form, overlaps included: `resolve` keeps the first and
    longest."""
    for start, end, key in find_keys(text, known.project):
        if key.type in KEYED:  # a run's too: `resolve`'s types leave it out, but its number is no bare number
            yield start, end, ObjectRef(key.type, key.id)
    for kind, pattern in _PATTERNS:
        yield from ((m.start(), m.end(), ObjectRef(kind, int(m.group(1)))) for m in pattern.finditer(text))
    for m in _ALIAS_FORM.finditer(text):
        yield m.start(), m.end(), ObjectRef(SCHEMES[m.group(1)], int(m.group(2)))
    yield from ((m.start(), m.end(), BareNumber(int(m.group(1) or m.group(2)))) for m in _BARE.finditer(text))
    for m in _EXTERNAL.finditer(text):
        if (sequence := known.external.get(int(m.group(1)))) is not None:
            yield m.start(), m.end(), ObjectRef("backlog", sequence)
    yield from _named(text, "account", known.accounts)
    yield from _named(text, "module", known.modules)


def seed_keys_written(question: str, known: Known) -> list[tuple[str, ObjectRef]]:
    """The seed keys the question writes (« BL-11 ») that the backlog knows, each with the item it is the old
    name of, in order, each once: code tells the model « BL-11 est l'ancien nom de CAD-17 »."""
    found: list[tuple[str, ObjectRef]] = []
    for m in _EXTERNAL.finditer(fold(question)):
        if (sequence := known.external.get(int(m.group(1)))) is not None:
            pair = (f"BL-{m.group(1)}", ObjectRef("backlog", sequence))
            if pair not in found:
                found.append(pair)
    return found


def writes_external(question: str) -> bool:
    """The question writes a seed key (« BL-11 »): only then does code need `Known.external`."""
    return _EXTERNAL.search(fold(question)) is not None


def points_at_screen(question: str) -> bool:
    """The question points at what the screen shows (« ce rang », « cette demande », « celle-ci »)."""
    return _POINTING.search(fold(question)) is not None


def resolve(
    question: str,
    known: Known = NOTHING_KNOWN,
    *,
    types: Collection[ObjectType] = READ_TYPES,
    selection: ObjectRef | None = None,
    limit: int = MAX_PREFETCH,
) -> list[Named]:
    """What the PO named, in the order written, each once, at most `limit`: the objects of `types` and the
    bare numbers; then the screen's selection when the question points at it. Overlapping matches keep the
    first and longest (« retour #397 » is one feedback, not a feedback and a bare number)."""
    text = fold(question)
    out: list[Named] = []
    taken_to = -1
    for start, end, named in sorted(_found(text, known), key=lambda f: (f[0], -f[1])):
        if start < taken_to:
            continue
        taken_to = end
        if (isinstance(named, BareNumber) or named.type in types) and named not in out:
            out.append(named)
    if (
        selection is not None
        and selection.type in types
        and selection not in out
        and points_at_screen(question)
    ):
        out.append(selection)
    return out[:limit]


# ── A bare number: code chooses, or asks (ADR-060) ──────────────────────────────────────────────────


def pick(
    number: int, matches: Sequence[RecordType], context: Mapping[str, Collection[int]]
) -> list[ObjectRef]:
    """What a bare number names, given the types that hold an object of that number (`matches`, looked up by
    the caller) and the objects already in the conversation or on the screen (`context`, ids by type):
    - none: nothing;
    - one: that object;
    - several, exactly one of them in the context: that one;
    - otherwise every candidate: the caller asks the PO which (`ask_which`), the model never guesses."""
    candidates = [ObjectRef(t, number) for t in matches]
    in_context = [c for c in candidates if number in context.get(c.type, ())]
    return in_context if len(candidates) > 1 and len(in_context) == 1 else candidates


def _choices(candidates: Sequence[ObjectRef]) -> str:
    """The candidates as linked keys with their type, joined by « ou »."""
    shown = [f"[{r}]({r}) ({KINDS[r.type].article} {KINDS[r.type].label})" for r in candidates]
    return f"{', '.join(shown[:-1])} ou {shown[-1]}"


ASK_KEY = "Écrivez la clé pour que je lise le bon."


def ask_which(ambiguous: Sequence[Sequence[ObjectRef]]) -> str:
    """The question code asks when bare numbers name several objects (one group of candidates per number),
    in French, each candidate linked by its key: no model call."""
    if len(ambiguous) == 1:
        group = ambiguous[0]
        return f"Le numéro {group[0].id} désigne plusieurs objets : {_choices(group)} ? {ASK_KEY}"
    lines = [f"- {group[0].id} : {_choices(group)} ?" for group in ambiguous]
    return "\n".join(["Ces numéros désignent plusieurs objets :", *lines, ASK_KEY])


NO_OTHER = (
    "De quel autre objet parlez-vous ? Rien dans notre conversation ne le désigne encore : écrivez sa clé ou "
    "sélectionnez-le à l'écran."
)


def ask_other(candidates: Sequence[ObjectRef]) -> str:
    """The question code asks when « l'autre » names no single object (ADR-099): the candidates by key, or,
    with none, how to name it. No model call."""
    if not candidates:
        return NO_OTHER
    if len(candidates) == 1:  # the caller resolves a single candidate; kept total for a direct call
        (only,) = candidates
        return f"Vous parlez de [{only}]({only}) ({KINDS[only.type].article} {KINDS[only.type].label}) ?"
    return f"Lequel de ces objets voulez-vous dire : {_choices(candidates)} ? {ASK_KEY}"


def _which(types: Collection[ObjectType], owner: bool) -> tuple[str, str]:
    """How code asks which object a pointing word means, and the pronoun that stands for it: one type named
    (« Quelle demande ? »), else the word's gender (« Laquelle ? », « Lequel ? »); a possessive points at the
    object things belong to, of any type (« De quel objet parlez-vous ? »)."""
    if owner:
        return "De quel objet parlez-vous", "le"
    if len(types) == 1:
        (only,) = types
        kind = KINDS[only]
        return (f"Quelle {kind.label}" if kind.article == "une" else f"Quel {kind.label}"), (
            "la" if kind.article == "une" else "le"
        )
    feminine = all(KINDS[t].article == "une" for t in types)
    return ("Laquelle", "la") if feminine else ("Lequel", "le")


def ask_pointed(types: Collection[ObjectType], *, owner: bool, candidates: Sequence[ObjectRef]) -> str:
    """The question code asks when the PO's pointing word (« celle-ci », « ce retour », « ses comptes ») names
    nothing the conversation holds (T9.8, ADR-099's « l'autre » turn): the candidates of René's last list by
    key, or, with none, how to name it. No model call."""
    which, pronoun = _which(types, owner)
    if not candidates:
        return (
            f"{which} ? Rien dans notre conversation ne {pronoun} désigne encore : écrivez sa clé ou "
            f"sélectionnez-{pronoun} à l'écran."
        )
    if len(candidates) == 1:
        (only,) = candidates
        return f"Vous parlez de [{only}]({only}) ({KINDS[only.type].article} {KINDS[only.type].label}) ?"
    verb = "parlez-vous" if owner else "voulez-vous dire"
    head = "De quel objet" if owner else which
    return f"{head} {verb} : {_choices(candidates)} ? {ASK_KEY}"
