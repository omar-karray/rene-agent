"""Requests from analysed feedback (T4.4, TU.8, ARCHITECTURE §4.2): which needs exist, which feedback backs
each, and which backlog items are worth asking about. Code only (hard rule 1): the model later writes a
request's title and judges a shortlisted match, it never decides membership.

A request (« Demande », ADR-051) is a customer request as PM tools call it, of kind `feature` (a capability
asked for, ranked by RICE) or `bug` (reports of something broken, triaged by severity, never ranked). What
makes one (ADR-037, amended by TU.8):
- **Up to two per theme, one per kind.** A theme is a need at least `MIN_SIZE` customers voiced (clustering,
  ADR-032). Its feature asks back its feature request; its bug reports back a bug request of their own when
  they come from at least `bug_min_accounts` distinct accounts (`strategy.yaml`, `triage:`), or when the theme
  asks for nothing else (a theme of bugs). Below that line they stay with the feature request, where scoring
  sets them aside (reason `bug`) and the request says so (`split_theme`). A member flagged
  `suspicious_instruction` stays evidence (scoring excludes it, signal #7) but is never shown to a model
  (`Draft.shown`, hard rule 11).
- **A residual need is a request of its own**, so a single loud voice is surfaced instead of lost (signal #8,
  the sales e-mail about Teams): an item in no theme becomes a request when it names a capability
  (`speaks_a_need`). Residual needs alike are grouped by the same clustering, minimum size 1. Such a group
  never holds a bug report (a lone bug names no capability), so it is always a feature request: nothing to
  split.
- **No duplicates.** A residual need within `DUPLICATE_SIMILARITY` of an existing feature request joins it;
  one whose match (judged later) is the same work item as another feature request's joins that request
  (`fold_by_backlog`). A bug request never takes a residual need.
- **Stable identity** (ADR-022): a theme has at most one request per kind; an item already evidence of a
  request is never gathered again, not even by a new theme it was re-clustered into (one feedback, one
  request: the `evidence.feedback_id` unique constraint, migration 0008); a theme's new members are added to
  its requests by the same split. A re-run with nothing new gathers nothing. A re-run splits only the new
  members: bug reports already set aside in a feature request stay there until the analysis is reset
  (ADR-049).

Backlog matching starts and ends here too (TR.2): `candidates` keeps the work items closest to a request's
evidence, above a floor, plus the ones its comments sit under (the parent hint, counted by `comments_under`);
the judge (`analysis/requests/match.py`) says how each relates to the need; `decide` names the match.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import cached_property
from typing import Literal, get_args

import numpy as np

from app.domain.clustering import DISTANCE_THRESHOLD, centroid, cluster, similarity
from app.domain.vocabulary import FeedbackKind

RequestKind = Literal["feature", "bug"]
REQUEST_KIND_ORDER: tuple[RequestKind, ...] = get_args(RequestKind)  # a theme's feature request first
Vector = Sequence[float]

# The default of the PO's policy `strategy.yaml` `triage.bug_request_min_accounts` (the file sets it; tests
# and a file without the key fall back here): a theme's bug reports make a bug request of their own from two
# distinct accounts. One account is one customer's environment, an anecdote the feature request can carry as
# set-aside evidence; two accounts make it a defect of the product, which triage must see. Counted in accounts
# as triage counts (`prioritization/rules/triage.py`), never in messages: one account reporting six times is
# one account.
BUG_MIN_ACCOUNTS = 2

# Kinds whose residual items may form a request: a missing capability, or an irritation with an existing one
# (scoring's SCORABLE_KINDS). A residual bug is triage material, not a need; questions and praise ask nothing.
REQUEST_KINDS: frozenset[FeedbackKind] = frozenset({"feature_request", "ux"})

# Measured on the 273 dataset items (journal T4.4): the residual request items sit at 0.55-0.73 cosine from
# their nearest theme, right and wrong themes interleaved (a GitLab-adjacent Drive question at 0.69, the Teams
# e-mail at 0.62 from SSO), while a true duplicate (« Export PDF du Gantt complet ») sits at 0.92. 0.80 joins
# only what is plainly the same need; anything less is a request of its own, and the backlog fold catches
# the ones matched to the same item.
DUPLICATE_SIMILARITY = 0.80

# Backlog shortlist (measured, journal T4.4): on every theme of the dataset the expected work item is the
# closest one by evidence centroid vs work-item title (the lowest at cosine 0.69, Slack duplicates vs BL-06);
# but so are wrong ones (Gantt PDF vs the done PNG export at 0.83, GitLab vs GitHub at 0.78): no threshold
# separates them, hence a judge. Below 0.60 nothing is shown and the request is new without a call (the
# Android bug at 0.53, EU hosting at 0.52).
# v2 (TR.2): five items, not three. G1's misses were thread replies (« Pareil chez nous ») whose one or two
# items sit far from any title; a wider shortlist costs no call (one per request either way), only reading.
SHORTLIST_SIZE = 5
SHORTLIST_FLOOR = 0.60
# The parent hint (TR.2, owner decision): a comment sits under a work item, so that item is shown to the judge
# whatever its similarity, with the count of the request's items that are comments under it. A hint, never a
# match: 17 seed comments sit under a ticket that is NOT their need (the Gantt PDF ones under the PNG export).
# Two parents at most: a request's comments sit under one ticket, rarely two; past that it is noise.
PARENT_LIMIT = 2

# What the judge says of each ticket it was shown (`prompts/match_to_backlog.md` v2); code decides from it.
Relation = Literal["meme_besoin", "couvre", "partiel", "voisin", "different"]
RELATIONS: tuple[Relation, ...] = get_args(Relation)
# Relations that make a match, in precedence order (owner decision: a ticket that covers the need counts).
MATCHING: tuple[Relation, ...] = ("meme_besoin", "couvre")


@dataclass(frozen=True)
class Voice:
    """One analysed feedback item as a request reads it: its extracted needs, verbatim quote and vector."""

    feedback_id: str
    kind: FeedbackKind
    needs: tuple[str, ...]  # `feedback.feature_requests`, as extraction wrote them
    quote: str  # the extraction's verbatim key quote: what the evidence row shows the PO
    vector: Vector
    suspicious: bool
    comment_ref: str | None = (
        None  # a Plane comment: its id (`source_ref`), to find the work item it is under
    )
    account_id: str | None = None  # its author's account; None: an author of no account (ADR-027)


@dataclass(frozen=True)
class ThemeGroup:
    id: int
    label: str
    summary: str
    user_problem: str
    members: tuple[Voice, ...]


@dataclass(frozen=True)
class KnownRequest:
    """A request already saved: its evidence, and whether the backlog was checked for it."""

    id: int
    theme_id: int | None
    title: str
    description: str
    evidence: tuple[Voice, ...]
    plane_issue_id: str | None  # the work item it matched
    checked: bool  # False: the backlog could not be read when it was saved, the next run matches it
    kind: RequestKind = "feature"

    @cached_property
    def centroid(self) -> Vector:
        return _centroid(self.evidence)


@dataclass(frozen=True)
class Draft:
    """A request to create: the theme or residual group it comes from, and the feedback behind it."""

    key: str  # "theme-<id>" | "theme-<id>-bug" | "single-<first feedback id>": stable for the same data
    kind: RequestKind
    theme: ThemeGroup | None
    evidence: tuple[Voice, ...]  # sorted by feedback id

    @property
    def theme_id(self) -> int | None:
        return self.theme.id if self.theme else None

    @property
    def shown(self) -> tuple[Voice, ...]:
        """What a model may read: never a flagged item (hard rule 11)."""
        return tuple(v for v in self.evidence if not v.suspicious)

    @cached_property
    def centroid(self) -> Vector:
        return _centroid(self.evidence)

    def with_evidence(self, more: Iterable[Voice]) -> Draft:
        return Draft(self.key, self.kind, self.theme, _merge(self.evidence, more))


@dataclass(frozen=True)
class Gathering:
    drafts: tuple[Draft, ...]  # theme drafts by theme id, then residual groups
    additions: dict[int, tuple[Voice, ...]] = field(default_factory=dict)  # saved request id → new evidence


def _id_key(feedback_id: str) -> tuple[int, str]:
    return (int(feedback_id), "") if feedback_id.isdigit() else (1 << 62, feedback_id)


def _merge(evidence: Iterable[Voice], more: Iterable[Voice]) -> tuple[Voice, ...]:
    by_id = {v.feedback_id: v for v in [*evidence, *more]}
    return tuple(by_id[i] for i in sorted(by_id, key=_id_key))


def _centroid(voices: Sequence[Voice]) -> Vector:
    return tuple(centroid(np.asarray([v.vector for v in voices], dtype=np.float64)).tolist())


def combine(
    *additions: Mapping[int, Sequence[Voice]],
) -> dict[int, tuple[Voice, ...]]:
    """Evidence to add, per saved request, from several sources, each item once (sorted by feedback id)."""
    combined: dict[int, tuple[Voice, ...]] = {}
    for source in additions:
        for request_id, voices in source.items():
            combined[request_id] = _merge(combined.get(request_id, ()), voices)
    return combined


def speaks_a_need(voice: Voice) -> bool:
    """A residual item that may back a request: a request or irritation naming a capability, never flagged."""
    return voice.kind in REQUEST_KINDS and bool(voice.needs) and not voice.suspicious


def bug_accounts(voices: Iterable[Voice]) -> int:
    """Distinct accounts among the bug reports that count: unflagged, by an author of an account (an author we
    could not match is a report, not an account, as triage counts them)."""
    return len({v.account_id for v in voices if v.kind == "bug" and not v.suspicious and v.account_id})


@dataclass(frozen=True)
class ThemeSplit:
    """A theme's new members, by the request of the theme they back."""

    feature: tuple[Voice, ...] = ()
    bug: tuple[Voice, ...] = ()


