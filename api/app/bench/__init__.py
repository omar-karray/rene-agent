"""The question workbench (TC.15, ADR-067): René's own bench, where the PO asks a question set to René on one
or two models side by side and judges each answer.

- **A session** (`bench_session`) is one pass over a question set (`evals/assistant/sets/<set>.yaml`). The set
  stays a file; the session keeps what the PO wrote about its questions (`bench_question`: the text as edited,
  the answer they expect, their observation) and every answer René gave (`bench_answer`).
- **An answer** is one row per question, chat (René A or René B) and attempt: a relaunch is a new row, so the
  history of a question on a model stays. The row keeps its own copy of the question sent and of the answer,
  the typed keys it cited, the tools it called, its time and tokens, and points at its run (SET NULL) and its
  thread (as text): a deleted thread erases its model calls' texts, never the PO's record.
- **René answers for real** (`runner.py`, `turns.py`): each (question, chat, attempt) is a turn of a fresh
  `console` thread, started by the same function as the chat's own `POST …/messages`, so no history leaks
  between questions and the answer is the one a PO would get. The turns run in this API process: a closed tab
  never loses a « launch all ».
- **One turn per provider at a time** from the bench: the Mac mini holds one model, so two local chats answer
  one after the other; a local chat and a Mistral chat answer side by side.
- **The report** (`report.py`): Markdown for a person, JSON complete, with the questions, the code's expected
  facts, the PO's notes, every attempt and the run's model calls while they exist.

These are the PO's evaluation records: « Reset analysis » never touches them; `make demo-bake` keeps them.
`make eval-assistant` launches here too (TC.32, `cli.py`): code scores every session, a person judges.
"""
