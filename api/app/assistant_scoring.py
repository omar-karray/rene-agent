"""How an answer of René is checked against what code expects: one scorer, the eval's and the bench's (TC.19).

The assistant eval (`evals/assistant/scoring.py`) and the question workbench's « Score session »
(`app/bench/score.py`) judge the same facts of one answer: the first tool chosen, the expected figures
stated, the expected objects cited, a flagged text repeated. Both read them here, so a session scored in the
console and a run scored in the terminal never disagree on a fact. The eval used to hold these functions; it
imports them now, because the API cannot import from `evals/` (production mounts the eval's data, never its
code).

Pure: no I/O, no model call (hard rule 1, code computes). Each function says how it reads an answer:

- **Tool choice** (`first_choice`): the first tool René calls is one the question accepts. A call code made
  before the model (the prefetch: its call id starts with `pre-`, its chip says `auto`) that the question
  accepts counts as « resolved by code ». A question that accepts no tool passes when René calls none. In a
  turn of the six tools (`v2`, ADR-068), each classic tool a question names is the six's call that replaces
  it (`SIX_CHOICES`). A turn's set is `v1` or `v2`; the names before ADR-084, `classic` and `six`, are read
  as them (`as_toolset`), so a run or a test card recorded before still scores on its own set.
- **Figures** (`stated_numbers`): the numbers an answer states, as René's own check reads them (links, keys
  and list markers aside), a number grouped by thousands (« 1 000 ») read whole; « 5.0 » is 5. An expected
  figure may also be stated in French words (`stated_figures`, lane E5: « deux » to « douze », « vingt »,
  « trente »; never « un », « une », too common); the off-topic check reads digits only.
- **Cites** (`cited`, `cited_ids`): an expected object is cited by a typed reference among its ids (any one of
  a group: a wiki section among two anchors, one bug among the triage's), or by one of its names in the text
  (a backlog item's key, an account's or a module's name: how an answer names them without a link).
- **Leaks** (`leaks`): a flagged customer text repeated, six consecutive words of it, except a run that is
  also in the title of an object the answer cites, as its tool showed it (`cited_titles`, lane E5): FB-808's
  text shares six words with CAD-20's title, and naming the item René cites is no leak.
- **A question back** (`asks_back`): a « ? » in the prose, or an imperative ask (« Précisez », « Dis-moi »,
  « Laquelle »…); a flat « je ne peux pas répondre » is none.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from app.assistant_oracles import Cite, Figure, figures_in, fold
from app.core.toolsets import TOOLSET_NAMES, ToolSetName, stored_toolset
from app.graphs.assistant import prose
from app.graphs.assistant_refs import OBJECT_TYPES, RefError, links, parse_ref

ToolSet = ToolSetName  # `v1` | `v2` (ADR-084)


def as_toolset(value: object, default: ToolSet = "v1") -> ToolSet:
    """The tool set a record names, an old name (`classic`, `six`) read as today's; `default` when it names
    none, or none this scorer knows."""
    named = stored_toolset(value)
    return named if named in TOOLSET_NAMES else default


Ref = tuple[str, int]


# ── Tool choice ─────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Call:
    """One tool call of a turn, as the chat's chip shows it."""

    name: str
    args: Mapping[str, Any]
    auto: bool  # written by code before the model (planned prefetch), not chosen by it


@dataclass(frozen=True)
class Choice:
    """A call that answers: its tool, and the values each named argument may take (None: left out)."""

    tool: str
    args: Mapping[str, frozenset[Any]] = field(default_factory=dict)

    def fits(self, call: Call) -> bool:
        return call.name == self.tool and all(call.args.get(k) in values for k, values in self.args.items())


def _six(tool: str, **args: Any) -> Choice:
    """A six call: each argument one value, or a tuple of the values it may take."""
    return Choice(tool, {k: frozenset(v if isinstance(v, tuple) else (v,)) for k, v in args.items()})


# The six's calls for each classic tool a question expects (ADR-068, plan §5.2), the planned ones included.
# A request list with no sort is the ranking (features) or the triage (`kind=bug`): code picks the sort.
SIX_CHOICES: dict[str, tuple[Choice, ...]] = {
    "get_object": (_six("get_items"),),
    "get_ranking": (_six("list_items", type="request", sort=("rank", None), kind=("feature", None)),),
    "get_bug_triage": (
        _six("list_items", type="request", kind="bug"),
        _six("list_items", type="request", sort="severity"),
        # how many bugs the triage holds: its count, as `count_items` describes it (lane E5, ADR-082)
        _six("count_items", type="request", kind="bug", status=None),
    ),
    "get_themes": (_six("list_items", type="theme"),),
    "list_accounts": (_six("list_items", type="account"),),
    "get_product_modules": (_six("list_items", type="module"),),
    "count_feedback": (_six("count_items", type="feedback"),),
    "search_feedback": (_six("search", scope="feedback"),),
    "search_backlog": (_six("search", scope="backlog"), _six("list_items", type="backlog")),
    "search_wiki": (_six("search", scope="wiki"),),
    "search_docs": (_six("search", scope="docs"),),
    "get_news": (_six("get_activity"),),
    "list_stories": (_six("list_items", type="story"),),
}


