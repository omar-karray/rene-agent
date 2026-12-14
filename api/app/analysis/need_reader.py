"""The needs as the readers downstream read them (analysis v2, plan §13 lane D): SQL only, the rules are in
`domain/needs.py`.

One place for the few statements every reader shares, so Reach, triage, Flux, René's counts and the outcome
cannot read the needs two ways:
- `open_need()`: the SQL twin of `needs.is_open` (resolution NULL or requestable);
- `counts_under(kinds)`: the feedback that count under one of `kinds` (`needs.feedback_kinds`): its own kind,
  or an open need of that kind. Flux's kind filter and René's `count_feedback` use it;
- `holds_mixed()`: the SQL twin of `needs.is_mixed` (open needs of both kinds), Flux's `kind=mixed`;
- `kind_rows(conditions)`: one row per (feedback, kind it counts under), for a split by kind that agrees with
  the filter (a mixed feedback is in both groups);
- `request_needs` (rows): the needs placed in requests, by (request, feedback), for `needs.evidence_kind`;
- `bug_reports_query(...)`: a bug request's reports, one row per evidence row, as triage reads them
  (`GET /triage`, a run's outcome, the bug sheet's facts);
- `evidence_kind_sql(...)`: the SQL twin of `needs.evidence_kind`, for the counts the catalog makes in SQL;
- `need_views` (rows): the needs of some feedback or some requests, as the API shows them (`NeedView`).

Customer words (the quotes) are returned as data; nothing here calls a model.
"""

from collections import defaultdict
from collections.abc import Collection, Mapping, Sequence
from typing import Any, cast

from sqlalchemy import ColumnElement, Select, and_, case, func, literal, or_, select, union
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.expression import Subquery

from app.analysis.views import AsideView, NeedView, cited_sections, grounding_reason
from app.changes.asides import SetAside
from app.changes.written_by import Written, rene_words, written_by
from app.db.models import Account, CustomerRequest, Evidence, Feedback, FeedbackNeed, RequestKind
from app.domain.changes import shown
from app.domain.keys import format_key
from app.domain.needs import ANSWERED, FEEDBACK_KIND_OF_NEED, NeedFacts
from app.domain.vocabulary import REQUESTABLE, FeedbackKind, NeedAside, NeedKind, Resolution

RequestFeedback = tuple[int, int]  # (request id, feedback id): one evidence row


def open_need() -> ColumnElement[bool]:
    """`needs.is_open` in SQL: not grounded yet, or still to build or fix."""
    return or_(FeedbackNeed.resolution.is_(None), FeedbackNeed.resolution.in_(sorted(REQUESTABLE)))


def need_kinds_for(kinds: Collection[FeedbackKind]) -> list[NeedKind]:
    """The need kinds that count as one of `kinds` (`feature_request` ← `feature`, `bug` ← `bug`)."""
    return [need for need, kind in FEEDBACK_KIND_OF_NEED.items() if kind in kinds]


def counts_under(kinds: Collection[FeedbackKind]) -> ColumnElement[bool]:
    """Feedback that counts under one of `kinds` (`needs.feedback_kinds`): its own kind is one, or it holds
    an open need of one."""
    own = Feedback.kind.in_(sorted(kinds))
    by_need = need_kinds_for(kinds)
    if not by_need:
        return own
    holding = select(FeedbackNeed.feedback_id).where(open_need(), FeedbackNeed.kind.in_(by_need))
    return or_(own, Feedback.id.in_(holding))


def holds_mixed() -> ColumnElement[bool]:
    """`needs.is_mixed` in SQL: the feedback holds an open need of every need kind (a feature asked and a
    defect reported at once)."""
    return and_(
        *(
            Feedback.id.in_(select(FeedbackNeed.feedback_id).where(open_need(), FeedbackNeed.kind == need))
            for need in FEEDBACK_KIND_OF_NEED
        )
    )


def _feedback_kind_of_need() -> ColumnElement[Any]:
    whens = [(FeedbackNeed.kind == need, literal(kind)) for need, kind in FEEDBACK_KIND_OF_NEED.items()]
    return case(*whens)


