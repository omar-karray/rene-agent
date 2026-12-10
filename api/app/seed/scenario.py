"""The feedback scenario (`seed/scenario.yaml`): schema, deterministic expansion, gold labels, assembly.

Code decides everything countable (hard rule 1): how many items per theme and channel, which account and
contact writes, on which day and hour, with which sentiment/urgency target, length band and canon facts.
A text writer (LLM or human) only fills the French `subject`/`body` of each slot; `assemble()` merges them.
Labels are derived 1:1 from the slots, so they are true by construction. See docs/DATASET.md.

CLI (from `api/`):
    uv run python -m app.seed.scenario            # expand: writes seed/data/slots.json and seed/labels.json
    uv run python -m app.seed.scenario assemble   # merges seed/data/texts/*.json into seed/data/feedback.json
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError, model_validator

from app.core.yaml_io import safe_load
from app.domain.vocabulary import CHANNELS, Channel, FeedbackKind, Segment
from app.seed.world import Account, Contact, World, check_integrity, load_world, segment_of

CHANNELS_WITH_SUBJECT: frozenset[Channel] = frozenset({"email", "intake"})
LengthBand = Literal["xs", "s", "m", "l"]
LENGTH_BANDS: tuple[LengthBand, ...] = ("xs", "s", "m", "l")
Flag = Literal["suspicious_instruction", "single_account_pressure"]
OUTCOME_PATTERN = r"^(new_feature|bug_triage|noise|injection|pressure|match:BL-\d{2})$"

# An author never carries the same fact more than twice within a theme (no copy-paste customers).
MAX_FACT_REPEATS_PER_AUTHOR = 2

# Spike rule of docs/ARCHITECTURE.md §4.2: more than +50 % vs the previous period, and at least 5 items.
SPIKE_PERIOD_DAYS = 14
SPIKE_MIN_RATIO = 1.5
SPIKE_MIN_COUNT = 5


def is_spike(days_ago: Sequence[int]) -> bool:
    """True when the last 14 days hold >= 5 items and more than 1.5x the 14 days before."""
    recent = sum(1 for d in days_ago if 0 <= d < SPIKE_PERIOD_DAYS)
    previous = sum(1 for d in days_ago if SPIKE_PERIOD_DAYS <= d < 2 * SPIKE_PERIOD_DAYS)
    return recent >= SPIKE_MIN_COUNT and recent > previous * SPIKE_MIN_RATIO


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# ── Scenario schema ──────────────────────────────────────────────────────────────────


class DateWindow(_Model):
    days: tuple[int, int]  # [first, last] days before DEMO_NOW, inclusive
    n: int = Field(gt=0)

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        first, last = self.days
        if not 0 <= first <= last:
            raise ValueError(f"date window {self.days} must satisfy 0 <= first <= last")
        return self


class Fact(_Model):
    """A canon fact a slot can carry, with the conditions under which it is true for the slot.

    Written in YAML as a plain string (no condition) or as a mapping with `text` and conditions.
    """

    text: str
    plans: list[str] = Field(default_factory=list)  # the account's plan must be one of these (empty: any)
    accounts: list[str] = Field(default_factory=list)  # the account must be one of these (empty: any)
    exclude_personas: list[str] = Field(default_factory=list)  # authors with these personas never carry it
    targets: list[str] = Field(default_factory=list)  # backlog items a comment carrying it may sit under
    stake: bool = False  # justifies urgency 3 (an audit, a renewal, a blocked review)
    cycle: bool = True  # False: never dealt by the cycle, only used to replace a fact that does not fit

    @model_validator(mode="before")
    @classmethod
    def _from_text(cls, data: object) -> object:
        return {"text": data} if isinstance(data, str) else data


class Theme(_Model):
    id: str = Field(pattern=r"^[a-z0-9_]+$")
    label: str
    signal: int | None = Field(default=None, ge=1, le=9)
    kind: FeedbackKind
    expected_outcome: str = Field(pattern=OUTCOME_PATTERN)
    brief: str
    accounts: list[str] = Field(default_factory=list)
    segment: Segment | None = None
    contacts: list[str] = Field(default_factory=list)  # restrict authors to these e-mails
    internal_author: str | None = None  # team member id (company.yaml), instead of a customer contact
    prefer_personas: list[str] = Field(default_factory=list)
    channels: dict[Channel, int]
    comment_targets: list[str] = Field(default_factory=list)
    related_backlog: str | None = None
    dates: list[DateWindow] = Field(min_length=1)
    after_release: str | None = None
    spike: bool = False
    sentiment: tuple[float, float]
    urgency: dict[int, int]
    length: dict[LengthBand, int] | None = None
    must_mention: list[str] = Field(default_factory=list)
    facts: list[Fact] = Field(default_factory=list)
    facts_per_slot: int = Field(default=1, ge=0)
    # True when the theme's subject (or its must_mention) is itself what is at stake for an urgent item: a
    # client deliverable, a broken field app, a renewal. Otherwise urgency 3 needs a fact with `stake: true`.
    stake_in_subject: bool = False
    flags: list[Flag] = Field(default_factory=list)
    live_inject: bool = False
    # Ids are append-only: every slot of wave n is numbered after every slot of earlier waves, so a theme
    # added later (wave 2: API, iPad, imports, code hosts) never renumbers an item already written and read.
    wave: int = Field(default=1, ge=1)

    @property
    def total(self) -> int:
        return sum(self.channels.values())

    @property
    def cycled_facts(self) -> list[Fact]:
        """The facts dealt round-robin to the slots (in YAML order); the others are substitutes only."""
        return [f for f in self.facts if f.cycle]

    @property
    def fact_scoped_targets(self) -> bool:
        """True when comment relevance is decided per fact (some fact declares `targets`), not per theme."""
        return any(f.targets for f in self.facts)

    def fact(self, text: str) -> Fact:
        """The fact with this text; a must_mention text counts as a fact without conditions."""
        found = next((f for f in self.facts if f.text == text), None)
        if found is None and text in self.must_mention:
            return Fact(text=text)
        if found is None:
            raise KeyError(f"{self.id}: unknown fact {text!r}")
        return found

    @property
    def backlog_match(self) -> str | None:
        """Backlog item the theme maps to: the match target, or the item a special item relates to."""
        if self.expected_outcome.startswith("match:"):
            return self.expected_outcome.removeprefix("match:")
        return self.related_backlog

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if (not self.accounts) == (self.segment is None):
            raise ValueError(f"{self.id}: give exactly one of `accounts` or `segment`")
        if any(n <= 0 for n in self.channels.values()):
            raise ValueError(f"{self.id}: channel counts must be positive (omit a channel instead)")
        if sum(w.n for w in self.dates) != self.total:
            dated = sum(w.n for w in self.dates)
            raise ValueError(f"{self.id}: date windows hold {dated} items, channels {self.total}")
        low, high = self.sentiment
        if not -1.0 <= low <= high <= 1.0:
            raise ValueError(f"{self.id}: sentiment range must satisfy -1 <= low <= high <= 1")
        if not self.urgency or set(self.urgency) - {1, 2, 3} or min(self.urgency.values()) <= 0:
            raise ValueError(f"{self.id}: urgency weights must use levels 1..3 with positive weights")
        if self.length is not None and (not self.length or min(self.length.values()) <= 0):
            raise ValueError(f"{self.id}: length weights must be positive")
        if "comment" in self.channels and not self.comment_targets:
            raise ValueError(f"{self.id}: comments need `comment_targets`")
        if self.facts and self.facts_per_slot > len(self.cycled_facts):
            raise ValueError(f"{self.id}: facts_per_slot exceeds the number of cycled facts")
        if not self.facts and not self.must_mention:
            raise ValueError(f"{self.id}: give `facts` or `must_mention`")
        texts = [f.text for f in self.facts] + self.must_mention
        if len(texts) != len(set(texts)):
            raise ValueError(f"{self.id}: duplicate fact texts")
        if 3 in self.urgency and not self.stake_in_subject and not any(f.stake for f in self.facts):
            raise ValueError(f"{self.id}: urgency 3 needs a `stake: true` fact or `stake_in_subject: true`")
        return self


class Scenario(_Model):
    version: int
    seed: int
    window_days: int = Field(gt=0)
    hours: dict[Channel, tuple[int, int]]
    length_bands: dict[LengthBand, tuple[int, int]]
    channel_length: dict[Channel, dict[LengthBand, int]]
    themes: list[Theme]

    @model_validator(mode="after")
    def _complete(self) -> Self:
        for name, table in (("hours", self.hours), ("channel_length", self.channel_length)):
            if set(table) != set(CHANNELS):
                raise ValueError(f"`{name}` must cover every channel {CHANNELS}")
        for first, last in self.hours.values():
            if not 0 <= first <= last <= 23:
                raise ValueError("hours must satisfy 0 <= first <= last <= 23")
        ids = [t.id for t in self.themes]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate theme ids")
        return self

    def theme(self, theme_id: str) -> Theme:
        return next(t for t in self.themes if t.id == theme_id)


# ── Slots, labels, assembled feedback ──────────────────────────────────────────────


class Author(_Model):
    name: str
    email: str
    role: str
    persona: str | None
    internal: bool


class Slot(_Model):
    id: str = Field(pattern=r"^FB-\d{4}$")
    channel: Channel
    theme: str
    theme_label: str
    signal: int | None
    kind: FeedbackKind
    expected_outcome: str
    backlog_match: str | None
    flags: list[Flag]
    account_id: str
    account_name: str
    industry: str
    segment: Segment
    plan: str
    author: Author
    days_ago: int
    time: str = Field(pattern=r"^\d{2}:\d{2}$")
    sentiment: float
    urgency: int
    length_band: LengthBand
    words: tuple[int, int]
    facts: list[str]
    comment_on: str | None
    comment_on_title: str | None


class Label(_Model):
    id: str
    channel: Channel
    account_id: str
    segment: Segment
    author_email: str
    internal_author: bool
    days_ago: int
    theme: str
    signal: int | None
    kind: FeedbackKind
    expected_outcome: str
    backlog_match: str | None
    flags: list[Flag]
    sentiment: float
    urgency: int


class Text(_Model):
    subject: str | None = None
    body: str


class FeedbackItem(Slot):
    subject: str | None
    body: str


class SlotsFile(_Model):
    scenario_version: int
    seed: int
    window_days: int
    count: int
    slots: list[Slot]


class AssemblyError(ValueError):
    """Every problem found while merging texts with slots, reported at once."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("\n".join(problems))
        self.problems = problems


