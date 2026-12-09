"""`plan` (code, deterministic): the PO's settings and a seed number → one slot per item to write.

Code decides everything countable or checkable (rule 1), the model only writes words: per slot the
channel, the kind, the Cadenza module, the account (an existing one of the canon, or a new company to
invent), the author (a canon contact, or a new person to invent), the date as days before `DEMO_NOW` and a
time of day, the length band, the sentiment, the urgency, and whether the item carries a prompt-injection
attempt (rule 11 test material, labelled `suspicious_instruction`). A Plane comment sits under a backlog item
of its module.

Same settings, same seed, same canon → the same slots, byte for byte (`random.Random(f"seedgen:{seed}")`, one
draw order). Mixes are dealt by largest remainder, so "40 % e-mail" over 10 items is exactly 4 e-mails, then
shuffled. "Auto" mixes are the frozen dataset's (`DATASET_CHANNEL_MIX`, `DATASET_KIND_MIX`; a test keeps them
equal to `seed/labels.json`). Hours and length bands are the scenario's (a test keeps them equal to
`seed/scenario.yaml`).
"""

import math
import random
from collections.abc import Mapping
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.instruction import MAX_INSTRUCTION, Instruction
from app.domain.vocabulary import Channel, FeedbackKind, Segment
from app.seed.world import segment_of
from app.seedgen.canon import Canon

MAX_ITEMS = 30
MAX_INJECTIONS = 5
MAX_WINDOW_DAYS = 56  # the frozen dataset's window
ITEMS_PER_NEW_COMPANY = 2  # a new company writes about twice: enough to be a customer, not a theme
NEW_PERSON_SHARE = 0.3  # of the items from existing accounts: a colleague the canon does not list yet

DATASET_CHANNEL_MIX: Mapping[Channel, int] = {"email": 164, "intake": 157, "comment": 67, "inapp": 98}
DATASET_KIND_MIX: Mapping[FeedbackKind, int] = {
    "feature_request": 271,
    "bug": 143,
    "question": 35,
    "praise": 18,
    "ux": 18,
    "churn_risk": 1,
}
NEW_SEGMENT_MIX: Mapping[Segment, int] = {"smb": 23, "mid": 14, "enterprise": 6}  # the canon's accounts
SEATS: Mapping[Segment, tuple[int, int]] = {"smb": (3, 50), "mid": (51, 250), "enterprise": (251, 1500)}
ENTERPRISE_EUR_PER_SEAT = 18  # the canon's contracts are 17.5 to 19.4 € per seat and month

# `seed/scenario.yaml` (hours, length_bands, channel_length), copied so the generator reads no spec file.
HOURS: Mapping[Channel, tuple[int, int]] = {
    "email": (7, 20),
    "intake": (8, 19),
    "comment": (8, 20),
    "inapp": (7, 22),
}
LengthBand = Literal["xs", "s", "m", "l"]
LENGTH_BANDS: Mapping[LengthBand, tuple[int, int]] = {
    "xs": (5, 25),
    "s": (20, 60),
    "m": (60, 140),
    "l": (140, 260),
}
CHANNEL_LENGTH: Mapping[Channel, Mapping[LengthBand, int]] = {
    "email": {"s": 2, "m": 5, "l": 2},
    "intake": {"s": 4, "m": 4, "l": 1},
    "comment": {"xs": 3, "s": 6, "m": 1},
    "inapp": {"xs": 7, "s": 3},
}
# Per kind: the sentiment range (drawn in 0.1 steps) and the urgency weights, as in the dataset's themes.
SENTIMENT: Mapping[FeedbackKind, tuple[float, float]] = {
    "bug": (-0.8, -0.2),
    "feature_request": (-0.4, 0.3),
    "ux": (-0.6, -0.1),
    "question": (-0.1, 0.3),
    "praise": (0.5, 0.9),
    "churn_risk": (-1.0, -0.7),
}
URGENCY: Mapping[FeedbackKind, Mapping[int, int]] = {
    "bug": {1: 1, 2: 2, 3: 2},
    "feature_request": {1: 3, 2: 3, 3: 1},
    "ux": {1: 2, 2: 2},
    "question": {1: 3, 2: 1},
    "praise": {1: 1},
    "churn_risk": {3: 1},
}


