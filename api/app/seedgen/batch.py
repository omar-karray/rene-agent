"""`write` and the review state: a batch is one reviewable YAML file, `seed/generated/<batch>.yaml`.

The file holds everything needed to judge and reproduce it: the settings and seed number, the model and the
prompt versions, the token counts the provider reported, the new accounts, every item with its intended labels
(the shape of `seed/labels.json`, plus `module` and `need`), the items dropped by the checks and why, and the
PO's review (pending / accepted / rejected, edited or not) and load state. A console reload reads it back.

Ids never collide: a batch has a 4-character tag, unique among the batch files, and every id carries it:
items `GEN-<TAG>-01`, new accounts `GACC-<TAG>-1`. The frozen dataset uses `FB-…`, the simulator `SIM-…`, the
canon `ACC-..`, so a generated item is told apart everywhere, and in Plane by its `external_source`
(`cadenza-generated`). A new account's `GACC-…` id is the batch's own: at load it gets its real id in René's
table, `ACC-<n>` from ACC-57 on (`loader.account_ids`, ADR-076), and the file is written back with it.

Writes are atomic (a temporary file, then a rename), so a crash never leaves half a batch.
"""

import hashlib
import re
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

from app.core.yaml_io import safe_load
from app.domain.vocabulary import Channel, FeedbackKind, Segment
from app.seedgen.plan import GenerateSettings

BATCH_ID = re.compile(r"^gen-\d{8}-\d{6}-[0-9A-F]{4}$")
ITEM_ID = re.compile(r"^GEN-[0-9A-F]{4}-\d{2}$")
ReviewStatus = Literal["pending", "accepted", "rejected"]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class GenContact(_Model):
    name: str
    role: str
    email: str


class GenAccount(_Model):
    """A new customer company: what the `account` table holds, plus its people and the model's words."""

    id: str  # GACC-<TAG>-n until loaded, then its ACC-<n> in René's table (the loader, ADR-076)
    ref: str  # the plan's NEW-n
    name: str
    domain: str
    industry: str
    city: str
    plan: str
    seats: int
    segment: Segment
    mrr: int  # computed by code: the contract, or seats x the plan's price
    contract_mrr_eur: int | None = None
    contacts: list[GenContact]


class GenAuthor(_Model):
    name: str
    email: str
    role: str
    persona: str | None = None
    new: bool  # invented in this batch (a new company's person, or a new colleague)


class Labels(_Model):
    """The intended labels, in `seed/labels.json`'s shape. `theme` and `signal` stay empty: a generated item
    belongs to no planted theme; `need` says in words what it asks for, `module` where."""

    id: str
    channel: Channel
    account_id: str  # "" for a tester's feedback sent with no account (`sample_written.py`)
    segment: Segment | None  # None: no account
    author_email: str
    internal_author: bool = False
    days_ago: int
    theme: str | None = None
    signal: int | None = None
    kind: FeedbackKind
    expected_outcome: str  # bug_triage | noise | injection | new_feature | match:BL-xx
    backlog_match: str | None
    flags: list[str]
    sentiment: float
    urgency: int
    module: str
    need: str


class Review(_Model):
    status: ReviewStatus = "pending"
    edited: bool = False  # the PO changed the subject or the body
    at: datetime | None = None


Origin = Literal["generator", "tester"]


class GenItem(_Model):
    """`origin` `tester`: written by a person in Flux's modal, no model (`sample_written.py`); its labels hold
    what they chose (channel, account, author, kind) and neutral values for the rest, which nobody
    labelled."""

    id: str
    channel: Channel
    account_id: str
    account_name: str
    new_account: bool
    author: GenAuthor
    subject: str | None
    body: str
    comment_on: str | None = None
    comment_on_title: str | None = None
    days_ago: int
    time: str
    words: tuple[int, int]
    labels: Labels
    warnings: list[str] = Field(default_factory=list)
    redrafted: bool = False  # passed the checks on the second draft
    review: Review = Field(default_factory=Review)
    loaded_at: datetime | None = None  # written into its channel
    origin: Origin = "generator"


