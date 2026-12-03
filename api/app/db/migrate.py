"""`python -m app.db.migrate` (make migrate): bring the database to the code's schema, idempotently.

Two owners, one step: Alembic for our tables (`upgrade head`), LangGraph for its checkpoint tables.

Run explicitly (by `make setup`, after a pull that adds a migration, and by the demo scripts), not at
container start: a failing migration then stops a command in the terminal with its error, instead of a
restart loop of the API; the API never changes a schema behind the PO's back, e.g. on a restored golden demo
dump; and there is exactly one writer of DDL, whatever the number of API processes.
"""

import asyncio
import sys
from pathlib import Path
from typing import Literal

from alembic import command
from alembic.config import Config

from app.db.checkpointer import setup_checkpointer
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


def main() -> int:
    command.upgrade(alembic_config(), "head")
    asyncio.run(setup_checkpointer(database_url()))
    print("migrations applied: our schema at head, LangGraph checkpoint tables ready")
    return 0


if __name__ == "__main__":
    sys.exit(main())
