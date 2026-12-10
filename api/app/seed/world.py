"""The Cadenza world canon (`seed/world/*.yaml`): typed schema, loader, derived facts, integrity checks.

The canon stores minimal facts (seats, plan, contract price); segment and MRR are derived here by code
(hard rule 1). `check_integrity` returns every violation so the test shows them all at once.
See docs/DATASET.md.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.core.yaml_io import safe_load
from app.domain.vocabulary import Segment
from app.prioritization.rules.factors import PriorityRules
from app.prioritization.rules.triage import TriageRules
from app.stories.estimation.scale import FIBONACCI

FIBONACCI_POINTS = frozenset(FIBONACCI)  # one scale, estimation's (T6.3)
EXPECTED_ACCOUNTS = 43
EXPECTED_SEGMENT_SPLIT = {"enterprise": 6, "mid": 14, "smb": 23}
EXPECTED_PERSONAS = 6
EXPECTED_BACKLOG_ITEMS = 35
EXPECTED_REFERENCE_STORIES = 5
MUST_MAX_SHARE = 0.6  # PLAN D9: Must never takes more than 60 % of the capacity
# The weak-signal cap (TV.1 decision 3) lowers a ceiling into the horizon: a Must cap lowers nothing, a Won't
# cap would push a weak signal out of the plan, which is the PO's call, not a rule's.
CEILING_CAPS = frozenset({"should", "could"})
# Themes matched to existing items: planted signals #5 and #4, wave 2 (API tokens, Jira/Asana import), wave 3
# (search filters, client portal, Spart AI, MCP tools, API lists, Discord threads).
MATCH_TARGETS = (
    *("BL-06", "BL-07", "BL-26", "BL-27"),
    *("BL-22", "BL-30", "BL-31", "BL-32", "BL-33", "BL-34", "BL-35"),
)
# Planted signals that must be discovered as NEW: no backlog title may already cover them.
MUST_BE_ABSENT = {
    "SSO / SAML": re.compile(r"\b(sso|saml)\b", re.I),
    "Gantt PDF export": re.compile(r"\bpdf\b", re.I),
    "Microsoft Teams": re.compile(r"\bteams\b", re.I),
    "offline mode": re.compile(r"hors[ -]ligne|offline", re.I),
    "Bitbucket / Azure DevOps": re.compile(r"bitbucket|azure devops", re.I),
}


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Company(_Model):
    name: str
    legal_name: str
    fictional: Literal[True]
    tagline: str
    pitch: str
    founded: int
    headquarters: str
    employees: int
    customers_total: int
    domain: str
    support_email: str
    product_owner_email: str


class TeamMember(_Model):
    id: str
    name: str
    role: str
    email: str
    note: str | None = None


class Plan(_Model):
    id: str
    name: str
    price_per_seat_eur: int | None
    max_seats: int | None = None
    includes: list[str] = Field(default_factory=list)


class SegmentDef(_Model):
    label: str
    max_seats: int | None


class Release(_Model):
    version: str
    days_ago: int = Field(gt=0)
    highlights: list[str]


class CompanyFile(_Model):
    company: Company
    team: list[TeamMember]
    plans: list[Plan]
    segments: dict[Segment, SegmentDef]
    releases: list[Release]
    glossary: dict[str, str]


class Module(_Model):
    id: str
    name: str
    status: Literal["disponible", "partiel", "absent"]
    features: list[str]
    known_limits: list[str] = Field(default_factory=list)


class Persona(_Model):
    id: str
    name: str
    typical_segment: Segment
    role: str
    goals: list[str]
    frustrations: list[str]
    vocabulary: list[str]
    channels: list[Literal["email", "ticket", "comment"]]
    tone: str


class KeyResult(_Model):
    id: str
    text: str


class Okr(_Model):
    id: str
    objective: str
    key_results: list[KeyResult]


class Lens(_Model):
    id: str
    name: str
    okrs: list[str]
    segment_weights: dict[Segment, float]


class Delivery(_Model):
    sprint_length_days: int
    sprint_capacity_points: int
    squads: int
    # The plan's span (TV.1): MoSCoW fills `horizon_sprints * sprint_capacity_points`, less the bug share.
    horizon_sprints: int = Field(ge=1)
    bug_reserve: float = Field(ge=0, lt=1)


class Strategy(_Model):
    vision: str
    north_star_metric: str
    okrs: list[Okr]
    lenses: list[Lens]
    delivery: Delivery
    # validated by the domain model itself (scales complete and ordered, confidence levels, the cap's types);
    # v1's `ScoringRules` plus prioritization's keys, so v1 readers keep reading it unchanged
    scoring: PriorityRules
    triage: TriageRules  # bug severity thresholds (TT.4), positive by the domain model
    principles: list[str]


class Contact(_Model):
    name: str
    role: str
    email: str
    persona: str | None = None


class Account(_Model):
    id: str = Field(pattern=r"^ACC-\d{2}$")
    name: str
    domain: str
    industry: str
    city: str
    plan: str
    seats: int = Field(gt=0)
    contract_mrr_eur: int | None = None
    customer_since: str = Field(pattern=r"^\d{4}-\d{2}$")
    health: Literal["vert", "orange", "rouge"]
    contacts: list[Contact] = Field(min_length=1)


class Criterion(_Model):
    given: str
    when: str
    then: str


class Story(_Model):
    as_a: str
    i_want: str
    so_that: str
    acceptance_criteria: list[Criterion]


class BacklogItem(_Model):
    id: str = Field(pattern=r"^BL-\d{2}$")
    title: str
    kind: Literal["story", "bug", "chore"]
    module: str
    state: Literal["backlog", "todo", "in_progress", "done"]
    priority: Literal["urgent", "high", "medium", "low", "none"]
    points: int | None = None
    created_days_ago: int = Field(ge=0)
    labels: list[str] = Field(default_factory=list)
    reference: bool = False
    story: Story | None = None
    description: str | None = None


class World(_Model):
    company: CompanyFile
    modules: list[Module]
    personas: list[Persona]
    strategy: Strategy
    accounts: list[Account]
    backlog: list[BacklogItem]

    def plan(self, plan_id: str) -> Plan:
        return next(p for p in self.company.plans if p.id == plan_id)


def default_world_dir() -> Path:
    """`seed/world/` of the repository the settings name (`REPO_DIR`: `/repo` in copilot-api, the checkout
    otherwise), so a runner the console starts in the container reads the same world as on the host (TC.32:
    the file's own place pointed at `/seed/world` there)."""
    from app.core.settings import get_settings

    return get_settings().repo_dir / "seed" / "world"


def _read(path: Path) -> dict[str, object]:
    data = safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path.name}: expected a mapping at the top level")
    return data


