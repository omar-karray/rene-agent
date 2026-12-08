---
title: Graphs
description: "The Graphs tab: every LangGraph graph as the compiled code describes it, its steps named verb + object, and the prompt each step sends."
sidebar:
  order: 3
---

The Graphs tab of the Runs page (`/console/runs?tab=graphs`) shows every graph the API runs, one card each: its
name, its number of steps, one line on what it is for, its diagram, the prompt files each model step sends (linked
to [Prompts](/console/prompts/)), and its last run.

**The diagram cannot drift from the code.** It is not drawn by hand: the API asks each compiled graph for its own
description (`get_graph()`), returns its steps, edges and Mermaid text (`GET /console/graphs`,
`api/app/console_graphs.py`), and the browser renders it. A dashed arrow is decided at run time by a routing
function. When a run's node is itself a graph (the new analysis), the drawing opens it and shows its inner steps,
the ones the live trace names (`api/app/graphs/drawing.py`).

## One name per step

Each step is named for what it does and to what, in the product's words: `read_feedback`, `assess_impact`,
`rank_requests`, never a lone verb or a technique ([ADR-053](/core/decisions/)). A step is registered as its own
function, so the name in the code is the name in the trace, the call log, the step statistics, this tab and this
site. The story and chat graphs keep their earlier names: a paused story or a saved conversation remembers its steps
by name.

## The graphs at this stage

| Graph | Steps, in order | Steps that call the model |
|---|---|---|
| `ingest` | `fetch_mailpit`, `fetch_plane_intake`, `fetch_plane_comments`, `fetch_storage_drops` (in parallel), `normalize_messages`, `drop_duplicates`, `save_feedback`, `attribute_relayed`, `archive_payloads` | none |
| `analyze` | `load_unread_feedback`, `read_feedback`, `check_readings`, `embed_needs`, `save_readings`, then `plan_requests`, `group_themes` | `read_feedback` |
| `prioritize` | `load_requests`, `select_evidence`, `assess_impact`, `score_rice`, `propose_moscow`, `rank_requests`, `explain_ranks`, `save_scores` | `assess_impact`, `propose_moscow`, `explain_ranks` |
| `stories` | `load_request`, `draft`, `invest_critic`, `revise`, `estimate`, `review` (the PO's pause), then `approve`, `push_to_plane`, `export` or `reject` | `draft`, `invest_critic`, `revise`, `estimate` |
| `assistant` | `prepare`, then `agent` and `tools` in turn (one read tool per round, 4 rounds at most), then `answer` | `agent`, `answer` |
| `seedgen` | `plan`, `context`, `invent_companies`, `draft`, `check`, `write` | `invent_companies`, `draft` |
| `questiongen` | `read_state`, `pick_subjects`, `write_questions`, `save_set` | `write_questions` |
| `analyze_v1` | the previous analysis, kept compiled until the new one replaces it | `read_feedback`, `name_themes`, `match_to_backlog`, `write_requests` |

`seedgen` and `questiongen` are console tools, not René's graphs: see [Feedback generator](/console/generator/) and
[Question sets](/console/question-sets/). Three runs the runner starts are not LangGraph graphs but are recorded and
traced the same way, with their own steps: the seed (one step per target: accounts, storage, Mailpit, Plane), the
reset (`plane`, then `database`) and the knowledge index (`read_sections`, `embed_sections`, `save_sections`).

## The new analysis run

Analysis is being rebuilt around the **need**: one thing the product should do or stop doing, read in one feedback,
with its own verbatim quotes and its own vector (analysis v2, ADR-057, proposed). The `analyze` run the console
starts has three stages, each a graph of its own: reading, requests, themes. **Only the reading stage is built.** The
requests and themes stages are pass-throughs for now: the run reads, then ends without grouping.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: The analyze run at this stage
  accDescr: The reading stage loads the unread feedback, has the model read the next chunk of 25 items one call each, checks the readings in code, embeds each need, and saves the chunk. It loops until everything is read, then hands over to the requests and themes stages, which are pass-throughs for now. If the provider or the model server stops, the run saves what it read and ends without grouping.
  load[load_unread_feedback]
  read[read_feedback<br/>one call per item]
  check[check_readings<br/>code]
  embed[embed_needs]
  save[save_readings<br/>next chunk of 25]
  model[Chat model]
  server[Model server<br/>embeddings]
  requests[plan_requests<br/>not built yet]
  themes[group_themes<br/>not built yet]
  load --> read --> check --> embed --> save
  save -- more to read --> read
  save -- all read --> requests --> themes
  read <--> model
  embed <--> server
  class load,read,check,embed,save step
  class requests,themes src
  class model,server ext
```

<figcaption>The reading stage loops by chunks; the two grouping stages are placeholders until they are built.</figcaption>
</figure>

- `load_unread_feedback`: the feedback never read (or a chosen sample), each comment with the title of the work item
  it sits under.
- `read_feedback` (model): one call per feedback, by chunks of 25; one retry fed with the code's objections; an item
  invalid twice stays unread; a provider out of reach stops the run.
- `check_readings` (code): every quote must be a verbatim copy of the text, duplicate needs are merged, unknown
  module names are cleared.
- `embed_needs`: a vector per need and per feedback, by the configured embedder (the self-hosted model server by
  default, never a cloud API); the server off, the run stops.
- `save_readings`: needs, derived columns and vectors in one transaction, then the next chunk. A run that stops
  saves first: the model's work is never lost, and nothing is grouped on a partial set.

Code: `api/app/analysis/graphs/pipeline.py` (the run) and `read_feedback.py` (the reading stage).
