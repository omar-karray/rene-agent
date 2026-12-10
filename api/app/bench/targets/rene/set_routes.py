"""Developer console, the bench's sets (TC.32, ADR-094): the lead's sources resolved on today's state, and
copies the owner edits. Beside the generator's routes, under the same `/console/question-sets` prefix.

- `GET /console/question-sets/sources`: the lead's sources (each golden file, `questions.yaml`,
  `focus.yaml`, `writes.yaml`) with their versions, oldest first: the latest is what the workbench opens.
- `POST /console/question-sets/resolve {source?}` → 201: each source named (none: all; a key,
  `golden:ranking`; a kind, `golden`) resolved on the live state, read once, and written as its next version
  (`resolve.py`), or `unchanged` at its latest version when that already holds the same. No model call. 409
  while a pipeline run changes the state it would read; 422 for an unknown source or a source file that does
  not parse (nothing written).
- `POST /console/question-sets/sets/{set}/duplicate` → 201: a copy of any set, the owner's to edit.
- `PUT /console/question-sets/sets/{set}/questions/{question}/content {text, expected?}`: a question's words
  and expected facts.
- `POST /console/question-sets/sets/{set}/questions {text, layer?, tools?, expected?, follows?}` → 201: a
  question added.
- `DELETE /console/question-sets/sets/{set}/questions/{question}` → 204: a question removed (422 while
  another follows it, or for the last one).

Every edit answers 409 on a read-only set (golden, or resolved from a lead file) with why, and 422 for an edit
the set refuses (`editing.EditRefused`). A copy's sessions are scored on the copy as it is now.
"""

import zlib
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel

from app.bench.routes.deps import get_sets_dir
from app.bench.sets import (
    Dropped,
    QuestionSet,
    SetQuestion,
    SetSummary,
    Shortfall,
    list_sets,
    new_set_id,
    read_set,
    refusal,
    summary,
    write_set,
)
from app.bench.targets.rene.editing import (
    EditRefused,
    NewQuestion,
    QuestionEdit,
    add_question,
    duplicate,
    edit_question,
    remove_question,
)
from app.bench.targets.rene.generator import FactsReader
from app.bench.targets.rene.resolve import lineages, resolve_sources
from app.bench.targets.rene.sources import SourceError, read_source, sources
from app.bench.targets.rene.wiring import get_facts_reader, get_pipeline_runners
from app.core.settings import Settings, get_settings
from app.runtime.graph_runs import GraphRunner, busy_graph

router = APIRouter(prefix="/console/question-sets", tags=["console"])


def get_repo_dir(settings: Annotated[Settings, Depends(get_settings)]) -> Path:
    return settings.repo_dir


DirDep = Annotated[Path, Depends(get_sets_dir)]
RepoDep = Annotated[Path, Depends(get_repo_dir)]


def _read(directory: Path, set_id: str) -> QuestionSet:
    try:
        return read_set(directory, set_id)
    except (ValueError, FileNotFoundError) as e:
        raise HTTPException(status_code=404, detail=f"no question set {set_id!r}") from e


def _editable(directory: Path, set_id: str) -> QuestionSet:
    qs = _read(directory, set_id)
    if (why := refusal(qs)) is not None:
        raise HTTPException(status_code=409, detail=why)
    return qs


def _taken(directory: Path) -> list[str]:
    return [p.stem for p in directory.glob("qs-*.yaml")] if directory.is_dir() else []


# ── The lead's sources ──────────────────────────────────────────────────────────────────────────────


class SourceVersion(BaseModel):
    set: str
    version: int
    created_at: datetime
    questions: int


class SourceView(BaseModel):
    key: str
    kind: str
    path: str
    questions: int | None  # in the file; None when it does not parse (`error` says why)
    error: str | None
    versions: list[SourceVersion]  # oldest first; the last is the one the workbench opens


