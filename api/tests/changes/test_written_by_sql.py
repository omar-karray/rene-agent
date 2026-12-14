"""Who wrote the words shown now (`app/changes/written_by.py`, owner 2026-12-12: whoever wrote the final
words): a request's title, a theme's label, a need's statement, derived from the change log by one statement,
run offline on an in-memory SQLite database with the columns it reads, as
`tests/analysis/test_bug_reports_sql.py` does.

René's accepted proposals are stored in the PO's columns (`po_title`, `po_statement`): a column alone put the
PO's mark « Vous » on René's words. The log says who wrote them: René's card applied as he wrote it is René's,
the card edited first is the PO's, the PO's own change is the PO's, an undo gives the words back to whoever
wrote them before, and no change leaves them the analysis's."""

from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy import Connection, create_engine, insert, text

from app.analysis.need_reader import _need_view
from app.changes.written_by import Written, entries_by_key, rene_words, standing_entries, written_by
from app.db.models import ChangeLog, ChangeProposal
from app.domain.vocabulary import WrittenBy

TABLES = (
    "CREATE TABLE change_proposal (id INTEGER PRIMARY KEY, payload JSON)",
    "CREATE TABLE change_log (id INTEGER PRIMARY KEY, proposal_id INTEGER, actor VARCHAR(8),"
    " operation VARCHAR(16), targets JSON, before JSON, after JSON, undoes_id INTEGER)",
)

GENERATED = "Export comptable"  # the analysis's own title
READ = "Exporter les écritures vers le logiciel comptable"  # the analysis's own statement for BES-4


class Log:
    """The log of one test, written as the service writes it: an entry per change, a card per proposal."""

    def __init__(self, db: Connection) -> None:
        self._db = db
        self._next = 0

    def entry(
        self,
        operation: str,
        targets: list[str],
        after: dict[str, Any],
        *,
        by: str = "po",
        card: dict[str, Any] | None = None,
        before: dict[str, Any] | None = None,
        undoes: int | None = None,
    ) -> int:
        """An entry applied: the PO's own (`by` po), or René's `card` (its payload) the PO decided."""
        self._next += 1
        entry = self._next
        if card is not None:
            self._db.execute(insert(ChangeProposal), {"id": entry, "payload": card})
        row = {
            "id": entry,
            "proposal_id": None if card is None else entry,
            "actor": by,
            "operation": operation,
            "targets": targets,
            "before": before or {},
            "after": after,
            "undoes_id": undoes,
        }
        self._db.execute(insert(ChangeLog), row)
        return entry

    def rename(self, key: str, own: str, *, by: str = "po", proposed: str | None = None) -> int:
        card = None if proposed is None else {"title": proposed}
        return self.entry("rename", [key], {key: {"generated": GENERATED, "own": own}}, by=by, card=card)

    def create(self, key: str, title: str, *, by: str, proposed: str | None = None) -> int:
        card = None if proposed is None else {"title": proposed, "own": None if title == proposed else title}
        return self.entry("create", [key, "REQ-2"], {key: {"title": title, "needs": [1]}}, by=by, card=card)

    def edit_need(self, key: str, shown: str, *, by: str = "po", proposed: str | None = None) -> int:
        card = None if proposed is None else {"need": 4, "statement": proposed, "kind": None}
        before = {"need": {"statement": READ, "kind": "feature"}}
        after = {"need": {"statement": shown, "kind": "feature"}}
        return self.entry("edit_need", [key, "REQ-1"], after, by=by, card=card, before=before)

    def undo(self, entry_id: int, key: str) -> int:
        after = {key: {"generated": GENERATED, "own": None}}
        return self.entry("rename", [key], after, undoes=entry_id)

    def by(self, key: str, own: str | None, generated: str = GENERATED) -> WrittenBy | None:
        written = entries_by_key(self._db.execute(standing_entries()))
        return written_by(written.get(key, []), generated, own)

    def rene(self, key: str, own: str | None, generated: str = GENERATED) -> str | None:
        """René's last words for the object while the PO's stand (the marked edit's base)."""
        written = entries_by_key(self._db.execute(standing_entries()))
        return rene_words(written.get(key, []), generated, own)


@pytest.fixture
def log() -> Iterator[Log]:
    engine = create_engine("sqlite://")
    with engine.begin() as c:
        for ddl in TABLES:
            c.execute(text(ddl))
        yield Log(c)


# ── Titles ──────────────────────────────────────────────────────────────────────────────────────────


