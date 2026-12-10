"""What a story draft reads of its request (S1, `app/stories/basis/`; review D1 to D4), offline.

The needs shown (by distance to the request's centroid, flagged out, at most 8), the theme's problems
numbered and the model's choice checked, the cited wiki headings of known limits and defects, the bug refusal
on `request.kind`, and `SqlBasisStore` on recorded rows: its statements compile for Postgres and it reads what
the draft needs, nothing ordered or cut in SQL."""

import asyncio
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from typing import Any

import pytest
from sqlalchemy.dialects import postgresql

from app.db.models import RequestKind
from app.stories.basis.grounding import MAX_HEADINGS, cited_headings, section_label
from app.stories.basis.model import BacklogLink, DraftNeed, NeedCandidate, RequestForDraft
from app.stories.basis.problems import (
    MAX_PROBLEMS,
    check_problem,
    chosen_problem,
    problem_index,
    theme_problems,
)
from app.stories.basis.select import MAX_NEEDS, NoNeedToShow, select_needs, story_input
from app.stories.basis.store import SqlBasisStore, backlog_link, problems_of
from app.stories.model import NeedRef
from app.stories.store import NotAStory, RequestNotFound
from tests.stories.support.fakes import MemoryBasisStore

CENTROID = (1.0, 0.0, 0.0)


def need(
    feedback_id: int,
    position: int = 0,
    *,
    vector: tuple[float, ...] | None = None,
    flagged: bool = False,
    resolution: str | None = "new",
    sections: tuple[int, ...] = (),
    module: str | None = "notifications",
) -> NeedCandidate:
    return NeedCandidate(
        need=DraftNeed.model_validate(
            {
                "ref": NeedRef(feedback_id=feedback_id, position=position),
                "statement": f"Besoin lu dans le retour {feedback_id}.",
                "quotes": (f"citation du retour {feedback_id}",),
                "module": module,
                "channel": "email",
                "segment": "mid",
                "resolution": resolution,
                "flagged": flagged,
            }
        ),
        vector=vector,
        section_ids=sections,
    )


def request(*needs: NeedCandidate, **changes: Any) -> RequestForDraft:
    values: dict[str, Any] = {
        "request_id": 7,
        "kind": "feature",
        "title": "Prévenir le remplaçant d'un tour de garde",
        "description": "Les remplaçants veulent être prévenus dès qu'on leur attribue un tour.",
        "centroid": CENTROID,
        "needs": needs,
        "theme_id": 3,
        "problems": ("Les responsables ne savent pas qui couvre.", "Le remplaçant l'apprend trop tard."),
    }
    return RequestForDraft.model_validate(values | changes)


def refs(needs: Any) -> list[tuple[int, int]]:
    return [(n.ref.feedback_id, n.ref.position) for n in needs]


# ── The needs shown (D1) ────────────────────────────────────────────────────────────────────────────


def test_needs_are_shown_nearest_the_requests_centroid_first() -> None:
    shown = select_needs(
        request(
            need(10, vector=(0.0, 1.0, 0.0)),  # orthogonal: far
            need(11, vector=(1.0, 0.1, 0.0)),  # nearest
            need(12, vector=(1.0, 1.0, 0.0)),  # between
        )
    )
    assert refs(shown) == [(11, 0), (12, 0), (10, 0)]


def test_ties_and_unembedded_needs_are_ordered_by_their_key_last() -> None:
    shown = select_needs(
        request(
            need(30, vector=None),
            need(21, 1, vector=(2.0, 0.0, 0.0)),  # same direction as 20#0: a tie, by key
            need(20, 0, vector=(1.0, 0.0, 0.0)),
            need(5, 2, vector=None),
        )
    )
    assert refs(shown) == [(20, 0), (21, 1), (5, 2), (30, 0)]


def test_without_a_centroid_needs_are_in_key_order() -> None:
    shown = select_needs(request(need(9, vector=(1.0, 0.0, 0.0)), need(4, 1), need(4, 0), centroid=None))
    assert refs(shown) == [(4, 0), (4, 1), (9, 0)]


def test_a_flagged_feedbacks_needs_are_never_shown() -> None:
    shown = select_needs(request(need(1, vector=CENTROID, flagged=True), need(2, vector=(0.0, 1.0, 0.0))))
    assert refs(shown) == [(2, 0)]


def test_at_most_eight_needs_are_shown() -> None:
    many = [need(i, vector=(1.0, i / 10, 0.0)) for i in range(1, 13)]
    shown = select_needs(request(*reversed(many)))
    assert MAX_NEEDS == 8 and refs(shown) == [(i, 0) for i in range(1, 9)]
    assert len(select_needs(request(*many), limit=3)) == 3