def load_world(directory: Path | None = None) -> World:
    d = directory or default_world_dir()
    return World.model_validate(
        {
            "company": _read(d / "company.yaml"),
            "modules": _read(d / "product.yaml")["modules"],
            "personas": _read(d / "personas.yaml")["personas"],
            "strategy": _read(d / "strategy.yaml"),
            "accounts": _read(d / "accounts.yaml")["accounts"],
            "backlog": _read(d / "backlog.yaml")["items"],
        }
    )


def segment_of(world: World, seats: int) -> Segment:
    """Segment from seat count, using the thresholds of company.yaml (smb ≤ 50 < mid ≤ 250 < enterprise)."""
    for name in ("smb", "mid"):
        limit = world.company.segments[name].max_seats
        if limit is not None and seats <= limit:
            return name
    return "enterprise"


def mrr_eur(world: World, account: Account) -> int:
    """Monthly recurring revenue: the negotiated contract for Enterprise, else seats x price per seat."""
    if account.contract_mrr_eur is not None:
        return account.contract_mrr_eur
    price = world.plan(account.plan).price_per_seat_eur
    if price is None:
        raise ValueError(f"{account.id}: plan {account.plan} has no seat price and no contract")
    return account.seats * price


def _duplicates(values: list[str]) -> set[str]:
    seen: set[str] = set()
    return {v for v in values if v in seen or seen.add(v)}  # type: ignore[func-returns-value]


