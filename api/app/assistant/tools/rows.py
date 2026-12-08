"""Builds the parts of a tool row that name objects and counts: typed keys, never bare ids (ADR-060), and
totals said with the part shown.
"""

from collections.abc import Iterable
from datetime import datetime
from typing import Any

from app.assistant.refs import ObjectRef, RefType


def amount(n: int, singular: str, plural: str) -> str:
    """« 1 citation montrée », « 3 citations montrées »: a number and its words, agreed by code (French:
    « 0 retour » is singular too)."""
    return f"{n} {singular if abs(n) < 2 else plural}"


def shown_of(total: int, shown: int, what: tuple[str, str], shown_words: tuple[str, str]) -> str:
    """A total and the part of it a view shows, in one phrase (ADR-076): « 52 besoins, 12 montrés ». A view
    that shows them all says the total alone. Models read a sample's length as the total (« 3 » for a request
    of 48 feedback), so the object says both where the figure is."""
    head = amount(total, *what)
    return head if shown >= total else f"{head}, {amount(shown, *shown_words)}"


def keyed(kind: RefType, ident: int, label: str | None) -> dict[str, Any]:
    """Who a row is, as the model reads it (ADR-060): its key (« REQ-34 »), its type, its label (a title, a
    name; customer words go through `model_text` first). Never a bare id: the model then cites, fetches and
    links the key, so feedback 34 cannot be taken for request 34."""
    return {"ref": str(ObjectRef(kind, ident)), "type": kind, "label": label}


def keys_of(kind: RefType, ids: Iterable[int]) -> list[str]:
    """A list of objects of one type as keys, for a `…_refs` field: `[212, 9]` → `["FB-212", "FB-9"]`."""
    return [str(ObjectRef(kind, i)) for i in ids]


def int_ids(ids: Iterable[str | int]) -> list[int]:
    """Scoring keeps feedback ids as strings (`"212"`): the chat cites them as numbers."""
    return [int(i) for i in ids]


def day(at: datetime | None) -> str | None:
    """A timestamp as its ISO date (« 2026-12-04 »), the precision a row shows."""
    return None if at is None else at.date().isoformat()