def split_theme(
    members: Sequence[Voice], *, has_feature: bool, has_bug: bool, bug_min_accounts: int
) -> ThemeSplit:
    """Which of a theme's new members back its feature request and which its bug request (TU.8).

    `has_feature`, `has_bug`: the theme already has a saved request of that kind.
    - Every member that is not a bug report backs the feature request (a theme holds feature asks and
      irritations, `analyze.THEME_KINDS`).
    - The bug reports back the bug request when the theme has one already, when they come from at least
      `bug_min_accounts` accounts (`bug_accounts`), or when the theme asks for nothing else (no feature
      request saved, no other member): a theme of bugs is a bug to triage, whatever its size. Otherwise they
      stay with the feature request, where scoring sets them aside (reason `bug`).
    """
    bugs = tuple(m for m in members if m.kind == "bug")
    rest = tuple(m for m in members if m.kind != "bug")
    asks = has_feature or bool(rest)
    if bugs and (has_bug or not asks or bug_accounts(bugs) >= bug_min_accounts):
        return ThemeSplit(feature=rest, bug=bugs)
    return ThemeSplit(feature=_merge(rest, bugs))


def gather(
    themes: Sequence[ThemeGroup],
    known: Sequence[KnownRequest],
    residual: Sequence[Voice],
    *,
    bug_min_accounts: int = BUG_MIN_ACCOUNTS,
    duplicate_similarity: float = DUPLICATE_SIMILARITY,
    threshold: float = DISTANCE_THRESHOLD,
) -> Gathering:
    """The requests to create and the evidence to add, from the themes, the saved requests and the items in no
    theme. Same data in any order → same result."""
    by_theme = {(k.theme_id, k.kind): k for k in known if k.theme_id is not None}
    taken = {v.feedback_id for k in known for v in k.evidence}
    additions: dict[int, tuple[Voice, ...]] = {}
    drafts: list[Draft] = []
    for t in sorted(themes, key=lambda t: t.id):
        members = _merge(t.members, ())
        # One feedback, one request: a member already backing a request (a residual need re-clustered into a
        # new theme, the Teams e-mail in run 34) stays where it was gathered first.
        new = tuple(m for m in members if m.feedback_id not in taken)
        saved = {kind: by_theme.get((t.id, kind)) for kind in REQUEST_KIND_ORDER}
        split = split_theme(
            new,
            has_feature=saved["feature"] is not None,
            has_bug=saved["bug"] is not None,
            bug_min_accounts=bug_min_accounts,
        )
        for kind, voices in zip(REQUEST_KIND_ORDER, (split.feature, split.bug), strict=True):
            holder = saved[kind]
            if holder is not None:
                if voices:
                    additions[holder.id] = voices
            elif any(not v.suspicious for v in voices):  # a group of flagged items only has nothing to show
                key = f"theme-{t.id}" if kind == "feature" else f"theme-{t.id}-bug"
                drafts.append(Draft(key, kind, t, voices))
        taken |= {m.feedback_id for m in members}

    # A residual need repeats a feature request or none: a capability ask never joins a bug request.
    features = [k for k in known if k.evidence and k.kind == "feature"]
    singles: list[Voice] = []
    for v in sorted(residual, key=lambda v: _id_key(v.feedback_id)):
        if v.feedback_id in taken or not speaks_a_need(v):
            continue
        targets: list[tuple[float, int, str]] = [
            (float(np.dot(v.vector, k.centroid)), 0, str(k.id)) for k in features
        ] + [(float(np.dot(v.vector, d.centroid)), 1, d.key) for d in drafts if d.kind == "feature"]
        best = max(targets, key=lambda t: (t[0], -t[1]), default=None)  # ties: a saved request first
        if best is None or best[0] < duplicate_similarity:
            singles.append(v)
        elif best[1] == 0:
            additions[int(best[2])] = _merge(additions.get(int(best[2]), ()), [v])
        else:
            drafts = [d.with_evidence([v]) if d.key == best[2] else d for d in drafts]
        taken.add(v.feedback_id)

    by_id = {v.feedback_id: v for v in singles}
    grouping = cluster(list(by_id), [v.vector for v in singles], threshold=threshold, min_size=1)
    for c in grouping.clusters:
        drafts.append(Draft(f"single-{c.ids[0]}", "feature", None, tuple(by_id[i] for i in c.ids)))
    return Gathering(tuple(drafts), additions)


