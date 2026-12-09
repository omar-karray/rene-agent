"""The PO's overrides of the ranking, through one ledger (V3; owner decision 7 of §2, review D9).

    model.py    the override state: what a PO `score` row and a `reprioritize` change-log entry hold
    store.py    what the plan reads: the current overrides, René's waiting proposals (Protocol, faked)
    service.py  apply, undo, history and René's proposals, over the change log's service

One write path: the override is the change log's `reprioritize` operation (`app/changes/ops/reprioritize.py`).
The screen's « Appliquer » (`POST /changes`), René's accepted proposal (`Changes.decide`) and « Annuler »
write the same PO row and the same `change_log` entry (its inverse the previous state). The operation marks
the request kept (ADR-065), so a default « Reset analysis » keeps the request and its override; the reset that
forgets the PO's decisions clears both.
"""