def kind_rows(conditions: Sequence[ColumnElement[bool]]) -> Subquery:
    """One row `(feedback_id, kind)` per kind each feedback matching `conditions` counts under: its own (NULL
    when not read yet) and its open needs' (a UNION: distinct pairs). The conditions are on `feedback` alone
    (Flux's are: the others are subqueries)."""
    own = select(Feedback.id.label("feedback_id"), Feedback.kind.label("kind")).where(*conditions)
    by_need = (
        select(Feedback.id.label("feedback_id"), _feedback_kind_of_need().label("kind"))
        .join(FeedbackNeed, FeedbackNeed.feedback_id == Feedback.id)
        .where(open_need(), *conditions)
    )
    return union(own, by_need).subquery("feedback_kinds")


def request_needs_query(request_ids: Collection[int] | None = None) -> Select[*tuple[Any, ...]]:
    query: Select[*tuple[Any, ...]] = select(
        FeedbackNeed.request_id, FeedbackNeed.feedback_id, FeedbackNeed.kind, FeedbackNeed.resolution
    ).where(FeedbackNeed.request_id.is_not(None))
    if request_ids is not None:
        query = query.where(FeedbackNeed.request_id.in_(sorted(request_ids)))
    return query


def bug_reports_query(request_ids: Collection[int] | None = None) -> Select[*tuple[Any, ...]]:
    """The reports of bug requests (all, or those of `request_ids`): one row per evidence row, with what
    triage reads of the feedback (request id, feedback id, kind, account, segment, urgency, received,
    flagged), by request then feedback. Read from `evidence`: every other table joins onto it, so the FROM
    never depends on which column comes first. A bug request with no evidence has no row, and no severity
    to count."""
    query: Select[*tuple[Any, ...]] = (
        select(
            Evidence.request_id,
            Feedback.id,
            Feedback.kind,
            Feedback.account_id,
            Account.segment,
            Feedback.urgency,
            Feedback.received_at,
            Feedback.suspicious_instruction,
        )
        .select_from(Evidence)
        .join(CustomerRequest, CustomerRequest.id == Evidence.request_id)
        .join(Feedback, Feedback.id == Evidence.feedback_id)
        .outerjoin(Account, Account.id == Feedback.account_id)
        .where(CustomerRequest.kind == RequestKind.BUG)
        .order_by(Evidence.request_id, Feedback.id)
    )
    if request_ids is not None:
        query = query.where(Evidence.request_id.in_(sorted(request_ids)))
    return query


async def request_needs(
    session: AsyncSession, request_ids: Collection[int] | None = None
) -> dict[RequestFeedback, list[NeedFacts]]:
    """The needs placed in requests (all, or those of `request_ids`), by (request, feedback): what
    `needs.evidence_kind` reads for each evidence row. A pre-v2 evidence row has no entry."""
    found: dict[RequestFeedback, list[NeedFacts]] = defaultdict(list)
    for request_id, feedback_id, kind, resolution in (
        await session.execute(request_needs_query(request_ids))
    ).tuples():
        found[(request_id, feedback_id)].append(facts_of(kind, resolution))
    return dict(found)


def request_need_counts() -> Subquery:
    """Per (request, feedback): its needs placed there, and the open ones by kind (`evidence_kind_sql`)."""
    is_open = open_need()
    return (
        select(
            FeedbackNeed.request_id,
            FeedbackNeed.feedback_id,
            func.count().label("needs"),
            func.count().filter(and_(is_open, FeedbackNeed.kind == "feature")).label("features"),
            func.count().filter(and_(is_open, FeedbackNeed.kind == "bug")).label("bugs"),
        )
        .where(FeedbackNeed.request_id.is_not(None))
        .group_by(FeedbackNeed.request_id, FeedbackNeed.feedback_id)
        .subquery("request_needs")
    )


def evidence_kind_sql(counts: Subquery) -> ColumnElement[Any]:
    """`needs.evidence_kind` in SQL, over `request_need_counts()` outer-joined on the evidence row: the
    feedback's own kind when no need of it is in the request, else feature, bug, or answered."""
    return case(
        (counts.c.needs.is_(None), Feedback.kind),
        (counts.c.features > 0, literal(FEEDBACK_KIND_OF_NEED["feature"])),
        (counts.c.bugs > 0, literal(FEEDBACK_KIND_OF_NEED["bug"])),
        else_=literal(ANSWERED),
    )


