---
title: Runs and graphs
description: How to read the run history, the nodes and model calls of a run, the live view of a run in progress, and the diagram of each graph.
sidebar:
  order: 90
---

The Runs page (`/console/runs`) lists every run of every graph, from every source, and draws each graph as the agent framework describes it. A **run** is one recorded execution of a graph (an ingest, an analysis, a prioritization, a chat turn). A **graph** is the fixed sequence of **nodes** (steps) a run goes through. A **model call** is one request to the model made by a node. The page is read-only: the actions that start runs are on the stage pages under Pipeline.

<img src="/screens/console/light/runs.png" alt="The Runs page of the console: the run history, with the node trace of one run expanded." class="dark:sl-hidden" loading="lazy" />
<img src="/screens/console/dark/runs.png" alt="The Runs page of the console: the run history, with the node trace of one run expanded." class="light:sl-hidden" loading="lazy" />

The page has a title and a one-line blurb ("Every run of every graph, from every source: the one going on followed live, then what each did node by node, and the graphs as LangGraph describes them. The actions are on the Pipeline pages."), a block "Live run", then two tabs: "Runs" and "Graphs". The open tab is in the address (`?tab=graphs`), so a view can be linked. The page refreshes the run list every 10 seconds; the time of the last refresh shows at the right of the tabs.

Two older addresses redirect: `/console/graphs` opens the "Graphs" tab, and `/console/runs?tab=data` opens the Data tab of the Analysis page.

## Run history in the Runs tab

The "Runs" tab lists the most recent 30 runs, newest first, from the stage pages, the product screens, `make` targets and LangGraph Studio. It reads `GET /console/runs?limit=30`. A run opened by a link may be older: the list then reaches back as far as the API allows (200).

| Column | What it holds |
|---|---|
| (chevron) | Click the row to open or close the run. |
| "#" | The run key, `RUN-<n>`. |
| "run" | A state dot (done, failed, running) and the graph name: `ingest`, `analyze`, `prioritize`, `stories`, `draft_stories`, `bug_sheet`, `guided_analysis`, `assistant`, `changes`, `seed`, `reset`, `knowledge` and so on. |
| "model" | The provider and model of the run as a violet chip, or "no model". |
| "started" | The start time in the browser's locale. |
| "duration" | Seconds, or minutes and seconds. "running?" when the run has no end time. |
| "what it did" | One line from the run's recorded counts, for example "N created, N already there" for seed, "N new, N already stored, N failed" for ingest, "from grouping, N themes, N requests, N Plane items cleared" for reset. A failed run shows "failed: " and the error in red. |

States: a run is "running" while it has no end time, "failed" when its stats hold an error (or a seed missed a target), "done" otherwise.

| Message | When |
|---|---|
| "No run yet." | The list is empty. |
| "RUN-<n> is not among the last N runs the console lists." | A linked run is older than the list. |
| An error block | The API did not answer. |

Writes: nothing. The page only reads.

## A run's nodes

Clicking a row opens the **steps table** of the run, with one row per node. The link form is `/console/runs?run=<id>&node=<node>`: it opens the run, scrolls to it, highlights the row and opens the calls of that node.

| Column | What it holds |
|---|---|
| "node" | The node name, in verb plus object form (`read_feedback`, `assess_impact`, `save_themes`). |
| "runs" | How many times the node ran (a node in a loop runs once per chunk). |
| "time" | Total time of the node, with a bar showing its share of the run. |
| "model calls" | The number of model calls the node made. A number above zero is a violet button (tooltip "Show these calls as sent and as answered") that opens the call log of the node. |
| "errors" | Errors recorded for the node, in red when above zero. |

Under the table, a disclosure "raw stats" shows the run's recorded statistics as JSON. A run without per-node timing shows its totals only.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: From a run to its model calls
  accDescr: A run is a row of the history. It opens into a table of nodes. A node that calls the model lists its model calls. Each call shows the instructions, the messages sent and the answer.
  run[Run<br/>row of the history]
  node[Node<br/>row of the steps table]
  call[Model call<br/>number, time, tokens]
  text[Instructions, messages sent,<br/>answer]
  run --> node --> call --> text
  class run src
  class node,call step
  class text src