def check_integrity(world: World) -> list[str]:
    errors: list[str] = []
    err = errors.append
    plans = {p.id for p in world.company.plans}
    modules = {m.id for m in world.modules}
    personas = {p.id for p in world.personas}
    okrs = {o.id for o in world.strategy.okrs}
    segments = set(world.company.segments)

    # ids
    for label, ids in (
        ("account", [a.id for a in world.accounts]),
        ("backlog", [b.id for b in world.backlog]),
        ("module", [m.id for m in world.modules]),
        ("persona", [p.id for p in world.personas]),
        ("contact e-mail", [c.email for a in world.accounts for c in a.contacts]),
        ("account domain", [a.domain for a in world.accounts]),
    ):
        if dup := _duplicates(ids):
            err(f"duplicate {label}: {sorted(dup)}")

    # company and team: fictional, *.test only
    if not world.company.company.domain.endswith(".test"):
        err("company domain must be *.test")
    for m in world.company.team:
        if not m.email.endswith(f"@{world.company.company.domain}"):
            err(f"team {m.id}: e-mail outside the company domain")

    # accounts
    if len(world.accounts) != EXPECTED_ACCOUNTS:
        err(f"expected {EXPECTED_ACCOUNTS} accounts, got {len(world.accounts)}")
    split = {s: 0 for s in EXPECTED_SEGMENT_SPLIT}
    for a in world.accounts:
        seg = segment_of(world, a.seats)
        split[seg] += 1
        if a.plan not in plans:
            err(f"{a.id}: unknown plan {a.plan}")
            continue
        if (a.plan == "enterprise") != (seg == "enterprise"):
            err(f"{a.id}: plan {a.plan} inconsistent with segment {seg} ({a.seats} seats)")
        if (a.plan == "enterprise") != (a.contract_mrr_eur is not None):
            err(f"{a.id}: contract_mrr_eur must be set for Enterprise and only for Enterprise")
        max_seats = world.plan(a.plan).max_seats
        if max_seats is not None and a.seats > max_seats:
            err(f"{a.id}: {a.seats} seats exceed the {a.plan} plan limit ({max_seats})")
        if not a.domain.endswith(".test"):
            err(f"{a.id}: domain must be *.test")
        for c in a.contacts:
            if not c.email.endswith(f"@{a.domain}"):
                err(f"{a.id}: contact e-mail {c.email} not on {a.domain}")
            if c.persona is not None and c.persona not in personas:
                err(f"{a.id}: unknown persona {c.persona}")
    if split != EXPECTED_SEGMENT_SPLIT:
        err(f"segment split {split} != expected {EXPECTED_SEGMENT_SPLIT}")

    # personas
    if len(world.personas) != EXPECTED_PERSONAS:
        err(f"expected {EXPECTED_PERSONAS} personas, got {len(world.personas)}")

    # strategy
    for lens in world.strategy.lenses:
        if set(lens.segment_weights) != segments:
            err(f"lens {lens.id}: weights must cover {sorted(segments)}")
        if missing := set(lens.okrs) - okrs:
            err(f"lens {lens.id}: unknown OKRs {sorted(missing)}")
    scoring = world.strategy.scoring
    if scoring.moscow.must > MUST_MAX_SHARE:
        err(f"scoring: Must share {scoring.moscow.must} exceeds {MUST_MAX_SHARE} of capacity (D9)")
    for size, points in scoring.effort_tshirt_points.items():
        if points not in FIBONACCI_POINTS:
            err(f"scoring: T-shirt {size} = {points} points is not on the Fibonacci scale")
    cap = scoring.ceiling_cap
    if cap.cap not in CEILING_CAPS:
        err(f"scoring: ceiling_cap {cap.cap} must be one of {sorted(CEILING_CAPS)} (decision 3)")
    if len(set(cap.flags)) != len(cap.flags):
        err(f"scoring: ceiling_cap lists a flag twice ({', '.join(cap.flags)})")

    # backlog
    if len(world.backlog) != EXPECTED_BACKLOG_ITEMS:
        err(f"expected {EXPECTED_BACKLOG_ITEMS} backlog items, got {len(world.backlog)}")
    references = [b for b in world.backlog if b.reference]
    if len(references) != EXPECTED_REFERENCE_STORIES:
        err(f"expected {EXPECTED_REFERENCE_STORIES} reference stories, got {len(references)}")
    for b in world.backlog:
        if b.module not in modules:
            err(f"{b.id}: unknown module {b.module}")
        if b.points is not None and b.points not in FIBONACCI_POINTS:
            err(f"{b.id}: {b.points} points is not on the Fibonacci scale")
        if b.reference:
            if b.state != "done" or b.points is None or b.story is None:
                err(f"{b.id}: a reference story must be done, estimated and written as a story")
            elif len(b.story.acceptance_criteria) < 2:
                err(f"{b.id}: a reference story needs at least 2 acceptance criteria")
        for signal, pattern in MUST_BE_ABSENT.items():
            if pattern.search(b.title):
                err(f"{b.id}: covers '{signal}', which the agent must discover as new")
    by_id = {b.id: b for b in world.backlog}
    for target in MATCH_TARGETS:
        if target not in by_id or by_id[target].state != "backlog":
            err(f"{target}: must exist in state 'backlog' (match target of a theme)")

    return errors
