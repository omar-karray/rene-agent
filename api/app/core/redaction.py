"""Personal data pseudonymised on the way to a cloud model, restored on the way back (hard rule 12, TT.1,
ADR-058). Pure: no I/O; the names come from a `NameSource` (`core/pii_sources.py` reads our database and
files, the tests give fixed ones).

What is detected
- **Patterns**: e-mail addresses, phone numbers (French national and international forms), URLs.
- **Names from our own data**, never guessed: the people (feedback authors, the accounts' contacts, Cadenza's
  team) and the customer organisations (the accounts' names, the distinctive words of those names, their
  domains). A name is matched case- and accent-insensitively, on word boundaries, the longest first
  (« Élodie Marchetti » before « Élodie »). A single word of a name (a first name signing a message, a last
  name) is matched only when written with a capital (« Élodie », not « élodie »); particles (« Le » of
  « Le Gall ») and last names that are everyday words (« Petit souci… ») never alone.

What is not: Cadenza's own name, products and modules, ids (`FB-…`, `ACC-…`, `CAD-…`, `BL-…`, request and
theme numbers: René's evidence relies on them, and an id identifies no one outside our own database), dates,
amounts, figures. A person or a company named in a text but absent from our data is not caught (no guessing:
see ADR-058 for the NER alternative).

Placeholders: `[PERSONNE_1]`, `[ORGANISATION_1]`, `[EMAIL_1]`, `[TELEPHONE_1]`, `[URL_1]`. French, like the
prompts and the answers around them (the model reads « [PERSONNE_2] signale… » as a sentence of the text);
square brackets, which none of our delimiters use (`<retour_client>` blocks, `{req.id}` markers). Numbered per
kind by first appearance across one payload (`Pseudonyms`: system, then every message, tool results and
tool-call arguments in order), so a growing conversation, sent again whole, keeps its numbers. One written
value, one placeholder: « Hexalis » and « Groupe Hexalis » are two values (each restores to its own exact
words, which is what makes a restored quote a word-for-word copy of the customer's text).

Restoring: `Pseudonyms.restore` swaps every known placeholder back (an unknown one stays as written);
`restore_value` walks a structured answer; `restore_snapshot` restores a streamed answer parsed so far,
holding back a placeholder cut in the middle (`[PERSO`); `StreamRestorer` does the same for free text sent in
pieces.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol, get_args

from pydantic import BaseModel

Kind = Literal["PERSONNE", "ORGANISATION", "EMAIL", "TELEPHONE", "URL"]
KINDS: tuple[Kind, ...] = get_args(Kind)

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# French numbers (01 23 45 67 89, 01.23.45.67.89, 0123456789, +33 1 23 45 67 89, +33 (0)1 23 45 67 89) and
# international ones (+44 20 7946 0958, +1 415 555 2671): a « + », a country code, then 3 to 5 groups.
PHONE = re.compile(
    r"(?<![\w+])(?:"
    r"\+33\s?(?:\(0\)\s?)?[1-9](?:[\s.-]?\d{2}){4}"
    r"|\+\d{1,3}(?:[\s.-]?(?:\(0\)[\s.-]?)?\d{2,4}){3,5}"
    r"|0[1-9](?:[\s.-]?\d{2}){4}"
    r")(?!\w)"
)
URL = re.compile(r"\b(?:https?://|www\.)[^\s<>\"«»]+", re.IGNORECASE)
URL_TRAILING = ".,;:!?)]}'\u2019\u00bb"  # punctuation that ends a sentence, not the address
PLACEHOLDER = re.compile(r"\[(" + "|".join(KINDS) + r")_(\d+)\]", re.IGNORECASE)

PARTICLES = frozenset(
    {"de", "du", "des", "la", "le", "les", "van", "von", "der", "den", "da", "di", "del", "ben"}
)
# Last names that are everyday French words, often capitalised at a sentence start (« Petit souci… »): matched
# only inside a full name (« Romain Petit »). Folded. First names are not listed: they sign messages.
COMMON_WORDS = frozenset(
    {
        "petit",
        "blanc",
        "roux",
        "carre",
        "moulin",
        "fontaine",
        "roche",
        "riviere",
        "colin",
        "marchand",
        "chevalier",
    }
)
MIN_PART = 3  # a single word shorter than this is never matched alone
MIN_ALIAS = 4  # a word of an organisation's name, to stand for it alone (see `aliases`)
_SEPARATOR = r"[\s\u00a0\-\u2010\u2011]+"  # a space, a no-break space or a hyphen between two words of a name
_APOSTROPHE = "['\u2019]"
_ACCENTS = {
    "a": "aàâäáãå",
    "c": "cç",
    "e": "eéèêë",
    "i": "iîïíì",
    "n": "nñ",
    "o": "oôöóòõ",
    "u": "uùûüú",
    "y": "yÿý",
}


def fold(text: str) -> str:
    """Lower case, accents stripped: « Élodie » → « elodie »."""
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


# ── The names we know ────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Names:
    """The raw lexicon a source gives: people's names, and organisations as (name, domain)."""

    people: frozenset[str] = frozenset()
    organisations: frozenset[tuple[str, str]] = frozenset()  # (name, domain); domain "" when unknown

    def __or__(self, other: Names) -> Names:
        return Names(self.people | other.people, self.organisations | other.organisations)

    @classmethod
    def of(cls, people: Iterable[str] = (), organisations: Iterable[tuple[str, str]] = ()) -> Names:
        """Blank and padded values cleaned up."""
        return cls(
            frozenset(" ".join(p.split()) for p in people if p and p.strip()),
            frozenset((" ".join(n.split()), d.strip().lower()) for n, d in organisations if n and n.strip()),
        )


