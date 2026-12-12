"""argon2id in PHC form (app/auth/passwords.py): Authelia's digests verify unchanged; always one check."""

from argon2 import PasswordHasher, Type
from argon2.low_level import hash_secret

from app.auth.passwords import (
    MAX_LANES,
    MAX_MEMORY_KIB,
    MAX_PASSES,
    MAX_PASSWORD,
    Passwords,
    is_phc_argon2id,
    within_bounds,
)


def authelia_digest(password: str) -> str:
    """A digest as Authelia writes it with René's settings (argon2id, t=3, m=64 MiB, p=4, 32-byte key, 16-byte
    salt), made here: no real hash is ever stored in the repository."""
    salt = b"0123456789abcdef"
    raw = hash_secret(
        password.encode(), salt, time_cost=3, memory_cost=65536, parallelism=4, hash_len=32, type=Type.ID
    )
    return raw.decode()


def test_an_authelia_digest_verifies_as_it_is() -> None:
    digest = authelia_digest("an-invented-reviewer-pass")
    assert digest.startswith("$argon2id$v=19$m=65536,t=3,p=4$") and is_phc_argon2id(digest)
    passwords = Passwords()
    assert passwords.check(digest, "an-invented-reviewer-pass")
    assert not passwords.check(digest, "another-pass-entirely")


def test_new_hashes_use_authelias_parameters() -> None:
    assert Passwords().hash("an-invented-admin-pass").startswith("$argon2id$v=19$m=65536,t=3,p=4$")


class Counting(PasswordHasher):
    def __init__(self) -> None:
        super().__init__(time_cost=1, memory_cost=8, parallelism=1)
        self.verified: list[str] = []

    def verify(self, hash: str | bytes, password: str | bytes) -> bool:
        self.verified.append(str(hash))
        return super().verify(hash, password)


def test_no_digest_still_costs_one_verification_against_the_stand_in() -> None:
    hasher = Counting()
    passwords = Passwords(hasher)
    assert not passwords.check(None, "anything-at-all")
    assert hasher.verified == [passwords.unknown]  # the same work as a real account's


def test_an_overlong_or_unreadable_digest_is_refused_not_raised() -> None:
    passwords = Passwords(Counting())
    digest = passwords.hash("x" * MAX_PASSWORD)
    assert passwords.check(digest, "x" * MAX_PASSWORD)
    assert not passwords.check(digest, "x" * (MAX_PASSWORD + 1))  # checked (cut), then refused
    assert not passwords.check("$2y$10$not-argon", "whatever")


def costly(memory: int = 8, passes: int = 1, lanes: int = 1) -> str:
    """A digest with the given cost, written by hand (making one with a huge cost would take that cost)."""
    real = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1).hash("an-invented-pass-here")
    salt_and_hash = real.split("$", 4)[4]
    return f"$argon2id$v=19$m={memory},t={passes},p={lanes}${salt_and_hash}"


def test_a_digest_over_the_cost_bounds_is_never_verified_as_it_is() -> None:
    assert within_bounds(costly()) and within_bounds(costly(MAX_MEMORY_KIB, MAX_PASSES, MAX_LANES))
    for unbounded in (costly(memory=MAX_MEMORY_KIB * 32), costly(passes=10_000), costly(lanes=64)):
        assert not within_bounds(unbounded)
        hasher = Counting()
        passwords = Passwords(hasher)
        assert not passwords.check(unbounded, "an-invented-pass-here")
        assert hasher.verified == [passwords.unknown]  # the stand-in's usual work, never the digest's cost
    assert not within_bounds("$argon2id$v=19$m=lots$x$y")
