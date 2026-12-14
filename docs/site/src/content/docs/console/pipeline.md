---
title: Pipeline stages
description: How a pipeline stage page of the console is laid out, how to follow a run live, and how to compare two runs.
sidebar:
  order: 30
---

The "Pipeline" menu of the console holds one page per stage of René's pipeline: "Ingest", "Knowledge index", "Analysis" and "Prioritize". The four pages share one layout, described here. A stage is a step of the pipeline that the operator starts from a button; its actions are background runs, and a run is one recorded execution of a graph (a LangGraph program of René).

<img src="/screens/console/light/pipeline.png" alt="The Analysis stage page of the console: the runner, then the comparison with the previous run." class="dark:sl-hidden" loading="lazy" />
<img src="/screens/console/dark/pipeline.png" alt="The Analysis stage page of the console: the runner, then the comparison with the previous run." class="light:sl-hidden" loading="lazy" />

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: From a Run button to a recorded run
  accDescr: The operator presses Run. The API starts a background run and answers with its id. The page follows the run live, the run is recorded, and the Runs tab and the comparison read it.
  button[Run button]
  start[Start the run]
  follow[Follow the run live]
  record[Record the run]
  tabs[Runs tab and comparison]
  button --> start --> follow --> record --> tabs
  class button po
  class start,follow,record step
  class tabs src
```

<figcaption>A run starts in the background at once; the page follows it, and the recorded run feeds the tabs and the comparison.</figcaption>
</figure>

## Anatomy of a stage page

From top to bottom, a stage page holds a title, the runner, the comparison (two stages), and the tabs.

| Part | What it holds |
|---|---|
| Title and blurb | The stage name as an h1, and one line saying what the stage does. On stages that call a model, the line adds "Violet marks what the model wrote; counts are computed by code." |
| "Runner" | The stage's actions, each with a Run button, then the live view of the run going on. |
| "Compared with the previous run" | The latest run against the one before. On "Analysis" and "Prioritize" only. |
| Tabs | "Runs" on every stage; "Graph" when the stage runs a graph; "Data" on "Analysis" only. |

The stages differ by their actions and tabs:

| Stage | Address | Actions in the runner | Tabs | Comparison |
|---|---|---|---|---|
| "Ingest" | `/console/pipeline/ingest` | Seed, Ingest | Runs, Graph (`ingest`) | no |
| "Knowledge index" | `/console/pipeline/knowledge` | Knowledge index | Runs | no |
| "Analysis" | `/console/pipeline/analysis` | Reset analysis, Analysis | Runs, Graph (`analyze`), Data | yes |
| "Prioritize" | `/console/pipeline/prioritize` | Prioritize | Runs, Graph (`prioritize`) | yes |

The open tab is kept in the address as `?tab=`: the first tab has no parameter, so a link such as `/console/pipeline/analysis?tab=data` opens the Data tab. On the right of the tab bar, a small icon and a time show the last refresh of the runs list, which refetches every 10 seconds.

## The runner of a stage

"Runner" is a bordered block with the header line "One action at a time across the whole pipeline." On a stage that calls a model it adds that each graph runs on its own model, chosen on its cell or its card (the same choice is made on "Assignments", see [Assignments](/console/assignments/)), and shows "environment default" with a chip naming the default provider and model.

Each action is a cell. The cells of one page sit side by side when the stage has two actions.

| Part of a cell | What it shows |
|---|---|
| Number and name | Its position in the pipeline (01 Seed, 02 Ingest, 03 Knowledge index, 04 Reset analysis, 05 Analysis, 06 Prioritize) and its name. |
| Button | "Run" on most actions, "Rebuild" on the knowledge index. While the action runs the button reads "Running" with a spinner, and "Starting" while the request is sent. |
| Blurb | One line saying what the action does. |
| Status line | On the knowledge index only: see [Knowledge index](/console/knowledge-index/). |
| Model | For model actions, the model chip with a dropdown to choose the provider and model of the next run. The dropdown lists every provider of the catalog with its models; a model the graph cannot take (never verified, failed a check it needs, or disabled) is greyed, cannot be chosen, and says why under its name. A chat that shares the self-hosted server with a run waits its turn. For the others, the text "no model", or "no LLM · EmbeddingGemma, in process" for the knowledge index. |
| Refusal | "Refused here: `<reason>`" in red when the model cannot run: no model configured, a provider locked as a cloud model without its PII masker, or a provider that is unreachable, misconfigured or missing its model. The button is disabled. The API refuses the same cases, and a model that the catalog marks as not verified for the graph's needs. |
| Last run | A status dot (done, failed, running), the run key, its age ("just now", "3 min ago"), its duration and one line of what it did; "no end recorded yet" for a run without an end; "Never run." when none exists. |

Seed shows "Never loaded from here (make seed keeps no run row)." when no seed run is recorded.

Two actions ask for confirmation first, in a dialog with a "Cancel" button: Seed ("Load the seed dataset?", confirmed by "Load seed") and Reset analysis ("Reset René's analysis?"). The other actions start at once.

Only one action runs at a time across the whole pipeline. While any run goes on, every "Run" button is disabled. This holds for a run started on any stage page, on a product screen, or by another client of the API, and the API also refuses an overlap with HTTP 409. When a run of another stage holds the buttons, the runner says "`<action>` RUN-`<n>` is running: one action at a time, so the buttons here wait for it." with a link "Follow it on the `<stage>` page". A refused start shows "`<action>` refused. HTTP 409: `<reason>`".

Under the cells, the runner shows one of three things: the live view of the run followed (next section), the hold message above, or the idle line "A run started here or on a product screen is followed live, node by node. Runs from `make` targets or Studio appear in the runs below when they end."

## The live view of a run

The live view follows the run going on, node by node, from the run's trace. The API streams the trace as server-sent events at `GET /runs/{id}/trace`; it holds names and numbers only. It exists for runs that this API process started. A run launched by `make` runs in its own process, has a recorded run and call log, but has no live trace.

The view has five parts:

| Part | What it shows |
|---|---|
| Header | A line "René · `<model>` · `<activity>`" (activities: seeding, ingesting, resetting, analysing, prioritizing, indexing knowledge, then "finished" or "stopped on an error"), with a badge "running", "done" or "failed", and a link "steps and calls in Runs". |
| Counters | "elapsed", then once the model is called: calls, input and output tokens, seconds per call, retries (amber when above 0) and errors (red when above 0). |
| Graph | The run's graph drawn live: each step is a sphere with its code name; violet marks steps that call the model, grey steps of code only. A step that is done carries its time, the running one is lit, the edges taken are darker, a loop shows its progress, and each model call sends a pulse. Without a drawn layout, one row per step lists its state instead. |
| Log | One line per step start, step end and model call, newest at the bottom, in a scrolling area labelled "Run log". A button "follow" appears after scrolling up and jumps back to the end. |
| Call panel | Clicking a model-call line opens "Call `#<seq>` of RUN-`<n>`, as sent and as answered", with a "Close" button. |

