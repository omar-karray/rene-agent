"""How every reader sees a feedback's needs (analysis v2, ADR-057, ADR-059, plan §13-14). Pure: no I/O.

Since v2 a feedback holds 0-6 needs (`feedback_need`), each a `feature` or a `bug`, each grounded against the
product's documentation (`resolution`). The readers downstream (Reach, triage, Flux, the counts, the outcome,
René's tools) used to read one kind per feedback (`feedback.kind`); they now read the needs, through the few
rules below, so a feedback that asks for one thing and reports a defect in another counts under both, each in
the request it backs.

- **Open need.** A need the backlog may still have to answer: `resolution` in `vocabulary.REQUESTABLE`
  (`known_limit`, `defect`, `new`) or NULL (not grounded yet: nothing says the documentation answers it). A
  need the documentation answers (`exists`: a how-to question; `shipped`: already released) is not a request
  and counts nowhere a request counts.
- **The kinds a feedback counts under** (`feedback_kinds`): its own `feedback.kind` (derived by the reading,
  today's vocabulary) and the kind of each open need (`feature` → `feature_request`, `bug` → `bug`). Flux's
  kind filter and René's counts by kind read this: a feedback with a bug need and a feature need is in both.
  `mixed` (`is_mixed`) is that case: open needs of both kinds.
- **The kind of one evidence row** (`evidence_kind`): a feedback backs a request through its needs placed in
  that request (`feedback_need.request_id`, `requests.evidence.derived_evidence`), so its kind *in that
  request* is theirs, not the feedback's: a bug need in a bug request is a bug report there, the same
  feedback's feature need makes it a feature ask in the feature request. Reach (`scoring.partition_evidence`)
  and triage (`triage.triage`) read this kind. Evidence of no need (rows written before v2) keeps the
  feedback's kind, so both pipelines read right until the cutover.

A feedback counted once per request is the evidence table's own key, `(request_id, feedback_id)`: two needs of
one feedback in one request are one row, one account for Reach.
"""

from collections.abc import Iterable
from dataclasses import dataclass

from app.domain.vocabulary import REQUESTABLE, FeedbackKind, NeedKind, Resolution

# A need's kind in the feedback vocabulary the readers count with (the reading's own mapping,
# `analysis.reading.check.KIND_OF_NEED`).
FEEDBACK_KIND_OF_NEED: dict[NeedKind, FeedbackKind] = {"feature": "feature_request", "bug": "bug"}
# What a feedback whose needs the documentation all answers is (plan §14: all exists/shipped → question).
ANSWERED: FeedbackKind = "question"


@dataclass(frozen=True)
class NeedFacts:
    """What the readers need of one need: its kind and what grounding said of it."""

    kind: NeedKind
    resolution: Resolution | None  # None: not grounded yet


def is_open(resolution: Resolution | None) -> bool:
    """Still to build or fix: requestable, or not grounded yet. `exists` and `shipped` are answered."""
    return resolution is None or resolution in REQUESTABLE


def open_kinds(needs: Iterable[NeedFacts]) -> tuple[NeedKind, ...]:
    """The distinct kinds of the open needs, `feature` before `bug`."""
    kinds = {n.kind for n in needs if is_open(n.resolution)}
    return tuple(k for k in FEEDBACK_KIND_OF_NEED if k in kinds)


def is_mixed(needs: Iterable[NeedFacts]) -> bool:
    """A feature asked and a defect reported in one message, both still open: the API's « mixed »."""
    return len(open_kinds(needs)) > 1


def feedback_kinds(kind: FeedbackKind | None, needs: Iterable[NeedFacts]) -> tuple[FeedbackKind, ...]:
    """Every kind the feedback counts under: its own, then its open needs' (distinct, in that order). Empty
    for a feedback not read yet (no kind, no need)."""
    found: list[FeedbackKind] = [] if kind is None else [kind]
    found += [FEEDBACK_KIND_OF_NEED[k] for k in open_kinds(needs)]
    return tuple(dict.fromkeys(found))


def evidence_kind(feedback_kind: FeedbackKind | None, needs: Iterable[NeedFacts]) -> FeedbackKind | None:
    """The kind of a feedback as evidence of one request, from its needs placed in that request:
    `feature_request` when one of them is an open feature need, else `bug` when one is an open bug need, else
    `question` (the documentation answers them all: not a request). No need in the request (evidence written
    before v2): the feedback's own kind."""
    needs = tuple(needs)
    if not needs:
        return feedback_kind
    kinds = open_kinds(needs)
    if not kinds:
        return ANSWERED
    return FEEDBACK_KIND_OF_NEED[kinds[0]]  # `feature` first: an ask in its request is never a bug report
