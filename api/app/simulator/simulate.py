"""The live-demo simulator (TS.4, PLAN D7): customers writing in, on demand, from hand-written texts.

`POST /simulate/inject` (`simulator/routes.py`) plays the CUSTOMERS, not the agent: it writes what customers
would have sent, and nothing else. A signal is one file of `seed/inject/` (`offline_mobile.yaml`: 8 Plane
Intake tickets, 4 in-app comments), and the simulator writes it through the same doors as `make seed`:
- an intake ticket into the project's Intake queue, its sender and date on the relay line
  (`connectors/relay.py`), tagged `external_source = cadenza-simulation`, `external_id = SIM-…`;
- an in-app comment as the widget drops it, `drops/inapp/<id>.json`, in the shape ingest reads (`InappDrop`).

It never creates a project, a work item, a comment, a label, an e-mail or a database row: the agent's own
pipeline (`/ingest/run`, then `/analysis/run`) picks the items up like any other feedback. Rule 4 is not in
play: nothing here writes the agent's output to Plane, it stands in for the customers who write to it.

Deterministic (rule 13): the texts are fixed, and an item is dated `minutes_before` minutes before the demo
clock (`DEMO_NOW`); an injection of `count` items takes the file's first `count`. Idempotent: the stable
keys are looked up first, so a second injection writes nothing. `make demo-reset` takes all of it back
(Plane's database and the storage volumes are restored whole); never bake after an inject.

`make seed`'s writers (`app/seed/load.py`) take the dataset's `FeedbackItem`, which carries the gold labels;
the simulator reuses the layer under them instead (`relayed_html`, `INAPP_PREFIX`, `InappDrop`, the canon
accounts), so its tickets and drops are byte-for-byte the shape ingest already parses.
"""

from collections.abc import Sequence
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.connectors.plane import PlaneClient
from app.connectors.relay import Sender, relayed_html
from app.core.storage import Storage
from app.core.yaml_io import safe_load
from app.ingest.normalize import INAPP_PREFIX, DropAccount, DropUser, InappDrop
from app.seed.world import World

EXTERNAL_SOURCE = "cadenza-simulation"  # the seed's is `cadenza-seed`: Plane tells the two apart
INJECT_DIR = Path("seed") / "inject"  # under the repository root (`Settings.repo_dir`)
MAX_ITEMS = 12  # the largest signal: the bound of `count`

SimChannel = Literal["intake", "inapp"]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SimAuthor(_Model):
    name: str
    email: str


class SimItem(_Model):
    id: str = Field(pattern=r"^SIM-[A-Z]+-\d{2}$")
    channel: SimChannel
    account: str = Field(pattern=r"^ACC-\d{2}$")
    author: SimAuthor
    minutes_before: int = Field(ge=1)  # strictly before the demo clock: nothing is dated in the future
    subject: str | None = None
    body: str = Field(min_length=1)

    @model_validator(mode="after")
    def _subject_on_tickets_only(self) -> "SimItem":
        if (self.channel == "intake") != (self.subject is not None):
            raise ValueError(f"{self.id}: an intake ticket has a subject, an in-app comment has none")
        return self


class Signal(_Model):
    signal: str
    label: str
    items: list[SimItem] = Field(min_length=1, max_length=MAX_ITEMS)

    @model_validator(mode="after")
    def _oldest_first(self) -> "Signal":
        """The file is in date order, so `count` items are always the first (oldest) ones."""
        minutes = [i.minutes_before for i in self.items]
        if minutes != sorted(minutes, reverse=True) or len(set(minutes)) != len(minutes):
            raise ValueError(f"{self.signal}: items must be listed oldest first, one date each")
        if len({i.id for i in self.items}) != len(self.items):
            raise ValueError(f"{self.signal}: duplicate item ids")
        return self


class Written(BaseModel):
    intake: int = 0
    inapp: int = 0


class InjectReport(BaseModel):
    """`written`: what this injection created; `already`: chosen items found in place, left untouched."""

    signal: str
    written: Written
    already: int


