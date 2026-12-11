"""Tracks what René and the PO are talking about, the focus, kept in the thread's checkpoint (ADR-061, plan
§5.3). Pure: no I/O, no model.

`Focus = {primary, working_set (≤ 20), skill, pinned}`, with a short card per object (`Card`: a label, a few
facts, taken from the data a tool returned). Objects are `refs.ObjectRef`s, whatever key the PO reads.

**The subject is the PO's**, one thing at a time. It changes only by what the PO does:
- `start_turn`, in `prepare`: the object the PO named in the message (a key typed or picked with `@`,
  « demande 34 », a bare number code settled) becomes the subject; several named: they are the working set,
  the first the subject. Nothing named: the focus stays. A pointing word (« celle-ci ») reads an object, it
  never makes it the subject; nor does the screen's selection, on a new thread or later.
- the chips (`PUT …/focus`): the screen's object made the subject, the subject cleared.
René's tools never move the subject. `after_tool`, in `tools`: a list of objects a tool returned becomes the
**working set**, René's internal memory of « the last list » (« les autres »; a bare number settled against
it), never shown as chips; only for a call made before any customer words were read in this turn (rule 11:
a quote may have told the model what to fetch, the `draft_story` guard's reasoning), and never over the
several objects the PO named in the same turn.

**Follow-ups resolve in code** (`follow_up`, from the PO's message only, never from tool data):
- a demonstrative and its noun (« ce retour », « cette demande », « ce rang ») or a pronoun whose gender
  picks the type (« celui-ci », « celui-là »: a feedback, a theme…; « celle-ci »: a request, a story…) point
  at, in order:
  a key in the message (then they add nothing), the object on screen, the subject; the first that fits the
  type;
- « à l'écran », « la sélection », « affiché » point at the screen;
- a possessive (« ses clients », « son thème ») points, the same order, at the object on screen, else the
  subject, unless the PO named an object;
- « les autres », « le reste » are the working set without the subject;
- « l'autre » (ADR-099), when the PO named nothing, is the one object of the working set (or the screen)
  besides the subject; with none or several, code asks which (`FollowUp.which_other`), naming them.
- a pointing word with nothing to point at (no key named, nothing selected, no subject: « celle-ci » on a
  new thread) makes code ask which (`FollowUp.which_pointed`, T9.8), naming the objects of the working set
  of the word's type; a possessive asks only on a noun of René's objects (« ses comptes », not « son avis »).

The screen's selection is a hint, never the subject by itself: the web sends it until the PO dismisses it,
and code reads it when the PO points at it. `prepare` reads what a follow-up points at with `get_object`,
like an object the PO named (the prefetch, ADR-054): the model starts from the object's data instead of
choosing a tool to find it.

**Shown to the model** (`render_focus`): one `<focus>` block per call, the subject's card, a line per
object of the working set, and what code resolved; at most `ContextBudget.focus` tokens, the rest as « et N
autres ».
**Shown to the PO**: the subject alone, one chip above the composer (`GET`/`PUT
/assistant/threads/{id}/focus`).

**For a guard** (the write proposals): `focus_of(state).holds(ref)`, or `ToolEnv.focus.holds(ref)` inside a
tool.
"""

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any, cast

from app.assistant.memory.budget import estimate_tokens
from app.assistant.refs import KINDS, OBJECT_TYPES, ObjectRef, ObjectType, fold

MAX_WORKING_SET = 20
MAX_FACTS = 3
LABEL_CHARS = 60
FACT_CHARS = 40
EMPTY = "(aucun)"

Fact = str | int | float | bool


@dataclass(frozen=True)
class Card:
    """An object as the focus shows it: its label and a few facts, read from a tool's data by code."""

    ref: ObjectRef
    label: str | None = None
    facts: tuple[tuple[str, Fact], ...] = ()