class NameSource(Protocol):
    """Where the lexicon comes from (the database and our files in the app, fixed names in the tests)."""

    async def names(self) -> Names: ...


@dataclass(frozen=True)
class StaticNames:
    fixed: Names

    async def names(self) -> Names:
        return self.fixed


def aliases(name: str, domain: str) -> set[str]:
    """The words of an organisation's name that stand for it alone: those its own domain spells (« Hexalis »
    of « Groupe Hexalis », hexalis.test; not « Groupe »). A rule from our data, not a list of generic
    words."""
    label = fold(domain.split(".")[0]) if domain else ""
    words = re.findall(r"[\w\u2019']+", name)
    return {w for w in words if len(w) >= MIN_ALIAS and label and fold(w) in label}


def _letter(ch: str, *, upper_only: bool) -> str:
    """A character class matching `ch` in any case and accent (or only upper case, for a capital)."""
    variants = _ACCENTS.get(fold(ch), fold(ch) if ch.isalpha() else "")
    if not variants:
        return re.escape(ch)
    upper = "".join(dict.fromkeys(v.upper() for v in variants))
    return f"[{upper}]" if upper_only else f"[{''.join(dict.fromkeys(variants + upper))}]"


def _spelling(value: str, *, capital: bool) -> str:
    """A name as a pattern: any case and accent, spaces and hyphens interchangeable; `capital`: the first
    letter must be upper case (a single word, so a common word written in lower case is not taken)."""
    out: list[str] = []
    words = re.split(_SEPARATOR, value.strip())
    for w_index, word in enumerate(words):
        if w_index:
            out.append(_SEPARATOR)
        for c_index, ch in enumerate(word):
            if ch in "'\u2019":
                out.append(_APOSTROPHE)
            else:
                out.append(_letter(ch, upper_only=capital and w_index == 0 and c_index == 0))
    return "".join(out)