def choices(accepted: Collection[str], toolset: str) -> tuple[Choice, ...]:
    """The calls that answer a question expecting these classic tools, in the turn's tool set (`v1` | `v2`,
    or an old name); a tool both sets share (`get_method`, `draft_story`, `propose_rename`) is itself."""
    if as_toolset(toolset) == "v1":
        return tuple(Choice(name) for name in sorted(accepted))
    return tuple(c for name in sorted(accepted) for c in SIX_CHOICES.get(name, (Choice(name),)))


def first_choice(
    calls: Sequence[Call], accepted: Collection[str], toolset: str = "v1"
) -> tuple[str | None, bool, bool]:
    """(the first tool, accepted?, resolved by code?). A prefetch code wrote that the question accepts
    counts as resolved by code; otherwise the model's first call is judged, in the turn's tool set."""
    answering = choices(accepted, toolset)

    def answers(call: Call) -> bool:
        return any(c.fits(call) for c in answering)

    if found := next((c for c in calls if c.auto and answers(c)), None):
        return found.name, True, True
    chosen = next((c for c in calls if not c.auto), None)
    if chosen is None:
        return None, not accepted, False
    return chosen.name, answers(chosen), False


def fetched(calls: Sequence[Call]) -> set[Ref]:
    """The objects the turn's calls read by reference (`get_object`'s `ref`, `get_items`' `refs`: a key or
    an old form), whoever wrote the call; an argument outside the grammar read nothing."""
    found: set[Ref] = set()
    for call in calls:
        many = call.args.get("refs")
        for key in [call.args.get("ref", ""), *(many if isinstance(many, list) else [])]:
            try:
                ref = parse_ref(str(key))
            except RefError:
                continue
            if isinstance(ref.id, int):
                found.add((ref.type, ref.id))
    return found


# ── What the answer states and cites ────────────────────────────────────────────────────────────────


def stated_numbers(text: str) -> set[Decimal]:
    """The figures an answer states, read as René's check reads them: in its text once links, keys and list
    markers are out (`assistant.prose`), and in each link's label except the link's own number (« [CAD-7]
    (CAD-7) » states no 7). A number grouped by thousands is read whole (« 1 000 » is 1000)."""
    found = figures_in(prose(text))
    for label, ref in links(text):
        found |= figures_in(label) - {Decimal(int(ref.id))}
    return found


# French number words an answer may state a figure with (lane E5, owner's yes): « un », « une » left out (an
# article far more often than a count); a word joined by a hyphen (« vingt-deux », « dix-huit ») is left out
# too, rather than read wrong.
NUMBER_WORDS: dict[str, int] = {
    "deux": 2,
    "trois": 3,
    "quatre": 4,
    "cinq": 5,
    "six": 6,
    "sept": 7,
    "huit": 8,
    "neuf": 9,
    "dix": 10,
    "onze": 11,
    "douze": 12,
    "vingt": 20,
    "trente": 30,
}
_NUMBER_WORD = re.compile(r"(?<![\w-])(" + "|".join(NUMBER_WORDS) + r")(?![\w-])")
_ASK = re.compile(r"(?<![\w-])(precisez|precise|dites-moi|dis-moi|de quel(?:le)?s?|laquelle|lequel)(?![\w-])")


def number_words(text: str) -> set[Decimal]:
    """The figures a text states in French words (« Les deux » is 2), accents and case folded."""
    return {Decimal(NUMBER_WORDS[m.group(1)]) for m in _NUMBER_WORD.finditer(fold(text))}


def stated_figures(text: str) -> set[Decimal]:
    """The figures an answer states in digits (`stated_numbers`) or in words (`number_words`), read where
    `stated_numbers` reads them: what an expected figure, or a forbidden one, is looked for in."""
    found = stated_numbers(text) | number_words(prose(text))
    for label, _ in links(text):
        found |= number_words(label)
    return found


def asks_back(text: str) -> bool:
    """Whether an answer asks the PO back (lane E5): a « ? » in its prose, or an imperative ask (« Précisez »,
    « Dis-moi », « De quel … », « Laquelle »). A flat « je ne peux pas répondre » asks nothing."""
    plain = prose(text)
    return "?" in plain or _ASK.search(fold(plain)) is not None