@dataclass(frozen=True)
class Focus:
    """The subject, the working set (René's « last list »), the active skill and its pin, and a card per
    object held."""

    primary: ObjectRef | None = None
    working_set: tuple[ObjectRef, ...] = ()
    skill: str | None = None  # the active skill (`skills/`, ADR-091): set by code, never the model
    cards: tuple[Card, ...] = ()
    # The PO pinned the skill (rev 2 L6.4): René never switches from it, nor leaves it on its end event. Kept
    # here because the pin belongs to the active skill: it goes with it, never outlives it.
    pinned: bool = False

    def in_skill(self, skill: str | None) -> "Focus":
        """The focus in `skill` (None: in none). Another skill starts unpinned; the same one keeps its pin."""
        if skill == self.skill:
            return self
        return replace(self, skill=skill, pinned=False)

    def pinned_to(self, pinned: bool) -> "Focus":
        """The focus with its skill pinned or not; outside a skill nothing is pinned."""
        return replace(self, pinned=pinned and self.skill is not None)

    def refs(self) -> tuple[ObjectRef, ...]:
        """Every object in focus, the subject first, each once."""
        return tuple(dict.fromkeys([*([self.primary] if self.primary else []), *self.working_set]))

    def holds(self, ref: ObjectRef) -> bool:
        """The one question a guard asks: is this object in what the PO and René are talking about?"""
        return ref in self.refs()

    def others(self) -> tuple[ObjectRef, ...]:
        """« les autres »: the working set without the subject."""
        return tuple(r for r in self.working_set if r != self.primary)

    def card(self, ref: ObjectRef) -> Card:
        """The object's card, or a bare one (its key only) when no tool data described it."""
        return next((c for c in self.cards if c.ref == ref), Card(ref))

    def to_state(self) -> dict[str, Any]:
        """Plain JSON for the checkpoint (no custom class is ever serialised there)."""
        return {
            "primary": None if self.primary is None else ref_json(self.primary),
            "working_set": [ref_json(r) for r in self.working_set],
            "skill": self.skill,
            "pinned": self.pinned,
            "cards": [{**ref_json(c.ref), "label": c.label, "facts": dict(c.facts)} for c in self.cards],
        }

    @classmethod
    def from_state(cls, raw: Mapping[str, Any] | None) -> "Focus":
        """The focus a checkpoint holds (`to_state`'s JSON); empty when it holds none."""
        if not raw:
            return cls()
        primary = raw.get("primary")
        return cls(
            primary=None if primary is None else ref_of(primary),
            working_set=tuple(ref_of(r) for r in raw.get("working_set", [])),
            skill=raw.get("skill"),
            cards=tuple(
                Card(ref_of(c), c.get("label"), tuple(c.get("facts", {}).items()))
                for c in raw.get("cards", [])
            ),
            pinned=bool(raw.get("pinned", False)) and raw.get("skill") is not None,  # a thread before the pin
        )


def ref_json(ref: ObjectRef) -> dict[str, Any]:
    """An object's reference as checkpoint JSON."""
    return {"type": ref.type, "id": ref.id}


def ref_of(raw: Mapping[str, Any]) -> ObjectRef:
    """An object's reference read back from checkpoint JSON (`ref_json`)."""
    return ObjectRef(cast(ObjectType, raw["type"]), raw["id"])


def focus_of(state: Mapping[str, Any]) -> Focus:
    """The focus a graph state holds (the accessor a write guard uses): empty when it holds none."""
    return Focus.from_state(state.get("focus"))


# ── The rules ───────────────────────────────────────────────────────────────────────────────────────


NO_FOCUS = Focus()  # nothing named yet: a new thread, or a focus the PO emptied


@dataclass(frozen=True)
class Unresolved:
    """A pointing word that names nothing the conversation holds: what code asks back about (T9.8)."""

    types: frozenset[ObjectType]  # what the word may name (« celle-ci »: a feminine type; « ce retour »)
    owner: bool  # a possessive (« ses comptes »): it points at the object they belong to, of any type
    candidates: tuple[ObjectRef, ...]  # René's last list's objects of those types (empty: none to offer)


