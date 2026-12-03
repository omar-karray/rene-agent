"""Alembic environment: our models are the target, `DATABASE_URL` the database.

Synchronous on purpose: a migration is a one-off CLI step, and psycopg 3 serves both modes from one URL.
Only our tables are compared: LangGraph's checkpoint tables live in the same database but are versioned by
LangGraph (`setup_checkpointer`), so autogenerate and `alembic check` must not propose to drop them.
"""

import logging

from alembic import context
from sqlalchemy import create_engine, pool

from app.db.migrate import include_name
from app.db.models import Base
from app.db.session import database_url

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """`alembic upgrade head --sql`: print the SQL instead of running it (no connection)."""
    context.configure(
        url=database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        include_name=include_name,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(database_url(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, include_name=include_name)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
