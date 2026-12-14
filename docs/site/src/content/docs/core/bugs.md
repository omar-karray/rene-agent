---
title: "Bug sheets"
description: "The bug_sheet graph: how René drafts a bug sheet from a bug request, how the PO reviews it, how it reaches the Plane backlog, and how a sent bug's life is read back."
sidebar:
  order: 85
---

A feedback that reports a defect, not a wish, becomes a **bug request**. A bug request gets a **bug sheet**, not a story: a short, checked write-up of the impact, the steps to reproduce and the expected and actual behaviour. The sheet is drafted by René, reviewed by the PO and sent to the Plane backlog only on the PO's click. It follows the story graph's pattern.

## The graph

The `bug_sheet` graph is in `api/app/bugs/graph.py`.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: The bug_sheet graph
  accDescr: The graph loads the bug, drafts a sheet with one model call, then pauses at review, where only the PO decides. Approving goes to send_to_plane. Regenerating goes back to draft. Editing goes through apply_edit and back to review. Setting aside and taking back also return to review. The send to Plane is reachable only from approve.
  load[load_bug]
  draft[draft]
  review[review<br/>interrupt]
  apply[apply_edit]
  approve[approve]
  send[send_to_plane]
  plane[Plane backlog]
  load --> draft --> review
  review -->|approve| approve --> send --> plane
  review -->|regenerate| draft
  review -->|edit| apply --> review
  review -.->|set_aside, take_back| review
  class load,draft,apply,approve,send step
  class review po
  class plane ext
```

<figcaption>The sheet waits at review; the send is reached from approve only, so the PO's click is the only way to Plane.</figcaption>
</figure>

- `load_bug` builds the draft's input from the bug request and its needs. A feature is refused, and so is a bug with no need to show.
- `draft` makes one structured model call (`api/app/prompts/draft_bug_sheet.md`). Code checks the answer and allows one retry: each step's quote must be a continuous span of the cited need's customer words, the module must be one of the canon's, no customer name may appear and no figure may be invented. The cloud path masks names. The model is the console's `stories` choice.
- `review` is an `interrupt()` and nothing else.
- `apply_edit` saves the PO's own words while the sheet waits or is set aside; every quote stays the customer's, and the facts stay code's.
- `approve` then `send_to_plane` builds the payload by code and creates the work item. A failed send records an error and leaves the thread pending at that node, to be retried.
- `set_aside` keeps the sheet, editable; `take_back` puts it back to draft.

Code, not the model, writes the **severity**, the **accounts** and the **evidence** (`api/app/bugs/facts.py`).

## The store

A bug sheet is a row of the `story` table with kind `bug`, with the same statuses (draft, approved, pushed, set aside) and the same soft delete as a story. There is one live sheet per bug.

## Routes

| Route | What it does |
|---|---|
| `POST /bugs/sheets` | Starts the graph for a bug request |
| `GET /bugs/sheets?request_id=` | The sheets of a bug request |
| `GET /bugs/sheets/{id}` | One sheet |
| `POST /bugs/sheets/{id}/resume` | The PO's decision: `approve`, `set_aside`, `take_back`, `regenerate` or `edit` |
| `POST /bugs/sheets/{id}/send` | Retries a failed send |
| `DELETE /bugs/sheets/{id}` | Soft delete |
| `POST /bugs/sheets/{id}/restore` | Restores a deleted sheet |

## What reaches Plane

The payload is a work item in the backlog (`create_work_item`), never the intake, where customer feedback arrives. It has no state, the labels « Bug », `rené` and the module, and a priority from the severity that counts at the moment of the click: S1 is urgent, S2 high, S3 medium. The PO's own severity, when they set one, wins over code's. The reference is René's `external_source` and `external_id = bug-<id>`, so the send is idempotent. No customer quote leaves René: the quotes stay on the PO's sheet, and the work item carries feedback keys.

## A sent bug's life

Once sent, a bug has a life, derived at each look from the backlog mirror (see [Connectors](/core/connectors/)) and never stored (`api/app/bugs/life.py`): `sent` while its work item is open; `fixed` once the item is in Plane's completed group; `reopened` when a counted report arrives after the fix. A fixed bug leaves the plan's bug reserve; a reopened one returns. Plane is read only when a sheet was sent, and when Plane is unreachable nothing leaves the reserve: a bug is never dropped on a guess.

The PO's operations on a bug (`bug_status`, `bug_severity`, `reclassify`) are change operations: see [Changes and undo](/core/changes/).

## The S1 alarm

When an analysis makes a bug S1 that was not (a new bug request counts), René says so in the chat of the person who ran it, naming the report that tipped it (`api/app/bugs/alarm.py`). Code compares the severities; a severity the PO set themselves raises nothing.

## Activity

A bug sheet writes the same `story.*` events as a story, with `data.kind = bug`. The graph is quiet: it writes no run events.

## Related

- [The story graph](/core/stories/): the pattern it follows.
- [Prioritization](/core/prioritization/): the bug reserve and severity triage.
- [Connectors](/core/connectors/): the Plane client and the backlog mirror.
- [Bug sheets](/app/bugs/): the PO's view.
