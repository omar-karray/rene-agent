"""Every account renders its own key (E3b item 1, ADR-076).

A generated batch named a new company `GACC-<TAG>-n` and the key read the number off its end: `GACC-98BA-1`,
`GACC-BB52-1` and the canon's `ACC-01` all rendered « ACC-01 ». Now the loader gives a new account the next
free `ACC-<n>` from ACC-57, and migration 0021 renames the 13 loaded before. Offline: the canon file, the
batch files, the migration's own module and its `--sql` output.
"""

import importlib.util
import io
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import cast

import pytest
import yaml
from alembic import command

from app.assistant.checks import oracles as orc
from app.core.settings import get_settings
from app.db.migrate import alembic_config
from app.domain.keys import FIRST_GENERATED_ACCOUNT, account_number, format_key
from app.seedgen.batch import GenAccount, GenContact, list_batches
from app.seedgen.loader import account_ids, with_account_ids
from tests.seedgen_fakes import batch, item

REPO = Path(__file__).resolve().parents[2]
MIGRATION = REPO / "api/app/db/migrations/versions/20261208_0021_account_keys.py"


def migration() -> ModuleType:
    spec = importlib.util.spec_from_file_location("migration_0021", MIGRATION)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


MAPPING: dict[str, str] = migration().MAPPING


def canon_ids() -> list[str]:
    data = yaml.safe_load((REPO / "seed/world/accounts.yaml").read_text(encoding="utf-8"))
    return [str(a["id"]) for a in data["accounts"]]


def rendered(account_id: str) -> str | None:
    number = account_number(account_id)
    return None if number is None else format_key("account", number)


# ── The key ─────────────────────────────────────────────────────────────────────────────────────────


def test_an_account_number_is_read_off_an_account_key_only() -> None:
    assert (account_number("ACC-05"), account_number("ACC-57"), account_number("ACC-123")) == (5, 57, 123)
    assert account_number("GACC-98BA-1") is None  # never its tag's last digit
    assert account_number("acc-05") is None and account_number("ACC-") is None and account_number("") is None


def test_every_account_renders_a_unique_key_that_is_its_own_id() -> None:
    """The canon's 43 and the 13 generated ones migration 0021 names: one key each, and the key is the id."""
    ids = canon_ids() + list(MAPPING.values())
    keys = [rendered(i) for i in ids]
    assert keys == ids  # each renders as itself: the chip, the link and the row say the same
    assert len(set(keys)) == len(ids)
    assert max(account_number(i) or 0 for i in canon_ids()) < FIRST_GENERATED_ACCOUNT


def test_no_loaded_batch_file_keeps_a_batch_id_and_unloaded_ones_keep_theirs() -> None:
    """A loaded batch's accounts have their account key: the files 0021 covers say its new ids, a batch
    loaded since says the key the loader gave it (`ACC-70`); a batch never loaded keeps its `GACC-…` (the
    loader names it at load)."""
    for b in list_batches(REPO / "seed/generated"):
        loaded = {i.account_id for i in b.items if i.loaded_at is not None}
        for account in b.accounts:
            assert account.id not in MAPPING, b.batch
            if account.id in loaded:
                assert account_number(account.id) is not None, (b.batch, account.id)
        for i in b.items:
            assert i.account_id == i.labels.account_id, i.id


def test_an_oracle_binds_an_account_without_a_key_and_cites_none() -> None:
    facts = cast(orc.Facts, SimpleNamespace(feedback=()))
    odd = orc._account_bound(orc.AccountFact("GACC-98BA-1", "Nexalys Énergie", "smb", 12), facts)
    assert odd.fields == {"name": "Nexalys Énergie"} and odd.cites == ()
    [cite] = orc._account_bound(orc.AccountFact("ACC-59", "Nexalys Énergie", "smb", 12), facts).cites
    assert cite.ids == (59,)


# ── At load ─────────────────────────────────────────────────────────────────────────────────────────


def company(account_id: str, domain: str) -> GenAccount:
    return GenAccount(
        id=account_id, ref="NEW-1", name="Société", domain=domain, industry="Conseil", city="Lyon",
        plan="team", seats=5, segment="smb", mrr=45,
        contacts=[GenContact(name="A B", role="Gérante", email=f"a@{domain}")],
    )  # fmt: skip


def test_a_new_account_gets_the_next_free_key_from_57_and_a_known_domain_keeps_its_id() -> None:
    canon = {"hexalis.test": "ACC-01", "pivoine.test": "ACC-43"}
    fresh = [company("GACC-AB12-1", "ombelle.test"), company("GACC-AB12-2", "HEXALIS.test")]
    assert account_ids(fresh, canon) == {"GACC-AB12-1": "ACC-57", "GACC-AB12-2": "ACC-01"}

    after = canon | {"ombelle.test": "ACC-57", "tamaris.test": "ACC-69"}
    later = [company("GACC-CD34-1", "ombelle.test"), company("GACC-CD34-2", "girofle.test")]
    assert account_ids(later, after) == {"GACC-CD34-1": "ACC-57", "GACC-CD34-2": "ACC-70"}
    assert account_ids(later, after) == account_ids(later, after)  # deterministic


def test_a_renamed_batch_says_the_new_id_wherever_it_named_the_account() -> None:
    b = batch([item(1, "email"), item(2, "inapp", subject=None)])
    renamed = with_account_ids(b, {"GACC-AB12-1": "ACC-57"})
    assert [a.id for a in renamed.accounts] == ["ACC-57"]
    assert {(i.account_id, i.labels.account_id) for i in renamed.items} == {("ACC-57", "ACC-57")}
    assert with_account_ids(b, {}) is b and b.accounts[0].id == "GACC-AB12-1"  # the input is not changed


# ── Migration 0021 ──────────────────────────────────────────────────────────────────────────────────


@pytest.fixture
def offline_sql(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://user@db.invalid/copilot")
    get_settings.cache_clear()
    buffer = io.StringIO()
    config = alembic_config()
    config.output_buffer = buffer
    command.upgrade(config, "0020:0021", sql=True)
    yield buffer.getvalue()
    get_settings.cache_clear()


def test_the_mapping_is_one_to_one_onto_fresh_keys() -> None:
    assert all(old.startswith("GACC-") for old in MAPPING)
    numbers = [account_number(new) for new in MAPPING.values()]
    assert numbers == list(range(FIRST_GENERATED_ACCOUNT, FIRST_GENERATED_ACCOUNT + len(MAPPING)))
    assert not set(MAPPING.values()) & set(canon_ids())


def test_the_upgrade_renames_rows_and_feedback_under_a_dropped_then_recreated_key(offline_sql: str) -> None:
    sql = offline_sql
    drop = sql.index("ALTER TABLE feedback DROP CONSTRAINT fk_feedback_account_id_account")
    create = sql.index("ALTER TABLE feedback ADD CONSTRAINT fk_feedback_account_id_account FOREIGN KEY")
    for old, new in MAPPING.items():
        row = sql.index(f"UPDATE account SET id = '{new}' WHERE id = '{old}'")
        fed = sql.index(f"UPDATE feedback SET account_id = '{new}' WHERE account_id = '{old}'")
        assert drop < row < fed < create


def test_the_downgrade_inverts_the_mapping() -> None:
    module = migration()
    up = module.statements(MAPPING)
    down = module.statements({new: old for old, new in MAPPING.items()})
    assert [(p["new"], p["old"]) for _, p in up] == [(p["old"], p["new"]) for _, p in down]
