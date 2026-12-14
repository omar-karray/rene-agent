"""René's database at a fresh start: which tables keep their rows, which are emptied. The lists are pure; the
SQL is at the end.

The keep-list is explicit and short, each table with its reason; **every other table of the models' metadata
is emptied**, so a table added later is wiped by default (a test checks that the keep-list names real tables
and that every table falls on one side). LangGraph's checkpoint tables are not in the metadata (LangGraph owns
their schema, `db/checkpointer.py`): they are named here, emptied with the rest.

The live database is read too (`classify`): a table it holds that neither list names (a leftover, a table
another tool made) is reported, and the wipe refuses to run while one exists; so does a table of the models
the database lacks (a migration not applied). The schema's own version rows (`alembic_version`, LangGraph's
`checkpoint_migrations`) are never touched.
"""

from collections.abc import Collection, Mapping
from dataclasses import dataclass

from sqlalchemy import MetaData, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.console.fresh_start import Refused

# What survives a fresh start, and why: who may sign in, and what the owner set in the console.
KEPT: Mapping[str, str] = {
    "auth_account": "sign-in: the accounts people sign in with (deploy imports them, the CLI manages them)",
    "auth_attempt": "sign-in: the attempts the lockout counts and auth-activity.sh reads (the audit trail)",
    "provider": "console configuration: the model providers (an env provider's row, a console-added one)",
    "provider_secret": "console configuration: the providers' keys, sealed (write-only in the console)",
    "model": "console configuration: the model catalog and each model's verification (the probe's result)",
    "model_assignment": "console configuration: which provider and model runs each graph",
}
# The schema's version rows: Alembic's and LangGraph's. Never in a wipe, whatever the lists say.
SCHEMA_VERSIONS: Mapping[str, str] = {
    "alembic_version": "the schema's version (Alembic)",
    "checkpoint_migrations": "the checkpoint tables' version (LangGraph)",
}
# LangGraph's checkpoint tables (`db/checkpointer.py`): the paused threads (stories, proposals, chats…).
CHECKPOINT_TABLES: tuple[str, ...] = ("checkpoint_writes", "checkpoint_blobs", "checkpoints")


def wiped_tables(metadata: MetaData) -> tuple[str, ...]:
    """Every table of the models but the kept ones, then LangGraph's: the tables a fresh start empties."""
    return tuple(sorted(set(metadata.tables) - set(KEPT))) + CHECKPOINT_TABLES


def foreign_keys_into(metadata: MetaData, kept: Collection[str], wiped: Collection[str]) -> list[str]:
    """Kept tables whose rows point at a wiped table: `TRUNCATE` would refuse them (and `CASCADE` would empty
    the kept table). Empty for a sound keep-list; a test holds it so."""
    return sorted(
        f"{name}.{fk.parent.name} -> {fk.column.table.name}"
        for name in kept
        for fk in metadata.tables[name].foreign_keys
        if fk.column.table.name in wiped
    )


@dataclass(frozen=True)
class TablePlan:
    """The database's tables, sorted out against the lists."""

    kept: tuple[str, ...]
    wiped: tuple[str, ...]
    unknown: tuple[str, ...]  # in the database, in no list: the wipe refuses
    missing: tuple[str, ...]  # in the models, not in the database (not migrated): the wipe refuses

    @property
    def refusals(self) -> list[str]:
        reasons = []
        if self.unknown:
            reasons.append(
                f"tables no list names: {', '.join(self.unknown)} (add each to KEPT or the models)"
            )
        if self.missing:
            reasons.append(
                f"tables of the models missing in the database: {', '.join(self.missing)} (migrate)"
            )
        return reasons


def classify(live: Collection[str], metadata: MetaData) -> TablePlan:
    """The live tables against the lists. LangGraph's tables are optional: a database where no graph ever
    paused may not have them yet."""
    wiped = wiped_tables(metadata)
    known = set(KEPT) | set(wiped) | set(SCHEMA_VERSIONS)
    return TablePlan(
        kept=tuple(t for t in KEPT if t in live),
        wiped=tuple(t for t in wiped if t in live),
        unknown=tuple(sorted(set(live) - known)),
        missing=tuple(sorted(set(metadata.tables) - set(live))),
    )


def truncate_statement(tables: Collection[str]) -> str:
    """One `TRUNCATE` for all of them: foreign keys between them are fine in one statement, sequences restart,
    and no `CASCADE` (a kept table pointing at one would make it fail, never empty the kept table)."""
    if not tables:
        raise ValueError("nothing to truncate")
    return f"TRUNCATE TABLE {', '.join(_quoted(t) for t in tables)} RESTART IDENTITY"


def _quoted(name: str) -> str:
    if not name.replace("_", "").isalnum() or not name.islower():  # the lists' own names, never user input
        raise ValueError(f"unexpected table name {name!r}")
    return f'"{name}"'


# ── SQL ─────────────────────────────────────────────────────────────────────────────────────────────

LOCK_TIMEOUT = "30s"  # a request holding a table longer than this fails the wipe rather than hanging it


class SqlTables:
    """The live database: its tables, their rows, the wipe."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def live(self) -> set[str]:
        """The tables of the `public` schema (where René's and LangGraph's live)."""
        async with self._sessions() as session:
            rows = await session.scalars(text("select tablename from pg_tables where schemaname = 'public'"))
            return set(rows)

    async def counts(self, tables: Collection[str]) -> dict[str, int]:
        async with self._sessions() as session:
            return {
                t: int(await session.scalar(text(f"select count(*) from {_quoted(t)}")) or 0) for t in tables
            }

    async def wipe(self, plan: TablePlan) -> dict[str, int]:
        """Empties the plan's wiped tables in one transaction; returns the rows each held."""
        if plan.refusals:
            raise Refused("; ".join(plan.refusals))
        async with self._sessions() as session, session.begin():
            await session.execute(text(f"set local lock_timeout = '{LOCK_TIMEOUT}'"))
            held = {
                t: int(await session.scalar(text(f"select count(*) from {_quoted(t)}")) or 0)
                for t in plan.wiped
            }
            await session.execute(text(truncate_statement(plan.wiped)))
        return held
