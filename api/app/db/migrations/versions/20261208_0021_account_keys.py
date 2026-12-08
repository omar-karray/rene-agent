"""Generated accounts get real account ids (E3b item 1, ADR-076): `GACC-<TAG>-n` → `ACC-<n>` from ACC-57.

A DATA migration. The feedback generator named each new company `GACC-<TAG>-n` (its batch's tag), and the
account key read the number off the end: `GACC-98BA-1`, `GACC-BB52-1` and the canon's `ACC-01` all rendered
« ACC-01 » (bench session 38: three companies under one chip). The loader now gives a new account its real
id at load (`seedgen.loader.account_ids`); this migration renames the 13 already loaded, once.

The mapping is a constant, reviewed in the diff: the loaded batches in creation order, then each batch's
accounts in their own order (`seed/generated/*.yaml`, rewritten with the same ids in the same change). It is
the same on every database that loaded these batches, and the downgrade inverts it exactly. A database
holding another `GACC-…` id (a batch loaded elsewhere, not in this table) stops the upgrade with its ids
rather than guess one: add them to `MAPPING` (online check; `--sql` cannot read rows).

What references an account id, and what is done:
- `account.id` (the row) and `feedback.account_id` (its only foreign key, no ON UPDATE CASCADE): the key is
  dropped, both columns renamed by the mapping, the key recreated (it validates every row again).
- Not rewritten, on purpose: records of what was said at the time. `llm_call.messages`, the chat checkpoints
  and `chat_thread.text`, `bench_answer` (their « ACC-01 » was the collision being fixed). No run's `stats`,
  score, story or activity event holds an account id (prioritize reads accounts in memory; `activity_event`
  names runs, requests, themes, stories).
- Outside Postgres: Plane and Mailpit hold the senders' e-mail addresses, never an account id. The in-app
  drops in storage (`drops/inapp/GEN-….json`) keep the batch id the widget « sent »: ingest takes a drop's
  account id only when the table knows it, else matches its sender's domain (`AccountDirectory.match`), so a
  re-ingest lands on the new id.

Revision ID: 0021
Revises: 0020 (bench conversation)
Create Date: 2026-12-08
"""

from collections.abc import Mapping, Sequence

import sqlalchemy as sa
from alembic import context, op

revision: str = "0021"
down_revision: str | None = "0020"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

FK = "fk_feedback_account_id_account"
GENERATED = "GACC-%"

# Batch id → account id in René's table: the 13 accounts loaded on 2026-12-08, batches by creation time.
MAPPING: dict[str, str] = {
    "GACC-B820-1": "ACC-57",  # gen-20261205-210027-B820 · Éclaireur Solutions
    "GACC-BB52-1": "ACC-58",  # gen-20261206-151020-BB52 · Vexalor Industries
    "GACC-98BA-1": "ACC-59",  # gen-20261206-162007-98BA · Nexalys Énergie
    "GACC-98BA-2": "ACC-60",  # · Artéflor
    "GACC-98BA-3": "ACC-61",  # · Vexel Solutions
    "GACC-98BA-4": "ACC-62",  # · Aquarion
    "GACC-98BA-5": "ACC-63",  # · Lumisens
    "GACC-47B8-1": "ACC-64",  # gen-20261206-190952-47B8 · Éclat Synergie
    "GACC-4BCC-1": "ACC-65",  # gen-20261206-235638-4BCC · Valmora Solutions
    "GACC-A396-1": "ACC-66",  # gen-20261207-171829-A396 · Éclatant Conseil
    "GACC-5D10-1": "ACC-67",  # gen-20261207-174919-5D10 · Aquilon Solutions
    "GACC-B24E-1": "ACC-68",  # gen-20261207-175120-B24E · Nexalys Solutions
    "GACC-6755-1": "ACC-69",  # gen-20261207-175421-6755 · Stratéva
}


def statements(mapping: Mapping[str, str]) -> list[tuple[str, dict[str, str]]]:
    """The updates for one direction: each account row, then its feedback (no row matches: no change)."""
    out: list[tuple[str, dict[str, str]]] = []
    for old, new in mapping.items():
        params = {"old": old, "new": new}
        out.append(("UPDATE account SET id = :new WHERE id = :old", params))
        out.append(("UPDATE feedback SET account_id = :new WHERE account_id = :old", params))
    return out


def _unknown_generated() -> list[str]:
    """`GACC-…` ids the mapping does not hold (online only: offline SQL has no rows to read)."""
    if context.is_offline_mode():
        return []
    query = sa.text("SELECT id FROM account WHERE id LIKE :g ORDER BY id")
    rows = op.get_bind().execute(query, {"g": GENERATED})
    return [str(r[0]) for r in rows if str(r[0]) not in MAPPING]


def _rename(mapping: Mapping[str, str]) -> None:
    op.drop_constraint(FK, "feedback", type_="foreignkey")
    for sql, params in statements(mapping):
        op.execute(sa.text(sql).bindparams(**params))
    op.create_foreign_key(FK, "feedback", "account", ["account_id"], ["id"])


def upgrade() -> None:
    if unknown := _unknown_generated():
        raise RuntimeError(
            f"generated accounts not in 0021's MAPPING: {', '.join(unknown)}; give each an ACC-<n> id after "
            f"{max(MAPPING.values(), key=lambda i: int(i.split('-')[1]))} and run again"
        )
    _rename(MAPPING)


def downgrade() -> None:
    _rename({new: old for old, new in MAPPING.items()})
