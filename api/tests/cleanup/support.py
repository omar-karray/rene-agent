"""The guided cleanup's world in memory (offline): the change store's fakes (`tests/changes/support/fakes.py`)
read as the cleanup's backlog, the way `cleanup.facts.SqlBacklogReader` reads the rows.

    REQ-34 (needs 1, 2) and REQ-35 (need 3) in TH-12; REQ-35 is close to REQ-34 (a duplicate)
    REQ-36 (need 4) alone in TH-13 (a thin request, a thin theme), TH-14 empty
    need 5 open and close to no request; need 6 « plus tard » for 40 days
"""

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from langgraph.checkpoint.memory import InMemorySaver

from app.changes.cleanup import AsideNeedFacts, OpenNeedFacts, RequestFacts, ThemeFacts
from app.changes.service import Changes
from app.cleanup.facts import Backlog, NeedText
from app.cleanup.graph import CleanupContext, session_of
from tests.analysis.support.fakes import MemoryRequestStore, MemoryThemeStore, StoredRequest, StoredTheme
from tests.changes.support.fakes import START, MemoryChangeStore, open_need

THREAD = "chat-cleanup"
NOW = START + timedelta(days=60)


@dataclass
class MemoryBacklog:
    """`BacklogReader` over the change store's tables. `since`: when each need set aside was set aside."""

    memory: MemoryChangeStore
    since: dict[int, datetime] = field(default_factory=dict)
    reads: int = 0

    async def backlog(self) -> Backlog:
        self.reads += 1
        t = self.memory.tables
        requests, themes = t.requests, t.themes
        counted = {r.id: len(requests.needs_of(r.id)) for r in requests.rows}
        facts = [RequestFacts(r.id, r.kind, counted[r.id], r.centroid) for r in requests.rows]  # type: ignore[arg-type]
        held = [ThemeFacts(th.id, len(themes.requests_of(th.id))) for th in themes.rows]
        open_needs: list[OpenNeedFacts] = []
        aside: list[AsideNeedFacts] = []
        texts: dict[int, NeedText] = {}
        for n in requests.needs:
            if n.request_id is not None:
                continue
            texts[n.id] = NeedText(n.id, n.feedback_id, n.kind, t.po_statements.get(n.id, n.statement))
            if n.id in requests.excluded:
                aside.append(AsideNeedFacts(n.id, "excluded", self.since.get(n.id, START)))
            elif n.id in t.later:
                aside.append(AsideNeedFacts(n.id, "later", self.since.get(n.id, START)))
            else:
                open_needs.append(OpenNeedFacts(n.id, n.vector))
        vectors = {th.id: th.centroid for th in themes.rows}
        return Backlog(facts, held, vectors, open_needs, aside, texts)


def backlog_store() -> MemoryChangeStore:
    """The module's world."""
    requests = MemoryRequestStore()
    requests.needs = [
        open_need(1, 101, [1.0, 0.0, 0.0], 34, "exporter le planning en PDF"),
        open_need(2, 102, [1.0, 0.0, 0.0], 34, "imprimer le planning"),
        open_need(3, 103, [0.95, 0.31, 0.0], 35, "sortir le planning en PDF"),
        open_need(4, 104, [0.0, 0.0, 1.0], 36, "importer depuis un tableur"),
        open_need(5, 105, [0.0, 1.0, 0.0], None, "recevoir un rappel par SMS"),
        open_need(6, 106, [0.0, 0.7, 0.7], None, "partager un lien public en lecture"),
    ]
    for id, title, vector in (
        (34, "Exporter le planning en PDF", [1.0, 0.0, 0.0]),
        (35, "Planning en PDF", [0.95, 0.31, 0.0]),
        (36, "Import depuis un tableur", [0.0, 0.0, 1.0]),
    ):
        requests.rows.append(StoredRequest(id, "feature", title, f"Demande : {title}.", vector, None, 1))
    themes = MemoryThemeStore(requests)
    themes.rows = [
        StoredTheme(12, "Exports", "", [], [1.0, 0.0, 0.0], 1, 1),
        StoredTheme(13, "Imports", "", [], [0.0, 0.2, 1.0], 1, 1),
        StoredTheme(14, "Vide", "", [], [0.0, 1.0, 0.0], 1, 1),
    ]
    themes.theme_of = {34: 12, 35: 12, 36: 13}
    memory = MemoryChangeStore(threads=[THREAD], requests=requests, themes=themes)
    memory.tables.later.add(6)
    return memory


@dataclass
class World:
    """One person's cleanup on the module's world: the store, its backlog, the checkpointer, the context."""

    memory: MemoryChangeStore = field(default_factory=backlog_store)
    saver: InMemorySaver = field(default_factory=InMemorySaver)
    username: str = "alice"

    def __post_init__(self) -> None:
        self.reader = MemoryBacklog(self.memory, {6: START + timedelta(days=20)})
        self.changes = Changes(self.memory)

    @property
    def ctx(self) -> CleanupContext:
        return CleanupContext(
            changes=self.changes,
            checkpointer=self.saver,
            backlog=self.reader,
            clock=lambda: NOW,
            username=self.username,
            session=session_of(self.username),
            thread_id=THREAD,
        )


def run(coroutine: Any) -> Any:
    return asyncio.run(coroutine)
