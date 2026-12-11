"""Where sets live and how they are read and written: one YAML file per set, `<sets>/<set>.yaml`, or in a
folder, `<sets>/<folder>/<set>.yaml` (owner, 2026-12-11: the sets card groups them by folder).

The directory is the repository's `evals/assistant/sets/` (`SETS`, under the repository root), shared by the
console and the eval runner. A set's id reads `qs-<date>-<time>-<tag>` (`SET_ID`) and is unique across the
folders: a set is found by its id wherever it sits, so nothing that reads a set needs its folder. A folder is
one level deep, named by the PO in a few plain characters (`FOLDER`): never a path a request could choose.
Writes are atomic (a temporary file, then a rename); a set rewritten stays where it is; a move is a rename.
Multi-line texts are written as `|` blocks so a set file reads like the lead's own.
"""

import hashlib
import os
import re
import unicodedata
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from app.bench.sets.model import QuestionSet
from app.core.yaml_io import safe_load

SET_ID = re.compile(r"^qs-\d{8}-\d{6}-[0-9A-F]{4}$")
SETS = Path("evals") / "assistant" / "sets"  # under the repository root
FOLDER_CHARS = 40
# Letters (any language: « Thèmes clés »), digits, spaces, `_`, `-` and an apostrophe, starting with a
# letter or a digit: no dot, no slash, no path. Round 6's root cause: an ASCII-only rule refused the owner's
# French names, and the web greyed « Create » without saying why. Names are NFC: macOS may hand a folder's
# name back decomposed.
FOLDER = re.compile(rf"^[^\W_][\w '\u2019-]{{0,{FOLDER_CHARS - 1}}}$")


class FolderRefused(ValueError):
    """A folder action refused, with the HTTP status that says why (422 a bad name, 404 none, 409 taken or
    not empty)."""

    def __init__(self, status: int, detail: str) -> None:
        super().__init__(detail)
        self.status = status
        self.detail = detail


class _Dumper(yaml.SafeDumper):
    """Multi-line texts as `|` blocks."""


def _str(dumper: yaml.SafeDumper, value: str) -> yaml.ScalarNode:
    style = "|" if "\n" in value else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", value, style=style)


_Dumper.add_representer(str, _str)


def dump(qs: QuestionSet) -> str:
    data: Any = qs.model_dump(mode="json")
    return yaml.dump(data, Dumper=_Dumper, allow_unicode=True, sort_keys=False, width=120)


# ── Folders ─────────────────────────────────────────────────────────────────────────────────────────


def _nfc(value: str) -> str:
    return unicodedata.normalize("NFC", value)


def folder_name(value: str) -> str:
    """A folder's name, NFC, its spaces folded; `FolderRefused` (422) when it is not one."""
    name = _nfc(" ".join(value.split()))
    if not FOLDER.match(name):
        raise FolderRefused(
            422,
            f"a folder's name holds 1 to {FOLDER_CHARS} letters, digits, spaces, _, - or ', starting with"
            " a letter or a digit",
        )
    return name


def _folder_dirs(directory: Path) -> dict[str, Path]:
    """Each folder by its NFC name, with the path the filesystem gave."""
    if not directory.is_dir():
        return {}
    return {_nfc(p.name): p for p in directory.iterdir() if p.is_dir() and FOLDER.match(_nfc(p.name))}


def _sort_key(name: str) -> tuple[str, str]:
    """« Équipe » before « Tests »: by the letters without their accents, then as written."""
    plain = "".join(c for c in unicodedata.normalize("NFD", name) if not unicodedata.combining(c))
    return plain.lower(), name


def list_folders(directory: Path) -> list[str]:
    """The folders, by name (NFC), in reading order."""
    return sorted(_folder_dirs(directory), key=_sort_key)


def _folder_dir(directory: Path, folder: str | None, *, exists: bool = True) -> Path:
    if folder is None:
        return directory
    name = folder_name(folder)
    found = _folder_dirs(directory).get(name)
    if found is not None:
        return found
    if exists:
        raise FolderRefused(404, f"no folder {name!r}")
    return directory / name


def make_folder(directory: Path, folder: str) -> str:
    name = folder_name(folder)
    if any(f.lower() == name.lower() for f in list_folders(directory)):
        raise FolderRefused(409, f"a folder {name!r} exists already")
    (directory / name).mkdir(parents=True)
    return name


def rename_folder(directory: Path, folder: str, new: str) -> str:
    """The folder renamed, its sets with it."""
    old = _folder_dir(directory, folder)
    name = folder_name(new)
    if name != old.name and any(f.lower() == name.lower() and f != old.name for f in list_folders(directory)):
        raise FolderRefused(409, f"a folder {name!r} exists already")
    old.rename(directory / name)
    return name


