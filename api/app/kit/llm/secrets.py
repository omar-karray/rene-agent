"""A provider's key at rest (ADR-121): sealed with AES-GCM under the master key `SECRETS_KEY`, write-only.

`make env` writes `SECRETS_KEY` (64 hex characters, 32 bytes) into `.env`; `SECRETS_KEY_VERSION` (default 1)
names it. Each sealed key keeps the version that sealed it and is bound to its provider (the provider's id is
the associated data: a ciphertext copied onto another provider does not open). `make secrets-rotate`
(`kit/llm/rotate.py`) re-seals every key under a new master key with the next version; the old master key then
opens nothing.

No value ever leaves this module but to the client that calls the provider: an error names the provider and
the versions, never the key nor a piece of it, and `Sealed`'s repr holds no bytes.
"""

from __future__ import annotations

import os
import secrets
from collections.abc import Mapping
from dataclasses import dataclass, field

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

SECRETS_KEY = "SECRETS_KEY"
SECRETS_KEY_VERSION = "SECRETS_KEY_VERSION"
KEY_BYTES = 32  # AES-256
NONCE_BYTES = 12  # GCM's standard nonce


class SecretsUnavailable(Exception):
    """A key cannot be sealed or opened: no master key, a malformed one, or one that did not seal it. The
    message never holds a key."""


@dataclass(frozen=True)
class Sealed:
    """A key as stored: ciphertext (with its tag), nonce, and the master key version that sealed it."""

    ciphertext: bytes = field(repr=False)
    nonce: bytes = field(repr=False)
    key_version: int


def new_master_key() -> str:
    """A fresh master key, as `.env` holds it: 64 hex characters."""
    return secrets.token_hex(KEY_BYTES)


class SecretBox:
    """Seals and opens provider keys under one master key."""

    def __init__(self, master_key: str, version: int = 1) -> None:
        try:
            raw = bytes.fromhex(master_key.strip())
        except ValueError:
            raw = b""
        if len(raw) != KEY_BYTES:
            raise SecretsUnavailable(
                f"{SECRETS_KEY} is not {KEY_BYTES * 2} hex characters: `make env` makes one"
            )
        if version < 1:
            raise SecretsUnavailable(f"{SECRETS_KEY_VERSION} must be 1 or more")
        self._aead = AESGCM(raw)
        self.version = version

    def __repr__(self) -> str:
        return f"SecretBox(version={self.version})"

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> SecretBox | None:
        """The box of `SECRETS_KEY`; None when it is unset (a console key cannot then be set or read)."""
        e = os.environ if env is None else env
        master = e.get(SECRETS_KEY, "")
        if not master or master == "<generated>":
            return None
        try:
            version = int(e.get(SECRETS_KEY_VERSION) or 1)
        except ValueError:
            raise SecretsUnavailable(f"{SECRETS_KEY_VERSION} is not a number") from None
        return cls(master, version)

    def seal(self, owner: str, value: str) -> Sealed:
        """`value` sealed for the provider `owner`."""
        nonce = os.urandom(NONCE_BYTES)
        return Sealed(self._aead.encrypt(nonce, value.encode(), owner.encode()), nonce, self.version)

    def open(self, owner: str, sealed: Sealed) -> str:
        """The key of the provider `owner`. Raises `SecretsUnavailable` when this master key did not seal
        it."""
        if sealed.key_version != self.version:
            raise SecretsUnavailable(
                f"the key of {owner} was sealed with master key version {sealed.key_version}, and "
                f"{SECRETS_KEY} is version {self.version}: set its key again, or restore that master key"
            )
        try:
            return self._aead.decrypt(sealed.nonce, sealed.ciphertext, owner.encode()).decode()
        except InvalidTag:
            raise SecretsUnavailable(
                f"the key of {owner} cannot be opened with this {SECRETS_KEY} (version {self.version})"
            ) from None


def rotate(old: SecretBox, new: SecretBox, sealed: Mapping[str, Sealed]) -> dict[str, Sealed]:
    """Every key opened with `old` and sealed again with `new`. All or nothing: one key that `old` cannot open
    raises before anything is returned, so the caller writes nothing."""
    if new.version <= old.version:
        raise SecretsUnavailable(f"the new master key's version must be above {old.version}")
    return {owner: new.seal(owner, old.open(owner, s)) for owner, s in sealed.items()}