```

<figcaption>The count of model calls in a node row opens the calls of that node.</figcaption>
</figure>

## The call log of a model step

The call log lists every model call a node made, in call order, as the provider received it and as it answered. The log holds the customer text as sent, so it stays inside the console.

<!-- screen: console-run-calls.png -->

The panel header reads "Model calls of <node>" and a range such as "1–20 of N, as the provider received them". It pages by 20 with the buttons "Previous" and "Next". When the node has no kept call, the range reads "none kept" with a note.

Each call is one row:

| Part of the row | What it shows |
|---|---|
| `#<seq>` | The call's number in the run, the same number as in the live log. |
| Duration | Seconds, with two decimals. |
| Tokens | "input → output tokens", when the provider reported them. |
| Badge "error" | The call failed (network, timeout, HTTP error). |
| Badge "retry" | The call is the retry of an answer that failed validation; the error is fed back to the model. |
| Model chip | The model that answered. |
| Prompt links | One link per prompt file the call used, opening that prompt's page; see [Prompts](/console/prompts/). |

Clicking the row opens it:

| Block | What it holds |
|---|---|
| Button "Show instructions (system prompt)" followed by ten characters of its hash | Loads the rendered instructions on demand ("instructions · N chars"); the button reads "Hide instructions (system prompt)" when open. Instructions are stored once per version. |
| "sent · <role>" | Each message sent, labelled with its role. |
| "answer · written by the model" | The structured answer, indented when it is JSON, in violet. |
| "error" | The error text of a failed call, in red, instead of the answer. |

Endpoints: `GET /console/runs/{id}/calls?node=&offset=&limit=` (pages of at most 100), `GET /console/runs/{id}/calls?seq=<n>` (one call by its number), `GET /console/system-prompts/{sha}` (the instructions text).

## Liveness of a run

The block "Live run" at the top of the page follows the run going on, wherever it was started. Its header says "The pipeline's run going on, wherever it was started, followed node by node." and links to its stage page. When nothing runs it says "No run going on. Start one from its stage page under Pipeline; one started on a product screen shows here too."

The live view of a run has four parts.

| Part | What it shows |
|---|---|
| Header line | "René", the short model name and what he does ("analysing", "prioritizing", "resetting", "ingesting", "seeding", "indexing knowledge", then "finished" or "stopped on an error"). Under it: elapsed time, call count, tokens in and out, seconds per call, retries and errors, counted by code from the trace. |
| The graph | Each step is a sphere: violet when it calls the model, grey when it is code. Done steps carry their time, the running one is lit, taken edges are darker, a loop shows items done of the total, its pace and the time left. Each model call sends a pulse from its step, amber for a retry, red for a failure. |
| Step rows | A graph without a drawn layout (seed, reset, stories and others) shows one row per step with its state: "waiting", "running", "done", "failed", "not reached". |
| The log | One line per run start, step start, step end (with counts) and model call, newest at the bottom. A button "follow" returns to the end after scrolling up. |

Clicking a step of the graph filters the log to that step's lines; the line "log · all lines · click a step of the graph to see its lines only" turns into the step name with a line count and a button "all". Clicking a model call line ("Open this call as sent and as answered") opens the section "Call #<n> of RUN-<n>, as sent and as answered" with the call, and a button "Close".

The live trace carries names and numbers only, never customer text or prompts. Those stay in the call log. A failed run shows "Error: " with the detail below the log.

How the page knows a run is alive:

