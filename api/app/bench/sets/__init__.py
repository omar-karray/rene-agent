"""Question sets, the bench core's input (ADR-120): one YAML file per set, whatever wrote it.

- `model.py`: the format (a set, its questions, what a right answer states, how it was made);
- `files.py`: where sets live, their ids, read, write, list;
- `importing.py`: a file pasted or picked in the console, checked by the format and by the target;
- `generate.py`: the generator's frame, a set written by a model about what the target offers
  (`BenchTarget.subjects()`); `job.py`: the one set being written, as the console polls it.

The words a target gives its questions (layers, safety cases, skills, screens) are plain strings here; the
target checks them (`BenchTarget.check_set`). The common names are re-exported below.
"""

from app.bench.sets.files import (
    SET_ID,
    SETS,
    FolderRefused,
    dump,
    folder_of,
    list_folders,
    list_sets,
    located_sets,
    new_set_id,
    path_of,
    read_set,
    set_ids,
    write_set,
)
from app.bench.sets.importing import IMPORT_BYTES, IMPORTED_TITLE, SetImportError, import_set
from app.bench.sets.model import (
    COPY_PROVIDER,
    GOLDEN_PROVIDER,
    IMPORTED_PROVIDER,
    RESOLVED_PROVIDER,
    THREAD_PROVIDER,
    TITLE_CHARS,
    Dropped,
    Expected,
    ExpectedCite,
    ExpectedFigure,
    ExpectedProposal,
    FocusExpected,
    ImportedFrom,
    QuestionSet,
    RecordedAnswer,
    SetQuestion,
    SetSource,
    SetSummary,
    Shortfall,
    ThreadSource,
    Usage,
    clean_title,
    refusal,
    summary,
)

__all__ = [
    "COPY_PROVIDER",
    "GOLDEN_PROVIDER",
    "IMPORTED_PROVIDER",
    "IMPORTED_TITLE",
    "IMPORT_BYTES",
    "RESOLVED_PROVIDER",
    "SETS",
    "SET_ID",
    "THREAD_PROVIDER",
    "TITLE_CHARS",
    "Dropped",
    "Expected",
    "ExpectedCite",
    "ExpectedFigure",
    "ExpectedProposal",
    "FocusExpected",
    "FolderRefused",
    "ImportedFrom",
    "QuestionSet",
    "RecordedAnswer",
    "SetImportError",
    "SetQuestion",
    "SetSource",
    "SetSummary",
    "Shortfall",
    "ThreadSource",
    "Usage",
    "clean_title",
    "dump",
    "folder_of",
    "import_set",
    "list_folders",
    "list_sets",
    "located_sets",
    "new_set_id",
    "path_of",
    "read_set",
    "refusal",
    "set_ids",
    "summary",
    "write_set",
]
