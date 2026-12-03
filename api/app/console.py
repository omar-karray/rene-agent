"""Developer console endpoints (`/console/*`): project docs, tasks, journal and the dataset review (T2.2).

Local-only tooling for the owner: Traefik listens on 127.0.0.1 and these docs are never part of the
public site (hard rule 14). Documents are served from a whitelist (never `docs/BREIF.md`, never `.env`);
TASKS and JOURNAL are parsed by code (hard rule 1). Review decisions are the only write, to
`seed/review/decisions.json` (versioned in git), so the owner's T2.2 verdicts travel with the dataset.
"""

import asyncio
import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.core.settings import Settings, get_settings

router = APIRouter(prefix="/console", tags=["console"])
SettingsDep = Annotated[Settings, Depends(get_settings)]

DOCS = {
    "plan": "docs/PLAN.md",
    "architecture": "docs/ARCHITECTURE.md",
    "decisions": "docs/DECISIONS.md",
    "dataset": "docs/DATASET.md",
    "plane": "docs/PLANE.md",
    "demo": "docs/DEMO.md",
    "evals": "evals/report.md",  # the latest eval run per provider (T9.1)
}
FEEDBACK = "seed/data/feedback.json"
DECISIONS = "seed/review/decisions.json"
Decision = Literal["ok", "fix", "reject"]
_write_lock = asyncio.Lock()

# ── docs ─────────────────────────────────────────────────────────────────────────


class Document(BaseModel):
    name: str
    path: str
    markdown: str


@router.get("/docs")
async def list_docs() -> dict[str, str]:
    return DOCS


@router.get("/docs/{name}")
async def read_doc(name: str, settings: SettingsDep) -> Document:
    if name not in DOCS:
        raise HTTPException(status_code=404, detail=f"unknown document {name!r}")
    path = settings.repo_dir / DOCS[name]
    if not path.is_file():
        raise HTTPException(status_code=404, detail=f"{DOCS[name]} not found (is docs/ mounted?)")
    return Document(name=name, path=DOCS[name], markdown=path.read_text(encoding="utf-8"))


# ── tasks ────────────────────────────────────────────────────────────────────────

TaskStatus = Literal["open", "in_progress", "done"]
_TASK = re.compile(r"^- \[(?P<mark>[ x~])\] \*\*(?P<id>.+?)\*\*\s*(?:`(?P<horizon>[CPFS])`)?\s*(?P<text>.*)$")
_PHASE = re.compile(r"^## (?P<id>P\d+|[A-Z][\w-]*)(?:\s+[—-]\s+(?P<title>.*))?$")
_MARKS: dict[str, TaskStatus] = {" ": "open", "~": "in_progress", "x": "done"}


class Task(BaseModel):
    id: str
    status: TaskStatus
    horizon: str | None
    text: str


class Phase(BaseModel):
    id: str
    title: str
    tasks: list[Task]
    counts: dict[str, int]


class TaskBoard(BaseModel):
    phases: list[Phase]
    counts: dict[str, int]
    next: list[Task]


def _counts(tasks: list[Task]) -> dict[str, int]:
    return {s: sum(1 for t in tasks if t.status == s) for s in ("done", "in_progress", "open")} | {
        "total": len(tasks)
    }


def parse_tasks(markdown: str) -> TaskBoard:
    phases: list[Phase] = []
    for line in markdown.splitlines():
        if heading := _PHASE.match(line):
            title = heading["title"] or heading["id"]
            phases.append(Phase(id=heading["id"], title=title, tasks=[], counts={}))
        elif (task := _TASK.match(line)) and phases:
            phases[-1].tasks.append(
                Task(id=task["id"], status=_MARKS[task["mark"]], horizon=task["horizon"], text=task["text"])
            )
    phases = [p.model_copy(update={"counts": _counts(p.tasks)}) for p in phases if p.tasks]
    every = [t for p in phases for t in p.tasks]
    # Next: what is in progress, then the open tasks of the earliest phase that still has open work.
    in_progress = [t for t in every if t.status == "in_progress"]
    first_open = next((p for p in phases if any(t.status == "open" for t in p.tasks)), None)
    upcoming = [t for t in first_open.tasks if t.status == "open"] if first_open else []
    return TaskBoard(phases=phases, counts=_counts(every), next=[*in_progress, *upcoming][:8])