A step state reads waiting, running, done, failed or "not reached". Steps that work through items show a progress bar and a line such as "reading 75 / 486" with a rate per minute and the time left. In the graph, a click on a step filters the log to its lines: the line "log · all lines · click a step of the graph to see its lines only" becomes the step name with its line count and an "all" button to clear the filter.

At the end, the view shows the run's report: for Ingest, "`<n>` new, `<n>` already there, `<s>` s" and a "channel +n" list (an error per channel in red); for Seed, "`<n>` created, `<n>` already there" and the counts per target; for Reset analysis, the scope, whether the PO's decisions were forgotten and what was cleared; for the knowledge index, sections, pages, embedded count and added, updated, removed, unchanged. An error ends the view with a line "Error: `<detail>`". When the live trace is gone (the API restarted, or the run is too old), the view says "The live trace of RUN-`<n>` is gone (the API restarted, or the run is too old): see it in Runs."

## The tabs of a stage page

The tabs sit under the runner and the comparison.

| Tab | What it holds |
|---|---|
| "Runs" | The runs of the stage's graphs, newest first, picked from the last 200 runs the API returns. A line says which graphs are listed and links to "Runs" for all of them. A table lists, per run: a chevron, the run key, the graph with a state dot, the model chip (or "no model"), the start time, the duration and a line of what it did. "No run yet." shows when the list is empty. |
| "Graph" | The card of the stage's graph: its name, a badge "`<n>` nodes", a one-line summary, the model picker for graphs whose model is chosen in the console, the diagram, the prompts of each model node as links, and "Last run RUN-`<n>`: `<what it did>`." or "Never run yet." The text "Dashed arrows: decided at run time." explains the diagram. A line says the diagram is drawn from the compiled graph. When the API lists no such graph: "The API lists no graph named `<name>`." |
| "Data" | On "Analysis" only: what the pipeline produced so far. See [Analysis](/console/analysis/). |

A click on a run row opens its steps: a table with the columns node, runs, time (with a bar), model calls and errors, and a "raw stats" fold. Clicking a model-call count opens the calls of that node as sent and as answered. A link of the form `/console/runs?run=<id>&node=<node>` opens a run at a given node; "`<run key>` is not among the last `<n>` runs the console lists." shows when the run is older than the list.

## Comparing two runs

"Compared with the previous run" lays out the latest run of a graph against the one before. It exists on "Analysis" and "Prioritize". Code computes every number and every difference from the outcome each run keeps when it ends (`GET /console/runs/comparison`, refreshed every 30 seconds); the page only lays them out.

The block's line says "The latest `<Analysis or Prioritize>` against the run before, from what each kept when it ended. Computed by code." Its header links the two runs by key. Its body takes one of these forms:

| State | What the page shows |
|---|---|
| Loading | "Loading…" |
| Error | "The comparison could not be read: `<message>`". |
| No finished run | "No finished run yet." |
| One run only | "One run only: nothing to compare yet." |
| No summary | "No summary for RUN-`<n>` and RUN-`<m>` (older than this view, failed, or stopped before ranking): nothing to compare." |
| Compared | A table with the columns count, before, after and change. A change reads a signed number, "=" when equal, "new" or "gone". |

For "Analysis" the counts are themes, requests (per kind), bugs (per severity), feedback read, feedback in no theme, and the run's cost: model calls, retries, failed items and seconds. For "Prioritize" the counts are candidates, ranked, unscored, set aside and the same cost lines. "Prioritize" adds the top ten as the run ranked it: for each request its rank (and the previous rank in brackets), its title, its RICE score (before and after when it changed) and a marker: "entered", "left", "↑`<n>`", "↓`<n>`" or "=". Requests are matched by title text because ids change across resets, so a title written differently reads as one request leaving and another entering. When the two runs ranked under different lenses the block says "The two runs ranked under different lenses."

Source: `web/app/console/pipeline/_components/stage-page.tsx`, `web/app/console/runs/runner.tsx`, `web/app/console/_components/model-picker.tsx`, `web/app/console/runs/live-run-view.tsx`, `web/app/console/runs/live-run.ts`, `web/app/console/runs/live-graph-view.tsx`, `web/app/console/runs/comparison.tsx`, `web/app/console/runs/page-tabs.tsx`, `web/app/console/runs/runs-tab.tsx`, `web/app/console/runs/data-tab.tsx`, `web/app/console/runs/actions.ts`, endpoints `GET /runs/{id}/trace`, `GET /console/runs`, `GET /console/runs/comparison`