# ── The draft's input (D1, D2, D3, D4) ──────────────────────────────────────────────────────────────


def test_a_bug_request_is_not_a_story_whatever_its_needs_say() -> None:
    """D4 (finding F3): the request's kind decides, as René's tool does, not its feedback's first need."""
    with pytest.raises(NotAStory):
        story_input(request(need(1, vector=CENTROID), kind="bug"))
    assert story_input(request(need(1, vector=CENTROID), kind="feature")).needs


def test_a_request_whose_needs_are_all_flagged_has_nothing_to_draft_from() -> None:
    with pytest.raises(NoNeedToShow):
        story_input(request(need(1, flagged=True)))
    with pytest.raises(ValueError):  # a ValueError: a route answers it as a 422
        story_input(request())


def test_the_input_carries_the_needs_problems_headings_backlog_and_rank() -> None:
    backlog = BacklogLink(work_item_id="wi-9", ref="CAD-9")
    read = story_input(
        request(
            need(2, vector=(1.0, 1.0, 0.0), resolution="known_limit", sections=(51,)),
            need(1, vector=CENTROID, resolution="new", sections=(50,)),
            problems=(" Le remplaçant  l'apprend trop tard. ", "", "le remplaçant l'apprend trop tard."),
            sections={50: "Agenda · Synchronisation", 51: "Notifications · Limites"},
            backlog=backlog,
            ranking_run_id=40,
            rank=3,
        )
    )
    assert refs(read.needs) == [(1, 0), (2, 0)]
    assert read.problems == ("Le remplaçant l'apprend trop tard.",)
    assert read.headings == ("Notifications · Limites",)  # a `new` need's sections are only close: not shown
    assert (read.backlog, read.ranking_run_id, read.rank, read.theme_id) == (backlog, 40, 3, 3)
    assert read.title == "Prévenir le remplaçant d'un tour de garde"


def test_the_memory_store_feeds_the_input_like_the_sql_one() -> None:
    store = MemoryBasisStore({7: request(need(1, vector=CENTROID))})
    assert story_input(asyncio.run(store.request_for_draft(7))).request_id == 7
    with pytest.raises(RequestNotFound):
        asyncio.run(store.request_for_draft(8))


# ── The theme's problems (D2) ───────────────────────────────────────────────────────────────────────


def test_problems_are_stripped_deduplicated_and_capped_in_order() -> None:
    stored = [" Un ", "", "un", "Deux", "Trois  problèmes", "Quatre", "Cinq"]
    assert theme_problems(stored) == ("Un", "Deux", "Trois problèmes", "Quatre")
    assert MAX_PROBLEMS == 4 and theme_problems([]) == ()


def test_the_models_problem_number_is_checked_and_mapped_to_its_text() -> None:
    problems = ("Premier.", "Second.")
    assert chosen_problem(2, problems) == "Second." and chosen_problem(None, problems) is None
    with pytest.raises(ValueError, match="entre 1 et 2"):
        chosen_problem(3, problems)
    with pytest.raises(ValueError, match="null"):
        check_problem(1, 0)
    assert check_problem(None, 0) is None


def test_a_stored_problem_is_found_again_by_its_number() -> None:
    problems = ("Premier.", "Second.")
    assert problem_index("Second.", problems) == 2
    assert problem_index(None, problems) is None and problem_index("Disparu.", problems) is None


# ── Grounding (D3) ──────────────────────────────────────────────────────────────────────────────────


def test_headings_are_those_known_limits_and_defects_cite_distinct_in_need_order() -> None:
    needs = [
        need(1, resolution="defect", sections=(3, 1)),
        need(2, resolution="exists", sections=(2,)),
        need(3, resolution="known_limit", sections=(1, 4, 9)),
        need(4, resolution=None, sections=(5,)),
    ]
    sections = {1: "Page · Un", 2: "Page · Deux", 3: "Page · Trois", 4: "Page · Quatre", 5: "Page · Cinq"}
    assert cited_headings(needs, sections) == ("Page · Trois", "Page · Un", "Page · Quatre")  # 9: unknown id
    assert cited_headings(needs, sections, limit=2) == ("Page · Trois", "Page · Un")
    assert MAX_HEADINGS == 4


def test_a_section_is_named_by_its_page_and_heading() -> None:
    assert section_label("Notifications", "Limites") == "Notifications · Limites"
    assert section_label("Notifications", "Notifications") == "Notifications"


# ── `SqlBasisStore` on recorded rows ────────────────────────────────────────────────────────────────


def sql(statement: Any) -> str:
    return str(statement.compile(dialect=postgresql.dialect()))