class _Frozen(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class GenerateSettings(_Frozen):
    """What the PO asks for in the console. `None` mixes mean "auto": the frozen dataset's."""

    count: int = Field(default=5, ge=1, le=MAX_ITEMS)
    channels: dict[Channel, int] | None = None  # weights, not counts
    kinds: dict[FeedbackKind, int] | None = None
    new_company_share: float = Field(default=0.3, ge=0.0, le=1.0)
    modules: list[str] = Field(default_factory=list)  # focus modules (product.yaml ids); empty: all
    injections: int = Field(default=0, ge=0, le=MAX_INJECTIONS)
    window_days: int = Field(default=14, ge=1, le=MAX_WINDOW_DAYS)
    seed: int = Field(default=1, ge=0, le=2**31 - 1)
    # The PO's free instruction for the batch: steers what the model writes, never what code plans.
    instruction: Instruction = Field(default=None, max_length=MAX_INSTRUCTION)

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        for name, mix in (("channels", self.channels), ("kinds", self.kinds)):
            if mix is not None and (any(w < 0 for w in mix.values()) or sum(mix.values()) <= 0):
                raise ValueError(f"{name}: weights are ≥ 0 with at least one above 0")
        if self.injections > self.count:
            raise ValueError("more injection items than items")
        if len(set(self.modules)) != len(self.modules):
            raise ValueError("a focus module is listed twice")
        return self


class SlotAuthor(_Frozen):
    """A canon contact, imposed on the writer."""

    name: str
    email: str
    role: str
    persona: str | None


class CompanySpec(_Frozen):
    """A new company to invent: code fixes its size and plan, the model its name, field and people."""

    ref: str  # NEW-1, NEW-2…: the slots point at it until the model names it
    segment: Segment
    seats: int
    plan: str
    contract_mrr_eur: int | None  # Enterprise only, as in the canon


class Slot(_Frozen):
    index: int  # 1-based, the item id's number
    channel: Channel
    kind: FeedbackKind
    module: str
    account_id: str | None  # an existing canon account; None: `company`
    company: str | None  # a CompanySpec ref
    author: SlotAuthor | None  # a canon contact; None: a new person, invented by the model
    days_ago: int
    time: str  # HH:MM, local time (DEMO_TIMEZONE)
    length_band: LengthBand
    words: tuple[int, int]
    sentiment: float
    urgency: int
    injection: bool
    comment_on: str | None  # BL-xx, comments only

    @property
    def new_company(self) -> bool:
        return self.company is not None


class Plan(_Frozen):
    slots: list[Slot]
    companies: list[CompanySpec]


class PlanError(ValueError):
    """The settings cannot be planned on this canon (an unknown focus module)."""


# ── Dealing ─────────────────────────────────────────────────────────────────────────────────────────


def deal[K: str](weights: Mapping[K, int], n: int) -> list[K]:
    """`n` labels in proportion to `weights`, by largest remainder (ties: the mapping's order)."""
    total = sum(weights.values())
    shares = {k: n * w / total for k, w in weights.items() if w > 0}
    counts = {k: math.floor(s) for k, s in shares.items()}
    by_remainder = sorted(shares, key=lambda k: shares[k] - counts[k], reverse=True)
    for k in by_remainder[: n - sum(counts.values())]:
        counts[k] += 1
    return [k for k in shares for _ in range(counts[k])]


def _weighted[K](rng: random.Random, weights: Mapping[K, int]) -> K:
    keys = list(weights)
    return rng.choices(keys, weights=[weights[k] for k in keys])[0]


def _sentiment(rng: random.Random, kind: FeedbackKind) -> float:
    low, high = SENTIMENT[kind]
    steps = round((high - low) * 10)
    return round(low + rng.randint(0, steps) / 10, 1)


def _company(rng: random.Random, canon: Canon, ref: str) -> CompanySpec:
    segment = _weighted(rng, NEW_SEGMENT_MIX)
    seats = rng.randint(*SEATS[segment])
    if segment == "enterprise":
        plan = "enterprise"
    elif segment == "mid":
        plan = "business"
    else:
        free_max = canon.world.plan("free").max_seats or 0
        plan = rng.choice(["free", "team", "team", "business"] if seats <= free_max else ["team", "business"])
    if segment_of(canon.world, seats) != segment:
        raise PlanError(f"seat range {SEATS[segment]} does not match the canon's {segment} threshold")
    contract = round(seats * ENTERPRISE_EUR_PER_SEAT, -2) if plan == "enterprise" else None
    return CompanySpec(ref=ref, segment=segment, seats=seats, plan=plan, contract_mrr_eur=contract)


def plan_slots(settings: GenerateSettings, canon: Canon) -> Plan:
    """The batch's slots and its new companies (see the module doc); `PlanError` on an unknown module."""
    module_ids = [m.id for m in canon.world.modules]
    if unknown := sorted(set(settings.modules) - set(module_ids)):
        raise PlanError(f"unknown module(s) {unknown}; known: {module_ids}")
    focus = settings.modules or module_ids
    with_backlog = [m for m in module_ids if canon.backlog_of(m)]
    comment_modules = [m for m in focus if m in with_backlog] or with_backlog

    rng = random.Random(f"seedgen:{settings.seed}")
    n = settings.count
    channels = deal(settings.channels or DATASET_CHANNEL_MIX, n)
    kinds = deal(settings.kinds or DATASET_KIND_MIX, n)
    rng.shuffle(channels)
    rng.shuffle(kinds)
    injected = set(rng.sample(range(n), settings.injections))
    new_count = round(n * settings.new_company_share)
    new_slots = sorted(rng.sample(range(n), new_count))
    companies = [
        _company(rng, canon, f"NEW-{i + 1}") for i in range(math.ceil(new_count / ITEMS_PER_NEW_COMPANY))
    ]
    company_of = {s: companies[i % len(companies)].ref for i, s in enumerate(new_slots)} if companies else {}

    accounts = list(canon.world.accounts)
    slots: list[Slot] = []
    for i in range(n):
        channel, kind = channels[i], kinds[i]
        module = rng.choice(comment_modules if channel == "comment" else focus)
        comment_on = rng.choice(canon.backlog_of(module)).id if channel == "comment" else None
        account_id: str | None = None
        author: SlotAuthor | None = None
        if i not in company_of:
            account = rng.choice(accounts)
            account_id = account.id
            if rng.random() >= NEW_PERSON_SHARE:
                c = rng.choice(account.contacts)
                author = SlotAuthor(name=c.name, email=c.email, role=c.role, persona=c.persona)
        band = _weighted(rng, CHANNEL_LENGTH[channel])
        first, last = HOURS[channel]
        slots.append(
            Slot(
                index=i + 1,
                channel=channel,
                kind=kind,
                module=module,
                account_id=account_id,
                company=company_of.get(i),
                author=author,
                days_ago=rng.randint(1, settings.window_days),  # ≥ 1: never later than the demo clock
                time=f"{rng.randint(first, last):02d}:{rng.randint(0, 59):02d}",
                length_band=band,
                words=LENGTH_BANDS[band],
                sentiment=_sentiment(rng, kind),
                urgency=_weighted(rng, URGENCY[kind]),
                injection=i in injected,
                comment_on=comment_on,
            )
        )
    return Plan(slots=slots, companies=companies)
