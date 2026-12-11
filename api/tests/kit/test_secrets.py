"""A provider's key at rest (ADR-121): sealed, bound to its provider, opened only by the master key that
sealed it, rotated all or nothing; no error text and no repr holds a key."""

import pytest

from app.kit.llm.secrets import Sealed, SecretBox, SecretsUnavailable, new_master_key, rotate

KEY = "sk-test-0123456789abcdef"


def box(version: int = 1) -> SecretBox:
    return SecretBox(new_master_key(), version)


def test_a_sealed_key_opens_with_its_master_key_for_its_provider_only() -> None:
    b = box()
    sealed = b.seal("google-ai-studio", KEY)

    assert KEY.encode() not in sealed.ciphertext
    assert b.open("google-ai-studio", sealed) == KEY
    with pytest.raises(SecretsUnavailable) as copied:
        b.open("openrouter", sealed)  # a ciphertext copied onto another provider
    assert KEY not in str(copied.value)


def test_rotation_reseals_every_key_and_the_old_master_key_opens_nothing() -> None:
    old, new = box(1), box(2)
    sealed = {"a": old.seal("a", KEY), "b": old.seal("b", "another-key-xyz")}

    rotated = rotate(old, new, sealed)

    assert {k: s.key_version for k, s in rotated.items()} == {"a": 2, "b": 2}
    assert new.open("a", rotated["a"]) == KEY and new.open("b", rotated["b"]) == "another-key-xyz"
    for owner, s in rotated.items():
        with pytest.raises(SecretsUnavailable, match="version 2"):
            old.open(owner, s)
    same_version = SecretBox(new_master_key(), 2)
    with pytest.raises(SecretsUnavailable, match="cannot be opened"):
        same_version.open("a", rotated["a"])


def test_rotation_is_all_or_nothing_and_moves_forward() -> None:
    old, stranger = box(1), box(1)
    sealed = {"a": old.seal("a", KEY), "b": stranger.seal("b", KEY)}

    with pytest.raises(SecretsUnavailable):
        rotate(old, box(2), sealed)
    with pytest.raises(SecretsUnavailable, match="above 1"):
        rotate(old, box(1), {"a": sealed["a"]})


def test_the_master_key_comes_from_the_environment_and_is_checked() -> None:
    assert SecretBox.from_env({}) is None
    assert SecretBox.from_env({"SECRETS_KEY": "<generated>"}) is None
    assert SecretBox.from_env({"SECRETS_KEY": new_master_key(), "SECRETS_KEY_VERSION": "3"}).version == 3  # type: ignore[union-attr]
    with pytest.raises(SecretsUnavailable, match="64 hex characters") as short:
        SecretBox.from_env({"SECRETS_KEY": "deadbeef"})
    assert "deadbeef" not in str(short.value)


def test_no_repr_holds_a_key_or_its_ciphertext() -> None:
    b = box()
    sealed = b.seal("p", KEY)

    assert repr(sealed) == "Sealed(key_version=1)"
    assert repr(b) == "SecretBox(version=1)"
    assert isinstance(sealed, Sealed)