def test_renes_rename_applied_unchanged_is_renes(log: Log) -> None:
    log.rename("REQ-1", "Exporter vers la comptabilité", by="rene", proposed="Exporter vers la comptabilité")
    assert log.by("REQ-1", own="Exporter vers la comptabilité") == "rene"


def test_renes_rename_edited_before_applying_is_the_pos(log: Log) -> None:
    log.rename("REQ-1", "Export vers Pennylane", by="rene", proposed="Exporter vers la comptabilité")
    assert log.by("REQ-1", own="Export vers Pennylane") == "po"


def test_the_pos_own_rename_is_the_pos(log: Log) -> None:
    log.rename("TH-3", "Exports", by="po")
    assert log.by("TH-3", own="Exports") == "po"


def test_undo_gives_the_words_back_to_whoever_wrote_them(log: Log) -> None:
    log.rename("REQ-1", "Exporter vers la comptabilité", by="rene", proposed="Exporter vers la comptabilité")
    mine = log.rename("REQ-1", "Export Pennylane", by="po")
    assert log.by("REQ-1", own="Export Pennylane") == "po"
    log.undo(mine, "REQ-1")
    assert log.by("REQ-1", own="Exporter vers la comptabilité") == "rene"


def test_every_rename_undone_is_the_analysis_again(log: Log) -> None:
    words = "Exporter vers la comptabilité"
    renes = log.rename("REQ-1", words, by="rene", proposed=words)
    log.undo(renes, "REQ-1")
    assert log.by("REQ-1", own=None) is None


def test_no_change_is_the_analysis(log: Log) -> None:
    log.rename("REQ-9", "Ailleurs", by="po")  # another request's change says nothing of this one
    assert log.by("REQ-1", own=None) is None


def test_a_request_rene_wrote_is_his_unless_the_po_edited_it(log: Log) -> None:
    log.create("REQ-5", "Relances automatiques", by="rene", proposed="Relances automatiques")
    log.create("REQ-6", "Relances par SMS", by="rene", proposed="Relances automatiques")
    log.create("REQ-7", "Mes relances", by="po")  # made on a page: the PO typed its title
    assert log.by("REQ-5", own=None, generated="Relances automatiques") == "rene"
    assert log.by("REQ-6", own="Relances par SMS", generated="Relances automatiques") == "po"
    assert log.by("REQ-7", own=None, generated="Mes relances") == "po"


def test_words_in_the_pos_column_the_log_does_not_explain_stay_the_pos(log: Log) -> None:
    """Set before the log kept them, or the log's words no longer shown: the column is the PO's."""
    assert log.by("REQ-1", own="Titre ancien") == "po"
    log.rename("REQ-2", "Autre chose", by="rene", proposed="Autre chose")
    assert log.by("REQ-2", own="Encore autre chose") == "po"


# ── A need's statement ──────────────────────────────────────────────────────────────────────────────


def test_renes_rewording_of_a_need_applied_unchanged_is_his(log: Log) -> None:
    words = "Exporter les écritures comptables vers Pennylane"
    log.edit_need("BES-4", words, by="rene", proposed=words)
    assert log.by("BES-4", own=words, generated=READ) == "rene"


def test_the_pos_own_rewording_is_the_pos_and_typing_renes_sentence_back_is_the_analysis(log: Log) -> None:
    log.edit_need("BES-4", "Export Pennylane", by="po")
    assert log.by("BES-4", own="Export Pennylane", generated=READ) == "po"
    log.edit_need("BES-4", READ, by="po")  # René's own sentence back: the PO's column cleared
    assert log.by("BES-4", own=None, generated=READ) is None


def test_a_kind_change_alone_says_nothing_of_the_sentence(log: Log) -> None:
    words = "Exporter vers Pennylane"
    log.edit_need("BES-4", words, by="rene", proposed=words)
    before = {"need": {"statement": words, "kind": "feature"}}
    log.entry("edit_need", ["BES-4"], {"need": {"statement": words, "kind": "bug"}}, before=before)
    assert log.by("BES-4", own=words, generated=READ) == "rene"


def test_a_split_and_an_added_need_name_their_writer(log: Log) -> None:
    parts = [{"statement": "Exporter vers Pennylane", "quotes": []}, {"statement": "Planifier", "quotes": []}]
    after = {"need": {"statement": "Exporter vers Pennylane"}, "new": {"id": 9, "statement": "Planifier"}}
    log.entry("split_need", ["BES-4", "BES-9"], after, by="rene", card={"need": 4, "parts": parts})
    added = {"need": {"id": 11, "feedback_id": 3, "statement": "Relancer par SMS", "kind": "feature"}}
    log.entry("add_need", ["BES-11", "FB-3"], added, by="po")
    assert log.by("BES-4", own="Exporter vers Pennylane", generated=READ) == "rene"
    assert log.by("BES-9", own=None, generated="Planifier") == "rene"  # the new need: its own column
    assert log.by("BES-11", own=None, generated="Relancer par SMS") == "po"
    assert log.by("BES-12", own=None, generated="Lu par René") is None