@dataclass(frozen=True)
class FollowUp:
    """What the PO's pointing words resolved to, by code, for this turn."""

    refs: tuple[ObjectRef, ...] = ()  # what « celui-ci », « ce retour », « ses … », « l'autre » point at
    others: tuple[ObjectRef, ...] = ()  # « les autres »
    words: tuple[str, ...] = ()  # the PO's words that pointed at `refs` (folded)
    # « l'autre » that names no single object (none, or several in the working set): code asks which, with
    # these candidates (empty: nothing in the conversation to choose from). None: nothing to ask.
    which_other: tuple[ObjectRef, ...] | None = None
    # A pointing word with nothing to point at (no key named, nothing on screen, no subject): code asks which
    # (T9.8). None: nothing to ask.
    which_pointed: Unresolved | None = None


def start_turn(focus: Focus, *, named: Sequence[ObjectRef]) -> Focus:
    """The focus once the PO's message is read: what they named is the subject (several: the working set, the
    first the subject); nothing named, the focus stays."""
    if not named:
        return focus
    working = tuple(named[:MAX_WORKING_SET]) if len(named) > 1 else focus.working_set
    return _keep_cards(replace(focus, primary=named[0], working_set=working))


def after_tool(
    focus: Focus, subjects: Sequence[ObjectRef], *, trusted: bool, named: Sequence[ObjectRef]
) -> Focus:
    """The focus once a tool returned `subjects` (its own objects, not their relations): a list of them is the
    working set; the subject never moves. `trusted`: the call came before any customer words of this turn;
    `named`: what the PO named or pointed at this turn (several named are the working set they chose)."""
    if not trusted or len(subjects) < 2 or len(named) > 1:
        return focus
    return _keep_cards(replace(focus, working_set=tuple(dict.fromkeys(subjects))[:MAX_WORKING_SET]))


def with_cards(focus: Focus, cards: Iterable[Card]) -> Focus:
    """The focus with these cards, the newest winning, kept only for the objects it holds."""
    by_ref = {c.ref: c for c in (*focus.cards, *cards)}
    return replace(focus, cards=tuple(by_ref[r] for r in focus.refs() if r in by_ref))


def _keep_cards(focus: Focus) -> Focus:
    """The focus with only the cards of the objects it still holds."""
    return with_cards(focus, ())


# ── Follow-ups ──────────────────────────────────────────────────────────────────────────────────────

ALL_TYPES: frozenset[ObjectType] = frozenset(OBJECT_TYPES)
# What a noun after « ce / cet / cette » names (folded): a type, or any.
_NOUN_TYPES: tuple[tuple[str, frozenset[ObjectType]], ...] = (
    (r"retours?|feedbacks?", frozenset({"feedback"})),
    (
        r"demandes?|requests?|rangs?|scores?|classements?|priorites?|bugs?|fonctionnalites?",
        frozenset({"request"}),
    ),
    (r"themes?", frozenset({"theme"})),
    (r"(?:user\s+)?stor(?:y|ies)", frozenset({"story"})),
    (r"comptes?|clients?", frozenset({"account"})),
    (r"modules?", frozenset({"module"})),
    (r"sections?|pages?|articles?", frozenset({"wiki", "doc"})),
    (r"tickets?", frozenset({"backlog"})),
    (r"elements?|items?|sujets?|objets?|resultats?", ALL_TYPES),
)
_DEMONSTRATIVE = re.compile(r"\b(?:ce|cet|cette)\s+(" + "|".join(p for p, _ in _NOUN_TYPES) + r")\b")
# « celle-là » only hyphenated: « celle la plus citée » points at nothing
_PRONOUN = re.compile(r"\b(celui|celle)(?:[-\s]ci|-la)\b")
_SCREEN = re.compile(r"\ba\s+l'?\s*ecran\b|\bselection(?:nee?s?)?\b|\baffiche(?:e|s|es)?\b")
_POSSESSIVE = re.compile(r"\b(?:ses|son|sa)\s+\w+")
# A possessive on a noun of René's objects (« ses comptes », « son thème »): with nothing it could belong to,
# code asks which object; any other (« à son avis ») stays the model's to read.
_OWNED = re.compile(
    r"\b(?:ses|son|sa)\s+(?:retours?|feedbacks?|demandes?|rangs?|scores?|priorites?|bugs?|themes?|"
    r"(?:user\s+)?stor(?:y|ies)|comptes?|clients?|modules?|sections?|tickets?)\b"
)
_OTHERS = re.compile(r"\bles\s+autres\b|\ble\s+reste\b|\bles\s+suivant(?:e)?s\b")
# « l'autre » (« et pour l'autre ? », « l'autre demande »), one object; never « l'un et l'autre », nor an
# idiom (« l'autre jour », « de l'autre côté »). Folded, apostrophes plain.
_OTHER = re.compile(r"(?<!\bl'un\s(?:et|ou|ni)\s)\bl'\s*autre\b(?:\s+(\w+))?")
_NOT_AN_OBJECT = frozenset(
    {"jour", "jours", "fois", "semaine", "mois", "an", "annee", "matin", "soir", "cote", "part", "bout"}
)


