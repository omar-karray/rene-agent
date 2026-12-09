---
title: "Resetting the analysis"
description: "What a reset of the analysis clears and keeps, and what to run afterwards."
sidebar:
  order: 70
---

<!-- to write: opening paragraph: what this page answers and who it is for (console user) -->

## What a reset clears

<!-- to write: list -->

## What it keeps

<!-- to write: the PO's decisions -->

## Also forget the PO's decisions

<!-- to write: the option -->

## Afterwards: analysis, then prioritize

<!-- to write: order -->

## Related

<!-- to write: links to the neighbouring pages, one line each -->

## Existing text (to rework)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

The feedback is René's fixed input. Everything René derives from it (readings, requests, themes, scores, stories) is
disposable, and is rebuilt every time a model or a prompt is tried. Two parts of the Runs page serve that loop:
**« Reset analysis »** in the runner, and **« Compared with the previous run »** under it.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: The loop for trying a model or a prompt
  accDescr: The feedback stays fixed. Reset analysis clears what René derived, from grouping or from reading. Analysis then Prioritize rebuild it. The Runs page compares each with its previous run, by code. The operator changes the model or a prompt, then resets again.
  feedback[Feedback<br/>the fixed input]
  reset[Reset analysis<br/>from grouping or from reading]
  analysis[Analysis]
  prioritize[Prioritize]
  compare[Compared with<br/>the previous run]
  tune[Change the model<br/>or a prompt]
  feedback --> reset --> analysis --> prioritize --> compare --> tune --> reset
  class feedback src
  class reset,analysis,prioritize,compare step
  class tune po
```

<figcaption>The dataset never moves; only what René derives from it is rebuilt and compared.</figcaption>
</figure>

#### « Reset analysis »

Clicking the action opens a confirmation dialog. It has two scopes:

| | « From grouping » (the default) | « From reading » |
|---|---|---|
| Clears | René's own work items in Plane, scores (the PO's overrides too, except on a request the PO kept), stories, evidence, the needs' links to requests, requests, the links between feedback and themes, themes (except what the PO shaped) | The same, plus the readings: the needs found in each feedback, the feedback columns the reading wrote, and the vectors |
| The next Analysis | Groups the kept readings again: no reading call | Reads every feedback again: one model call each |

Vectors go with the readings because a vector is made from what the reading found: a vector without its reading
would be stale. **Always kept:** the feedback, the customer accounts, the run history and its model calls, and the
chat threads.

- **The PO's decisions are kept.** Whatever the PO shaped on the request and theme pages (renamed, merged, moved,
  placed, « Pas une demande ») stays, with the readings behind it and the PO's priority on those requests, unless
  the box « Also forget the PO's decisions » is ticked. See [Changing the analysis](/app/changing-the-analysis/).
- **A preview with counts.** The dialog counts what the chosen scope would clear and keep, now, without changing
  anything (`GET /console/reset`), and says what the next Analysis will cost. The reset starts only from the dialog's
  button.
- **Plane first, and only René's items.** It deletes the work items tagged with René's external source (the stories
  the PO approved and René pushed), never the backlog, the intake tickets or the comments. If Plane cannot be read,
  the dialog says so and the reset stops there, before the database: a pass that left René's stories in the backlog
  would match the new requests to them. The database part is one transaction.
- **Never during a run.** The API refuses a reset while any run goes on (`409`), and refuses Analysis and
  Prioritize while a reset runs. The reset is a run itself, in the history with its counts.
- **The same code from the command line**: `make reanalyze` prints the same preview and asks for a typed
  confirmation. It refuses while any run holds its lock, whichever process runs it (see
  [Runs](/console/runs/#run-liveness-interrupted-runs)).

**Why an operator may write to Plane here.** René never writes to Plane without the PO's approval. This reset is not
René writing to the backlog: it is reachable only from the console and `make`, never from René's graphs, its chat or
the product screens, and it is confirmed each time against a preview ([ADR-049](/core/)). Code:
`api/app/console/reset.py`, the scopes in `api/app/domain/reset.py`.

#### « Compared with the previous run »

At the end of every Analysis and Prioritize run, code stores a short **outcome** in the run's stats. The console
shows the latest run of each against the run before it (`GET /console/runs/comparison`), every number and
difference computed by code (`api/app/domain/run_outcome.py`):

- **Analysis**: themes, requests by kind, bug requests by severity, feedback read, feedback read but in no theme.
- **Prioritize**: candidates, ranked, unscored, set aside (bug requests, which RICE does not rank); then the run's own
  top ten (René's ranking, before any PO override), each with its rank, its move (« ↑2 », « entered », « left ») and
  its RICE score before and after; a warning if the two runs used different strategy lenses.
- **Both**: what the run cost: model calls, retries, items that still failed after their retry, seconds.

The ranking is matched by **title text**, because ids change across resets: a request rebuilt is a new row. A title
René writes differently therefore reads as one request leaving and another entering; the console says so next to
the list. A run without an outcome (older than the comparison, failed, or stopped before ranking) is listed as
having none, and nothing is compared.
