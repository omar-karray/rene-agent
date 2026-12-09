---
title: "Graphs and runs"
description: "How René uses LangGraph: the graphs, step names, run recording, traces, liveness and structured output with its retry."
sidebar:
  order: 40
---

<!-- to write: opening paragraph: what this page answers and who it is for (developer) -->

## Graphs in the product

<!-- to write: table: graph, entry, interrupt? -->

## Step names

<!-- to write: naming rule -->

## How a run is recorded

<!-- to write: recording -->

## The trace and the call log

<!-- to write: trace, calls -->

## Liveness

<!-- to write: how -->

## Structured output and the retry

<!-- to write: validation, one retry -->

## Related

<!-- to write: links to the neighbouring pages, one line each -->

## Existing text (to rework)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

René's work is done by five LangGraph graphs in the API. Four are **workflows**, with fixed steps where code and the
model take turns; only the chat assistant chooses its own tools. That split is deliberate: fixed steps are
predictable, testable and hold up on a local model, and free tool choice is kept for the conversation
([ADR-002](/core/#the-agent)). A one-off measurement backs it: a free agent given the same job got the ids
right but, in each of its 3 runs, 3 of its 5 RICE scores disagreed with its own factors; the workflow computes them in
code.

Common to every graph:

- **Steps are named verb + object** in the product's words (`read_feedback`, `score_rice`, `push_to_plane`), the
  same name in the code, the traces, the console and these pages ([ADR-053](/core/#trust-and-the-demo)).
- **Dependencies come in the run's context** (stores, clients, the model router), so the tests run the very same
  graph on in-memory fakes and fake models, offline.
- **Every run is recorded**: a `run` row with its provider and model, the steps and their timings, each model call,
  and a live trace the console follows. A model step that loses its provider stops the run where it is, keeping what
  is done: ranking half a backlog would mislead.

| Graph | From → to | Model steps | Started from |
|---|---|---|---|
| `ingest` | four channels → `feedback` rows | none | console, `make ingest`, `POST /ingest/run` |
| `analyze` | feedback → needs → requests → themes | reading, writing, naming, backlog judging | console, `make analysis`, `POST /analysis/run` |
| `prioritize` | requests → scored, ranked, explained | impact, MoSCoW ceiling, rationale | « Priorisation » (*Prioritization*) screen, console |
| `stories` | a request → a story in Plane | draft, critique, revision, estimate | the PO, on a request or from the chat |
| `assistant` | a question → a checked answer | tool choice, answer | the « Demander à René » (*Ask René*) chat |

#### Ingest

Four fetches run in parallel (Mailpit, Plane Intake, Plane comments, in-app drops in storage), then
`normalize_messages` → `drop_duplicates` → `save_feedback` → `attribute_relayed` → `archive_payloads`. No model is
involved. A source that fails records its error and returns nothing; the other channels are still ingested and the
next run picks the missing items up. The run is idempotent: a feedback is unique per channel and source id, and the
same words from the same author are kept once ([ADR-028](/core/#the-data)). A message written by Cadenza's
own staff that names one customer account is attached to that account and marked as relayed
([ADR-040](/core/#trust-and-the-demo)).

#### Analysis

Analysis is being rebuilt (v2). Version 1 read **one** kind and **one** need per feedback, so a message asking for two
things fed only one request. In v2 the unit is the **need**: one thing the product should do or stop doing, read in
one feedback, with its own verbatim quotes and its own vector. A feedback reaches a request or a theme only through
its needs. The run (`analyze`) has three stages, each a graph that also runs alone.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: The analysis run
  accDescr: Unread feedback is loaded; the model reads each feedback into 0 to 6 needs; code checks that every quote is a word-for-word copy of the customer's text; the model server embeds each need; the readings are saved, 25 feedback per chunk, and the loop takes the next chunk. Once everything is read, the requests stage groups needs into requests and the themes stage groups requests into themes; those two stages are being built.
  unread[Unread feedback]
  load[load_unread_feedback]
  read[read_feedback<br/>model: 0 to 6 needs]
  check[check_readings<br/>code: quotes word for word]
  embed[embed_needs<br/>model server]
  save[save_readings<br/>25 per chunk]
  requests[plan_requests<br/>needs into requests<br/>being built]
  themes[group_themes<br/>requests into themes<br/>being built]
  unread --> load --> read --> check --> embed --> save
  save -- next chunk --> read
  save -- all read --> requests --> themes
  class unread src
  class load,read,check,embed,save,requests,themes step
```

<figcaption>The model reads, code checks every quote, and nothing is grouped until everything is read.</figcaption>
</figure>

**Reading** (built; first read live on 2026-12-07). One model call per feedback, which the evaluations measured as the best
setting on the local model. The model returns 0 to 6 needs, each with 1 to 3 quotes, a statement in René's French
words, a kind (`feature` or `bug`) and the Cadenza module it is about; a feedback with no need gets a nature instead
(question, praise…). Code then checks the answer against the text: a need none of whose quotes is a copy of the
customer's words is refused and fed back in the one retry; a single quote that is no copy is dropped and counted;
needs with the same statement are merged; an unknown module is cleared. Each need is embedded from its statement and
quotes; each feedback from its own text. A comment under a Plane work item is read with that item's title as delimited context, since « Pareil chez nous »
(*same here*) names no subject of its own. An item invalid twice stays unread for the next run; the model server off,
the readings are saved without vectors and the run stops before grouping.

**Requests and themes** (being built). Code will group open needs into requests by their vectors and the model will
write each request from all its statements; each request is then matched to the Plane backlog by a code shortlist
and a model judge ([ADR-037](/core/#the-data)). Code will group requests into themes and the model will
name them. Until these two stages land, the requests and themes in the database are those of version 1, which stays
runnable (`make analyze`) until the switch.

#### Prioritization

Code and model alternate; every number is code's ([ADR-003](/core/#the-agent),
[ADR-034](/core/#the-agent)).

| Step | Who | What it does |
|---|---|---|
| `load_requests` | code | The candidate requests and their evidence |
| `select_evidence` | code | What the model may read per request: scorable feedback, never a flagged one, one per account in turn |
| `assess_impact` | model | An Impact level against the strategy's rubric, with cited evidence, and a T-shirt effort |
| `score_rice` | code | Reach (distinct accounts), Confidence, Effort, RICE, in `app/prioritization/rules/scoring.py` |
| `propose_moscow` | model | A MoSCoW ceiling from the strategy and the facts, with no customer text |
| `rank_requests` | code | Rank, value/effort quadrant, the capacity rule with Musts first ([ADR-035](/core/#the-agent)) |
| `explain_ranks` | model | A 3 to 5 sentence rationale from the computed facts; every figure in it is checked |
| `save_scores` | code | The model's judgments, one row per request |

After the run, the « Priorisation » screen re-ranks by code on every read, with the PO's corrections and any strategy
lens, without calling the model again ([ADR-039](/core/#the-agent)). Bugs do not get a RICE score: they go to
a severity triage computed by code ([ADR-042](/core/#the-agent)).

#### Stories

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: The stories graph
  accDescr: A request is loaded; the model drafts a story; an INVEST critic reviews it and a failing story is revised, at most twice; the model estimates its points against reference stories. The graph then pauses at interrupt() for the PO, who approves, rejects or asks for a new draft. Only after approval is the story pushed to Plane as one work item.
  load[load_request]
  draft[draft<br/>model]
  critic[invest_critic<br/>model]
  revise[revise<br/>at most 2]
  estimate[estimate<br/>model]
  review[The PO reviews<br/>interrupt]
  approve[approve<br/>code]
  push[push_to_plane<br/>code, idempotent]
  plane[Plane work item]
  reject[reject]
  load --> draft --> critic --> estimate --> review
  critic -- fails --> revise --> critic
  review -- approves --> approve --> push --> plane
  review -- rejects --> reject
  review -- new draft --> draft
  class load,draft,critic,revise,estimate,approve,push,reject step
  class review po
  class plane ext
```

<figcaption>The graph stops at the PO; only an approval resumes it towards Plane.</figcaption>
</figure>

- **The pause is real.** `review` holds an `interrupt()` and nothing else. While it waits, the thread is checkpointed
  in Postgres: it survives a restart, and the PO's answer resumes it later
  ([ADR-008](/core/#the-agent), [ADR-038](/core/#the-agent)).
- **The PO edits words, not proof.** On approval the PO's edited text is kept, but the evidence ids stay as code set
  them.
- **One story, one work item.** The push carries an external source and id (`story-<id>`); it looks the item up first,
  and Plane's 409 on a duplicate gives back the existing one. A crash and a re-run never create a second item. The
  approved story is also exported as Markdown to storage.
- **Aids never block.** A critique, a revision or an estimate that fails is recorded on the story, which still reaches
  the PO without that aid ([ADR-044](/core/#the-agent)). A request that is mostly bugs is refused: bugs go to
  triage, not into stories.

#### The assistant

The chat is a small hand-written loop rather than a prebuilt agent, so every call goes through the same LLM layer and
code checks sit inside the loop ([ADR-045](/core/#the-agent)):
`prepare` → `agent` ⇄ `tools` (one tool per round, at most 4 rounds) → `answer`.

- **`prepare`** (code) adds the PO's message and trusted notes (the page, the selection, where each story of the
  conversation stands), then fetches the objects the message names, such as « demande 34 » or « #397 », before the
  model is asked anything ([ADR-054](/core/#the-agent)).
- **`agent`** (model) picks one tool with native tool calling; its arguments are validated by code, with one retry on
  an invalid call.
- **`tools`** (code) runs the tool and wraps its result as delimited data.
- **`answer`** (model) writes a structured answer, streamed to the screen. Code refuses a reference the tools did not
  show and a figure the model did not read; one retry, then a code-written answer that lists what the tools found.

It has 13 tools: 12 that only read (search and count feedback, themes, ranking, any object by reference, the backlog,
the Cadenza wiki, this documentation site, the product's modules, the accounts, the bug triage, the method's rules)
and `draft_story`, which starts the stories graph. `draft_story` runs only when the PO's own message asks for a story,
at most once per turn. **There is no Plane tool**: a story reaches Plane only through the stories graph's pause.

#### Outside René

Two more graphs live in the API as developer tools, never called by René: the feedback generator, which writes more
fictional feedback ([ADR-050](/core/#the-simulated-environment)), and the question-set writer, which drafts
questions to evaluate the assistant. Both are run from the [Console](/console/).
