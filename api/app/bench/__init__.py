"""The bench (TC.15, ADR-120): a question set asked to one model per session, each answer scored by code and
graded 1 to 5 by the PO.

- **A session** (`bench_session`) is one model (provider, model, mode) asked a question set
  (`evals/assistant/sets/<set>.yaml`), with a generated name the PO may change and a description. The set
  stays a file; the session keeps what the PO wrote about its questions (`bench_question`: the text as
  edited, the answer they expect, their observation) and every answer (`bench_answer`).
- **An answer** is one row per question and attempt: a relaunch is a new row, so a question's history stays.
  The row keeps its own copy of the question sent and of the answer, the keys it cited, the tools it called,
  its time and tokens, the PO's grade and comment, and points at its run (SET NULL) and its thread (as text).
- **The sets** (`sets/`): the set format, its files, the import and the generator's frame; what generated
  questions are about is the target's (`subjects()`).
- **The core and its targets** (`target.py`): the core (sets, sessions, runner, store, score, selection,
  results, versus, report, routes) never reaches the system under test, directly or through another module
  (`tests/bench/test_boundary.py` walks the graph); René's side lives in `targets/rene/`, plugged in once
  (`targets/plug.py`). His turns run for real, in this API process: a closed tab never stops a launch.
- **One turn per provider at a time** (`runner.py`): the self-hosted server holds one model, so two local
  sessions answer one after the other; a local session and a cloud one answer side by side.
- **The report** (`report.py`): Markdown for a person, JSON complete, with the questions, the code's expected
  facts, the PO's notes, every attempt and the run's model calls while they exist.

These are the PO's evaluation records: « Reset analysis » never touches them; `make demo-bake` keeps them.
`make eval-assistant` launches here too (TC.32, `cli.py`): code scores every session, a person grades.
"""
