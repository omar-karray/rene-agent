"""The app's YAML reads (`app/core/yaml_io.py`): the C loader when PyYAML has it, `SafeLoader` otherwise, and
either way only plain data: a Python tag is refused."""

import importlib

import pytest
import yaml

from app.core import yaml_io

TAGGED = "!!python/object/apply:os.getcwd []"


def test_the_c_loader_is_used_when_pyyaml_has_it() -> None:
    assert yaml_io.LOADER is getattr(yaml, "CSafeLoader", yaml.SafeLoader)
    assert yaml_io.safe_load("a: [1, deux]\nb: null\n") == {"a": [1, "deux"], "b": None}


def test_without_the_c_loader_it_falls_back_to_the_python_one(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delattr(yaml, "CSafeLoader", raising=False)
    try:
        fallback = importlib.reload(yaml_io)
        assert fallback.LOADER is yaml.SafeLoader
        assert fallback.safe_load("a: 1") == {"a": 1}
        with pytest.raises(yaml.constructor.ConstructorError):
            fallback.safe_load(TAGGED)
    finally:
        monkeypatch.undo()
        importlib.reload(yaml_io)


def test_a_python_tag_is_refused() -> None:
    with pytest.raises(yaml.constructor.ConstructorError):
        yaml_io.safe_load(TAGGED)
