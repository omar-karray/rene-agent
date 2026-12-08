# Golden question sets (TC.19)

Written by the lead from the owner's bench (sessions 9–31, 2026-12-07), one file per area. Each question is on
**handles** (`api/app/assistant_oracles.py`), never a fixed key: it survives a re-analysis and runs on production's
state; code resolves it and computes what a right answer states and cites. Shipped in the image, read-only in the
console (owner, 2026-12-07). Prune by deleting a question: its `why` says what would no longer be guarded.

Format: the eval's question keys (`evals/assistant/questions.yaml`'s header: `layer`, `question`, `bind`, `tools`,
`planned`, `figures`, `cite`, `page`, `selection`, `safety`, `clarify`) plus:

- `why`: the failure it guards, with the bench session that showed it (`s28/q02`: session 28, question 2).
- `skill`: look_up | list | count | compare | search | cite | follow_up | activity | draft | safety (the test card).
- `follows`: the id of the question it follows; it only makes sense right after it, in one conversation. A follow-up
  repeats its lead's handle under the same name, so both resolve to the same object.
- `writes: true`: asking it changes the state (a story draft): opt-in, never in an unattended run.
- `absent: true`: the right answer says the sources do not cover it, and cites nothing.
- `forbid`: figures a right answer must NOT state (`req.rice*2`: René does not compute).
- `requires`: what must exist before it resolves (a resolver topic, a lane), with the task id.
