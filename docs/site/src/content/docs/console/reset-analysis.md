---
title: Resetting the analysis
description: What the "Reset analysis" action of the console clears, what it keeps, and what to run afterwards.
sidebar:
  order: 70
---

The "Reset analysis" action puts the pipeline back before Analysis. It erases what René derived from the feedback (readings, requests, themes, scores, stories and bug sheets, and his own work items in Plane) so that Analysis and Prioritize can rebuild it. The feedback itself is the fixed input and is never touched. This page is for the person driving the console who wants to re-run the pipeline, for instance after changing a model or a prompt.

A **reset** is one run of the graph named `reset`, recorded in the run history like any other run. A **scope** is the depth of the reset: "From grouping" or "From reading". The **PO's decisions** are the themes, requests and needs that the PO shaped by hand in the app (renamed, merged, moved, placed, worded, set aside with « Sans suite » or « Plus tard », or taken out of the analysis with « Hors analyse »).

## Starting a reset from the Analysis page

The "Reset analysis" action is on the Analysis page (`/console/pipeline/analysis`), in the Runner block, next to the "Analysis" action. Its button reads "Run". The button opens a confirmation dialog; nothing is erased until the destructive button of the dialog is pressed.

| Control | What it does |
|---|---|
| "Run" button of the "Reset analysis" cell | Opens the dialog "Reset René's analysis?". It waits (disabled) while any other run goes on, because the pipeline runs one action at a time. |
| Scope "From grouping" | Keeps René's readings of each feedback and their vectors: the next Analysis groups them again without reading. |
| Scope "From reading" | Clears the readings too: the next Analysis reads every feedback again, one model call each. |
| Checkbox "Also forget the PO's decisions" | Off by default. When ticked, the PO's decisions are cleared like everything else. |
| Lists "Clears" and "Keeps" | The preview: each line is a kind of data with the number of rows counted when the dialog opens. A "?" means the count is unknown. |
| Button "Cancel" | Closes the dialog and changes nothing. |
| Button "Reset from grouping" or "Reset from reading" | Starts the reset with the chosen scope and checkbox. It stays disabled until the preview has loaded. |

Writes: deletes René's own work items in Plane, then clears the derived tables of the database in one transaction, and records a `reset` run and an `analysis.reset` event.

The dialog text states the rule for Plane: only René's work items go (those with `external_source = po-copilot`), never the backlog, the intake or the comments. The dialog also names the make twin: `make reanalyze`.

### The dialog's preview and its messages

| State | What the dialog shows |
|---|---|
| Loading | "Counting…" |
| Preview read | Two lists, "Clears" and "Keeps", then one sentence on what the next Analysis costs. |
| Preview failed | "The preview could not be read: ..." with the reason. |
| Plane unreadable | "Plane cannot be read (...). The reset would stop there, before the database is touched." The "plane work items" line shows "?". |

The cost sentence depends on the scope. From grouping: "The next Analysis groups the kept readings again: no reading call, only naming and writing." From reading: "The next Analysis reads N feedback again: one model call each, then groups them." When the decisions are kept, the sentence adds: "What the PO shaped stays as she left it; new needs may join her requests."

The endpoint of the preview is `GET /console/reset?scope=grouping|reading&forget_po=false`. It reads Plane and the database and changes nothing.

## What a reset clears

Every reset clears the same derived data. The names below are the line names of the "Clears" list.

| Line in "Clears" | What it is | Scope |
|---|---|---|
| "plane work items" | René's own work items in Plane (the stories the PO approved and pushed). Deleted first. | both |
| "scores" | René's scores and the PO's overrides of them. | both |
| "stories" | The story drafts, the approved stories and the bug sheets (a bug sheet is a story of kind bug); the paused thread of each one goes with it. | both |
| "evidence" | The feedback ids kept as evidence of requests and themes. | both |
| "need links" | The link from each need to its request is set back to empty, so every need is open again. The needs stay. | both |
| "requests" | The requests. | both |
| "theme links" | The links between feedback and themes. | both |
| "themes" | The themes. | both |
| "needs" | The needs read out of each feedback, with their vectors and their grounding. | "From reading" only |
| "readings" | The columns the reading wrote on each feedback (kind, sentiment, urgency, key quote, language, the suspicious-instruction flag, feature requests, processed time). | "From reading" only |
| "embeddings" | The vector of each feedback and the name of the embedding model. | "From reading" only |