# ── Paths and loading ─────────────────────────────────────────────────────────────


def default_seed_dir() -> Path:
    """`seed/` at the repository root (api/app/seed/scenario.py → ../../../seed)."""
    return Path(__file__).resolve().parents[3] / "seed"


def load_scenario(path: Path | None = None) -> Scenario:
    p = path or default_seed_dir() / "scenario.yaml"
    return Scenario.model_validate(safe_load(p.read_text(encoding="utf-8")))


def theme_accounts(world: World, theme: Theme) -> list[Account]:
    """Accounts a theme draws from: the explicit list, or every account of the segment (sorted by id)."""
    if theme.segment is not None:
        return sorted(
            (a for a in world.accounts if segment_of(world, a.seats) == theme.segment), key=lambda a: a.id
        )
    by_id = {a.id: a for a in world.accounts}
    return [by_id[i] for i in theme.accounts if i in by_id]


def fact_fits(fact: Fact, account: Account, persona: str | None) -> bool:
    """True when the fact can be said by this author of this account (plan, account, persona)."""
    return (
        (not fact.plans or account.plan in fact.plans)
        and (not fact.accounts or account.id in fact.accounts)
        and (persona is None or persona not in fact.exclude_personas)
    )


def check_scenario(world: World, scenario: Scenario) -> list[str]:
    """Referential integrity of the scenario against the canon. Returns every violation."""
    errors: list[str] = []
    err = errors.append
    accounts = {a.id: a for a in world.accounts}
    backlog = {b.id for b in world.backlog}
    personas = {p.id for p in world.personas}
    team = {m.id for m in world.company.team}
    releases = {r.version: r.days_ago for r in world.company.releases}
    covered: set[str] = set()

    for t in scenario.themes:
        if missing := [i for i in t.accounts if i not in accounts]:
            err(f"{t.id}: unknown accounts {missing}")
        pool = theme_accounts(world, t)
        if not pool:
            err(f"{t.id}: no account to draw from")
        if not t.live_inject:
            covered.update(a.id for a in pool)
        pool_emails = {c.email for a in pool for c in a.contacts}
        if stray := [e for e in t.contacts if e not in pool_emails]:
            err(f"{t.id}: contacts {stray} do not belong to the theme's accounts")
        if t.internal_author is not None and t.internal_author not in team:
            err(f"{t.id}: unknown team member {t.internal_author}")
        if unknown := [p for p in t.prefer_personas if p not in personas]:
            err(f"{t.id}: unknown personas {unknown}")
        for ref in [*t.comment_targets, *([t.backlog_match] if t.backlog_match else [])]:
            if ref not in backlog:
                err(f"{t.id}: unknown backlog item {ref}")
        plans = {p.id for p in world.company.plans}
        pool_ids = {a.id for a in pool}
        for f in t.facts:
            where = f"{t.id}: fact {f.text!r}"
            if stray := [p for p in f.plans if p not in plans]:
                err(f"{where}: unknown plans {stray}")
            if stray := [a for a in f.accounts if a not in pool_ids]:
                err(f"{where}: accounts {stray} are not in the theme's accounts")
            if stray := [p for p in f.exclude_personas if p not in personas]:
                err(f"{where}: unknown personas {stray}")
            if stray := [b for b in f.targets if b not in backlog]:
                err(f"{where}: unknown backlog items {stray}")
            if not any(fact_fits(f, a, c.persona) for a in pool for c in a.contacts):
                err(f"{where}: fits no author of the theme")
        if t.fact_scoped_targets:
            reachable = {b for f in t.facts for b in f.targets}
            if stray := [b for b in t.comment_targets if b not in reachable]:
                err(f"{t.id}: comment targets {stray} are the target of no fact")
        for w in t.dates:
            if w.days[1] > scenario.window_days:
                err(f"{t.id}: window {w.days} goes beyond {scenario.window_days} days")
        if t.after_release is not None:
            if t.after_release not in releases:
                err(f"{t.id}: unknown release {t.after_release}")
            elif any(w.days[1] >= releases[t.after_release] for w in t.dates):
                ago = releases[t.after_release]
                err(f"{t.id}: items must come after release {t.after_release} ({ago} days ago)")

    if silent := sorted(set(accounts) - covered):
        err(f"accounts without any feedback: {silent}")
    return errors