def _alternation(values: Iterable[str], *, capital: bool) -> re.Pattern[str] | None:
    """One pattern for many names, longest first (at one position the longest name wins), on word
    boundaries."""
    ordered = sorted(set(values), key=lambda v: (-len(v), v))
    if not ordered:
        return None
    body = "|".join(_spelling(v, capital=capital) for v in ordered)
    return re.compile(rf"(?<!\w)(?:{body})(?!\w)")


@dataclass(frozen=True)
class Found:
    """One detected value: where it is in the text, and its kind."""

    start: int
    end: int
    kind: Kind
    text: str


class Lexicon:
    """The compiled detectors: the three patterns, and our names."""

    def __init__(self, names: Names) -> None:
        self.names = names
        full = {p for p in names.people if len(p.split()) > 1}
        parts = {
            part
            for person in names.people
            for part in re.split(r"[\s\u00a0]+", person)
            if len(part) >= MIN_PART and fold(part) not in PARTICLES | COMMON_WORDS
        }
        orgs = {n for n, _ in names.organisations}
        org_words = {a for n, d in names.organisations for a in aliases(n, d)}
        domains = {d for _, d in names.organisations if d}
        # (pattern, kind), in priority order for values of the same span
        self._detectors: list[tuple[re.Pattern[str], Kind]] = [
            (EMAIL, "EMAIL"),
            (URL, "URL"),
            (PHONE, "TELEPHONE"),
        ]
        for pattern, kind in (
            (_alternation(orgs | domains, capital=False), "ORGANISATION"),
            (_alternation(full, capital=False), "PERSONNE"),
            (_alternation(org_words - parts, capital=True), "ORGANISATION"),
            (_alternation(parts, capital=True), "PERSONNE"),
        ):
            if pattern is not None:
                self._detectors.append((pattern, kind))  # type: ignore[arg-type]

    def find(self, text: str) -> list[Found]:
        """Every value to pseudonymise, left to right, without overlap: at one position the longest wins."""
        candidates: list[tuple[int, int, int, Kind]] = []
        for priority, (pattern, kind) in enumerate(self._detectors):
            for m in pattern.finditer(text):
                end = m.end()
                if kind == "URL":
                    end = m.start() + len(m.group(0).rstrip(URL_TRAILING))
                if end > m.start():
                    candidates.append((m.start(), -(end - m.start()), priority, kind))
        found: list[Found] = []
        reached = 0
        for start, negative_length, _, kind in sorted(candidates):
            if start < reached:
                continue
            end = start - negative_length
            found.append(Found(start, end, kind, text[start:end]))
            reached = end
        return found


EMPTY = Lexicon(Names())


# ── One payload's pseudonyms ─────────────────────────────────────────────────────────────────────────


class Masking(Protocol):
    """What the LLM layer needs of one call's masking (`Pseudonyms`, or `NO_MASKING` for a local model)."""

    @property
    def active(self) -> bool: ...

    @property
    def count(self) -> int: ...

    def redact(self, text: str) -> str: ...

    def restore(self, text: str) -> str: ...


class _Unmasked:
    """The local provider's masking: nothing leaves the machine, nothing to change."""

    active = False
    count = 0

    def redact(self, text: str) -> str:
        return text

    def restore(self, text: str) -> str:
        return text


NO_MASKING: Masking = _Unmasked()


@dataclass
class Pseudonyms:
    """The placeholders of one payload (one model call, its retry included): same value, same placeholder;
    numbered per kind by first appearance. Never stored: the call log keeps the redacted text only."""

    lexicon: Lexicon
    _by_value: dict[tuple[Kind, str], str] = field(default_factory=dict)
    _by_token: dict[str, str] = field(default_factory=dict)
    _next: dict[Kind, int] = field(default_factory=dict)

    @property
    def active(self) -> bool:
        return True

    @property
    def count(self) -> int:
        """Distinct values replaced so far in this payload."""
        return len(self._by_token)

    def _token(self, kind: Kind, value: str) -> str:
        key = (kind, value)
        if key not in self._by_value:
            n = self._next.get(kind, 0) + 1
            self._next[kind] = n
            token = f"[{kind}_{n}]"
            self._by_value[key] = token
            self._by_token[token] = value
        return self._by_value[key]

    def redact(self, text: str) -> str:
        if not text:
            return text
        out: list[str] = []
        at = 0
        for f in self.lexicon.find(text):
            out += [text[at : f.start], self._token(f.kind, f.text)]
            at = f.end
        out.append(text[at:])
        return "".join(out)

    def restore(self, text: str) -> str:
        if not self._by_token or "[" not in text:
            return text

        def back(m: re.Match[str]) -> str:
            return self._by_token.get(f"[{m.group(1).upper()}_{m.group(2)}]", m.group(0))

        return PLACEHOLDER.sub(back, text)


