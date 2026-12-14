"""« Pourquoi » on a story's page (rev 2 Stories, TV.1 S5), offline: the retours a request gained since the
draft (`basis/diff.py`), code's counts of the cited needs (`basis/cited.py`), and `SqlBasisStore.cited_needs`
on recorded rows: one statement, the needs named by their stable key, read back in the order cited."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from app.stories.basis.cited import tally_evidence
from app.stories.basis.diff import since_draft
from app.stories.basis.model import CitedNeed
from app.stories.basis.store import SqlBasisStore
from app.stories.model import NeedRef, StoryBasis
from tests.stories.test_basis import Session


def ref(feedback_id: int, position: int = 0) -> NeedRef:
    return NeedRef(feedback_id=feedback_id, position=position)


def test_nothing_new_since_the_draft() -> None:
    since = since_draft(StoryBasis(needs=(ref(11), ref(12))), [ref(12), ref(11)])
    assert (since.new_needs, since.new_feedback, since.retours) == (0, (), 0)


def test_a_new_feedback_is_a_new_retour() -> None:
    since = since_draft(StoryBasis(needs=(ref(11),)), [ref(11), ref(14), ref(13), ref(13, 1)])
    assert (since.new_needs, since.new_feedback, since.retours) == (3, (13, 14), 2)


def test_a_second_need_of_a_feedback_already_read_is_no_new_retour() -> None:
    since = since_draft(StoryBasis(needs=(ref(11),)), [ref(11), ref(11, 1)])
    assert (since.new_needs, since.retours) == (1, 0)


def test_a_need_the_request_lost_is_not_counted() -> None:
    assert since_draft(StoryBasis(needs=(ref(11), ref(12))), [ref(11)]).retours == 0


def cited(
    feedback_id: int, position: int = 0, account: str | None = None, segment: str | None = None
) -> CitedNeed:
    return CitedNeed.model_validate(
        {
            "need_id": feedback_id * 10 + position,
            "ref": ref(feedback_id, position),
            "statement": "Un besoin.",
            "quotes": ("des mots",),
            "channel": "email",
            "account_id": account,
            "account_name": None if account is None else f"Compte {account}",
            "segment": segment,
        }
    )


def test_counts_a_feedback_once_an_account_once_and_segments_by_accounts() -> None:
    tally = tally_evidence(
        [
            cited(11, 0, "ACC-01", "smb"),
            cited(11, 1, "ACC-01", "smb"),  # a second need of the same feedback
            cited(12, 0, "ACC-01", "smb"),  # a second feedback of the same account
            cited(13, 0, "ACC-02", "enterprise"),
            cited(14, 0),  # a sender with no account: a retour, no account
        ]
    )
    assert tally == (4, 2, {"enterprise": 1, "smb": 1})


def test_no_cited_need_counts_nothing() -> None:
    assert tally_evidence([]) == (0, 0, {})


def store(session: Session) -> SqlBasisStore:
    @asynccontextmanager
    async def open_session() -> AsyncIterator[Session]:
        yield session

    return SqlBasisStore(open_session)  # type: ignore[arg-type]


def test_the_sql_store_reads_the_cited_needs_back_in_the_order_cited() -> None:
    rows = [
        (501, 11, 0, "Être prévenu.", ["prévenez-moi"], "notifications", "email", "ACC-03", "Atelier", "smb"),
        (502, 12, 1, "Voir le tour.", None, None, "inapp", None, None, None),
    ]
    session = Session([rows])
    read = asyncio.run(store(session).cited_needs([ref(12, 1), ref(99), ref(11), ref(12, 1)]))

    assert [(n.need_id, n.ref, n.account_name, n.segment) for n in read] == [
        (502, ref(12, 1), None, None),
        (501, ref(11), "Atelier", "smb"),
    ]  # cited order, a ref with no need left out, a ref cited twice shown once
    assert read[1].quotes == ("prévenez-moi",) and read[0].quotes == ()
    [statement] = session.statements
    assert "JOIN feedback ON feedback.id = feedback_need.feedback_id" in statement
    assert "LEFT OUTER JOIN account ON account.id = feedback.account_id" in statement
    assert "feedback_need.feedback_id = %(feedback_id_1)s::INTEGER AND feedback_need.position = " in statement
    assert statement.count("feedback_need.feedback_id = %") == 3  # each need named once


def test_no_ref_reads_nothing() -> None:
    session = Session([])
    assert asyncio.run(store(session).cited_needs([])) == []
    assert session.statements == []
