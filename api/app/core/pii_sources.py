"""Where the redaction lexicon comes from (TT.1, ADR-058): our own data, read at each cloud call.

- `DatabaseNames`: the live state. The accounts (name, domain) and every feedback author (« Name <address> »:
  the name; the address is caught by the e-mail pattern anyway). Two small reads per call.
- `FileNames`: what the database does not hold. The CRM file (`seed/world/accounts.yaml`: the accounts and
  their contacts; `company.yaml`: Cadenza's team), the frozen dataset's authors (`seed/data/feedback.json`)
  and the generator's batches (`seed/generated/*.yaml`: new companies, their people). Parsed again only when a
  file changed (modification times), so a call costs a `stat` per file.
- `live_pseudonymizer`: both, for the app (copilot-api: database and repository at hand). A source that
  fails fails the call before anything is sent (`Pseudonymizer` is fail-closed). The host evals, without the
  database, use `FileNames` alone (`evals/run.py`): the gold sample is the frozen dataset.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Mapping
from email.utils import parseaddr
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.redaction import Names, Pseudonymizer
from app.core.settings import get_settings
from app.core.yaml_io import safe_load


def author_name(author: str | None) -> str:
    """« Élodie Marchetti <elodie@x.test> » → « Élodie Marchetti »; a bare address → ""."""
    name, _ = parseaddr(author or "")
    return name.strip()


class DatabaseNames:
    """The accounts and the feedback authors of René's database."""

    def __init__(self, sessions: Callable[[], async_sessionmaker[AsyncSession]]) -> None:
        """`sessions`: the factory getter, called at the first read (no database needed to build one)."""
        self._sessions = sessions

    async def names(self) -> Names:
        from app.db.models import Account, Feedback  # the models import the vector type: loaded on use

        async with self._sessions()() as session:
            accounts = (await session.execute(select(Account.name, Account.domain))).all()
            authors = (
                await session.execute(select(Feedback.author).where(Feedback.author.is_not(None)).distinct())
            ).scalars()
            return Names.of(people=(author_name(a) for a in authors), organisations=accounts)


def _yaml(path: Path) -> Any:
    return safe_load(path.read_text(encoding="utf-8")) if path.is_file() else None


def _mappings(value: Any) -> list[Mapping[str, Any]]:
    return [v for v in value if isinstance(v, Mapping)] if isinstance(value, list) else []


def _people_and_orgs(accounts: Iterable[Mapping[str, Any]]) -> tuple[list[str], list[tuple[str, str]]]:
    people: list[str] = []
    orgs: list[tuple[str, str]] = []
    for account in accounts:
        if name := account.get("name"):
            orgs.append((str(name), str(account.get("domain") or "")))
        people += [str(c["name"]) for c in _mappings(account.get("contacts")) if c.get("name")]
    return people, orgs


def read_file_names(repo: Path) -> Names:
    """Every name our seed files hold (see the module note). Missing files are skipped."""
    seed = repo / "seed"
    people: list[str] = []
    orgs: list[tuple[str, str]] = []
    world = _yaml(seed / "world" / "accounts.yaml") or {}
    p, o = _people_and_orgs(_mappings(world.get("accounts")))
    people, orgs = people + p, orgs + o
    company = _yaml(seed / "world" / "company.yaml") or {}
    people += [str(m["name"]) for m in _mappings(company.get("team")) if m.get("name")]
    dataset = seed / "data" / "feedback.json"
    items = json.loads(dataset.read_text(encoding="utf-8")) if dataset.is_file() else []
    for batch in sorted((seed / "generated").glob("*.yaml")):
        content = _yaml(batch) or {}
        p, o = _people_and_orgs(_mappings(content.get("accounts")))
        people, orgs = people + p, orgs + o
        items += _mappings(content.get("items"))
    for item in _mappings(items):
        author = item.get("author")
        if isinstance(author, Mapping) and author.get("name"):
            people.append(str(author["name"]))
        if item.get("account_name"):
            orgs.append((str(item["account_name"]), ""))
    return Names.of(people, orgs)


class FileNames:
    """`read_file_names`, cached until one of the files changes."""

    def __init__(self, repo: Path) -> None:
        self._repo = repo
        self._stamp: tuple[tuple[str, float], ...] | None = None
        self._names = Names()

    def _files(self) -> list[Path]:
        seed = self._repo / "seed"
        fixed = [
            seed / "world" / "accounts.yaml",
            seed / "world" / "company.yaml",
            seed / "data" / "feedback.json",
        ]
        return [*fixed, *sorted((seed / "generated").glob("*.yaml"))]

    async def names(self) -> Names:
        stamp = tuple((str(f), f.stat().st_mtime) for f in self._files() if f.is_file())
        if stamp != self._stamp:
            self._names, self._stamp = read_file_names(self._repo), stamp
        return self._names


class AllNames:
    """The union of several sources; one failing fails the whole (fail closed)."""

    def __init__(self, *sources: DatabaseNames | FileNames) -> None:
        self._sources = sources

    async def names(self) -> Names:
        total = Names()
        for source in self._sources:
            total = total | await source.names()
        return total


def live_pseudonymizer() -> Pseudonymizer:
    """The app's masker: our files and René's database (built without touching either)."""
    from app.db.session import get_sessionmaker

    return Pseudonymizer(AllNames(FileNames(get_settings().repo_dir), DatabaseNames(get_sessionmaker)))


def file_pseudonymizer(repo: Path) -> Pseudonymizer:
    """The host evals' masker: the seed files only (no database on the host)."""
    return Pseudonymizer(FileNames(repo))
