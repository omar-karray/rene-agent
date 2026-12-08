"""The themes stage scored against the dataset's gold, and its threshold sweep: code only, no model call.
ADR-069, plan §5.4 and §6.

What a theme should be: a subject over requests. The gold labels each feedback with one topic
(`seed/labels.json` `theme`, `gantt_pdf`, `spart_ai_slow`…), finer than a theme: the Spart AI topics are six
requests of one subject. The gold makes no claim about themes, so the target is report-only (plan §13): a
**family** is a topic's key up to its first `_` (`spart_ai_slow` → `spart`, `discord_silent` → `discord`), the
natural groupings the owner named (Spart AI, Discord, MCP, API, search, export…). A topic that has no sibling
is its own family.

Scored on the feedback the requests hold (what the themes stage was given; a feedback the reading or grounding
lost is upstream's miss, counted by the requests' eval):
- **count**: themes, requests themed and unthemed, requests per theme (mean, max, themes of one request),
  themes holding both a bug and a feature request;
- **purity**: over each theme's gold-labelled feedback, the share in its majority family (`family_purity`) and
  in its majority topic (`topic_purity`), weighted by feedback (micro);
- **families**: for each family, the theme holding most of its feedback, with recall (share of the
  family's feedback in it) and purity (share of that theme's labelled feedback that is the family's);
  recovered at ≥ 0.8 both, as ADR-032 scored themes;
- **split topics**: gold topics whose feedback spreads over more than one theme (report only).

Not topics: the gold's non-requests (`NOT_TOPICS`: how-to, praise, the injection, the sales pressure, churn),
left out of every share.

The sweep (`sweep`) groups the requests from zero at each distance (`group.new_groups`) and scores the result;
it also replays the run incrementally (the first half of the requests by id grouped, then the second half
attached at `1 - distance` and the rest grouped) and reports how often a pair of requests is together in both
or apart in both (`incremental_agreement`, the Rand index): ADR-041's identity, measured. `plateau` gives the
distances where the most families are recovered while the family purity holds: the ADR records that range,
not a point.
"""

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from itertools import combinations

from app.analysis.themes.group import attach, new_groups
from app.analysis.themes.model import UnthemedRequest

NOT_TOPICS = frozenset({"howto", "praise", "injection", "sales_pressure", "churn_risk"})
RECOVERED = 0.8  # recall and purity for a family to count as one theme (ADR-032's bar)
SWEEP_FROM, SWEEP_TO, SWEEP_STEP = 0.20, 0.70, 0.01


def family(topic: str) -> str:
    """A topic's family: its key up to the first `_` (`spart_ai_slow` → `spart`)."""
    return topic.split("_", 1)[0]


@dataclass(frozen=True)
class FamilyScore:
    family: str
    topics: int  # gold topics of the family among the requests' feedback
    feedback: int  # its labelled feedback in any request
    theme: str | None  # the theme holding most of it (None: none themed)
    recall: float
    purity: float

    @property
    def recovered(self) -> bool:
        return self.theme is not None and self.recall >= RECOVERED and self.purity >= RECOVERED


# Above this share of the themed requests in one theme, the eval raises an alarm: the 2026-12-07 full
# analysis put 62 of 63 requests in one theme at a provisional THEME_DISTANCE of 0.45 (ADR-069).
MAX_THEME_SHARE = 0.25
ALARM_FROM = 12  # themed requests: below that, a theme of a few requests is a large share by nature


@dataclass(frozen=True)
class ThemeScores:
    themes: int
    themed_requests: int
    unthemed_requests: int
    requests_per_theme: float  # mean
    largest_theme: int  # requests in the largest theme
    single_request_themes: int  # themes of one request (made by its feedback alone)
    mixed_kind_themes: int  # themes holding a bug and a feature request
    family_purity: float
    topic_purity: float
    families: tuple[FamilyScore, ...]  # the most feedback first
    split_topics: tuple[str, ...] = field(default_factory=tuple)  # topics spread over several themes

    @property
    def oversized(self) -> bool:
        """One theme holds more than `MAX_THEME_SHARE` of the themed requests: the threshold chains."""
        if self.themed_requests < ALARM_FROM:
            return False
        return self.largest_theme > MAX_THEME_SHARE * self.themed_requests

    @property
    def families_recovered(self) -> int:
        return sum(1 for f in self.families if f.recovered)

    @property
    def multi_topic_families(self) -> tuple[FamilyScore, ...]:
        """The groupings the owner named: families of more than one topic."""
        return tuple(f for f in self.families if f.topics > 1)


def _topics(requests: Iterable[UnthemedRequest], topic_of: Mapping[int, str]) -> list[str]:
    """The gold topics of the distinct feedback behind some requests (non-topics and unlabelled left out)."""
    feedback = sorted({f for r in requests for f in r.feedback_ids})
    return [t for f in feedback if (t := topic_of.get(f)) is not None and t not in NOT_TOPICS]


def _majority_share(values: Sequence[str]) -> int:
    return Counter(values).most_common(1)[0][1] if values else 0


