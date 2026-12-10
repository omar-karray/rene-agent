"""Helpers other test files import, first written for `tests/assistant/tools/readers/test_canon.py`."""

from collections import Counter
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

from app.assistant.refs import Known
from app.assistant.tools.ports import AccountActivity, CustomerAccount, NamedCount, RequestCount
from app.assistant.tools.readers.canon import (
    canon_known,
    with_canon,
)
from app.screens.feed import (
    AccountRow,
    CountGroup,
    FeedCount,
    FeedFilters,
)
from app.seed.world import load_world, mrr_eur, segment_of
from tests.assistant.support.world import FakeData

WORLD = load_world()


NOW = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)


DB_ROWS = [  # René's `account` rows as the seed writes them (`app/seed/load.py`)
    (a.id, a.name, segment_of(WORLD, a.seats), a.plan, mrr_eur(WORLD, a), a.seats) for a in WORLD.accounts
]


CUSTOMERS = with_canon(DB_ROWS, WORLD.accounts)


def ago(days: int) -> datetime:
    return NOW - timedelta(days=days)


# id, account, received, kind, channel
FEEDBACK: list[tuple[int, str | None, datetime, str | None, str]] = [
    (1, "ACC-01", ago(1), "bug", "email"),
    (2, "ACC-01", ago(2), "feature_request", "intake"),
    (3, "ACC-01", ago(40), "feature_request", "email"),
    (4, "ACC-01", ago(60), None, "email"),  # not analysed yet: no kind
    (5, "ACC-02", ago(3), "bug", "comment"),
    (6, "ACC-02", ago(50), "bug", "email"),
    (7, "ACC-03", ago(5), "feature_request", "email"),
    (8, "ACC-03", ago(6), "feature_request", "email"),
    (9, "ACC-05", ago(100), "feature_request", "email"),
    (10, "ACC-05", ago(101), "bug", "email"),
    (11, "ACC-05", ago(102), "bug", "email"),
    (12, None, ago(1), "bug", "email"),  # a sender of no known account
]


ACTIVITY = AccountActivity(
    themes=(
        NamedCount(id=3, label="Export Gantt en PDF", feedback=2),
        NamedCount(id=1, label="SSO", feedback=1),
    ),
    requests=(RequestCount(id=11, title="Exporter le Gantt en PDF", kind="feature", feedback=2),),
    last_at=ago(1),
)


class CanonData(FakeData):
    """`FakeData` with the canon's ports: the real modules and accounts, and the fixture's feedback counted
    under Flux's filters (a channel, a kind, a period, a segment, an account), split as SQL would split it."""

    def __init__(self, customers: Sequence[CustomerAccount] = CUSTOMERS) -> None:
        super().__init__()
        self.customers = list(customers)
        self.counted: list[tuple[FeedFilters, CountGroup | None]] = []

    def clock(self) -> datetime:
        return NOW

    def _rows(self, f: FeedFilters) -> list[tuple[int, str | None, datetime, str | None, str]]:
        segment = {a.id: a.segment for a in self.customers}
        return [
            r
            for r in FEEDBACK
            if (not f.channels or r[4] in f.channels)
            and (not f.kinds or r[3] in f.kinds)
            and (f.since is None or r[2] >= f.since)
            and (f.segment is None or (r[1] is not None and segment.get(r[1]) == f.segment))
            and (f.account_id is None or r[1] == f.account_id)
        ]

    async def count_feedback(self, filters: FeedFilters, by: CountGroup | None) -> FeedCount:
        self.counted.append((filters, by))
        rows = self._rows(filters)
        column = {"account": 1, "kind": 3, "channel": 4}
        groups = Counter(r[column[by]] for r in rows) if by is not None else Counter()
        # As Postgres orders `count(*) DESC, column`: NULL (no kind, no account) last among equals.
        ordered = sorted(groups.items(), key=lambda g: (-g[1], g[0] is None, g[0] or ""))
        return FeedCount(len(rows), len({r[1] for r in rows if r[1]}), tuple(ordered))

    async def accounts(self) -> list[AccountRow]:
        return list(self.customers)

    async def customer_accounts(self) -> list[CustomerAccount]:
        return list(self.customers)

    async def account_activity(self, account_id: str) -> AccountActivity:
        return ACTIVITY if account_id == "ACC-01" else AccountActivity()

    def modules(self) -> Sequence[Any]:
        return WORLD.modules

    async def known(self, question: str) -> Known:
        return canon_known(Known(), self.customers, WORLD.modules)