# ── René's last words, while the PO's stand (the marked edit's base, ADR-127 rule 5) ──────────────────────


def test_the_pos_rewording_of_the_analysis_sentence_is_marked_against_the_analysis(log: Log) -> None:
    log.edit_need("BES-4", "Exporter les écritures vers Pennylane", by="po")
    assert log.rene("BES-4", own="Exporter les écritures vers Pennylane", generated=READ) == READ


def test_the_pos_rewording_of_renes_applied_card_is_marked_against_the_card(log: Log) -> None:
    renes = "Exporter les écritures comptables vers Pennylane"
    log.edit_need("BES-4", renes, by="rene", proposed=renes)
    log.edit_need("BES-4", "Exporter les écritures vers Pennylane et Sage", by="po")
    assert log.rene("BES-4", own="Exporter les écritures vers Pennylane et Sage", generated=READ) == renes


def test_renes_card_the_po_edited_first_is_marked_against_what_he_proposed(log: Log) -> None:
    log.edit_need("BES-4", "Export Sage", by="rene", proposed="Exporter vers Pennylane")
    assert log.rene("BES-4", own="Export Sage", generated=READ) == "Exporter vers Pennylane"
    log.rename("REQ-6", "Relances par SMS", by="rene", proposed="Relances automatiques")
    assert log.rene("REQ-6", own="Relances par SMS") == "Relances automatiques"  # any word field, a title too


def test_words_that_are_not_the_pos_have_no_base_to_mark_against(log: Log) -> None:
    renes = "Exporter vers Pennylane"
    log.edit_need("BES-4", renes, by="rene", proposed=renes)
    assert log.rene("BES-4", own=renes, generated=READ) is None  # René's own: the shown text is the base
    assert log.rene("BES-5", own=None, generated=READ) is None  # the analysis's: the same


def test_a_need_the_po_made_is_theirs_word_for_word(log: Log) -> None:
    added = {"need": {"id": 11, "feedback_id": 3, "statement": "Relancer par SMS", "kind": "feature"}}
    log.entry("add_need", ["BES-11", "FB-3"], added, by="po")
    assert log.rene("BES-11", own=None, generated="Relancer par SMS") is None
    log.edit_need("BES-11", "Relancer par SMS et par e-mail", by="po")
    assert log.rene("BES-11", own="Relancer par SMS et par e-mail", generated="Relancer par SMS") is None


def test_an_undone_edit_of_renes_gives_the_base_back_to_the_one_before(log: Log) -> None:
    first = "Exporter vers Pennylane"
    log.edit_need("BES-4", first, by="rene", proposed=first)
    second = log.edit_need("BES-4", "Exporter vers Sage", by="rene", proposed="Exporter vers Sage")
    log.entry("edit_need", ["BES-4"], {"need": {"statement": first, "kind": "feature"}}, undoes=second)
    log.edit_need("BES-4", "Exporter vers Pennylane, chaque nuit", by="po")
    assert log.rene("BES-4", own="Exporter vers Pennylane, chaque nuit", generated=READ) == first


def test_words_in_the_pos_column_the_log_does_not_explain_are_marked_against_the_analysis(log: Log) -> None:
    assert log.rene("BES-4", own="Une phrase ancienne", generated=READ) == READ


def test_the_screens_need_view_shows_the_pos_sentence_and_its_writer_the_assistants_keeps_renes() -> None:
    row = SimpleNamespace(
        id=4, feedback_id=3, position=0, kind="feature", statement=READ, po_statement="Le mien", quotes=[],
        module=None, request_id=None, resolution=None, grounding=None, suspicious_instruction=False,
    )  # fmt: skip
    written = {"BES-4": [Written("BES-4", "po", "Le mien", None)]}
    screens = _need_view(row, written)
    assert (screens.statement, screens.statement_by, screens.statement_rene) == ("Le mien", "po", READ)
    assistant = _need_view(row)  # the assistant's tools read René's sentence, no writer
    assert (assistant.statement, assistant.statement_by, assistant.statement_rene) == (READ, None, None)
