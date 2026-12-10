"""Where sets live and how they are read and written: one YAML file per set, `<sets>/<set>.yaml`.

The folder is the repository's `evals/assistant/sets/` (`SETS`, under the repository root), shared by the
console and the eval runner. A set's id reads `qs-<date>-<time>-<tag>` (`SET_ID`): never a path a file could
choose. Writes are atomic (a temporary file, then a rename). Multi-line texts are written as `|` blocks so a
set file reads like the lead's own.
"""

import hashlib
import re
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from app.bench.sets.model import QuestionSet
from app.core.yaml_io import safe_load

SET_ID = re.compile(r"^qs-\d{8}-\d{6}-[0-9A-F]{4}$")
SETS = Path("evals") / "assistant" / "sets"  # under the repository root


class _Dumper(yaml.SafeDumper):
    """Multi-line texts as `|` blocks."""


def _str(dumper: yaml.SafeDumper, value: str) -> yaml.ScalarNode:
    style = "|" if "\n" in value else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", value, style=style)


_Dumper.add_representer(str, _str)


def dump(qs: QuestionSet) -> str:
    data: Any = qs.model_dump(mode="json")
    return yaml.dump(data, Dumper=_Dumper, allow_unicode=True, sort_keys=False, width=120)


def path_of(directory: Path, set_id: str) -> Path:
    if not SET_ID.match(set_id):
        raise ValueError(f"not a question set id: {set_id!r}")
    return directory / f"{set_id}.yaml"


def write_set(directory: Path, qs: QuestionSet) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = path_of(directory, qs.set)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(dump(qs), encoding="utf-8")
    tmp.replace(path)
    return path


def read_set(directory: Path, set_id: str) -> QuestionSet:
    path = path_of(directory, set_id)
    return QuestionSet.model_validate(safe_load(path.read_text(encoding="utf-8")))


def list_sets(directory: Path) -> list[QuestionSet]:
    """Every set file, newest first."""
    sets = [
        QuestionSet.model_validate(safe_load(p.read_text(encoding="utf-8")))
        for p in directory.glob("qs-*.yaml")
        if SET_ID.match(p.stem)
    ]
    return sorted(sets, key=lambda s: s.created_at, reverse=True)


def set_ids(directory: Path) -> list[str]:
    """The ids taken in the folder (none when it does not exist yet)."""
    return [p.stem for p in directory.glob("qs-*.yaml")] if directory.is_dir() else []


def new_set_id(created_at: datetime, seed: int, taken: Sequence[str]) -> str:
    """`qs-<date>-<time>-<tag>`; the tag hashes the creation time and the seed, again when already taken."""
    salt = 0
    while True:
        tag = hashlib.sha256(f"{created_at.isoformat()}:{seed}:{salt}".encode()).hexdigest()[:4].upper()
        set_id = f"qs-{created_at:%Y%m%d-%H%M%S}-{tag}"
        if set_id not in taken:
            return set_id
        salt += 1
