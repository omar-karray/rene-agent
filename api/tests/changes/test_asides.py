"""Who set a need aside, and why (the two-step analysis, ADR-127, board 6): the change log read back
(`changes/asides.py`), pure on the statement's rows; the SQL statement itself on the live stack."""

from app.changes.asides import SetAside, asides_of
from app.changes.ops.release import ReleaseArgs
from tests.changes.support.apply import apply
from tests.changes.test_ops_service import store


def test_the_newest_release_names_who_set_the_need_aside_and_rene_s_why() -> None:
    rows = [
        (["BES-5"], "po", {"need": {"request": None, "choice": "later"}}),
        (["BES-7"], "rene", {"need": {"request": None, "choice": "later", "why": "no_request"}}),
        (["BES-5", "REQ-34"], "rene", {"need": {"request": None, "choice": "later", "why": "flagged"}}),
    ]
    assert asides_of(rows) == {
        5: SetAside(by="rene", why="flagged"),  # the newest entry wins
        7: SetAside(by="rene", why="no_request"),
    }


def test_an_entry_without_a_known_why_or_a_need_reads_as_who_alone() -> None:
    rows = [
        (["BES-5"], "po", {"need": {"choice": "later", "why": "invented"}}),
        (["REQ-34"], "po", {}),
        ([], "po", {}),
    ]
    assert asides_of(rows) == {5: SetAside(by="po", why=None)}


def test_release_keeps_rene_s_why_in_its_entry_only_when_given() -> None:
    memory = store()
    applied = apply(memory, ReleaseArgs(need=5, choice="later", why="no_request"))
    (entry,) = [e for e in memory.tables.entries.values() if e.id == applied.id]
    assert entry.after["need"] == {"request": None, "choice": "later", "why": "no_request"}
    memory = store()
    applied = apply(memory, ReleaseArgs(need=5, choice="excluded"))
    (entry,) = [e for e in memory.tables.entries.values() if e.id == applied.id]
    assert entry.after["need"] == {"request": None, "choice": "excluded"}