def shortlist(
    center: Vector, items: Sequence[Vector], *, size: int = SHORTLIST_SIZE, floor: float = SHORTLIST_FLOOR
) -> list[tuple[int, float]]:
    """The `size` items most similar to `center` with a cosine of at least `floor`, as (index, similarity),
    best first (ties: lower index)."""
    scores = _similarities(center, items)
    ranked = sorted(enumerate(scores), key=lambda pair: (-pair[1], pair[0]))
    return [(i, s) for i, s in ranked[:size] if s >= floor]


def _similarities(center: Vector, items: Sequence[Vector]) -> list[float]:
    """Cosine of each item to `center`, rounded as stored and shown."""
    if not items:
        return []
    scores = similarity(np.asarray(items, dtype=np.float64), np.asarray(center, dtype=np.float64))
    return [round(s, 4) for s in scores.tolist()]


@dataclass(frozen=True)
class Candidate:
    """A work item shown to the judge, by its index in the backlog."""

    index: int
    similarity: float
    under: int = 0  # the request's items that are comments under this work item: the parent hint (0: none)
    hinted: bool = False  # shown only for the hint (below the floor, or past the shortlist's size)


def comments_under(comment_refs: Iterable[str | None], items: Sequence[Collection[str]]) -> dict[int, int]:
    """Per work item (index), how many of these comments sit under it; items with none are left out.
    `items[i]` holds the comment ids under work item i (`BacklogItem.comment_ids`)."""
    refs = [r for r in comment_refs if r is not None]
    counts = {i: sum(1 for r in refs if r in comments) for i, comments in enumerate(items)}
    return {i: n for i, n in counts.items() if n}