class ProjectMissing(Exception):
    """The Plane project ingest reads does not exist: `make seed` has not run."""


# ── Signals ─────────────────────────────────────────────────────────────────────────────────────────


def load_signals(repo_dir: Path) -> dict[str, Signal]:
    """Every signal of `seed/inject/`, by id (the file's `signal`, which must be its name)."""
    signals: dict[str, Signal] = {}
    for path in sorted((repo_dir / INJECT_DIR).glob("*.yaml")):
        signal = Signal.model_validate(safe_load(path.read_text(encoding="utf-8")))
        if signal.signal != path.stem:
            raise ValueError(f"{path.name}: declares signal {signal.signal!r}")
        signals[signal.signal] = signal
    return signals


def check_accounts(signal: Signal, world: World) -> None:
    """Each author writes from their account's domain: ingest attributes a ticket by the sender's domain."""
    domains = {a.id: a.domain for a in world.accounts}
    for item in signal.items:
        if item.account not in domains:
            raise ValueError(f"{item.id}: unknown account {item.account}")
        if not item.author.email.endswith(f"@{domains[item.account]}"):
            raise ValueError(f"{item.id}: {item.author.email} is not on {domains[item.account]}")


def chosen(signal: Signal, count: int) -> list[SimItem]:
    """The first `count` items: the same ones on every call."""
    return signal.items[:count]


def written_at(item: SimItem, clock: datetime, tz: ZoneInfo) -> datetime:
    """When the customer wrote it: `minutes_before` the demo clock, in the dataset's time zone."""
    return (clock - timedelta(minutes=item.minutes_before)).astimezone(tz)


def drop_key(item: SimItem) -> str:
    return f"{INAPP_PREFIX}{item.id}.json"


def drop(item: SimItem, account_name: str, when: datetime) -> InappDrop:
    """The in-app widget's file, built as ingest's own model so it cannot drift from what ingest reads."""
    return InappDrop(
        id=item.id,
        submitted_at=when,
        account=DropAccount(id=item.account, name=account_name),
        user=DropUser(name=item.author.name, email=item.author.email),
        message=item.body,
    )


def ticket_html(item: SimItem, when: datetime) -> str:
    return relayed_html(Sender(name=item.author.name, email=item.author.email), when, item.body)


# ── Writing ─────────────────────────────────────────────────────────────────────────────────────────


async def inject(
    items: Sequence[SimItem],
    *,
    signal: str,
    plane: PlaneClient,
    project_identifier: str,
    storage: Storage,
    world: World,
    clock: datetime,
    tz: ZoneInfo,
) -> InjectReport:
    """Writes the items not yet in place, oldest first: tickets into Plane Intake, comments as in-app drops.
    Nothing else. Everything is read before the first write, so a missing project writes nothing."""
    names = {a.id: a.name for a in world.accounts}
    project = next((p for p in await plane.projects() if p.identifier == project_identifier), None)
    if project is None:
        raise ProjectMissing(f"no Plane project {project_identifier}: run `make seed` first")
    in_place = {
        i.issue_detail.external_id
        for i in await plane.intake_items(project.id)
        if i.issue_detail.external_source == EXTERNAL_SOURCE
    } | {o.key for o in await storage.list_objects(INAPP_PREFIX)}

    written = Written()
    already = 0
    for item in items:
        when = written_at(item, clock, tz)
        if item.channel == "inapp":
            if drop_key(item) in in_place:
                already += 1
                continue
            body = drop(item, names[item.account], when).model_dump_json(indent=2)
            await storage.put(drop_key(item), body.encode(), content_type="application/json")
            written.inapp += 1
        else:
            if item.id in in_place:
                already += 1
                continue
            await plane.create_intake_item(
                project.id,
                item.subject or "",
                ticket_html(item, when),
                external_source=EXTERNAL_SOURCE,
                external_id=item.id,
            )
            written.intake += 1
    return InjectReport(signal=signal, written=written, already=already)
