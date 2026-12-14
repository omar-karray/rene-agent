---
title: "René live: the work log"
description: "How each graph step records what it does to each object, and how that work log reaches the screens and the chat as a live view."
sidebar:
  order: 45
---

The PO's screens show René at work: « lit le retour », then what the step found. That live view reads the **work log**: one row per object as a step begins on it and as it finishes it. This page describes the table, the writer, what each graph records and the two routes that serve it.

## The table

The table `run_work` holds one row per event of a step on an object:

| Column | Holds |
|---|---|
| `id` | The live stream's sequence number |
| `at` | When the row was written |
| `run_id`, `graph`, `step` | The run, its graph and the step (the node name, verb and object) |
| `kind` | `feedback`, `need`, `request`, `theme`, `story` or `bug` |
| `object_id` | The object's id; empty only for a request or theme not saved yet |
| `draft` | The run-local key of a request or theme before it has an id |
| `phase` | `start`, `end` or `fail` |
| `outcome` | Code's JSON: codes, counts, ids, René's own titles |
| `call_seq` | The `llm_call.seq` of the model call that served the object, so the console can open it |

The save step's row carries both the draft key and the id it became.

## The writer

`api/app/runtime/work.py` defines a `WorkLog` port that the graphs receive in their context. A graph run without a sink gets a null log, so node code never asks whether anyone listens. The writer for one run only appends to a buffer; a background task inserts the buffer every 0.25 seconds in one statement, and the last rows when the run closes. A run over several hundred needs costs a few dozen inserts. Writing never fails the run: a failed insert is logged and dropped. An object left open when the run ends (a provider stopped, a crash) is closed as `fail` with the reason `unfinished`.

The rows never hold customer text, quotes, prompts or free answers: only keys, codes, counts, ids and René's own titles. The screens read the words from the objects themselves.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: From a graph step to the screens
  accDescr: A graph step tells the work log that it starts and ends on an object. The writer batches the rows into the run_work table every quarter second. The routes GET /live/work and GET /live/stream read the table and serve the web screens and the chat.
  step[Graph step]
  log[WorkLog writer<br/>buffer, 0.25 s tick]
  table[(run_work)]
  routes[/live/work<br/>/live/stream]
  screens[Screens and chat]
  step --> log --> table --> routes --> screens
  class table src
  class step,log,routes step
  class screens po
```

<figcaption>A step tells the log, the writer batches rows into run_work, and two routes serve them to the screens.</figcaption>
</figure>

## What each graph records

| Graph | Steps that write the log |
|---|---|
| Ingest | `save_feedback`: one `end` per feedback brought in, `new` when the run stored it, else the id of the feedback that already held it; a fetched item that could not be loaded fails under its source key |
| Analysis | `load_unread_feedback` (with the queue position `{position, of}`), `check_readings`, `save_readings`, `judge_needs`, `write_requests`, `attach_to_requests`, `save_requests`, `group_new_themes`, `name_themes`, `assign_to_themes`, `save_themes` |
| Guided analysis | `place_needs`, `explain_routes` |
| Prioritize | `assess_impact`, `propose_moscow`, `explain_ranks`, per request |
| Stories | `draft`, `invest_critic`, `revise`, `estimate`, per story |

## The routes

- `GET /live/work?kind=&id=` returns the snapshot a screen opens on: `now` (the objects a running step works on), `recent` (the `end` and `fail` rows of the last 30 seconds) and `last_id`, where the stream resumes. `kind` and `id` narrow it to one kind or one object, as a panel asks about its own object.
- `GET /live/stream?after=` is a server-sent events stream (`event: work`, the row's id as the event id). It reads the table every second, so a run started from another process is seen too. A comment line every 15 seconds keeps proxies from closing a quiet stream, and `Last-Event-ID` resumes after a reconnect. Without either, it starts at the newest row, with no backlog.

The web reducer is `web/lib/live-work.ts`. A story being drafted shows on its request: the latest step under way among the new story's draft (no id yet, keyed by its request) and the steps on the request's saved stories (critique, estimate), each naming `request_id`; the request's panel and its row in « Demandes » read it.

The chat has its own stream, `GET /activity/stream?thread=`: it carries the PO's own actions made elsewhere, which René's open chat shows as short lines between the messages (the same events are read again when a conversation is reloaded). See [The assistant graph](/core/assistant/).

## One refresh path for every write

The page's own stream is `GET /activity/stream` without `thread`. Besides `notice` (a run of ingest, analysis or prioritize ended) and `after` (a change the signed-in person made elsewhere: another tab, the panel, the chat, a card they decided, a guided step), it sends the **`changed`** event: every change applied or undone and every story row that comes, goes or changes (`story.drafted`, `story.edited`, `story.deleted`, `story.restored`, `story.set_aside`, `story.taken_back`, `story.pushed`), whoever made it (René's, a run's, another person's), when no `after` line already carries it. A `changed` event holds the event id, its type, the actor, the operation and the object keys, never any words (customer text stays out of the stream). The web reads it, and every other source, through one table, `web/lib/refresh.ts`, which maps each kind of write to the views it refreshes (Flux, the feedback panel, the routes card, the history, requests, themes, the plan, stories, Home, the backlog, the chat's cards). A change to the analysis refreshes every view; a rename, a reprioritization and a story row refresh fewer. A test checks the whole sources × views matrix. No screen keeps a copy of the server's rows in its own state: Flux's panel reads its row by id from the feed's query, so its state line follows the data.

## Persistence

`run_work` goes with its run: reset keeps it with the run and its model calls, and the demo bake saves and restores it ([The demo world](/core/demo-world/)).

## Related

- [Graphs and runs](/core/graphs/): the graphs and how a run is recorded.
- [Data](/core/data/): the tables.
- [René at work](/app/rene-at-work/): the live view as the PO sees it.