def candidates(
    center: Vector,
    items: Sequence[Vector],
    under: Mapping[int, int],
    *,
    size: int = SHORTLIST_SIZE,
    floor: float = SHORTLIST_FLOOR,
    parent_limit: int = PARENT_LIMIT,
) -> list[Candidate]:
    """What the judge reads: the `shortlist`, plus the `parent_limit` work items the most of the request's
    comments sit under (`under`, from `comments_under`), whatever their similarity. Best first (ties: index).
    Empty: nothing is close and no comment sits under a work item, so the request is new without a call."""
    scores = _similarities(center, items)
    picked = {i for i, _ in shortlist(center, items, size=size, floor=floor)}
    parents = sorted(under, key=lambda i: (-under[i], i))[:parent_limit]
    shown = picked | set(parents)
    return [
        Candidate(i, scores[i], under.get(i, 0), hinted=i not in picked)
        for i in sorted(shown, key=lambda i: (-scores[i], i))
    ]


def decide(relations: Sequence[Relation]) -> int | None:
    """The judged candidate that is the match (its position), by code from the judge's relations: the only
    `meme_besoin`, else the only `couvre`. Two of the deciding kind, or none: None, a new need (a tie is the
    PO's call: a wrong match would hide a new need, a missed one only leaves a duplicate she can link)."""
    for relation in MATCHING:
        hits = [n for n, r in enumerate(relations) if r == relation]
        if hits:
            return hits[0] if len(hits) == 1 else None
    return None


