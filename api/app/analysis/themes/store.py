"""What the themes stage reads and writes, behind a protocol; `SqlThemeStore` is the Postgres one. ADR-069.

`tests/analysis/support/fakes.py` holds the in-memory fake with the same semantics, for graph tests.

Reads: the **unthemed** requests (a centroid, no theme), each with the feedback behind its needs and its
nearest unflagged quotes; each saved theme's request centroids (what joining compares with); the saved themes'
shown labels (the PO's when she set one: what a new label must not read like). Writes, in one transaction:
the new themes, `request.theme_id` (new and joined), then `feedback_theme` re-derived from needs → requests →
themes (`members.member_changes`), and the centroid and `last_run_id` of every saved theme whose members
changed. A theme's generated label, summary and problems are written once, when it is created; the PO's label
(ADR-063) is never written here.

`theme.centroid` is in feedback space (plan §13): the unit mean of its member feedback's own vectors, as
`reembed.theme_centroids` recomputes it, so `screens.catalog` and `stories_draft` keep ordering members by
`Feedback.embedding`. A theme none of whose feedback has a vector yet (the model server was down when they
were read) takes its requests' mean instead, from the same embedder; the next re-embed recomputes it.

Idempotency comes from the data, as for requests: a request is themed once (`theme_id IS NULL` is both what is
read and what the update requires), and the projection only touches rows that change, so a re-run with nothing
new writes nothing. The projection still runs when nothing is new: a request that gained needs in the requests
stage brings its new feedback into its theme here.
"""

from collections import defaultdict
from collections.abc import Collection, Mapping, Sequence
from typing import Protocol

from sqlalchemy import delete, insert, select, tuple_, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.analysis.requests.model import unit_mean
from app.analysis.themes.members import MemberChanges, member_changes
from app.analysis.themes.model import NeedQuote, ThemeGroup, ThemeName, UnthemedRequest, nearest_quotes
from app.changes.shown import request_title, theme_label
from app.core.embeddings import Vector
from app.db.models import CustomerRequest, Embedding, Feedback, FeedbackNeed, Theme, feedback_theme


class ThemeStore(Protocol):
    async def unthemed_requests(self) -> list[UnthemedRequest]:
        """Requests with a centroid and no theme, by id."""
        ...

    async def theme_members(self) -> dict[int, list[Vector]]:
        """Each saved theme's requests' centroids (theme id → vectors): what joining compares with."""
        ...

    async def theme_labels(self) -> list[str]:
        """Every saved theme's shown label, by theme id."""
        ...

    async def save_themes(
        self,
        new: Sequence[tuple[ThemeGroup, ThemeName]],
        joins: Mapping[int, Sequence[int]],
        run_id: int,
    ) -> list[int]:
        """New themes, `request.theme_id` (new and joined), then `feedback_theme` re-derived from needs →
        requests → themes, and the centroid and `last_run_id` of saved themes whose members changed: one
        transaction. Returns the new theme ids, in order."""
        ...


def _vector(value: Embedding) -> Vector:
    return [float(x) for x in value]


def new_theme(name: ThemeName, centroid: Vector, run_id: int) -> Theme:
    """A new theme's row: its name written once, `user_problem` the first problem (the readers before v2)."""
    return Theme(
        label=name.label,
        summary=name.summary,
        user_problem=name.user_problems[0],
        user_problems=list(name.user_problems),
        centroid=list(centroid),
        first_run_id=run_id,
        last_run_id=run_id,
    )


class SqlThemeStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def unthemed_requests(self) -> list[UnthemedRequest]:
        unthemed = (CustomerRequest.theme_id.is_(None), CustomerRequest.centroid.is_not(None))
        requests = (
            select(
                CustomerRequest.id,
                CustomerRequest.kind,
                request_title(),  # the shown title: the PO's when set
                CustomerRequest.description,
                CustomerRequest.centroid,
            )
            .where(*unthemed)
            .order_by(CustomerRequest.id)
        )
        needs = (
            select(
                FeedbackNeed.id,
                FeedbackNeed.request_id,
                FeedbackNeed.feedback_id,
                FeedbackNeed.embedding,
                FeedbackNeed.quotes,
                Feedback.suspicious_instruction,
            )
            .join(Feedback, Feedback.id == FeedbackNeed.feedback_id)
            .join(CustomerRequest, CustomerRequest.id == FeedbackNeed.request_id)
            .where(*unthemed)
            .order_by(FeedbackNeed.id)
        )
        feedback: dict[int, set[int]] = defaultdict(set)
        quotes: dict[int, list[NeedQuote]] = defaultdict(list)
        async with self._sessions() as session:
            for need_id, request_id, feedback_id, vector, need_quotes, suspicious in (
                await session.execute(needs)
            ).tuples():
                if request_id is None:
                    continue
                feedback[request_id].add(feedback_id)
                if vector is not None and need_quotes:
                    quotes[request_id].append(
                        NeedQuote(need_id, _vector(vector), need_quotes[0], bool(suspicious))
                    )
            rows = (await session.execute(requests)).tuples().all()
        return [
            UnthemedRequest(
                id=i,
                kind=str(kind),
                title=title,
                description=description,
                centroid=_vector(centroid),
                feedback_ids=tuple(sorted(feedback[i])),
                quotes=nearest_quotes(quotes[i], _vector(centroid)),
            )
            for i, kind, title, description, centroid in rows
            if centroid is not None  # the query keeps rows with one
        ]

    async def theme_members(self) -> dict[int, list[Vector]]:
        query = (
            select(CustomerRequest.theme_id, CustomerRequest.centroid)
            .where(CustomerRequest.theme_id.is_not(None), CustomerRequest.centroid.is_not(None))
            .order_by(CustomerRequest.theme_id, CustomerRequest.id)
        )
        members: dict[int, list[Vector]] = defaultdict(list)
        async with self._sessions() as session:
            for theme_id, centroid in (await session.execute(query)).tuples():
                if theme_id is not None and centroid is not None:
                    members[theme_id].append(_vector(centroid))
        return dict(members)

    async def theme_labels(self) -> list[str]:
        async with self._sessions() as session:
            return list((await session.scalars(select(theme_label()).order_by(Theme.id))).all())

    async def save_themes(
        self,
        new: Sequence[tuple[ThemeGroup, ThemeName]],
        joins: Mapping[int, Sequence[int]],
        run_id: int,
    ) -> list[int]:
        ids: list[int] = []
        async with self._sessions() as session, session.begin():
            for group, name in new:
                centroid = await feedback_centroid(session, group.feedback_ids) or group.centroid
                row = new_theme(name, centroid, run_id)
                session.add(row)
                await session.flush()
                ids.append(row.id)
                await self._place(session, row.id, [r.id for r in group.requests])
            for theme_id, request_ids in joins.items():
                await self._place(session, theme_id, request_ids)
            changes = await rewrite_members(session)
            for theme_id in set(changes.themes) - set(ids):
                await recenter_theme(session, theme_id, run_id)
        return ids

    @staticmethod
    async def _place(session: AsyncSession, theme_id: int, request_ids: Sequence[int]) -> None:
        """Requests into a theme, only those still in none (a request is themed once)."""
        if request_ids:
            await session.execute(
                update(CustomerRequest)
                .where(CustomerRequest.id.in_(request_ids), CustomerRequest.theme_id.is_(None))
                .values(theme_id=theme_id)
            )


# ── Derived from the needs: shared with the PO's changes (`app/changes/store.py`) ─────────────────


async def feedback_centroid(session: AsyncSession, feedback_ids: Collection[int]) -> Vector | None:
    """The unit mean of these feedback's own vectors; None when none has one."""
    vectors = (
        await session.scalars(
            select(Feedback.embedding).where(
                Feedback.id.in_(sorted(feedback_ids)), Feedback.embedding.is_not(None)
            )
        )
    ).all()
    found = [_vector(v) for v in vectors if v is not None]
    return unit_mean(found) if found else None


async def rewrite_members(session: AsyncSession, touched: Collection[int] = ()) -> MemberChanges:
    """`feedback_theme` of the themes holding a v2 request, and of `touched` (themes a change of the PO's may
    have emptied), as their requests' needs make it."""
    scope = set(
        (
            await session.scalars(
                select(CustomerRequest.theme_id)
                .where(CustomerRequest.theme_id.is_not(None), CustomerRequest.centroid.is_not(None))
                .distinct()
            )
        ).all()
    ) | set(touched)
    if not scope:
        return MemberChanges((), (), ())
    wanted = (
        await session.execute(
            select(FeedbackNeed.feedback_id, CustomerRequest.theme_id)
            .join(CustomerRequest, CustomerRequest.id == FeedbackNeed.request_id)
            .where(CustomerRequest.theme_id.in_(scope))
            .distinct()
        )
    ).tuples()
    current = (
        await session.execute(
            select(feedback_theme.c.feedback_id, feedback_theme.c.theme_id).where(
                feedback_theme.c.theme_id.in_(scope)
            )
        )
    ).tuples()
    changes = member_changes(
        set(current), {(f, t) for f, t in wanted if t is not None}, {t for t in scope if t is not None}
    )
    if changes.removed:
        await session.execute(
            delete(feedback_theme).where(
                tuple_(feedback_theme.c.feedback_id, feedback_theme.c.theme_id).in_(changes.removed)
            )
        )
    if changes.added:
        await session.execute(
            insert(feedback_theme), [{"feedback_id": f, "theme_id": t} for f, t in changes.added]
        )
    return changes


async def recenter_theme(session: AsyncSession, theme_id: int, run_id: int | None) -> None:
    """A saved theme whose members changed: its centroid over its members now; a run's id as its last run
    (None: a change of the PO's, which is no run)."""
    members = (
        await session.scalars(
            select(feedback_theme.c.feedback_id).where(feedback_theme.c.theme_id == theme_id)
        )
    ).all()
    values: dict[str, object] = {} if run_id is None else {"last_run_id": run_id}
    if (centroid := await feedback_centroid(session, members)) is not None:
        values["centroid"] = centroid
    if values:
        await session.execute(update(Theme).where(Theme.id == theme_id).values(**values))