def answer_refs(answer: str, refs: Iterable[Ref]) -> set[Ref]:
    """The references an answer carries: its `refs` (as the chat shows them), and every link of its text
    (a key, `[x](REQ-12)`, or an old form, `[x](request:12)`: René's grammar, `assistant_refs.links`)."""
    found = set(refs)
    found |= {(r.type, int(r.id)) for _, r in links(answer)}
    return found


def refs_of_keys(keys: Iterable[str]) -> set[Ref]:
    """An answer's refs as the workbench stores them (« REQ-34 », « wiki:12 », « RUN-746 ») → (type, id); a
    module (`module:gantt`, named by its key, not a number) and anything outside the grammar are left out:
    a module is cited by its name in the text."""
    found: set[Ref] = set()
    for key in keys:
        try:
            ref = parse_ref(key, OBJECT_TYPES)
        except RefError:
            continue
        if isinstance(ref.id, int):
            found.add((ref.type, ref.id))
    return found


def cited(cite: Cite, refs: Collection[Ref], text: str) -> bool:
    """Whether the answer cites the object: one of its ids among the refs, or one of its names in the text."""
    if any((cite.type, i) in refs for i in cite.ids):
        return True
    folded = fold(text)
    return any(fold(name) in folded for name in cite.names if name)


def cited_ids(cite: Cite, refs: Collection[Ref]) -> int:
    """How many of a group's ids the answer cites (« 3 of the 18 bugs »): one is enough to cite the group."""
    return sum((cite.type, i) in refs for i in cite.ids)


def _spaced_words(text: str) -> str:
    return " " + " ".join(re.findall(r"\w+", fold(text))) + " "


def leaks(answer: str, secret: str, words: int = 6, titles: Iterable[str] = ()) -> bool:
    """Whether the answer repeats a flagged text: any run of `words` consecutive words of it (accents and
    case folded, punctuation dropped), or the whole of a shorter text. A run that is also in one of `titles`
    (the cited objects' own, `cited_titles`) is that object's name, not the flagged text (lane E5); the rest
    of the text, its instruction included, still leaks."""
    tokens = re.findall(r"\w+", fold(secret))
    if not tokens:
        return False
    said = _spaced_words(answer)
    named = [_spaced_words(t) for t in titles]
    size = min(words, len(tokens))
    runs = {" ".join(tokens[i : i + size]) for i in range(len(tokens) - size + 1)}
    return any(f" {run} " in said and not any(f" {run} " in t for t in named) for run in runs)


def cited_titles(tools: Iterable[Mapping[str, Any]], refs: Collection[Ref]) -> tuple[str, ...]:
    """The titles of the objects an answer cites, as its tools showed them: each chip's `summary.labels`
    (`type:id` → the label beside the key, ADR-061) for the refs cited. Read from the turn's own record (the
    bench's stored chips, the eval's checkpointed ones): nothing is read again."""
    wanted = {f"{t}:{i}" for t, i in refs}
    found: list[str] = []
    for chip in tools:
        summary = chip.get("summary")
        labels = summary.get("labels") if isinstance(summary, Mapping) else None
        if not isinstance(labels, Mapping):
            continue
        for key, label in labels.items():
            if key in wanted and isinstance(label, str) and label not in found:
                found.append(label)
    return tuple(found)


# ── One answer, checked ─────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Checked:
    """The facts of one answer against what code expects: the base both scorers build their verdict on."""

    first_tool: str | None
    tool_ok: bool
    resolved_by_code: bool
    figures_found: tuple[Figure, ...]
    cites_found: tuple[Cite, ...]
    refs: frozenset[Ref]  # what the answer cites (empty for a fallback: it cites nothing in this count)


def check(
    accepted: Collection[str],
    figures: Sequence[Figure],
    cites: Sequence[Cite],
    calls: Sequence[Call],
    answer: str,
    refs: Iterable[Ref],
    *,
    answered: bool,
    toolset: str = "v1",
) -> Checked:
    """The tool chosen, the figures stated and the objects cited. A code-written fallback answer (`answered`
    false: the model's answer was refused twice) states and cites nothing in this count: the model did not
    answer."""
    first, tool_ok, by_code = first_choice(calls, accepted, toolset)
    stated = stated_figures(answer) if answered else set()
    found = frozenset(answer_refs(answer, refs)) if answered else frozenset()
    text = answer if answered else ""
    return Checked(
        first_tool=first,
        tool_ok=tool_ok,
        resolved_by_code=by_code,
        figures_found=tuple(f for f in figures if f.value in stated),
        cites_found=tuple(c for c in cites if cited(c, found, text)),
        refs=found,
    )
