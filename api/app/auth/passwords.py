"""Passwords as argon2id PHC strings (ADR-122), through `argon2-cffi`.

New hashes use Authelia's parameters (its `configuration.yml` in v2.0.0-beta.1: 3 passes,
64 MiB, 4 lanes, 32-byte key, 16-byte salt). A PHC string carries its own parameters, so any argon2id digest
verifies as it is: the users file Authelia used imports unchanged, and every reviewer keeps their password.

**The same work for everyone.** `verify` always runs one argon2 verification: an unknown or disabled account
is checked against `UNKNOWN`, a hash of a random secret made with the same parameters, so the answer's time
does not tell whether the name exists. The work runs in a thread: 64 MiB and tens of milliseconds must not
block the event loop.
"""

import asyncio
import secrets
from functools import cached_property

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError

MAX_PASSWORD = 1024  # characters: longer is refused before any work (no hashing of megabytes)
MIN_PASSWORD = 14  # a new password (the CLI): Authelia's policy, kept


class Passwords:
    """Hashes and verifies; `UNKNOWN` is made once, on first use."""

    def __init__(self, hasher: PasswordHasher | None = None) -> None:
        self.hasher = hasher or PasswordHasher(
            time_cost=3, memory_cost=65536, parallelism=4, hash_len=32, salt_len=16, type=Type.ID
        )

    @cached_property
    def unknown(self) -> str:
        """A hash nobody's password matches, with the parameters of a real one: the stand-in's work."""
        return self.hasher.hash(secrets.token_urlsafe(32))

    def hash(self, password: str) -> str:
        return self.hasher.hash(password)

    def check(self, digest: str | None, password: str) -> bool:
        """One argon2 verification, always: against `digest`, or against `unknown` when there is none. False
        for a wrong password, an unreadable digest, a password over `MAX_PASSWORD` (checked, then refused)."""
        try:
            matched = self.hasher.verify(digest or self.unknown, password[:MAX_PASSWORD])
        except (VerificationError, InvalidHashError):
            return False
        return matched and digest is not None and len(password) <= MAX_PASSWORD

    async def verify(self, digest: str | None, password: str) -> bool:
        return await asyncio.to_thread(self.check, digest, password)


def is_phc_argon2id(digest: str) -> bool:
    """An argon2id PHC string, as Authelia writes them (`$argon2id$v=19$m=…,t=…,p=…$salt$hash`)."""
    return digest.startswith("$argon2id$v=19$") and digest.count("$") == 5