def score_themes(
    themes: Mapping[str, Sequence[UnthemedRequest]],
    unthemed: Sequence[UnthemedRequest],
    topic_of: Mapping[int, str],
) -> ThemeScores:
    """The themes (key → their requests) and the requests in none, scored against `topic_of` (feedback id →
    gold topic). Pure and deterministic."""
    sizes = [len(rs) for rs in themes.values()]
    labelled = {key: _topics(rs, topic_of) for key, rs in themes.items()}
    weight = sum(len(ts) for ts in labelled.values())
    family_hits = sum(_majority_share([family(t) for t in ts]) for ts in labelled.values())
    topic_hits = sum(_majority_share(ts) for ts in labelled.values())

    everything = [r for rs in themes.values() for r in rs] + list(unthemed)
    all_topics = _topics(everything, topic_of)
    topics_by_family: dict[str, set[str]] = defaultdict(set)
    for t in all_topics:
        topics_by_family[family(t)].add(t)
    totals = Counter(family(t) for t in all_topics)
    families = []
    for name, total in totals.items():
        held = sorted(
            ((sum(1 for t in ts if family(t) == name), key) for key, ts in labelled.items()),
            key=lambda pair: (-pair[0], pair[1]),
        )
        best_count, best = held[0] if held and held[0][0] > 0 else (0, None)
        families.append(
            FamilyScore(
                family=name,
                topics=len(topics_by_family[name]),
                feedback=total,
                theme=best,
                recall=round(best_count / total, 3),
                purity=round(best_count / len(labelled[best]), 3) if best is not None else 0.0,
            )
        )
    families.sort(key=lambda f: (-f.feedback, f.family))
    spread: dict[str, set[str]] = defaultdict(set)
    for key, ts in labelled.items():
        for t in ts:
            spread[t].add(key)
    return ThemeScores(
        themes=len(themes),
        themed_requests=sum(sizes),
        unthemed_requests=len(unthemed),
        requests_per_theme=round(sum(sizes) / len(sizes), 2) if sizes else 0.0,
        largest_theme=max(sizes, default=0),
        single_request_themes=sum(1 for n in sizes if n == 1),
        mixed_kind_themes=sum(1 for rs in themes.values() if len({r.kind for r in rs}) > 1),
        family_purity=round(family_hits / weight, 3) if weight else 0.0,
        topic_purity=round(topic_hits / weight, 3) if weight else 0.0,
        families=tuple(families),
        split_topics=tuple(sorted(t for t, keys in spread.items() if len(keys) > 1)),
    )


# ── The sweep ───────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class SweepPoint:
    distance: float
    scores: ThemeScores
    incremental_agreement: float  # Rand index between from-zero and half-then-half groupings


def from_zero(requests: Sequence[UnthemedRequest], distance: float) -> dict[str, tuple[UnthemedRequest, ...]]:
    """What a run from zero would theme at `distance` (no naming: a group is a theme)."""
    return {g.key: g.requests for g in new_groups(requests, distance=distance).groups}


def incremental(
    requests: Sequence[UnthemedRequest], distance: float
) -> dict[str, tuple[UnthemedRequest, ...]]:
    """The same requests in two runs: the first half by id grouped from zero, then the second half attached to
    those themes at `1 - distance` and the rest grouped."""
    ordered = sorted(requests, key=lambda r: r.id)
    first, second = ordered[: len(ordered) // 2], ordered[len(ordered) // 2 :]
    themes = {key: list(rs) for key, rs in from_zero(first, distance).items()}
    numbered = dict(enumerate(sorted(themes), start=1))
    members = {n: [r.centroid for r in themes[key]] for n, key in numbered.items()}
    attachment = attach(second, members, similarity=round(1 - distance, 3))
    by_id = {r.id: r for r in second}
    for n, ids in attachment.joins.items():
        themes[numbered[n]] += [by_id[i] for i in ids]
    for key, rs in from_zero(attachment.left, distance).items():
        themes[f"late-{key}"] = list(rs)
    return {key: tuple(rs) for key, rs in themes.items()}


def rand_index(
    a: Mapping[str, Sequence[UnthemedRequest]], b: Mapping[str, Sequence[UnthemedRequest]], ids: Sequence[int]
) -> float:
    """The share of request pairs together in both groupings or apart in both (an unthemed request is
    alone)."""

    def owner(grouping: Mapping[str, Sequence[UnthemedRequest]]) -> dict[int, str]:
        return {r.id: key for key, rs in grouping.items() for r in rs}

    in_a, in_b = owner(a), owner(b)
    pairs = list(combinations(sorted(ids), 2))
    if not pairs:
        return 1.0

    def together(owners: Mapping[int, str], x: int, y: int) -> bool:
        return x in owners and owners.get(y) == owners[x]

    same = sum(1 for x, y in pairs if together(in_a, x, y) == together(in_b, x, y))
    return round(same / len(pairs), 4)


def distances(start: float = SWEEP_FROM, stop: float = SWEEP_TO, step: float = SWEEP_STEP) -> list[float]:
    count = round((stop - start) / step)
    return [round(start + k * step, 3) for k in range(count + 1)]


def sweep(
    requests: Sequence[UnthemedRequest], topic_of: Mapping[int, str], over: Sequence[float]
) -> list[SweepPoint]:
    """Each distance of `over`: the themes a run from zero would form, scored, and the incremental replay's
    agreement with it."""
    ids = [r.id for r in requests]
    points = []
    for distance in over:
        zero = from_zero(requests, distance)
        themed = {r.id for rs in zero.values() for r in rs}
        scores = score_themes(zero, [r for r in requests if r.id not in themed], topic_of)
        points.append(SweepPoint(distance, scores, rand_index(zero, incremental(requests, distance), ids)))
    return points


def plateau(points: Sequence[SweepPoint], *, purity: float = RECOVERED) -> tuple[float, float] | None:
    """The distances (lowest, highest) where the most families are recovered while the family purity stays at
    `purity` or above; None when no distance holds the purity."""
    held = [p for p in points if p.scores.family_purity >= purity]
    if not held:
        return None
    best = max(p.scores.families_recovered for p in held)
    at_best = [p.distance for p in held if p.scores.families_recovered == best]
    return min(at_best), max(at_best)
