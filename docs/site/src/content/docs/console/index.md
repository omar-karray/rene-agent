---
title: "The developer console"
description: "What the developer console is, how it is organised and which of its actions write."
sidebar:
  order: 10
---

<!-- to write: opening paragraph: what this page answers and who it is for (console user, developer) -->

## What the console is

<!-- to write: purpose, who it is for -->

## The navigation

<!-- to write: table of every nav item, group by group -->

## Actions that write and actions that read

<!-- to write: safe vs writing actions -->

## What only make does

<!-- to write: up, demo-bake, demo-reset, docs-deploy, nuke -->

## Related

<!-- to write: links to the neighbouring pages, one line each -->

## Existing text (to rework)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

The developer console is the operator's tool. It sits beside the product, not inside it: the Product Owner works in
René's screens (see [René App](/app/)); whoever runs the stack, tunes a prompt or evaluates René works here. It
answers three questions at any moment: what is René doing, what did it send to the model and get back, and is the
stack healthy.

#### What it is for

- **Run the pipeline and watch it.** Load the data, collect the feedback, rebuild the knowledge index, reset what
  René derived, run Analysis and Prioritize, each with a live view of the run as it goes.
- **Read every run.** Each run's steps, durations and counts, and each model call as the provider received it and
  as it answered.
- **Try a model or a prompt.** Reset the derived data, run again, compare with the run before.
- **Test René.** Talk to René with everything it receives and sends in view, draft question sets to evaluate it,
  generate more fictional feedback.
- **Check the system.** Every service's status, the active model, the self-checks of the stack.

#### Where it lives

At `/console` on the running stack, served by the same web app as the product (`web/app/console/`), backed by the
API's `/console/*` routes. It is served on the local machine only. It is a tool, not a product screen: it shows the
raw data, the prompts and the model calls that the product screens hide.

**English only, on purpose** ([ADR-025](/core/)). The product screens are in French by default with an
English switch, because the users are French Product Owners. The console is the operator's tool, and its readers are
developers and evaluators: one language, no switch. What René writes (themes, questions, feedback) stays in French
wherever it shows.

#### The menu at a glance

The top bar holds the sections used every day; the reference screens sit behind « More ».

| Menu | Screen | Page here |
|---|---|---|
| Runs | The runner, the live view, the comparison, the run history, the graphs, the data | [Runs](/console/runs/), [Reset and compare](/console/reset-analysis/), [Graphs](/console/runs/) |
| Prompts | Every prompt file and where it is used | [Prompts and playground](/console/prompts/) |
| Architecture | Every service of the stack, live; the model switch | [System](/console/architecture/) |
| Assistant | René's chat on a test bench | [Assistant bench](/console/assistant-workbench/) |
| Playground | A raw conversation with the active model | [Prompts and playground](/console/prompts/) |
| More → Dataset review, Tasks, Journal, Plan & docs | The project's own records | [Project screens](/console/) |
| More → Generate | The fictional feedback generator | [Feedback generator](/console/dataset-generator/) |
| More → Question sets | Questions to evaluate René's chat | [Question sets](/console/question-sets/) |

An Analysis screen will follow once the new analysis (reading, then requests and themes) is complete; until then, an
analysis run is followed on the Runs page like any other.

#### How the console drives and observes the pipeline

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: The console drives the pipeline and reads what it records
  accDescr: The operator starts an action from the runner. The API runs the graph in the background, one run at a time, calling the model where a step needs it. The run publishes a live trace of names and numbers, and records its row, step stats and every model call in Postgres. The Runs page reads both: the trace for the live view, the records for the history and the call log.
  operator[Operator]
  runner[Runner<br/>one action at a time]
  run[Graph run<br/>in the API, in the background]
  model[Model provider]
  trace[Live trace<br/>names and numbers only]
  records[Run row, step stats<br/>and call log in Postgres]
  views[Runs page<br/>live view, history, calls]
  operator --> runner --> run
  run <--> model
  run --> trace --> views
  run --> records --> views
  views --> operator
  class operator po
  class runner,run,views step
  class model ext
  class trace,records src
```

<figcaption>The console starts runs and reads two things they leave: a live trace while they go, and a record once they end.</figcaption>
</figure>

A button never waits for a run to finish: the API answers at once with the run's number (`202`), runs the graph in
the background (`api/app/runtime/graph_runs.py`), and refuses a second run that would overlap (`409`). The console then
follows that number. The same runs can be started from `make` targets or from the product screens; they all land in
the same history.
