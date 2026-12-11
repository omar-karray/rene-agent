"""`make secrets-rotate` (ADR-121): the store's keys re-sealed with the new master key, or nothing written."""

import pytest

from app.kit.llm.catalog import ProviderEntry
from app.kit.llm.rotation import boxes, rotate_keys
from app.kit.llm.secrets import SecretBox, SecretsUnavailable, new_master_key
from tests.kit.support.memory import MemoryCatalogStore

pytestmark = pytest.mark.anyio

KEY = "gk-test-0123456789abcdef"


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


async def _store(box: SecretBox) -> MemoryCatalogStore:
    store = MemoryCatalogStore()
    for pid in ("gx", "gy"):
        await store.add_provider(
            ProviderEntry(pid, pid, "openai_compatible", "https://m.test/v1"), box.seal(pid, KEY)
        )
    return store


async def test_every_key_is_resealed_with_the_new_master_key() -> None:
    old, new = boxes(
        {"SECRETS_KEY": new_master_key(), "NEW_SECRETS_KEY": new_master_key(), "NEW_SECRETS_KEY_VERSION": "2"}
    )
    store = await _store(old)

    assert await rotate_keys(store, old, new) == 2
    sealed = await store.sealed()
    assert {pid: new.open(pid, s) for pid, s in sealed.items()} == {"gx": KEY, "gy": KEY}
    with pytest.raises(SecretsUnavailable):
        old.open("gx", sealed["gx"])


async def test_a_key_the_old_master_key_cannot_open_leaves_the_store_untouched() -> None:
    old, stranger = SecretBox(new_master_key()), SecretBox(new_master_key())
    store = await _store(stranger)
    before = await store.sealed()

    with pytest.raises(SecretsUnavailable) as refused:
        await rotate_keys(store, old, SecretBox(new_master_key(), 2))

    assert await store.sealed() == before and KEY not in str(refused.value)


def test_both_master_keys_must_be_set() -> None:
    with pytest.raises(SecretsUnavailable, match="NEW_SECRETS_KEY"):
        boxes({"SECRETS_KEY": new_master_key()})
    with pytest.raises(SecretsUnavailable, match="nothing to rotate"):
        boxes({"NEW_SECRETS_KEY": new_master_key()})