def _aside(row: Any, asides: Mapping[int, SetAside] | None) -> AsideView | None:
    """The need's aside, when the read asked for them (`asides`) and it waits aside now."""
    if asides is None or (row.later_at is None and row.excluded_at is None):
        return None
    choice: NeedAside = "later" if row.later_at is not None else "excluded"
    found = asides.get(row.id)
    return AsideView(
        choice=choice,
        at=row.later_at or row.excluded_at,
        by=None if found is None else found.by,
        why=None if found is None else found.why,
    )


def _need_view(
    row: Any,
    written: Mapping[str, list[Written]] | None = None,
    asides: Mapping[int, SetAside] | None = None,
) -> NeedView:
    statement, by, rene = row.statement, None, None
    if written is not None:  # the screens' read: the sentence shown (the PO's first), its writer, René's last
        statement = shown(row.po_statement, row.statement)
        entries = written.get(format_key("need", row.id), [])
        by = written_by(entries, row.statement, row.po_statement)
        rene = rene_words(entries, row.statement, row.po_statement)
    return NeedView.model_validate(
        {
            "id": row.id,
            "feedback_id": row.feedback_id,
            "position": row.position,
            "kind": str(row.kind),
            "statement": statement,
            "statement_by": by,
            "statement_rene": rene,
            "quotes": list(row.quotes or []),
            "module": row.module,
            "request_id": row.request_id,
            "resolution": None if row.resolution is None else str(row.resolution),
            "cited": cited_sections(row.grounding),
            "reason": grounding_reason(row.grounding),
            "flagged": bool(row.suspicious_instruction),
            "aside": _aside(row, asides),
        }
    )


async def need_views(
    session: AsyncSession,
    *,
    feedback_ids: Collection[int] | None = None,
    request_ids: Collection[int] | None = None,
    written: Mapping[str, list[Written]] | None = None,
    asides: Mapping[int, SetAside] | None = None,
) -> list[NeedView]:
    """The needs of these feedback, or placed in these requests (both: either), by feedback then position.
    Neither given: none (the reader is always bounded by what the PO opened). `written` (the change log's
    words, `changes/written_by.read_written`): the screens' read, with the PO's sentence and its writer.
    `asides` (`changes/asides.read_asides`): the panel's read, with who set each need aside, and why."""
    wanted = []
    if feedback_ids:
        wanted.append(FeedbackNeed.feedback_id.in_(sorted(feedback_ids)))
    if request_ids:
        wanted.append(FeedbackNeed.request_id.in_(sorted(request_ids)))
    if not wanted:
        return []
    query = (
        select(
            FeedbackNeed.id,
            FeedbackNeed.feedback_id,
            FeedbackNeed.position,
            FeedbackNeed.kind,
            FeedbackNeed.statement,
            FeedbackNeed.po_statement,
            FeedbackNeed.quotes,
            FeedbackNeed.module,
            FeedbackNeed.request_id,
            FeedbackNeed.resolution,
            FeedbackNeed.grounding,
            FeedbackNeed.later_at,
            FeedbackNeed.excluded_at,
            Feedback.suspicious_instruction,
        )
        .join(Feedback, Feedback.id == FeedbackNeed.feedback_id)
        .where(or_(*wanted))
        .order_by(FeedbackNeed.feedback_id, FeedbackNeed.position)
    )
    return [_need_view(row, written, asides) for row in (await session.execute(query)).all()]


def own_kind(kind: Any) -> FeedbackKind | None:
    """`feedback.kind` (the column's StrEnum, its CHECK holds the vocabulary) read as its value."""
    return None if kind is None else cast(FeedbackKind, str(kind))


def facts_of(kind: Any, resolution: Any) -> NeedFacts:
    """A row's (kind, resolution) as `NeedFacts`: the columns' StrEnums (their CHECKs hold the vocabulary)
    read as their values."""
    return NeedFacts(
        kind=cast(NeedKind, str(kind)),
        resolution=None if resolution is None else cast(Resolution, str(resolution)),
    )
