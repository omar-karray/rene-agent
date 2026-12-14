"""Where a guided session stands, read from its checkpoint (pure: a `StateSnapshot` in, a word out).

A session's graph waits for the PO at an `interrupt()` whose payload's `kind` says which: a card on screen
(`proposal`, a cleanup's card; the two-step analysis's `needs` and `routes`, ADR-127) or `paused`
(« Arrêter », the model server gone, a breath). Code tells the rest
from the snapshot itself (ADR-113 (1)): no values yet is `idle`; nothing left to run is `done`; a node still
to run with no `interrupt()` waiting is a step that runs now, or one that died (`crashed`: the step stopped
past its last checkpoint; « Reprendre » runs it on from there, `ainvoke(None)`). A crash is never read as
« done ».
"""

from typing import Any, Literal

from langgraph.types import StateSnapshot

Status = Literal["idle", "waiting", "paused", "running", "crashed", "done"]
WAITS = ("waiting", "paused")  # a session on a card, or stopped: « Reprendre » or a decision moves it


def waiting_for(snapshot: StateSnapshot) -> dict[str, Any] | None:
    """What the paused graph waits for: the interrupt's payload (`kind`: a card's, or `paused`); None when it
    does not wait."""
    return dict(snapshot.interrupts[0].value) if snapshot.interrupts else None


def status_of(snapshot: StateSnapshot, running: bool = False) -> Status:
    """Where the session stands: waiting on the PO, or ended, or stopped with a node still to run (a step that
    runs now, or one that died)."""
    if not snapshot.values:
        return "idle"
    if (waiting := waiting_for(snapshot)) is not None:
        return "paused" if waiting["kind"] == "paused" else "waiting"
    if snapshot.next:
        return "running" if running else "crashed"
    return "done"