- The API streams each run's trace (`GET /runs/{id}/trace`, server-sent events). A tab opened late receives every event from the first. The API keeps the traces of the last 20 runs.
- A run started by `make analysis` or LangGraph Studio runs in another process: it has no live trace and appears in the history when it ends.
- A run is alive while it holds a database lock. If its process dies (a restart, a crash), the lock drops and the run is dead at once; the API closes dead runs as interrupted at start-up and records a `run.interrupted` event, so the history never shows a dead run as running.
- When a trace is unavailable, the page says "The live trace of RUN-<n> is gone (the API restarted, or the run is too old): see it in Runs."

Only one run of the pipeline goes at a time. A run on another stage page holds the buttons there with the line "<action> RUN-<n> is running: one action at a time, so the buttons here wait for it."

## The Graphs tab

The "Graphs" tab draws every graph the console knows, from the compiled graph itself: "Drawn from the compiled graphs (`get_graph().draw_mermaid()`): the picture cannot drift from the code." It reads `GET /console/graphs`, two cards per row on a wide screen.

| Graph | What it is for |
|---|---|
| `ingest` | Collects the feedback from the four channels into the feedback table. No model call. |
| `analyze` | Reads each new feedback's needs, grounds them in the wiki, writes them as requests matched to the backlog, then groups the requests into themes the model names. |
| `prioritize` | Judges each new or changed feature's Impact, scores RICE in code, proposes a MoSCoW ceiling, ranks by capacity in code, explains the features in the horizon. See [Prioritize](/console/prioritize/). |
| `stories` | Drafts a user story, pauses for the PO's review, pushes to Plane only once approved. |
| `draft_stories` | Drafts the top features of the plan, one `stories` thread each, waiting for the PO. No model call of its own. |
| `assistant` | The chat: picks read tools by round, then streams an answer checked by code. |
| `changes` | A change René proposed in the chat: paused for the PO's decision, applied by code. No model call. |
| `seedgen` | Developer tool outside René: fictional Cadenza feedback drafted on the cloud model. |
| `questiongen` | Console tool: questions to evaluate René, with expected facts picked by code. |
| `bug_sheet` | Drafts a bug's sheet from its reporters' exact words, pauses for the PO's review, sends it to Plane only on the PO's click. |
| `guided_analysis` | The PO's guided analysis: each feedback read and grounded, its needs settled, then a route for each need chosen by code and explained by René, each step waiting for the PO. |

Each card holds:

| Element | What it shows |
|---|---|
| Title | The graph name and a badge "N nodes". |
| Summary | One sentence on the graph. |
| Model chip with dropdown | For the graphs whose model the console chooses (`analyze`, `prioritize`, `stories`, `assistant`): the provider and model for the next run, and the latest eval scores. A bug sheet runs on the "Stories" model and the guided analysis on the "Analysis" model, so those two cards have no chip of their own. The two generators (`seedgen`, `questiongen`) carry an amber chip that lists Mistral models only. A model the graph cannot take is greyed with its reason. See [Assignments](/console/assignments/). |
| Diagram | The graph as a Mermaid picture. Dashed arrows are decided at run time. |
| "Prompts by node" | For each node that calls the model, links to the prompt files it sends. |
| Footer | "Last run RUN-<n>: <what it did>." or "Never run yet." |

While the list loads, grey placeholders show. A failed read shows an error block. On a stage page, the "Graph" tab shows the one card of its graph; if the API lists no such graph it says "The API lists no graph named <name>."

Source: `web/app/console/runs/runs-page.tsx`, `web/app/console/runs/runs-tab.tsx`, `web/app/console/runs/calls-panel.tsx`, `web/app/console/runs/graphs-tab.tsx`, `web/app/console/runs/live-run-view.tsx`, `web/app/console/runs/live-graph-view.tsx`, `web/app/console/runs/run-format.ts`, `web/app/console/runs/graph-layouts.ts`, `web/app/console/runs/page-tabs.tsx`, `web/app/console/graphs/page.tsx`, `api/app/console/graphs.py`, `api/app/runtime/trace.py`, `api/app/runtime/graph_runs.py`, `api/app/db/runs.py`