# ── Restoring what the model answered ────────────────────────────────────────────────────────────────


def pending_at(text: str) -> int:
    """Where a placeholder still being written starts at the end of `text` (`… [PERSO`), else len(text)."""
    at = text.rfind("[")
    if at < 0:
        return len(text)
    tail = text[at + 1 :].upper()
    for kind in KINDS:
        if f"{kind}_".startswith(tail) or re.fullmatch(rf"{kind}_\d*", tail):
            return at
    return len(text)


def restore_snapshot(masking: Masking, text: str) -> str:
    """A streamed answer parsed so far: the complete placeholders restored, a cut one held back (it shows
    once it closes), so each snapshot extends the previous one."""
    if not masking.active:
        return text
    return masking.restore(text[: pending_at(text)])


def restore_value(masking: Masking, value: Any, *, partial: bool = False) -> Any:
    """Every string inside a structured answer (a Pydantic model, dicts, lists, tuples), restored; the rest
    kept. A model is copied without re-validation: it was validated as the model wrote it, and a restored
    string is the very value its placeholder stood for. `partial`: a snapshot (`restore_snapshot`)."""
    if not masking.active:
        return value
    if isinstance(value, str):
        return restore_snapshot(masking, value) if partial else masking.restore(value)
    if isinstance(value, BaseModel):
        update = {}
        for name in type(value).model_fields:
            current = getattr(value, name)
            restored = restore_value(masking, current, partial=partial)
            if restored is not current:
                update[name] = restored
        return value.model_copy(update=update) if update else value
    if isinstance(value, Mapping):
        return {k: restore_value(masking, v, partial=partial) for k, v in value.items()}
    if isinstance(value, list):
        return [restore_value(masking, v, partial=partial) for v in value]
    if isinstance(value, tuple):
        return tuple(restore_value(masking, v, partial=partial) for v in value)
    return value


class StreamRestorer:
    """Free text arriving in pieces (the playground): each piece restored, a placeholder split across pieces
    held back until it closes or cannot be one. `close` gives what is left at the end."""

    def __init__(self, masking: Masking) -> None:
        self._masking = masking
        self._held = ""

    def feed(self, piece: str) -> str:
        if not self._masking.active:
            return piece
        text = self._held + piece
        cut = pending_at(text)
        self._held = text[cut:]
        return self._masking.restore(text[:cut])

    def close(self) -> str:
        held, self._held = self._held, ""
        return self._masking.restore(held)


# ── The masker the cloud client holds ────────────────────────────────────────────────────────────────


class Pseudonymizer:
    """Builds each call's `Pseudonyms` from the current names. The names are read at every call (a feedback
    ingested a second ago has its author in the lexicon); the detectors are compiled again only when the
    names changed. A source that fails raises: the caller sends nothing (fail closed)."""

    def __init__(self, source: NameSource) -> None:
        self._source = source
        self._compiled: Lexicon = EMPTY

    async def lexicon(self) -> Lexicon:
        names = await self._source.names()
        if names != self._compiled.names:
            self._compiled = Lexicon(names)
        return self._compiled

    async def begin(self) -> Pseudonyms:
        return Pseudonyms(await self.lexicon())
