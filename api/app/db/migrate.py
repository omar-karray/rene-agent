"""`python -m app.db.migrate` (make migrate): bring the database to the code's schema, idempotently.

Two owners, one step: Alembic for our tables (`upgrade head`), LangGraph for its checkpoint tables. Then one
data step that needs both: the assistant's history rows of older conversations (`backfill_chat_threads`).

Run explicitly (by `make setup`, after a pull that adds a migration, and by the demo scripts), not at
container start: a failing migration then stops a command in the terminal with its error, instead of a
restart loop of the API; the API never changes a schema behind the PO's back, e.g. on a restored golden demo
dump; and there is exactly one writer of DDL, whatever the number of API processes.
"""

import asyncio
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from alembic import command
from alembic.config import Config

from app.db.checkpointer import open_checkpointer, setup_checkpointer
from app.db.models import Base
from app.db.session import database_url

PYPROJECT = Path(__file__).resolve().parents[2] / "pyproject.toml"  # holds [tool.alembic]

NameType = Literal[
    "schema", "table", "column", "index", "unique_constraint", "foreign_key_constraint", "check_constraint"
]


def alembic_config() -> Config:
    return Config(toml_file=PYPROJECT)


def include_name(name: str | None, type_: NameType, parent_names: object) -> bool:
    """Alembic compares a reflected table only if our models define it: LangGraph's checkpoint tables share
    the database, and autogenerate or `alembic check` must never propose to drop them."""
    return type_ != "table" or name in Base.metadata.tables


async def backfill_chat_threads(url: str) -> int:
    """The history rows of the conversations older than `chat_thread` (0010), read from their checkpoints,
    which only LangGraph can decode: hence here, after both schemas, rather than in the SQL migration.
    Inserts missing rows only: idempotent."""
    from app.assistant.threads import CHAT_THREADS_SQL, SqlThreadStore, backfill
    from app.db.session import dispose_engine, get_sessionmaker

    sessions = get_sessionmaker()
    try:
        async with sessions() as session:
            thread_ids = list((await session.scalars(CHAT_THREADS_SQL)).all())
        async with open_checkpointer(url) as saver:
            return await backfill(saver, SqlThreadStore(sessions), thread_ids, datetime.now(UTC))
    finally:
        await dispose_engine()


def main() -> int:
    command.upgrade(alembic_config(), "head")
    url = database_url()
    asyncio.run(setup_checkpointer(url))
    added = asyncio.run(backfill_chat_threads(url))
    print("migrations applied: our schema at head, LangGraph checkpoint tables ready")
    print(f"chat history: {added} older conversations listed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