def remove_folder(directory: Path, folder: str) -> None:
    """An empty folder removed; refused while it holds anything."""
    path = _folder_dir(directory, folder)
    if held := [p.name for p in path.iterdir()]:
        sets = sum(name.endswith(".yaml") for name in held)
        raise FolderRefused(409, f"{path.name} holds {sets} set(s): move them out first")
    path.rmdir()


# ── Sets ────────────────────────────────────────────────────────────────────────────────────────────


def _checked_id(set_id: str) -> str:
    if not SET_ID.match(set_id):
        raise ValueError(f"not a question set id: {set_id!r}")
    return set_id


def _found(directory: Path, set_id: str) -> Path | None:
    """The set's file, in the directory or one of its folders; None: no such set."""
    name = f"{_checked_id(set_id)}.yaml"
    for place in [directory, *_folder_dirs(directory).values()]:
        if (place / name).is_file():
            return place / name
    return None


def path_of(directory: Path, set_id: str) -> Path:
    """The set's file where it is, else where a new set lands (the directory itself)."""
    return _found(directory, set_id) or directory / f"{_checked_id(set_id)}.yaml"


def folder_of(directory: Path, set_id: str) -> str | None:
    found = _found(directory, set_id)
    return None if found is None or found.parent == directory else _nfc(found.parent.name)


def delete_set(directory: Path, set_id: str) -> None:
    """The set's file removed; `FileNotFoundError` when there is none."""
    found = _found(directory, set_id)
    if found is None:
        raise FileNotFoundError(set_id)
    found.unlink()


def _write(path: Path, qs: QuestionSet) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(dump(qs), encoding="utf-8")
    tmp.replace(path)
    return path


def write_set(directory: Path, qs: QuestionSet, folder: str | None = None) -> Path:
    """The set written where it is; a new one in `folder` (None: the directory itself)."""
    found = _found(directory, qs.set)
    if found is not None:
        return _write(found, qs)
    return _write(_folder_dir(directory, folder) / f"{qs.set}.yaml", qs)


def move_set(directory: Path, set_id: str, folder: str | None) -> Path:
    """The set's file moved to `folder` (None: out of any), in one rename."""
    found = _found(directory, set_id)
    if found is None:
        raise FileNotFoundError(set_id)
    target = _folder_dir(directory, folder) / found.name
    if target != found:
        os.replace(found, target)
    return target


def save_set(directory: Path, qs: QuestionSet, folder: str | None) -> Path:
    """The set rewritten and moved to `folder` in one step: written in place, then renamed (both atomic)."""
    target = _folder_dir(directory, folder) / f"{_checked_id(qs.set)}.yaml"
    found = _found(directory, qs.set)
    _write(found or target, qs)
    if found is not None and found != target:
        os.replace(found, target)
    return target


def read_set(directory: Path, set_id: str) -> QuestionSet:
    found = _found(directory, set_id)
    if found is None:
        raise FileNotFoundError(set_id)
    return QuestionSet.model_validate(safe_load(found.read_text(encoding="utf-8")))


def _files(directory: Path) -> list[Path]:
    if not directory.is_dir():
        return []
    places = [directory, *_folder_dirs(directory).values()]
    return [p for place in places for p in place.glob("qs-*.yaml") if SET_ID.match(p.stem)]


def located_sets(directory: Path) -> list[tuple[QuestionSet, str | None]]:
    """Every set file with its folder (None: none), newest first."""
    found = [
        (
            QuestionSet.model_validate(safe_load(p.read_text(encoding="utf-8"))),
            None if p.parent == directory else _nfc(p.parent.name),
        )
        for p in _files(directory)
    ]
    return sorted(found, key=lambda s: s[0].created_at, reverse=True)


def list_sets(directory: Path) -> list[QuestionSet]:
    """Every set file, newest first, whatever its folder."""
    return [qs for qs, _ in located_sets(directory)]


def set_ids(directory: Path) -> list[str]:
    """The ids taken, in every folder (none when the directory does not exist yet)."""
    return [p.stem for p in _files(directory)]


def new_set_id(created_at: datetime, seed: int, taken: Sequence[str]) -> str:
    """`qs-<date>-<time>-<tag>`; the tag hashes the creation time and the seed, again when already taken."""
    salt = 0
    while True:
        tag = hashlib.sha256(f"{created_at.isoformat()}:{seed}:{salt}".encode()).hexdigest()[:4].upper()
        set_id = f"qs-{created_at:%Y%m%d-%H%M%S}-{tag}"
        if set_id not in taken:
            return set_id
        salt += 1