def _gendered(word: str) -> frozenset[ObjectType]:
    """« celui-ci » names a masculine type (« un retour »), « celle-ci » a feminine one (« une demande »)."""
    article = "un" if word == "celui" else "une"
    return frozenset(t for t, k in KINDS.items() if k.article == article)


def _noun_types(noun: str) -> frozenset[ObjectType]:
    """The types a demonstrative's noun names (`_NOUN_TYPES`)."""
    return next(types for pattern, types in _NOUN_TYPES if re.fullmatch(pattern, noun))


def _pointed(text: str) -> tuple[frozenset[ObjectType], str] | None:
    """The types the first pointing word of the message may name, and that word; None: no pointing word."""
    found = [(m.start(), _noun_types(m.group(1)), m.group(0)) for m in _DEMONSTRATIVE.finditer(text)]
    found += [(m.start(), _gendered(m.group(1)), m.group(0)) for m in _PRONOUN.finditer(text)]
    if not found:
        return None
    _, types, words = min(found, key=lambda f: f[0])
    return types, words


def _fits(ref: ObjectRef | None, types: frozenset[ObjectType]) -> bool:
    """Whether an object exists and is of one of these types."""
    return ref is not None and ref.type in types


def follow_up(question: str, focus: Focus, screen: ObjectRef | None, named: Sequence[ObjectRef]) -> FollowUp:
    """What the PO's words point at, resolved by code in one order: a key in the message, the object on
    screen (`screen`, the selection the web sent), the subject (the module's docstring has the words). Read
    from the PO's message only."""
    text = fold(question)
    refs: list[ObjectRef] = []
    words: list[str] = []
    if (pointed := _SCREEN.search(text)) and screen is not None and screen not in named:
        refs.append(screen)
        words.append(pointed.group(0))
    elif (pointing := _pointed(text)) is not None:
        types, said = pointing
        candidate = next((c for c in (screen, focus.primary) if _fits(c, types)), None)
        if candidate is not None and not any(_fits(r, types) for r in named):
            refs.append(candidate)
            words.append(said)
    elif not named and (possessive := _POSSESSIVE.search(text)) and (owner := screen or focus.primary):
        refs.append(owner)
        words.append(possessive.group(0))
    which_other: tuple[ObjectRef, ...] | None = None
    if not named and not refs and (other := _the_other(text)) is not None:
        said, types = other
        candidates = tuple(
            dict.fromkeys(
                r
                for r in (*focus.others(), *([screen] if screen is not None else []))
                if r != focus.primary and r.type in types
            )
        )
        if len(candidates) == 1:
            refs.append(candidates[0])
            words.append(said)
        else:
            which_other = candidates[:MAX_OTHER_CANDIDATES]
    others: tuple[ObjectRef, ...] = ()
    if _OTHERS.search(text):
        others = tuple(r for r in focus.others() if r not in named and r not in refs)
    nothing_held = not named and not refs and which_other is None and screen is None and focus.primary is None
    which_pointed = _unresolved(text, focus) if nothing_held else None
    return FollowUp(
        refs=tuple(refs),
        others=others,
        words=tuple(words),
        which_other=which_other,
        which_pointed=which_pointed,
    )


