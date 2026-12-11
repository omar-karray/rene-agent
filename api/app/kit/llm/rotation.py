"""Master key rotation (ADR-121): every sealed provider key opened with the old key, sealed again with the new
one, written in one transaction. The old key is still in `.env` until this returns: a failure leaves the store
and `.env` as they were.

`make secrets-rotate` runs it in the API container with the new key in `NEW_SECRETS_KEY` /
`NEW_SECRETS_KEY_VERSION`, then writes them to `.env` and restarts the API.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.kit.llm.secrets import SECRETS_KEY, SECRETS_KEY_VERSION, SecretBox, SecretsUnavailable, rotate
from app.kit.llm.store import CatalogStore

NEW_SECRETS_KEY = f"NEW_{SECRETS_KEY}"
NEW_SECRETS_KEY_VERSION = f"NEW_{SECRETS_KEY_VERSION}"


def boxes(env: Mapping[str, str]) -> tuple[SecretBox, SecretBox]:
    """The current box and the new one, both from the environment."""
    old = SecretBox.from_env(env)
    new = SecretBox.from_env(
        {SECRETS_KEY: env.get(NEW_SECRETS_KEY, ""), SECRETS_KEY_VERSION: env.get(NEW_SECRETS_KEY_VERSION, "")}
    )
    if old is None:
        raise SecretsUnavailable(f"{SECRETS_KEY} is not set: nothing to rotate from")
    if new is None:
        raise SecretsUnavailable(f"{NEW_SECRETS_KEY} is not set")
    return old, new


async def rotate_keys(store: CatalogStore, old: SecretBox, new: SecretBox) -> int:
    """Re-seal every key; the number re-sealed. Raises (writing nothing) if one key does not open."""
    resealed = rotate(old, new, await store.sealed())
    await store.replace_sealed(resealed)
    return len(resealed)