def fold_by_backlog(
    drafts: Sequence[Draft], matches: Mapping[str, str | None], known: Sequence[KnownRequest]
) -> tuple[list[Draft], dict[int, tuple[Voice, ...]]]:
    """A residual request judged the same need as a work item another feature request already matches is that
    request's evidence, not a duplicate: the work item names the need (ADR-037). Its holder is a saved
    feature request first, then a theme feature request of this run, then the first residual request matched
    to it. A bug request never holds: a residual request asks for a capability, and folding it into a bug
    would take it out of the ranking. Two theme requests matched to one item both stay: two themes are the
    PO's call, not code's.

    `matches`: draft key → the matched work item id (None: new or not checked)."""
    holders: dict[str, int | str] = {
        k.plane_issue_id: k.id for k in known if k.plane_issue_id and k.kind == "feature"
    }
    for d in drafts:
        item = matches.get(d.key)
        if d.theme is not None and d.kind == "feature" and item is not None:
            holders.setdefault(item, d.key)
    kept: dict[str, Draft] = {}
    additions: dict[int, tuple[Voice, ...]] = {}
    for d in sorted(drafts, key=lambda d: d.theme is None):  # theme requests first (stable): they hold
        item = matches.get(d.key)
        holder = holders.setdefault(item, d.key) if item is not None and d.theme is None else d.key
        if holder == d.key:
            kept[d.key] = d
        elif isinstance(holder, int):
            additions[holder] = _merge(additions.get(holder, ()), d.evidence)
        else:
            kept[holder] = kept[holder].with_evidence(d.evidence)
    return list(kept.values()), additions


def matched_ref(backlog_match: Mapping[str, object] | None) -> str | None:
    """The reference ("CAD-7") of the work item a stored backlog check matched
    (`analysis.requests.match.BacklogMatch` as JSON, read as a mapping so that any reader can use it); the
    work item's id when its reference is missing; None for a new need or an unchecked request."""
    if not backlog_match or not backlog_match.get("work_item_id"):
        return None
    item_id = backlog_match["work_item_id"]
    shortlist = backlog_match.get("shortlist")
    for item in shortlist if isinstance(shortlist, list) else []:
        if isinstance(item, Mapping) and item.get("id") == item_id and item.get("ref"):
            return str(item["ref"])
    return str(item_id)