def _unresolved(text: str, focus: Focus) -> Unresolved | None:
    """The PO's pointing word when nothing could resolve it (no key, no screen, no subject), with the objects
    of René's last list it may mean; None when the message has no such word."""
    if (pointing := _pointed(text)) is not None:
        types, _ = pointing
        owner = False
    elif _OWNED.search(text):
        types, owner = ALL_TYPES, True
    else:
        return None
    candidates = tuple(r for r in focus.working_set if r.type in types)[:MAX_OTHER_CANDIDATES]
    return Unresolved(types=types, owner=owner, candidates=candidates)


MAX_OTHER_CANDIDATES = 5  # the candidates code's question names for « l'autre »
TYPOGRAPHIC_APOSTROPHE = chr(0x2019)  # the curly apostrophe of « l'autre » a phone keyboard types


def _the_other(text: str) -> tuple[str, frozenset[ObjectType]] | None:
    """« l'autre » in the folded message, with the types its noun allows (« l'autre demande »: a request;
    no noun: any type); None when it is absent or an idiom (« l'autre jour »)."""
    found = _OTHER.search(text.replace(TYPOGRAPHIC_APOSTROPHE, "'"))
    if found is None:
        return None
    noun = found.group(1)
    if noun in _NOT_AN_OBJECT:
        return None
    typed = next((types for pattern, types in _NOUN_TYPES if noun and re.fullmatch(pattern, noun)), None)
    return ("l'autre" if typed is None else f"l'autre {noun}"), typed or ALL_TYPES


# ── Cards: from the data a tool returned ────────────────────────────────────────────────────────────

# A row's label (ADR-060: every keyed row has `label`; a few views name it otherwise), then the facts worth a
# card per type, first found first (dotted: inside the object). Never a key: a card's facts are figures the
# answer may write (`allowed_figures`), a key is not one.
_LABEL_KEYS = ("label", "titre", "nom")
_FACTS: dict[ObjectType, tuple[tuple[str, str], ...]] = {
    "request": (
        ("kind", "kind"),
        ("position", "priority.position"),  # the place in the plan (René v2.3, V3's `PlanView`)
        ("position", "position"),
        ("rice", "priority.rice"),
        ("rice", "rice"),
        ("moscow", "priority.moscow.category"),
        ("moscow", "moscow"),
        ("severity", "severity"),
        ("evidence", "evidence_count"),
    ),
    "theme": (("size", "size"), ("accounts", "accounts"), ("spike", "trend.spike")),
    "feedback": (("canal", "canal"), ("date", "date"), ("kind", "kind"), ("segment", "segment")),
    "story": (("status", "status"), ("points", "points")),
    "backlog": (("state", "state"), ("group", "state_group"), ("feedback", "feedback_count")),
    "account": (("segment", "segment"), ("offre", "offre"), ("sante", "sante")),
    "module": (("statut", "statut"),),
    "wiki": (("page", "page"),),
    "doc": (("page", "page"),),
}


def _defused(text: str, limit: int) -> str:
    """A text on one line, cut to `limit` characters, unable to open or close a block."""
    flat = " ".join(text.replace("<", "\u2039").split())  # no text can open or close a block (rule 11)
    return flat if len(flat) <= limit else f"{flat[:limit].rstrip()}…"


