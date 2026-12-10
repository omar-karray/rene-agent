"""René's adapter: the bench core's port (`app/bench/target.py`) on René's chat.

All the bench knows of René lives here: how a turn is asked and read back (`turns.py`), what code checks
in an answer (`checks.py`, with the golden rules, `golden.py`), what a turn did on its way (`trace.py`), the
figures over many answers (`summary.py`), a real thread taken as a set (`recording.py`), the lead's sets and
their resolution on today's state (`sources.py`, `resolve.py`, `editing.py`, `set_routes.py`) and what the
generator writes about (`subjects.py`). `target.py` assembles them into `ReneTarget`; `wiring.py` builds it
from the app's dependencies.

Kept import-light on purpose: `app.questiongen.store` reads `subjects.py`, so this package's `__init__` must
not import the adapter's modules (that would be a cycle through the set format).
"""
