"""A set file imported (TC.25, ADR-083): pasted or picked in the console, written as a new set.

The file is data: parsed by a safe loader that refuses aliases, never executed, and nothing from it reaches a
path (the caller writes the set under a new id, never the file's, so nothing is overwritten). It is checked
twice: against the set format (`model.py`), then by the target (`BenchTarget.check_set`: its layers, its
safety cases, its screens…); the refusal names the first errors of both. Its file's id, writer and date are
kept in `imported_from`. An import never makes a golden set: a file saying `provider: golden` becomes
`imported` like any other. Its expected facts stay as the file wrote them (no re-resolution on this state);
its thread notes are cleared (another state's threads). A set from a conversation keeps its recording and
its thread, its run ids cleared (another database's runs).
"""

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from typing import Any

import yaml
from pydantic import ValidationError

from app.bench.sets.files import SET_ID
from app.bench.sets.model import GOLDEN_PROVIDER, IMPORTED_PROVIDER, TITLE_CHARS, QuestionSet, clean_title
from app.core.redaction import EMAIL

IMPORTED_TITLE = "Imported set"  # an imported file's title when it holds none
IMPORT_BYTES = 256 * 1024  # an imported file's size cap (a generated set of 40 questions is far under it)
FIRST_ERRORS = 5

# The target's own rules on a set file's data, as it reads (`BenchTarget.check_set`): one line per problem.
SetCheck = Callable[[Mapping[str, Any]], Sequence[str]]


class SetImportError(ValueError):
    """A file the import refuses, said in short English (the console shows it as is)."""


class _NoAliasLoader(yaml.SafeLoader):
    """`yaml.safe_load`'s loader, refusing aliases: a set file never needs one, and a few nested aliases in a
    small file expand to millions of nodes once the model walks them."""

    def compose_node(self, parent: Any, index: Any) -> Any:
        if self.check_event(yaml.AliasEvent):
            raise SetImportError("YAML aliases (*name) are not accepted in a set file")
        return super().compose_node(parent, index)


def _yaml_error(e: yaml.YAMLError) -> str:
    mark = getattr(e, "problem_mark", None)
    where = f" (line {mark.line + 1}, column {mark.column + 1})" if mark is not None else ""
    return f"not valid YAML: {getattr(e, 'problem', None) or e}{where}"


def error_lines(e: ValidationError) -> list[str]:
    """A validation error as one line per problem: `questions.3.layer: Input should be …`."""
    return [f"{'.'.join(str(p) for p in err['loc']) or 'file'}: {err['msg']}" for err in e.errors()]


def _first(lines: Sequence[str]) -> str:
    """The first errors, one per line, then how many more."""
    shown = list(lines[:FIRST_ERRORS])
    if (more := len(lines) - len(shown)) > 0:
        shown.append(f"… and {more} more")
    return "\n".join(shown)


def import_set(
    text: str, set_id: str, created_at: datetime, check: SetCheck | None = None
) -> tuple[QuestionSet, list[str]]:
    """A set file's text as a new set, `set_id` written at `created_at`, and what the import changed, in short
    English. Raises `SetImportError` on a file that is not a valid set, by the format or by `check`."""
    if len(text.encode("utf-8")) > IMPORT_BYTES:
        raise SetImportError(f"the file is over {IMPORT_BYTES // 1024} KB")
    try:
        raw = yaml.load(text, Loader=_NoAliasLoader)  # a SafeLoader subclass: no Python object is built
    except yaml.YAMLError as e:
        raise SetImportError(_yaml_error(e)) from e
    if not isinstance(raw, dict):
        raise SetImportError("not a set file: a set is a mapping (set, title, settings, …, questions)")
    if EMAIL.search(text):
        raise SetImportError("a set never holds an e-mail address: remove it from the file")

    notes: list[str] = []
    file_id, file_provider = raw.pop("set", None), raw.pop("provider", None)
    raw.pop("imported_from", None)  # a set imported before: its origin is now the file it was read from
    resolved = raw.pop("source", None)  # a resolved set is the lead's on its own state: here, a plain import
    origin = {
        "set": file_id if isinstance(file_id, str) and SET_ID.match(file_id) else None,
        "provider": file_provider if isinstance(file_provider, str) else None,
        "created_at": raw.pop("created_at", None),
    }
    if file_provider == GOLDEN_PROVIDER:
        notes.append("provider golden replaced by imported: golden sets are the lead's, never imported")
    if resolved is not None:
        notes.append("its source (a lead file resolved on another state) dropped: an import is editable")
    title = clean_title(raw["title"]) if isinstance(raw.get("title"), str) else None
    if title is not None and len(title) > TITLE_CHARS:
        raise SetImportError(f"title: a set's title holds at most {TITLE_CHARS} characters")
    if title is None:  # named by code, not by a generator
        raw["title_edited"] = True
    raw |= {
        "set": set_id,
        "title": title or IMPORTED_TITLE,
        "provider": IMPORTED_PROVIDER,
        "created_at": created_at,
        "imported_from": origin,
    }
    try:
        qs = QuestionSet.model_validate(raw)
    except ValidationError as e:  # the target's words too, so one refusal names every kind of problem
        raise SetImportError(_first([*error_lines(e), *(check(raw) if check else [])])) from e

    if not qs.questions:
        raise SetImportError("questions: a set holds at least one question")
    if twice := sorted(i for i, n in Counter(q.id for q in qs.questions).items() if n > 1):
        raise SetImportError(f"questions: two questions share an id ({', '.join(twice)})")
    if noted := [q for q in qs.questions if q.thread_id is not None]:
        for q in noted:
            q.thread_id = None
        notes.append(f"{len(noted)} thread notes cleared: they name chat threads of the file's own state")
    if runs := [q.recorded for q in qs.questions if q.recorded is not None and q.recorded.run_id is not None]:
        for recorded in runs:
            recorded.run_id = None
        notes.append(
            f"{len(runs)} recorded answers kept, their run ids cleared: runs of the file's own database"
        )
    if check is not None and (problems := check(qs.model_dump(mode="json"))):
        raise SetImportError(_first(problems))
    return qs, notes