# ── Expansion ─────────────────────────────────────────────────────────────────────


def _stratified_days(window: DateWindow, rng: random.Random) -> list[int]:
    """n days spread evenly over the window: one stratum per item, a seeded random day inside each."""
    first, last = window.days
    span = last - first + 1
    days = []
    for j in range(window.n):
        low = first + j * span // window.n
        high = max(low, first + (j + 1) * span // window.n - 1)
        days.append(rng.randint(low, high))
    return days


def _pick_contact(account: Account, theme: Theme, rng: random.Random) -> Contact:
    candidates = list(account.contacts)
    if theme.contacts:
        candidates = [c for c in candidates if c.email in theme.contacts]
    elif theme.prefer_personas:
        preferred = [c for c in candidates if c.persona in theme.prefer_personas]
        candidates = preferred or candidates
    return rng.choice(candidates)


def _weighted[T](weights: dict[T, int], order: Sequence[T], rng: random.Random) -> T:
    keys = [k for k in order if k in weights]
    return rng.choices(keys, weights=[weights[k] for k in keys])[0]


def _draft_theme(world: World, scenario: Scenario, theme: Theme, seed: int) -> list[Slot]:
    """Slots of one theme with a placeholder id. One RNG per theme: editing one never reshuffles another."""
    rng = random.Random(f"{seed}:{theme.id}")
    days = sorted((d for w in theme.dates for d in _stratified_days(w, rng)), reverse=True)  # oldest first
    channels = [c for c in CHANNELS for _ in range(theme.channels.get(c, 0))]
    rng.shuffle(channels)
    accounts = theme_accounts(world, theme)
    rng.shuffle(accounts)
    team = {m.id: m for m in world.company.team}
    backlog = {b.id: b for b in world.backlog}

    slots: list[Slot] = []
    comments = 0
    for i, (day, channel) in enumerate(zip(days, channels, strict=True)):
        account = accounts[i % len(accounts)]
        if theme.internal_author is not None:
            member = team[theme.internal_author]
            author = Author(
                name=member.name, email=member.email, role=member.role, persona=None, internal=True
            )
        else:
            c = _pick_contact(account, theme, rng)
            author = Author(name=c.name, email=c.email, role=c.role, persona=c.persona, internal=False)
        first_hour, last_hour = scenario.hours[channel]
        time = f"{rng.randint(first_hour, last_hour):02d}:{rng.randint(0, 59):02d}"
        low, high = theme.sentiment
        sentiment = round(rng.uniform(low, high), 1) + 0.0  # + 0.0 turns -0.0 into 0.0
        urgency = _weighted(theme.urgency, (1, 2, 3), rng)
        band = _weighted(theme.length or scenario.channel_length[channel], LENGTH_BANDS, rng)
        k = theme.facts_per_slot
        dealt = theme.cycled_facts
        picked = [dealt[(i * k + j) % len(dealt)].text for j in range(k)] if dealt else []
        target = None
        if channel == "comment":
            target = theme.comment_targets[comments % len(theme.comment_targets)]
            comments += 1
        slots.append(
            Slot(
                id="FB-0000",
                channel=channel,
                theme=theme.id,
                theme_label=theme.label,
                signal=theme.signal,
                kind=theme.kind,
                expected_outcome=theme.expected_outcome,
                backlog_match=theme.backlog_match,
                flags=list(theme.flags),
                account_id=account.id,
                account_name=account.name,
                industry=account.industry,
                segment=segment_of(world, account.seats),
                plan=account.plan,
                author=author,
                days_ago=day,
                time=time,
                sentiment=sentiment,
                urgency=urgency,
                length_band=band,
                words=scenario.length_bands[band],
                facts=[*theme.must_mention, *picked],
                comment_on=target,
                comment_on_title=backlog[target].title if target else None,
            )
        )
    return _repair(world, theme, slots)


class _Repair:
    """Repair pass of one theme: make every slot true, touching only the slots that break a rule. No RNG.

    Rules (conventions of seed/scenario.yaml): each fact fits the account and the author (`fact_fits`);
    an author carries the same fact at most MAX_FACT_REPEATS_PER_AUTHOR times; a comment sits under an item
    one of its facts targets (when the theme scopes targets per fact); an urgency-3 slot carries a stake.
    A comment whose facts target another item moves there; otherwise a fact is replaced by the fitting fact
    this author used least, then the theme used least, then the first in YAML order.
    """

    def __init__(self, world: World, theme: Theme, slots: list[Slot]) -> None:
        self.theme = theme
        self.accounts = {a.id: a for a in world.accounts}
        self.backlog = {b.id: b for b in world.backlog}
        self.order = {f.text: n for n, f in enumerate(theme.facts)}
        # Theme-wide uses of each fact, counting only the uses that are true for their slot.
        self.uses = Counter(t for s in slots for t in s.facts if t in self.order and self.fits(t, s))
        self.by_author: Counter[tuple[str, str]] = Counter()

    def fits(self, text: str, slot: Slot) -> bool:
        return fact_fits(self.theme.fact(text), self.accounts[slot.account_id], slot.author.persona)

    def _spent(self, slot: Slot, text: str) -> bool:
        return self.by_author[(slot.author.email, text)] >= MAX_FACT_REPEATS_PER_AUTHOR

    def _best(self, slot: Slot, facts: list[str], need: Callable[[Fact], bool]) -> str:
        pool = [
            f.text
            for f in self.theme.facts
            if need(f) and f.text not in facts and self.fits(f.text, slot) and not self._spent(slot, f.text)
        ]
        if not pool:
            raise ValueError(
                f"{self.theme.id}: no fact fits {slot.id} ({slot.account_id}, {slot.author.email})"
            )
        email = slot.author.email
        return min(pool, key=lambda t: (self.by_author[(email, t)], self.uses[t], self.order[t]))

    def _put(self, slot: Slot, facts: list[str], k: int, text: str) -> None:
        if self.fits(facts[k], slot):
            self.uses[facts[k]] -= 1
        facts[k] = text
        self.uses[text] += 1

    def slot(self, slot: Slot) -> Slot:
        theme = self.theme
        facts = list(slot.facts)
        own = [k for k, t in enumerate(facts) if t in self.order]  # dealt positions (not must_mention)
        bad = [k for k in own if not self.fits(facts[k], slot) or self._spent(slot, facts[k])]
        good = [facts[k] for k in own if k not in bad]

        target = slot.comment_on
        if (
            target is not None
            and theme.fact_scoped_targets
            and not any(target in theme.fact(t).targets for t in good)
        ):
            moved = [b for t in good for b in theme.fact(t).targets]
            moved.sort(key=lambda b: b not in theme.comment_targets)  # stable: the theme's targets first
            if moved:
                target = moved[0]
            else:
                k = bad.pop(0) if bad else own[-1]
                self._put(slot, facts, k, self._best(slot, facts, lambda f: target in f.targets))
        for k in bad:
            self._put(slot, facts, k, self._best(slot, facts, lambda f: True))
        needs_stake = slot.urgency == 3 and not theme.stake_in_subject
        if needs_stake and not any(theme.fact(facts[k]).stake for k in own):
            stake = self._best(slot, facts, lambda f: f.stake)
            facts.append(stake)
            self.uses[stake] += 1
        for t in facts:
            if t in self.order:
                self.by_author[(slot.author.email, t)] += 1
        if facts == slot.facts and target == slot.comment_on:
            return slot
        title = self.backlog[target].title if target else None
        return slot.model_copy(update={"facts": facts, "comment_on": target, "comment_on_title": title})


def _repair(world: World, theme: Theme, slots: list[Slot]) -> list[Slot]:
    """Slots of a theme with every rule of `_Repair` satisfied, in the same order."""
    if not theme.facts:
        return slots
    repair = _Repair(world, theme, slots)
    return [repair.slot(s) for s in slots]


def expand(world: World, scenario: Scenario, seed: int | None = None) -> list[Slot]:
    """Every non-live theme expanded into slots, numbered FB-0001… wave by wave, each wave in chronological
    order (oldest first). Wave 1 alone numbers exactly as before waves existed (FB-0001…FB-0273)."""
    run_seed = scenario.seed if seed is None else seed
    drafts = [
        (theme.wave, n, s)
        for theme in scenario.themes
        if not theme.live_inject
        for n, s in enumerate(_draft_theme(world, scenario, theme, run_seed))
    ]
    drafts.sort(key=lambda d: (d[0], -d[2].days_ago, d[2].time, d[2].theme, d[1]))
    return [s.model_copy(update={"id": f"FB-{i:04d}"}) for i, (*_, s) in enumerate(drafts, start=1)]


def labels_from_slots(slots: Sequence[Slot]) -> list[Label]:
    """Gold labels, 1:1 with the slots (never hand-typed)."""
    return [
        Label(
            id=s.id,
            channel=s.channel,
            account_id=s.account_id,
            segment=s.segment,
            author_email=s.author.email,
            internal_author=s.author.internal,
            days_ago=s.days_ago,
            theme=s.theme,
            signal=s.signal,
            kind=s.kind,
            expected_outcome=s.expected_outcome,
            backlog_match=s.backlog_match,
            flags=list(s.flags),
            sentiment=s.sentiment,
            urgency=s.urgency,
        )
        for s in sorted(slots, key=lambda s: s.id)
    ]


def counts_table(slots: Sequence[Slot], scenario: Scenario) -> str:
    """Markdown table theme x channel, in scenario order (used by the CLI and docs/DATASET.md)."""
    counts = Counter((s.theme, s.channel) for s in slots)
    header = "| Theme | Signal | Expected outcome | " + " | ".join(CHANNELS) + " | Total |"
    lines = [header, "|" + "---|" * (len(CHANNELS) + 4)]
    for t in scenario.themes:
        if t.live_inject:
            continue
        row = [counts[(t.id, c)] for c in CHANNELS]
        signal = f"#{t.signal}" if t.signal else "organic"
        cells = " | ".join(str(n) for n in row)
        lines.append(f"| `{t.id}` | {signal} | `{t.expected_outcome}` | {cells} | {sum(row)} |")
    totals = [sum(counts[(t.id, c)] for t in scenario.themes) for c in CHANNELS]
    lines.append(f"| **Total** | | | {' | '.join(str(n) for n in totals)} | **{sum(totals)}** |")
    return "\n".join(lines)


# ── Assembly of written texts ─────────────────────────────────────────────────────

_TEXTS = TypeAdapter(dict[str, Text])


def load_texts(directory: Path) -> dict[str, dict[str, Text]]:
    """Every `*.json` text file of the directory, by file name. Raises AssemblyError on unreadable files."""
    files: dict[str, dict[str, Text]] = {}
    problems: list[str] = []
    for path in sorted(directory.glob("*.json")):
        try:
            files[path.name] = _TEXTS.validate_json(path.read_bytes())
        except ValidationError as e:
            problems.append(f"{path.name}: {e.error_count()} invalid entries ({e.errors()[0]['msg']})")
    if problems:
        raise AssemblyError(problems)
    return files


def assemble(slots: Sequence[Slot], texts: dict[str, dict[str, Text]]) -> list[FeedbackItem]:
    """Merge texts into slots. Every slot needs exactly one text; email/intake need a subject, others none."""
    by_id = {s.id: s for s in slots}
    found: dict[str, tuple[str, Text]] = {}
    problems: list[str] = []
    for file_name, entries in sorted(texts.items()):
        for slot_id, text in sorted(entries.items()):
            if slot_id not in by_id:
                problems.append(f"{file_name}: {slot_id} is not a slot")
            elif slot_id in found:
                problems.append(f"{slot_id}: duplicate text in {found[slot_id][0]} and {file_name}")
            else:
                found[slot_id] = (file_name, text)
    items: list[FeedbackItem] = []
    for slot in sorted(slots, key=lambda s: s.id):
        if slot.id not in found:
            problems.append(f"{slot.id}: missing text")
            continue
        text = found[slot.id][1]
        needs_subject = slot.channel in CHANNELS_WITH_SUBJECT
        if not text.body.strip():
            problems.append(f"{slot.id}: empty body")
        if needs_subject and not (text.subject or "").strip():
            problems.append(f"{slot.id}: a {slot.channel} needs a subject")
        if not needs_subject and text.subject is not None:
            problems.append(f"{slot.id}: a {slot.channel} has no subject")
        items.append(FeedbackItem(**slot.model_dump(), subject=text.subject, body=text.body))
    if problems:
        raise AssemblyError(problems)
    return items


# ── CLI ───────────────────────────────────────────────────────────────────────────


def _write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_expansion(seed_dir: Path, scenario: Scenario, slots: Sequence[Slot], seed: int) -> None:
    _write_json(
        seed_dir / "data" / "slots.json",
        SlotsFile(
            scenario_version=scenario.version,
            seed=seed,
            window_days=scenario.window_days,
            count=len(slots),
            slots=list(slots),
        ).model_dump(mode="json"),
    )
    labels = labels_from_slots(slots)
    _write_json(
        seed_dir / "labels.json",
        {"seed": seed, "count": len(labels), "labels": [lb.model_dump(mode="json") for lb in labels]},
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m app.seed.scenario", description="Expand the feedback scenario or assemble texts."
    )
    parser.add_argument("command", nargs="?", choices=("expand", "assemble"), default="expand")
    parser.add_argument("--seed", type=int, default=None, help="override the scenario seed (expand only)")
    args = parser.parse_args(argv)
    seed_dir = default_seed_dir()

    if args.command == "assemble":
        slots = SlotsFile.model_validate_json((seed_dir / "data" / "slots.json").read_bytes()).slots
        try:
            items = assemble(slots, load_texts(seed_dir / "data" / "texts"))
        except AssemblyError as e:
            print(f"assemble failed ({len(e.problems)} problems):\n{e}", file=sys.stderr)
            return 1
        _write_json(seed_dir / "data" / "feedback.json", [i.model_dump(mode="json") for i in items])
        print(f"wrote seed/data/feedback.json ({len(items)} items)")
        return 0

    world = load_world()
    scenario = load_scenario()
    if errors := check_integrity(world) + check_scenario(world, scenario):
        print("scenario or canon is inconsistent:\n" + "\n".join(errors), file=sys.stderr)
        return 1
    seed = scenario.seed if args.seed is None else args.seed
    slots = expand(world, scenario, seed)
    write_expansion(seed_dir, scenario, slots, seed)
    print(counts_table(slots, scenario))
    print(f"\nwrote seed/data/slots.json and seed/labels.json ({len(slots)} slots, seed {seed})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