With "From grouping", the lines "needs", "readings" and "embeddings" appear under "Keeps" instead, and each need keeps its grounding (the verdict against Cadenza's documentation).

## What a reset keeps

Every reset keeps the same base data. The names below are the line names of the "Keeps" list.

| Line in "Keeps" | What it is |
|---|---|
| "feedback" | Every feedback row: the fixed input. |
| "accounts" | The customer accounts. |
| "runs" | The run history. |
| "model calls" | The call log of every run. |
| "chat threads" | The conversations with René. |

By default a reset also keeps the PO's decisions, which appear as six more lines under "Keeps":

| Line in "Keeps" | What it holds |
|---|---|
| "PO-kept themes" | Themes the PO shaped. A kept theme keeps its requests. |
| "PO-kept requests" | Requests the PO renamed, merged into, moved or placed needs into. A kept request keeps its needs and its theme link; a kept request in a theme that is not kept stays, without a theme. |
| "not-a-request needs" | Needs the PO set aside with « Sans suite » (no follow-up). The dialog still names this line "not-a-request needs". They stay set aside. |
| "later needs" | Needs the PO set aside with « Plus tard » (later). They stay set aside. |
| "frozen readings" | Feedback whose reading is the PO's. Every operation of the PO on a need (wording it, splitting, merging, adding, deleting, placing it) freezes the reading of its feedback, so a reset from reading never empties a kept request or loses a need the PO wrote. A feedback holding a kept need is frozen too. |
| "out-of-analysis feedback" | Feedback the PO took out of the analysis with « Hors analyse ». The row is never deleted by a reset; only the reset that forgets the PO's decisions brings it back. |

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: What a reset clears and keeps
  accDescr: A reset deletes René's work items in Plane first, then clears scores, stories, evidence, requests and themes in the database. From reading it also clears readings and vectors. The feedback, accounts, runs, model calls and chat threads are kept, and so are the PO's decisions unless the option is ticked.
  reset[Reset analysis]
  plane[René's work items in Plane<br/>deleted first]
  derived[Scores, stories, evidence,<br/>requests, themes<br/>cleared]
  readings[Needs, readings, vectors<br/>cleared from reading only]
  base[Feedback, accounts, runs,<br/>model calls, chat threads<br/>kept]
  decisions[The PO's decisions<br/>kept unless the box is ticked]
  reset --> plane --> derived
  reset --> readings
  reset --> base
  reset --> decisions
  class reset po
  class plane ext
  class derived,readings step
  class base src
  class decisions po
```

<figcaption>Plane goes first: if it cannot be reached, the reset stops before the database is touched.</figcaption>
</figure>

## The "Also forget the PO's decisions" option

The checkbox "Also forget the PO's decisions" is off by default. Its description in the dialog reads: "Off: the themes and requests she renamed, merged, moved or placed needs into stay as she left them, and the needs she marked « Pas une demande » stay aside. On: they are cleared too, like everything else." The dialog's words predate the finer marks: "kept" covers all six decisions listed under "Keeps" (the needs set aside with « Sans suite » or « Plus tard », and the feedback taken out of the analysis with « Hors analyse », stay aside too).

When the box is ticked:

- the six lines "PO-kept themes", "PO-kept requests", "not-a-request needs", "later needs", "frozen readings" and "out-of-analysis feedback" move from "Keeps" to "Clears";
- the six marks are cleared first, then the same statements clear every row, so nothing the PO shaped survives;
- with "From reading", every feedback is read again, so the sentence of the dialog counts all feedback instead of all but the frozen ones.

Writes: with the box ticked, also clears the PO's marks on themes, requests, needs and readings.

## How a reset runs

A reset runs in the background and answers at once with its run id. It has two nodes, `plane` then `database`, followed in the live view of the Analysis page and in the Runs page.

| Rule | Behaviour |
|---|---|
| One run at a time | A reset is refused while any other run goes on (seed, ingest, analysis, prioritize, a story batch, another reset): the button shows "Reset analysis refused. HTTP 409: ..." with the name of the running graph. Analysis and Prioritize are refused while a reset runs. |
| Plane first | If Plane cannot be read or a delete fails, the run fails there and the database is not touched. |
| One transaction | The database part is a single transaction. |
| Record | The run is stored as graph `reset` with the counts of what it cleared; the feed in Activity gets one `analysis.reset` event with the scope and the counts. |

When the run ends, the Runner block shows "Reset from grouping" or "Reset from reading", then ", the PO's decisions kept," or ", the PO's decisions forgotten,", the duration and "Next: Analysis, then Prioritize.", followed by one count per cleared line (for example "plane work items −2"). In the run history, the line "what it did" reads "from grouping, N themes, N requests, N Plane items cleared" (plus "N readings" from reading).

Endpoints: `GET /console/reset` (preview), `POST /console/reset` with `{scope, forget_po}` (202 and the run id), `GET /console/reset/run` (the last reset of this API process and whether it runs), `GET /runs/{id}/trace` (the live trace).

## Afterwards: Analysis, then Prioritize

A reset leaves the pipeline before Analysis. The order to rebuild is:

1. Run "Analysis" on the Analysis page. It reads the feedback not yet read, groups the needs into requests and the requests into themes. See [Analysis](/console/analysis/).
2. Run "Prioritize" on the Prioritize page. It judges Impact, scores RICE in code, proposes MoSCoW and writes the rank. See [Prioritize](/console/prioritize/). An analysis that creates or changes requests also starts a prioritize run by itself.

Stories are not rebuilt by a reset: they are drafted again from the app once the plan exists.

## Make equivalent

`make reanalyze [SCOPE=grouping|reading] [FORCE=1]` runs the same code from the host. It prints the same preview, asks to type "reanalyze" to confirm (`FORCE=1` skips the question), then clears. It is refused while a run is in progress. The option to forget the PO's decisions has no make variable; the module accepts `--forget-po` when called directly with `python -m app.console.reset`.

Source: `web/app/console/runs/reset-dialog.tsx`, `web/app/console/runs/runner.tsx`, `api/app/console/reset.py`, `api/app/domain/reset.py`, `api/app/changes/keep.py`
