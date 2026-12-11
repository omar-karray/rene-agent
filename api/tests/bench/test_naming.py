"""A session's name (`app/bench/naming.py`, ADR-120): the model's slug, four hex digits, renamable."""

import random
import re

import pytest

from app.bench.naming import NAME_CHARS, SLUG_CHARS, NameRefused, new_name, normalised, passes, slug


@pytest.mark.parametrize(
    ("model", "expected"),
    [
        ("google/gemma-4-26b-a4b", "gemma-4-26b-a4b"),  # the last path segment
        ("mistral-small-2603", "mistral-small-2603"),
        ("Mistral-Medium-2604", "mistral-medium-2604"),  # lowercase
        ("ibm/granite-4.2-8b", "granite-4.2-8b"),  # dots kept
        ("lmstudio-community/qwen3:30b-a3b@q4_k_m", "qwen3-30b-a3b-q4-k-m"),  # each run of others is one -
        ("  spaced  out  ", "spaced-out"),
        ("org/--weird__/", "model"),  # nothing usable after the last slash
    ],
)
def test_the_slug_is_the_models_last_segment_in_lowercase(model: str, expected: str) -> None:
    assert slug(model) == expected


def test_a_long_model_id_is_cut_to_the_slug_length() -> None:
    model = "publisher/" + "a" * 60 + "-" + "b" * 59  # 120 characters after the publisher
    found = slug(model)
    assert len(found) <= SLUG_CHARS
    assert found == "a" * SLUG_CHARS


def test_a_new_name_is_the_slug_and_four_hex_digits() -> None:
    name = new_name("google/gemma-4-26b-a4b", lambda _: False, random.Random(1))
    assert re.fullmatch(r"gemma-4-26b-a4b-[0-9a-f]{4}", name)
    assert len(new_name("x/" + "z" * 120, lambda _: False)) <= NAME_CHARS


def test_a_collision_draws_again() -> None:
    first = new_name("gemma", lambda _: False, random.Random(7))
    asked: list[str] = []

    def taken(name: str) -> bool:
        asked.append(name)
        return name == first

    second = new_name("gemma", taken, random.Random(7))  # the same draw comes first, and is taken
    assert asked[0] == first
    assert second != first
    assert re.fullmatch(r"gemma-[0-9a-f]{4}", second)


@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        ("Gemma4 testing toolv1", "gemma4-testing-toolv1"),  # spaces become -
        ("  gemma-4  ", "gemma-4"),
        ("Qwen3 · prompt v18!", "qwen3-prompt-v18"),
    ],
)
def test_a_rename_is_normalised_like_a_slug(typed: str, expected: str) -> None:
    assert normalised(typed) == expected


@pytest.mark.parametrize("typed", ["", "   ", "!!!", "-", "x" * (NAME_CHARS + 1)])
def test_an_empty_or_too_long_name_is_refused(typed: str) -> None:
    with pytest.raises(NameRefused):
        normalised(typed)


def test_repeated_passes_are_numbered_from_the_second() -> None:
    assert passes("gemma-3f9a", 3) == ["gemma-3f9a", "gemma-3f9a-2", "gemma-3f9a-3"]
    assert passes("gemma-3f9a", 1) == ["gemma-3f9a"]
    with pytest.raises(NameRefused):
        passes("x" * (NAME_CHARS - 1), 2)
