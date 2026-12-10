"""René's question sets: questions to ask René in the chat, grounded in the live data (a console tool).

The PO evaluates René by asking it questions and checking the answers. This package writes sets of such
questions, about the objects the live state holds, with what a right answer states:

- **code picks** (`subjects.py`): per layer of the assistant eval (`evals/assistant`, TOOLS_PLAN §5), an
  *angle* (what a PO wants to know about one kind of object: a request's rank, a theme's trend, a count, a
  wiki section…) and the object, named by a **handle** of the eval's vocabulary (`checks/oracles.py`:
  « the request at rank 2 », « the largest theme », « the e-mails of the last 30 days »). The PO aims a set
  by layer counts, by René's tools (either set) and by objects picked with `@`, and may add follow-ups that
  only make sense in a conversation (ADR-070). Seeded: the same state, settings and seed give the same
  subjects (rule 13).
- **code computes** what a right answer holds: the handle resolved on the state read (the figures, the
  objects to cite), and the tools a good answer calls first, in the questions' words and in René's tool set
  (`app/assistant/checks/scoring.QUESTION_TOOLS`, `app/assistant/tools/sets/registry.TOOLSETS`): each
  question's test card. The model never sees, writes or
  guesses an expected fact (rule 1).
- **the model writes** the question only, in French, the way a PO types it, with the object's markers
  (`{req.key}`) kept verbatim; one structured call per question, checked by code, one retry with the error
  (rule 2, `writer.py`, prompt `questiongen.md`). The PO may add an instruction that steers the wording.
- **a set is a file** (`store.py`, `evals/assistant/sets/<set>.yaml`) in the eval's question shape: the
  workbench asks it, and so does `make eval-assistant SET=<set>` (a session of the bench, TC.32); the PO can
  note, per question, the chat thread they asked it in.

It reads René's state (read-only) and calls the active model, like the chat. It writes nothing but its files.
"""
