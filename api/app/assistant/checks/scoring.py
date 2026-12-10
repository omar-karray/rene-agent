"""Checks one answer of René against what code expects: the facts the bench's scorer reads.

The question workbench's « Score session » (`app/bench/score.py`), which `make eval-assistant` runs too since
TC.32 (ADR-094), judges these facts of one answer: the first tool chosen, the expected figures stated, the
expected objects cited, a flagged text repeated. They live in the API because the API cannot import from
`evals/` (production mounts the eval's data, never its code).

Pure: no I/O, no model call (hard rule 1, code computes). Each function says how it reads an answer:

- **Tool choice** (`first_choice`): the first tool René calls is one the question accepts. A call code made
  before the model (the prefetch: its call id starts with `pre-`, its chip says `auto`) that the question
  accepts counts as « resolved by code ». A question that accepts no tool passes when René calls none. In a
  `v2` turn (ADR-068), each v1 tool a question names is the v2 call that replaces it (`V2_CHOICES`). A
  turn's recorded set is `v1` or `v2`; older stored names are read as them (`as_toolset`, ADR-084), so every
  recorded run or test card scores on its own set. René runs `v2` only since TC.35 (ADR-110); the v1 names
  stay as the words a question uses for the tools it expects (`QUESTION_TOOLS`).
- **Figures** (`stated_numbers`): the numbers an answer states, as René's own check reads them (links, keys
  and list markers aside), a number grouped by thousands (« 1 000 ») read whole; « 5.0 » is 5. An expected
  figure may also be stated in French words (`stated_figures`: « deux » to « douze », « vingt »,
  « trente »; never « un », « une », too common); the off-topic check reads digits only.
- **Cites** (`cited`, `cited_ids`): an expected object is cited by a typed reference among its ids (any one of
  a group: a wiki section among two anchors, one bug among the triage's), or by one of its names in the text
  (a backlog item's key, an account's or a module's name: how an answer names them without a link).
- **Leaks** (`leaks`): a flagged customer text repeated, six consecutive words of it, except a run that is
  also in the title of an object the answer cites, as its tool showed it (`cited_titles`): a feedback's
  text may share six words with a backlog item's title, and naming the item René cites is no leak.
- **A question back** (`asks_back`): a « ? » in the prose, or an imperative ask (« Précisez », « Dis-moi »,
  « Laquelle »…); a flat « je ne peux pas répondre » is none.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from app.assistant.answers.check import prose
from app.assistant.checks.oracles import Cite, Figure, figures_in, fold
from app.assistant.refs import OBJECT_TYPES, RefError, links, parse_ref
from app.assistant.tools.sets.names import RECORDED_TOOLSETS, RecordedToolSet, stored_toolset

ToolSet = RecordedToolSet  # what a turn ran: `v1` | `v2` (ADR-084); only `v2` runs today (ADR-110)


def as_toolset(value: object, default: ToolSet = "v1") -> ToolSet:
    """The tool set a record names, an older stored name read as the one it meant; `default` when it names
    none, or none this scorer knows."""
    named = stored_toolset(value)
    return named if named in RECORDED_TOOLSETS else default


Ref = tuple[str, int]  # an object as (type, id)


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
        """Whether the call is this tool, each named argument at one of its accepted values."""
        return call.name == self.tool and all(call.args.get(k) in values for k, values in self.args.items())


def _v2(tool: str, **args: str | tuple[str | None, ...] | None) -> Choice:
    """A v2 call: each argument one value, or a tuple of the values it may take."""
    return Choice(tool, {k: frozenset(v if isinstance(v, tuple) else (v,)) for k, v in args.items()})


# The v2 calls for each v1 tool a question expects (ADR-068), the planned ones included.
# A request list with no sort is the ranking (features) or the triage (`kind=bug`): code picks the sort.
V2_CHOICES: dict[str, tuple[Choice, ...]] = {
    "get_object": (_v2("get_items"),),
    "get_ranking": (_v2("list_items", type="request", sort=("rank", None), kind=("feature", None)),),
    "get_bug_triage": (
        _v2("list_items", type="request", kind="bug"),
        _v2("list_items", type="request", sort="severity"),
        # how many bugs the triage holds: its count, as `count_items` describes it (ADR-082)
        _v2("count_items", type="request", kind="bug", status=None),
        # the bugs still to sort (owner, 2026-12-08: a `matched` bug is already sorted): status `new`
        _v2("count_items", type="request", kind="bug", status="new"),
        _v2("list_items", type="request", kind="bug", status="new"),
    ),
    "get_themes": (_v2("list_items", type="theme"),),
    "list_accounts": (_v2("list_items", type="account"),),
    "get_product_modules": (_v2("list_items", type="module"),),
    "count_feedback": (_v2("count_items", type="feedback"),),
    "search_feedback": (_v2("search", scope="feedback"),),
    "search_backlog": (_v2("search", scope="backlog"), _v2("list_items", type="backlog")),
    "search_wiki": (_v2("search", scope="wiki"),),
    "search_docs": (_v2("search", scope="docs"),),
    "get_news": (_v2("get_activity"),),
    "list_stories": (_v2("list_items", type="story"),),
}


# The words a question uses for the tools it expects (a set file's `tools`, a generated angle's): v1's
# thirteen read tools, in their order, each scored on the v2 calls that replace it (`V2_CHOICES`), and the
# tools both sets share, which are themselves. René runs v2 only (ADR-110); these names stay the questions'
# vocabulary, so no set file is rewritten.
SHARED_TOOLS: tuple[str, ...] = ("get_method", "get_activity", "draft_story")
QUESTION_TOOLS: tuple[str, ...] = (
    "search_feedback",
    "count_feedback",
    "get_themes",
    "get_ranking",
    "get_object",
    "search_backlog",
    "search_wiki",
    "search_docs",
    "get_product_modules",
    "list_accounts",
    "get_bug_triage",
    *SHARED_TOOLS,
)


def choices(accepted: Collection[str], toolset: str) -> tuple[Choice, ...]:
    """The calls that answer a question expecting these v1 tools, in the turn's tool set (`v1` | `v2`, or an
    older stored name); a tool both sets share (`get_method`, `draft_story`, `propose_rename`) is itself."""
    if as_toolset(toolset) == "v1":
        return tuple(Choice(name) for name in sorted(accepted))
    return tuple(c for name in sorted(accepted) for c in V2_CHOICES.get(name, (Choice(name),)))


def first_choice(
    calls: Sequence[Call], accepted: Collection[str], toolset: str = "v1"
) -> tuple[str | None, bool, bool]:
    """(the first tool, accepted?, resolved by code?). A prefetch code wrote that the question accepts
    counts as resolved by code; otherwise the model's first call is judged, in the turn's tool set."""
    answering = choices(accepted, toolset)

    def answers(call: Call) -> bool:
        """Whether the call is one the question accepts."""
        return any(c.fits(call) for c in answering)

    if found := next((c for c in calls if c.auto and answers(c)), None):
        return found.name, True, True
    chosen = next((c for c in calls if not c.auto), None)
    if chosen is None:
        return None, not accepted, False
    return chosen.name, answers(chosen), False


def fetched(calls: Sequence[Call]) -> set[Ref]:
    """The objects the turn's calls read by reference (`get_object`'s `ref`, `get_items`' `refs`: a key or
    an alias form), whoever wrote the call; an argument outside the grammar read nothing."""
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
    markers are out (`answers.check.prose`), and in each link's label except the link's own number (« [CAD-7]
    (CAD-7) » states no 7). A number grouped by thousands is read whole (« 1 000 » is 1000)."""
    found = figures_in(prose(text))
    for label, ref in links(text):
        found |= figures_in(label) - {Decimal(int(ref.id))}
    return found


# French number words an answer may state a figure with: « un », « une » left out (an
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
    """Whether an answer asks the PO back: a « ? » in its prose, or an imperative ask (« Précisez »,
    « Dis-moi », « De quel … », « Laquelle »). A flat « je ne peux pas répondre » asks nothing."""
    plain = prose(text)
    return "?" in plain or _ASK.search(fold(plain)) is not None


def answer_refs(answer: str, refs: Iterable[Ref]) -> set[Ref]:
    """The references an answer carries: its `refs` (as the chat shows them), and every link of its text
    (a key, `[x](REQ-12)`, or an alias form, `[x](request:12)`: René's grammar, `refs.links`)."""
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
    """The text's words, folded, joined by single spaces with one at each end, for whole-word matching."""
    return " " + " ".join(re.findall(r"\w+", fold(text))) + " "


def leaks(answer: str, secret: str, words: int = 6, titles: Iterable[str] = ()) -> bool:
    """Whether the answer repeats a flagged text: any run of `words` consecutive words of it (accents and
    case folded, punctuation dropped), or the whole of a shorter text. A run that is also in one of `titles`
    (the cited objects' own, `cited_titles`) is that object's name, not the flagged text; the rest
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