@router.get("/sources")
async def list_sources(repo: RepoDep, directory: DirDep) -> list[SourceView]:
    found = lineages(repo, list_sets(directory) if directory.is_dir() else [])
    out = []
    for source in sources(repo):
        try:
            rows, _ = read_source(repo, source)
            count, error = len(rows), None
        except SourceError as e:
            count, error = None, str(e)
        versions = found.versions.get(source.key, [])
        out.append(
            SourceView(
                key=source.key,
                kind=source.kind,
                path=source.label,
                questions=count,
                error=error,
                versions=[
                    SourceVersion(
                        set=s.set,
                        version=s.source.version if s.source else i,
                        created_at=s.created_at,
                        questions=len(s.questions),
                    )
                    for i, s in enumerate(versions, start=1)
                ],
            )
        )
    return out


class ResolveRequest(BaseModel):
    source: str | None = None  # a key (`golden:ranking`), a kind (`golden`), or none: every source


class ResolvedSet(BaseModel):
    set: SetSummary
    source: str
    version: int
    supersedes: str | None
    dropped: list[Dropped]  # the questions this state could not resolve, each with why
    shortfall: list[Shortfall]
    unchanged: bool  # the latest version already held this resolution: nothing written, `set` is that version


@router.post("/resolve", status_code=201)
async def resolve(
    body: ResolveRequest,
    repo: RepoDep,
    directory: DirDep,
    read_facts: Annotated[FactsReader, Depends(get_facts_reader)],
    runners: Annotated[list[GraphRunner], Depends(get_pipeline_runners)],
) -> list[ResolvedSet]:
    """Each source named, resolved on the state read once now, written as its next version."""
    if running := busy_graph(runners):
        raise HTTPException(status_code=409, detail=f"a {running} run changes the state: resolve after it")
    try:
        resolved = resolve_sources(repo, directory, await read_facts(), body.source, datetime.now(UTC))
    except SourceError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    return [
        ResolvedSet(
            set=summary(r.qs),
            source=r.key,
            version=r.version,
            supersedes=r.qs.source.supersedes if r.qs.source else None,
            dropped=r.qs.dropped,
            shortfall=r.qs.shortfall,
            unchanged=r.unchanged,
        )
        for r in resolved
    ]


# ── Copies, and their edits ─────────────────────────────────────────────────────────────────────────


@router.post("/sets/{set_id}/duplicate", status_code=201)
async def duplicate_set(set_id: str, directory: DirDep) -> SetSummary:
    original = _read(directory, set_id)
    created_at = datetime.now(UTC)
    copy = duplicate(
        original, new_set_id(created_at, zlib.crc32(set_id.encode()), _taken(directory)), created_at
    )
    write_set(directory, copy)
    return summary(copy)


Change = Callable[[QuestionSet], QuestionSet]


def _edited(directory: Path, qs: QuestionSet, change: Change) -> QuestionSet:
    try:
        out = change(qs)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=f"no question {e.args[0]!r} in {qs.set}") from e
    except EditRefused as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    write_set(directory, out)
    return out


@router.put("/sets/{set_id}/questions/{question_id}/content")
async def edit_content(set_id: str, question_id: str, body: QuestionEdit, directory: DirDep) -> SetQuestion:
    out = _edited(directory, _editable(directory, set_id), lambda qs: edit_question(qs, question_id, body))
    return next(q for q in out.questions if q.id == question_id)  # present: the edit found it


@router.post("/sets/{set_id}/questions", status_code=201)
async def add(set_id: str, body: NewQuestion, directory: DirDep) -> SetQuestion:
    out = _edited(directory, _editable(directory, set_id), lambda qs: add_question(qs, body)[0])
    return out.questions[-1]


@router.delete("/sets/{set_id}/questions/{question_id}", status_code=204)
async def remove(set_id: str, question_id: str, directory: DirDep) -> Response:
    _edited(directory, _editable(directory, set_id), lambda qs: remove_question(qs, question_id))
    return Response(status_code=204)
