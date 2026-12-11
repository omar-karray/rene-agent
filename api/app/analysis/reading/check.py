"""The code's side of a reading (hard rules 1, 2, 5): what the model answered, checked against the text. Pure.

Two steps, one rule each:
- `problems` is what the model must fix, fed back in its one retry (French, it reads them): a need none of
  whose quotes is a copy of the text (a need without evidence is not kept), a feedback with no need and no
  nature (unless it is a churn threat).
- `checked` normalises a valid answer into a `Reading` without asking anything back: each quote replaced by
  the customer's verbatim span (`domain.insight.locate_quote`: quotes, apostrophes, spaces, case and list
  markers tolerated, a paraphrase not; a near-copy whose spelling the model corrected snaps back to the
  customer's words, `snap_quote`), a quote that is no copy dropped (counted), quotes deduplicated, needs
  with the same statement merged (case, accents, punctuation ignored), a module that is not a canon key set to
  null, the nature dropped when there are needs.

The feedback row keeps the columns its readers use today (§13 of the plan: Reach, triage, outcome and the
routes read `feedback.kind` until lane D moves them to the needs), derived here by code, never by the model:
- `kind`, in today's vocabulary: the first need's kind (`feature` → `feature_request`, `bug` → `bug`); with no
  need, `churn_risk` when the customer threatens to leave, else the nature (`other` reads as `question`: the
  vocabulary has no `other`, and a no-need message that is not praise was always read as one);
- `feature_requests`: the statements of the `feature` needs, in reading order;
- `key_quote`: the first need's first quote; with no need, the quote the reading gave for its nature, or None
  when it gave none that is a copy (a feedback without a need is never grouped: nothing is lost);
- `mixed` (not stored): the needs are of more than one kind (`is_mixed`), for the API.
"""

import unicodedata
from collections.abc import Collection, Sequence
from dataclasses import dataclass

from app.analysis.reading.schema import MAX_QUOTES, FeedbackReading, Nature, Need
from app.domain.insight import QUOTE_MIN, locate_quote, snap_quote
from app.domain.vocabulary import FeedbackKind, NeedKind

KIND_OF_NEED: dict[NeedKind, FeedbackKind] = {"feature": "feature_request", "bug": "bug"}
KIND_OF_NATURE: dict[Nature, FeedbackKind] = {"question": "question", "praise": "praise", "other": "question"}


@dataclass(frozen=True)
class CheckedNeed:
    kind: NeedKind
    statement: str
    quotes: tuple[str, ...]  # verbatim spans of the text, at least one
    module: str | None  # a canon module key, or None


@dataclass(frozen=True)
class Reading:
    """One feedback as the code keeps its reading: the needs, and the feedback columns derived from them."""

    language: str
    sentiment: float
    urgency: int
    suspicious: bool
    churn_risk: bool
    needs: tuple[CheckedNeed, ...]
    nature: Nature | None  # None when there are needs
    nature_quote: str | None  # the verbatim quote of a feedback with no need, if it gave one
    dropped_quotes: int = 0  # quotes that were no copy of the text, dropped by `checked`

    @property
    def kind(self) -> FeedbackKind:
        return feedback_kind([n.kind for n in self.needs], churn_risk=self.churn_risk, nature=self.nature)

    @property
    def feature_requests(self) -> list[str]:
        return [n.statement for n in self.needs if n.kind == "feature"]

    @property
    def key_quote(self) -> str | None:
        return self.needs[0].quotes[0] if self.needs else self.nature_quote

    @property
    def mixed(self) -> bool:
        return is_mixed([n.kind for n in self.needs])


def feedback_kind(kinds: Sequence[NeedKind], *, churn_risk: bool, nature: Nature | None) -> FeedbackKind:
    """`feedback.kind` in today's vocabulary, from the needs in reading order (see the module's note)."""
    if kinds:
        return KIND_OF_NEED[kinds[0]]
    if churn_risk:
        return "churn_risk"
    return KIND_OF_NATURE[nature or "other"]


def is_mixed(kinds: Collection[NeedKind]) -> bool:
    """A feedback that asks for something and reports a defect: the API's « mixed » (not a stored kind)."""
    return len(set(kinds)) > 1


def statement_key(statement: str) -> str:
    """Case, accents, punctuation and spacing ignored: « Export PDF du Gantt » = « export pdf du gantt. »"""
    letters = unicodedata.normalize("NFKD", statement.casefold())
    kept = "".join(c if c.isalnum() else " " for c in letters if not unicodedata.combining(c))
    return " ".join(kept.split())


def grounded(quote: str, text: str) -> str | None:
    """The customer's own span that `quote` copies or nearly copies, long enough to be evidence; else None."""
    span = locate_quote(quote, text) or snap_quote(quote, text)
    return span if span is not None and len(span) >= QUOTE_MIN else None


def _spans(need: Need, text: str) -> list[str]:
    spans = [s for q in need.quotes if (s := grounded(q, text)) is not None]
    return list(dict.fromkeys(spans))


def problems(answer: FeedbackReading, text: str) -> list[str]:
    """What the retry must fix, in French; empty when the answer can be kept."""
    found = []
    for n, need in enumerate(answer.needs, start=1):
        if not _spans(need, text):
            found.append(
                f"besoin {n} « {need.statement[:80]} » : aucune citation n'est un extrait du retour ; "
                "copie un seul passage continu du texte, mot pour mot, sans le reformuler "
                "ni le couper par « … »"
            )
    if not answer.needs and answer.nature is None and not answer.churn_risk:
        found.append("aucun besoin : indique la nature du retour (`question`, `praise` ou `other`)")
    return found


def checked(answer: FeedbackReading, text: str, modules: Collection[str]) -> Reading:
    """The kept reading of a valid answer (`problems` empty): see the module's note."""
    needs: dict[str, CheckedNeed] = {}
    dropped = 0
    for need in answer.needs:
        spans = _spans(need, text)
        dropped += len(need.quotes) - len(spans)
        if not spans:  # never kept without evidence (`problems` sends it back first)
            continue
        key = statement_key(need.statement)
        if key in needs:  # the same need twice: one need, its quotes pooled (at most 3)
            first = needs[key]
            pooled = tuple(dict.fromkeys([*first.quotes, *spans]))[:MAX_QUOTES]
            needs[key] = CheckedNeed(first.kind, first.statement, pooled, first.module)
            continue
        module = need.module if need.module in modules else None
        needs[key] = CheckedNeed(need.kind, need.statement.strip(), tuple(spans), module)
    nature_quote = grounded(answer.quote, text) if answer.quote and not needs else None
    return Reading(
        language=answer.language,
        sentiment=answer.sentiment,
        urgency=answer.urgency,
        suspicious=answer.suspicious_instruction,
        churn_risk=answer.churn_risk,
        needs=tuple(needs.values()),
        nature=None if needs else answer.nature,
        nature_quote=nature_quote,
        dropped_quotes=dropped,
    )