class Dropped(_Model):
    id: str
    channel: Channel
    kind: FeedbackKind
    reasons: list[str]


class Usage(_Model):
    """What the provider reported, summed by code. None: a call reported nothing (a partial sum would lie)."""

    calls: int = 0
    input_tokens: int | None = 0
    output_tokens: int | None = 0


class Batch(_Model):
    batch: str
    tag: str
    created_at: datetime
    settings: GenerateSettings
    provider: str
    model: str
    prompts: dict[str, str]  # prompt name → version
    usage: Usage
    seconds: float
    accounts: list[GenAccount]
    items: list[GenItem]
    dropped: list[Dropped]

    def item(self, item_id: str) -> GenItem:
        return next(i for i in self.items if i.id == item_id)


class BatchSummary(BaseModel):
    batch: str
    created_at: datetime
    model: str
    items: int
    accepted: int
    rejected: int
    pending: int
    loaded: int
    dropped: int
    new_accounts: int


def summary(batch: Batch) -> BatchSummary:
    by = {s: sum(i.review.status == s for i in batch.items) for s in ("pending", "accepted", "rejected")}
    return BatchSummary(
        batch=batch.batch,
        created_at=batch.created_at,
        model=batch.model,
        items=len(batch.items),
        accepted=by["accepted"],
        rejected=by["rejected"],
        pending=by["pending"],
        loaded=sum(i.loaded_at is not None for i in batch.items),
        dropped=len(batch.dropped),
        new_accounts=len(batch.accounts),
    )


# ── Files ───────────────────────────────────────────────────────────────────────────────────────────


class _Dumper(yaml.SafeDumper):
    """Multi-line texts as `|` blocks, so a batch reads like the inject files."""


def _str(dumper: yaml.SafeDumper, value: str) -> yaml.ScalarNode:
    style = "|" if "\n" in value else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", value, style=style)


_Dumper.add_representer(str, _str)


def dump(batch: Batch) -> str:
    data: Any = batch.model_dump(mode="json")
    return yaml.dump(data, Dumper=_Dumper, allow_unicode=True, sort_keys=False, width=120)


def path_of(directory: Path, batch_id: str) -> Path:
    if not BATCH_ID.match(batch_id):
        raise ValueError(f"not a batch id: {batch_id!r}")
    return directory / f"{batch_id}.yaml"


def write_batch(directory: Path, batch: Batch) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = path_of(directory, batch.batch)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(dump(batch), encoding="utf-8")
    tmp.replace(path)
    return path


def read_batch(directory: Path, batch_id: str) -> Batch:
    path = path_of(directory, batch_id)
    return Batch.model_validate(safe_load(path.read_text(encoding="utf-8")))


def list_batches(directory: Path) -> list[Batch]:
    """Every batch file, newest first."""
    batches = [
        Batch.model_validate(safe_load(p.read_text(encoding="utf-8")))
        for p in directory.glob("gen-*.yaml")
        if BATCH_ID.match(p.stem)
    ]
    return sorted(batches, key=lambda b: b.created_at, reverse=True)


def new_batch_id(created_at: datetime, seed: int, taken_tags: Sequence[str]) -> tuple[str, str]:
    """(batch id, tag). The tag hashes the creation time and the seed; a tag already used is hashed again."""
    salt = 0
    while True:
        tag = hashlib.sha256(f"{created_at.isoformat()}:{seed}:{salt}".encode()).hexdigest()[:4].upper()
        if tag not in taken_tags:
            return f"gen-{created_at:%Y%m%d-%H%M%S}-{tag}", tag
        salt += 1


def item_id(tag: str, index: int) -> str:
    return f"GEN-{tag}-{index:02d}"


def account_id(tag: str, number: int) -> str:
    return f"GACC-{tag}-{number}"