class Rows:
    def __init__(self, rows: list[Any]) -> None:
        self._rows = rows

    def __iter__(self) -> Iterator[Any]:
        return iter(self._rows)

    def all(self) -> list[Any]:
        return self._rows

    def first(self) -> Any:
        return self._rows[0] if self._rows else None


class Session:
    """Answers each `execute` with the next recorded rows; keeps the statements, compiled for Postgres."""

    def __init__(self, answers: list[list[Any]]) -> None:
        self.answers = answers
        self.statements: list[str] = []

    async def execute(self, statement: Any) -> Rows:
        self.statements.append(sql(statement))
        return Rows(self.answers.pop(0))


def store(session: Session) -> SqlBasisStore:
    @asynccontextmanager
    async def open_session() -> AsyncIterator[Session]:
        yield session

    return SqlBasisStore(open_session)  # type: ignore[arg-type]


MATCH = {
    "shortlist": [{"id": "wi-7", "ref": "CAD-7", "external_id": None, "title": "Tours", "similarity": 0.8}],
    "floor": 0.6,
    "work_item_id": "wi-7",
    "reason": "Même besoin.",
}
REQUEST_ROW = (
    RequestKind.FEATURE,
    "Titre de la PO",  # the shown title, as `changes.shown.request_title` selects it
    "Description.",
    [0.6, 0.8, 0.0],
    3,
    MATCH,
    ["Premier problème.", "Second problème."],
    "Premier problème.",
)
NEED_ROWS = [
    (11, 0, "Être prévenu.", ["prévenez-moi"], "notifications", "known_limit", {"cited": [70]}, [1, 0, 0],
     "email", None, "mid"),
    (12, 1, "Voir le tour.", ["je ne vois rien"], None, "new", {"cited": [71]}, None, "inapp", True, None),
]  # fmt: skip


def test_the_sql_store_reads_the_request_its_needs_headings_and_rank() -> None:
    session = Session([[REQUEST_ROW], NEED_ROWS, [(70, "Notifications", "Limites")], [(55, {"position": 4})]])
    read = asyncio.run(store(session).request_for_draft(7))

    assert (read.kind, read.title, read.centroid, read.theme_id) == (
        "feature",
        "Titre de la PO",
        (0.6, 0.8, 0.0),
        3,
    )
    assert read.problems == ("Premier problème.", "Second problème.")
    assert read.backlog == BacklogLink(work_item_id="wi-7", ref="CAD-7")
    assert (read.ranking_run_id, read.rank) == (55, 4)
    assert read.sections == {70: "Notifications · Limites"}
    first, second = read.needs
    assert first.need.ref == NeedRef(feedback_id=11, position=0) and first.vector == (1.0, 0.0, 0.0)
    assert (first.need.segment, first.need.resolution, first.section_ids) == ("mid", "known_limit", (70,))
    assert (second.need.flagged, second.need.segment, second.vector) == (True, None, None)

    request_sql, needs_sql, sections_sql, rank_sql = session.statements
    assert "LEFT OUTER JOIN theme ON theme.id = request.theme_id" in request_sql
    assert "coalesce(request.po_title, request.title) AS title" in request_sql
    assert "WHERE feedback_need.request_id = %(request_id_1)s" in needs_sql
    assert "LEFT OUTER JOIN account ON account.id = feedback.account_id" in needs_sql
    assert "knowledge_chunk.id IN" in sections_sql  # only the sections a known limit or a defect cites: 70
    assert "score.facts IS NOT NULL" in rank_sql and "ORDER BY score.created_at DESC" in rank_sql
    assert "score.source = %(source_1)s" in rank_sql  # agent rows: a PO override has no plan position


def test_the_sql_store_reads_no_heading_when_no_known_limit_or_defect_cites_one() -> None:
    plain = [(*row[:5], "new", *row[6:]) for row in NEED_ROWS]
    session = Session([[REQUEST_ROW], plain, []])
    read = asyncio.run(store(session).request_for_draft(7))
    assert read.sections == {} and (read.ranking_run_id, read.rank) == (None, None)
    assert len(session.statements) == 3  # no knowledge_chunk read


def test_the_sql_store_refuses_an_unknown_request() -> None:
    with pytest.raises(RequestNotFound):
        asyncio.run(store(Session([[]])).request_for_draft(404))


def test_a_v1_theme_gives_its_single_problem_and_an_unmatched_request_no_backlog_link() -> None:
    assert problems_of(None, "Seul problème.") == ("Seul problème.",)
    assert problems_of([], "") == ()
    assert backlog_link(None) is None
    assert backlog_link(MATCH | {"work_item_id": None}) is None
    unreferenced = backlog_link(MATCH | {"shortlist": []})
    assert unreferenced == BacklogLink(work_item_id="wi-7", ref="wi-7")  # the id stands for a lost reference
