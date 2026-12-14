---
title: "Graphs and runs"
description: "How René uses LangGraph: the graphs, step names, run recording, traces, liveness and structured output with its retry."
sidebar:
  order: 40
---

This page explains how René uses LangGraph: which graphs exist, how their steps are named, and how every run is recorded, traced and kept alive. It is written for developers who read or extend a graph. Each graph has its own page; this one holds what they share.

A **graph** is a LangGraph state graph whose nodes are steps run by code or by the model. Most of René's work is done by **workflows**, graphs with fixed steps where code and the model take turns; only the assistant lets the model choose its own tools, inside a loop that code bounds. Fixed steps are predictable, testable on fake models and robust on a self-hosted model, so free tool choice is kept for the conversation.

## Graphs in the product

| Graph | Does | Started by | Pauses for the PO |
|---|---|---|---|
| `ingest` | Four channels become `feedback` rows; no model call | `POST /ingest/run`, `make ingest` | no |
| `analyze` | Feedback becomes needs, grounded needs, requests and themes, in four stages | `POST /analysis/run`, `make analysis` | no |
| `guided_analysis` | One person's queue of feedback is analysed in two steps: the needs (`show_needs`, `await_needs`, `settle_needs`), then where each goes (`route_needs`, `explain_routes`, `await_routes`, `settle_routes`). One session per person; each step is its own run; the model is Analysis's | René's chat, the `/analyser` skill | yes: at `await_needs`, at `await_routes`, and in `pause_session` |
| `prioritize` | Requests become judged, scored, ranked and explained | `POST /prioritize/run`, chained after an analysis | no |
| `stories` | One request becomes a story, reviewed, then pushed to Plane (`load_request`, `draft`, `invest_critic`, `revise`, `estimate`, `review`, `apply_edit`, `approve`, `push_to_plane`, `export`, `set_aside`, `take_back`) | `POST /stories/draft`, the assistant's `draft_story` tool | yes: at `review` |
| `draft_stories` | The top of the plan is drafted, one `stories` thread each (`select_requests`, `draft_each`, `report`) | `POST /stories/batch` | no itself; each thread it starts waits |
| `bug_sheet` | One bug request becomes a sheet, reviewed, then sent to Plane (`load_bug`, `draft`, `review`, `apply_edit`, `approve`, `send_to_plane`, `set_aside`, `take_back`); see [Bug sheets](/core/bugs/) | `POST /bugs/sheets` | yes: at `review` |
| `assistant` | A PO message becomes a checked answer (`prepare`, `guide`, `clarify`, `read_intent`, `agent`, `tools`, `answer`) | `POST /assistant/threads/{id}/messages` | no |
| `changes` | One proposal René made waits for the PO's decision (`load_proposal`, `await_decision`, `apply_decision`) | the assistant's write tools | yes: at `await_decision` |
| `guided_cleanup` | The backlog cleanup: code finds candidates, René proposes one card at a time; no model call and no run row | the `/organiser` skill | yes: at each card, and in `pause_session` |

Two more graphs are lab tools outside the product: the feedback generator (`seedgen`: `plan`, `context`, `invent_companies`, `draft`, `check`, `write`) and the question-set writer (`questiongen`). They run from the console, and the generator may use a cloud model, behind the canon guard. The model each graph uses comes from the model catalog and the console's assignments ([Models and providers](/core/models/)).

Three graphs are **quiet**: the assistant, the guided analysis and the bug sheet write no run events to the activity feed, since one run per chat turn, per click or per decision would flood it (`api/app/domain/activity.py`). What the PO decides there is in the feed as its own event. What each graph does to each object is in the work log ([René live](/core/live/)).

Every graph is compiled once for drawing (the console's graphs view and LangGraph Studio read it) and compiled again with the shared Postgres checkpointer when it runs with an interrupt. The `analyze` graph holds four compiled subgraphs as its nodes (`read_new_feedback`, `ground_needs`, `plan_requests`, `group_themes`); each also runs alone.

Dependencies reach a graph in its run context: stores, clients, the model router and the demo clock. Tests run the same graph on in-memory fakes and fake chat models, offline.

## Step names

A step is named **verb + object** in the product's words: `read_feedback`, `score_rice`, `push_to_plane`. The graphs whose state is checkpointed and resumed (stories, bug sheets, the assistant, changes and `seedgen`) keep short names such as `draft`, `review` and `approve`. The name of a node is the name of its function, so the code, the traces, the console and these pages cannot drift apart. A node name is part of every stored checkpoint, so it does not change once a graph can be paused. The console draws a graph from LangGraph's own description, with a subgraph's steps shown in place of the subgraph; step names are therefore unique across the stages of one graph.

## How a run is recorded

Every run opens a `run` row with its graph, the provider and model it uses, and its start; it closes the row with its stats. The start and end come from Postgres's clock, so they are a log of what really happened and never read the demo clock.

- **Starting.** A route starts a run in the background and answers 202 with the run id. One run of a graph at a time per API process (409 otherwise). Runs that share the model or change the data they read refuse each other: an analysis, a prioritization, a story batch, a reset and a seed.
- **Pinned model.** A run asks the router for its graph's model when it starts and keeps it. A change in the console applies to the next run.
- **Stats.** A callback handler passed in the run's config records, per step, the time spent and the model calls made, with each retry counted as a call. It records names, counts and durations only, never customer text. The run's own counts (needs read, requests written, a plan's positions) sit beside them.
- **A model lost mid-run.** A model step that loses its provider stops the run where it is and keeps what is done: ranking half a backlog would mislead, so later steps ask nothing and the saving step writes what exists.

## The trace and the call log

Two records, kept apart on purpose.

- **The live trace** (`GET /runs/{id}/trace`, server-sent events) publishes `node_start`, `node_end` with the node's duration and counts, `llm_call` with the model, tokens and time, and a final `done` with the run's report. A late subscriber first receives everything already published. The trace holds numbers and names, never customer words, and the hub keeps the last 20 runs; the `run` table is the permanent record.
- **The call log** (`llm_call`) holds every model call of a run as the provider received it and as it answered. For a cloud provider the log holds the masked text, so it shows exactly what left the machine. A call's instructions are stored once per distinct text, by SHA-256, in `llm_system_prompt`. Calls are numbered per run, and the trace's `llm_call` event carries the same number, so the console opens a trace line's prompt and answer.

The call log is the one place that holds customer text in prompts; it stays in René's own database and is read only through the console.

## Liveness

A run is alive while its process holds a Postgres advisory lock. The run row and the lock are created in one transaction, on a connection of the run's own; whatever ends the process (a restart, a crash, a kill), Postgres drops the connection and the lock at once. Runs whose lock is gone are closed as interrupted, keeping what they held, at API start-up and before any list of open runs.

A run's age says nothing about its process, and a row cannot know whether its process lives; Postgres can. Commands that rewrite derived data (a reset, a re-embed, a demo reset) refuse to run beside a live run.

## Structured output and the retry

Every model call returns an object of a Pydantic type, validated, with one retry that feeds the error back. The caller's own code check shares that retry. A transport failure raises at once with no hidden retry. [Models and providers](/core/models/#structured-output) describes the mechanism and its exceptions.

## Related

- [The analysis graph](/core/analysis/), [The prioritize graph and the plan](/core/prioritization/), [The story graph](/core/stories/), [The assistant graph](/core/assistant/) and [Changes and undo](/core/changes/): one page per graph.
- [Ingest](/core/ingest/): the graph that uses no model.
- [Bug sheets](/core/bugs/) and [René live](/core/live/): the bug graph and the work log.
- [Data](/core/data/): the `run` and `llm_call` tables.