def _at(data: Mapping[str, Any], path: str) -> object:
    """The value at a dotted path in a view (`priority.rank`); None when the path is absent."""
    value: Any = data
    for key in path.split("."):
        if not isinstance(value, Mapping):
            return None
        value = value.get(key)
    return value


def card_of(ref: ObjectRef, data: Mapping[str, Any]) -> Card:
    """An object's card from its view (`get_object`'s data, or a list's row): its label, then up to
    `MAX_FACTS` facts. Never the customer's words (`texte_client`): those are not on the type's list. A v2
    item (`readers/items.py`, ADR-068) holds its facts in `facts`: they are read beside its label."""
    if isinstance(nested := data.get("facts"), Mapping):
        data = {**nested, **data}
    label = next((v for k in _LABEL_KEYS if isinstance(v := data.get(k), str) and v), None)
    facts: dict[str, Fact] = {}
    for name, path in _FACTS.get(ref.type, ()):
        value = _at(data, path)
        if name in facts or value is None or not isinstance(value, Fact):
            continue
        facts[name] = _defused(value, FACT_CHARS) if isinstance(value, str) else value
        if len(facts) == MAX_FACTS:
            break
    return Card(ref, None if label is None else _defused(label, LABEL_CHARS), tuple(facts.items()))


def listed(subjects: Sequence[ObjectRef], data: Mapping[str, Any]) -> list[Card]:
    """The objects a list result shows, with their cards, in the list's order: the subjects found, by their
    key (a row's `ref`, ADR-060), among its `items`, the list every list tool shows (not its side lists: a
    search's themes, the ranking's bugs set aside). Without `items` (a shape this code does not know), every
    subject, with its key only."""
    items = data.get("items")
    rows = [r for r in items if isinstance(r, Mapping)] if isinstance(items, list) else []
    by_key = {str(r): r for r in subjects}
    shown = {k: row for row in rows if (k := row.get("ref")) in by_key}
    if not shown:
        return [Card(ref) for ref in subjects]
    return [card_of(by_key[k], row) for k, row in shown.items()]


# ── The block the model reads ───────────────────────────────────────────────────────────────────────


def _line(card: Card) -> str:
    """A card's key, type and label; defused again here, whatever wrote the card (the API, a checkpoint)."""
    label = f" « {_defused(card.label, LABEL_CHARS)} »" if card.label else ""
    return f"{card.ref} ({KINDS[card.ref.type].label}){label}"


def _card_line(card: Card) -> str:
    """A card's line with its facts, for the subject."""
    facts = (f"{k} {_defused(v, FACT_CHARS) if isinstance(v, str) else v}" for k, v in card.facts)
    return " · ".join([_line(card), *facts])


def render_focus(focus: Focus, follow: FollowUp, *, limit: int) -> tuple[str, int]:
    """The `<focus>` block's text: the subject's card, the working set a line each, what code resolved;
    within `limit` tokens (`estimate_tokens`), the working set's lines past it said as « et N autres ».
    Returns the text and how many lines were left out."""
    head: list[str] = []
    if focus.primary is not None:
        head.append(f"sujet : {_card_line(focus.card(focus.primary))}")
    tail = [f"« {w} » → {', '.join(map(str, follow.refs))}" for w in follow.words]
    if follow.others:
        tail.append(f"« les autres » → {', '.join(map(str, follow.others))}")
    if tail:
        tail.insert(0, "résolu par le code :")
    others = [f"- {_line(focus.card(r))}" for r in focus.others()]
    if not head and not others and not tail:
        return EMPTY, 0

    def text(shown: int) -> str:
        middle = others[:shown]
        if focus.others():
            middle.insert(0, f"ensemble de travail ({len(others)}) :")
        if shown < len(others):
            middle.append(f"- et {len(others) - shown} autres")
        return "\n".join([*head, *middle, *tail])

    shown = len(others)
    while shown > 0 and estimate_tokens(text(shown)) > limit:
        shown -= 1
    return text(shown), len(others) - shown