@router.get("/tasks")
async def tasks(settings: SettingsDep) -> TaskBoard:
    return parse_tasks(_read(settings.repo_dir / "docs/TASKS.md"))


# ── journal ──────────────────────────────────────────────────────────────────────


class JournalEntry(BaseModel):
    date: str
    task: str
    who: str
    done: str
    verified: str
    dead_ends: str


def parse_journal(markdown: str) -> list[JournalEntry]:
    """Rows of the journal table (6 columns), in file order (oldest first)."""
    entries = []
    for line in markdown.splitlines():
        if not re.match(r"^\| \d{4}-\d{2}-\d{2} \|", line):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split(" | ")]
        if len(cells) != 6:
            continue  # malformed row: skipped rather than misattributed
        entries.append(JournalEntry(**dict(zip(JournalEntry.model_fields, cells, strict=True))))
    return entries


@router.get("/journal")
async def journal(settings: SettingsDep) -> list[JournalEntry]:
    return parse_journal(_read(settings.repo_dir / "docs/JOURNAL.md"))


# ── dataset review (T2.2) ────────────────────────────────────────────────────────

_ITEM_FIELDS = (
    "id", "channel", "theme", "theme_label", "signal", "kind", "expected_outcome", "flags", "account_id",
    "account_name", "industry", "segment", "plan", "author", "days_ago", "sentiment", "urgency", "words",
    "facts", "comment_on_title", "subject", "body",
)  # fmt: skip


class Review(BaseModel):
    decision: Decision
    note: str = ""
    at: str


class ReviewIn(BaseModel):
    decision: Decision | None  # None clears the verdict
    note: str = ""


def _read(path: Path) -> str:
    if not path.is_file():
        raise HTTPException(status_code=404, detail=f"{path.name} not found (is the repo mounted?)")
    return path.read_text(encoding="utf-8")


def _load_decisions(path: Path) -> dict[str, Review]:
    if not path.is_file():
        return {}
    raw: dict[str, Any] = json.loads(path.read_text(encoding="utf-8") or "{}")
    return {k: Review.model_validate(v) for k, v in raw.items()}


def _progress(total: int, decisions: dict[str, Review]) -> dict[str, int]:
    by = {d: sum(1 for r in decisions.values() if r.decision == d) for d in ("ok", "fix", "reject")}
    return {"total": total, "reviewed": len(decisions), **by}


def _items(settings: Settings) -> list[dict[str, Any]]:
    data = json.loads(_read(settings.repo_dir / FEEDBACK))
    items: list[dict[str, Any]] = data if isinstance(data, list) else data["items"]
    return items


@router.get("/dataset")
async def dataset(settings: SettingsDep) -> dict[str, Any]:
    items = _items(settings)
    decisions = _load_decisions(settings.repo_dir / DECISIONS)
    ids = {i["id"] for i in items}
    decisions = {k: v for k, v in decisions.items() if k in ids}
    return {
        "items": [{k: i.get(k) for k in _ITEM_FIELDS} | {"review": decisions.get(i["id"])} for i in items],
        "progress": _progress(len(items), decisions),
    }


@router.put("/dataset/{item_id}/review")
async def review(item_id: str, body: ReviewIn, settings: SettingsDep) -> dict[str, Any]:
    items = _items(settings)
    if item_id not in {i["id"] for i in items}:
        raise HTTPException(status_code=404, detail=f"unknown item {item_id}")
    path = settings.repo_dir / DECISIONS
    async with _write_lock:
        decisions = _load_decisions(path)
        if body.decision is None:
            decisions.pop(item_id, None)
        else:
            decisions[item_id] = Review(
                decision=body.decision,
                note=body.note.strip(),
                at=datetime.now(UTC).isoformat(timespec="seconds"),
            )
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        ordered = {k: decisions[k].model_dump() for k in sorted(decisions)}
        tmp.write_text(json.dumps(ordered, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        tmp.replace(path)
    return {"review": decisions.get(item_id), "progress": _progress(len(items), decisions)}
