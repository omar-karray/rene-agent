---
title: Formalize the stories
description: "Block 3 (under construction): drafting, PO approval, sending to Plane; INVEST critique and estimation to come."
---

:::note[Under construction]
The **draft**, the **PO's approval** and **sending to Plane** are built and checked on the running stack: a draft
in 12 s, approval, exactly one work item created in Plane, a second approval refused. The INVEST critique and estimation are still planned, as is the review screen (the API for
now). The spike on the local model measured the full chain: draft, critique and estimation in
17 s ([details](/foundations/spikes/)).
:::

## The draft (built)

From a need and the feedback that justifies it, the model writes **one** user story in Cadenza's backlog format:
title, « En tant que… je veux… afin que… » (As a… I want… so that…), 2 to 6 Gherkin acceptance criteria
(« Étant donné / Quand / Alors »: Given / When / Then), out of scope, dependencies, open questions.

- **What the model reads**: the need and at most 8 of its feedback items, the most representative ones, with their
  channel and the customer's segment. Never the author's name, never a feedback item flagged as an instruction
  addressed to an AI.
- **What code provides**: the product modules, the six personas and an already-shipped story as a format example,
  taken from Cadenza's canon.
- **What code checks**: the persona is one of the six, every cited feedback item was actually shown, no two criteria
  say the same thing. A rejected answer is sent back to the model once with the reason.
- **What code sets**: the persona and the list of feedback items the story rests on (the evidence), from the numbers
  the model cited. The model counts nothing: the figures are displayed next to the story.

**Measurement** (local model, one story per theme until feature requests exist): 11 stories valid on the first try
out of 11, 8 to 11 s each; the persona chosen is the one the dataset expects for all 11 themes. Worth noting: for
data residency, customers ask for a contractual commitment, and the story faithfully reflects that. Whether to make
it a story, a legal task or a hosting option remains the PO's decision.

## Approval and sending to Plane (built)

```
request ──▶ draft ──▶ ⏸ the PO reviews ──┬── approves (as is or edited) ──▶ work item in Plane ──▶ .md export
               ▲                          ├── rejects: nothing leaves PO Copilot
               └──────────────────────────┘ regenerates: a new draft, a new pause
```

- **No story for a bug**: a request made mostly of bugs is refused before any model call; a bug goes to severity
  triage ([bug triage](/product/understand/#bug-triage-built)).
- **Pause for the PO**: the graph stops (LangGraph's `interrupt()`) and its state is saved in Postgres. The pause
  survives an API restart. No write to Plane without the PO's decision.
- **The PO edits the words, not the evidence**: they can rewrite the title, the sentence, the criteria; the list of
  feedback items behind the story stays the one code set. A persona outside the six is refused, and the story keeps
  waiting.
- **One story, one work item**: the work item carries an external identifier (`po-copilot`, `story-<id>`). The agent
  looks it up before creating, and Plane refuses a second work item with the same identifier: a resume after a crash
  never creates a duplicate. A story is decided only once.
- **Export**: the story in Markdown, with its evidence and its Plane reference (`CAD-…`), is copied to storage
  (`exports/stories/`).
- **Traceability**: each pass (the draft, each decision) is a run in the developer console, with its steps and model
  calls.

The API: `POST /stories/draft` (drafts and stops), `GET /stories/{id}`, `POST /stories/{id}/resume` with `approve`,
`reject` or `regenerate`.

## Still planned

- **INVEST critique**: a second call grades the story (Independent, Negotiable, Valuable, Estimable, Small, Testable)
  and proposes concrete fixes, at most two revisions, before the pause.
- **Relative estimation**: in Fibonacci points, by comparison with the closest already-estimated stories in the
  backlog. Above 13 points, the agent proposes a split.
- **The review screen**, with « Valider et envoyer dans Plane » (*Approve and send to Plane*), « Régénérer »
  (*Regenerate*) and « Rejeter » (*Reject*).
