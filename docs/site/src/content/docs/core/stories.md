---
title: "The story graph"
description: "How the story graph drafts, checks and revises a story, pauses for review, and pushes the approved story to Plane."
sidebar:
  order: 80
---

This page describes the `stories` graph: how one request becomes a user story, how the graph stops for the PO, and how an approved story becomes one work item in Plane. It also covers the batch graph that drafts the top of the plan. It is written for developers and technical reviewers. The model drafts, critiques and estimates; code selects the evidence, decides the loops, builds the Plane payload and is the only way to Plane.

A **story** is a user story drafted from a request: a three-part sentence, a problem, and 2 to 5 acceptance criteria in Gherkin, checked against the INVEST criteria and estimated in points.

## The story graph

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: The story graph
  accDescr: A request is loaded and the model drafts a story. An INVEST critic reviews it; a failing story is revised at most twice. The model estimates the points. The graph then stops at review, an interrupt, for the PO, who approves, rejects or asks for a new draft. Only an approval continues: the story is approved, pushed to Plane as one work item, and exported as Markdown.
  load[load_request]
  draft[draft<br/>model]
  critic[invest_critic<br/>model]
  revise[revise<br/>at most 2]
  estimate[estimate<br/>model]
  review[The PO reviews<br/>review, interrupt]
  approve[approve]
  push[push_to_plane]
  plane[Plane work item]
  load --> draft --> critic --> estimate --> review
  critic -- fails --> revise --> critic
  review -- approves --> approve --> push --> plane
  review -- new draft --> draft
  review -- rejects --> stop[reject]
  class load,draft,critic,revise,estimate,approve,push,stop step
  class review po
  class plane ext
```

<figcaption>The graph stops at the PO; only an approval resumes it towards Plane. After the push, `export` writes the Markdown copy.</figcaption>
</figure>

| Step | Who | What it does |
|---|---|---|
| `load_request` | code | Builds the draft's input from the request: its needs, most telling first by distance to the request's centroid, never a flagged feedback's, at most 8. A request that is a bug is refused, since bugs go to triage; a request with no need left to show is refused, since a story needs evidence |
| `draft`, `revise` | model | The story and its revision; both go through the same code checks, so a revision can only cite what a draft could |
| `invest_critic` | model | Six fixed fields, one per INVEST letter, each a level (ok, fragile or ko), a reason and a fix. A fragile or ko level needs a fix; code decides whether the story passed |
| `estimate` | model | Fibonacci points against the team's five reference stories; code checks that the comparisons agree with the points, and marks a story above 13 points for splitting |
| `review` | the PO | `interrupt()` and nothing else |
| `approve` | code | Keeps the PO's edited words, and the evidence ids exactly as code set them |
| `push_to_plane` | code | The Plane work item, idempotent |
| `export` | code | The Markdown copy in storage, best effort |
| `reject` | code | Marks the story rejected |

The pause is real: the thread is checkpointed in Postgres, so a restart does not lose it, and the PO's answer resumes the same thread. A critique, a revision or an estimate that fails is recorded on the story, which still reaches the PO without that aid. Only a thread that passed `approve` can reach the push, so the PO's decision is the only road to Plane.

`POST /stories/draft` drafts synchronously and answers when the graph is paused at the review (3 model calls when the first critique passes, 7 at worst). One draft per request at a time: a request with a draft running joins it, and one with a draft waiting returns that draft, whoever asked (the page, the assistant or a batch). `POST /stories/{id}/resume` takes the PO's `approve`, `reject` or `regenerate`; a story can be decided only while it waits.

## Batch

`draft_stories` drafts the top N features of the plan (5 by default, up to 20), each through its own `stories` thread, each waiting for the PO. The batch approves nothing and writes nothing to Plane.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: The batch graph
  accDescr: Code selects the features of the current plan inside the horizon, skipping those that cannot or should not be drafted. It then drafts one request per pass, and stops when the list is done or the model is lost, and writes a report. Each drafted story waits for the PO in its own thread.
  select[select_requests]
  each[draft_each<br/>one request a pass]
  report[report]
  select --> each
  each --> each
  each --> report
  select --> report
  class select,each,report step
```

<figcaption>The batch fills the review queue; the PO approves each story on its own thread.</figcaption>
</figure>

`select_requests` takes the plan's features, in plan order, inside the horizon (never Won't), and skips each request with a reason, the first that holds in this order: a bug, a draft in flight, a story waiting, approved or pushed (`has_story`), a match to a backlog work item (`in_backlog`), a story the PO rejected (unless asked to include it). A re-run after a crash drafts only what is missing. A story failing is recorded on its line and the loop goes on; a model that cannot be reached stops the loop, since the next requests would only wait for the same timeout. The batch runs in the background as its own run (`POST /stories/batch`, 202), and is refused while another run that uses the model is open.

## Push and retry

The payload is built by one function, `plane_payload`, which also builds the preview the PO sees before approving, so the PO sees exactly what Plane will receive.

- **One story, one work item.** The push carries `external_source = po-copilot` and `external_id = story-<id>`. It looks the item up by that pair first, and Plane's 409 answer to a racing create is handled by looking it up again. A crash and a re-run never create a second item.
- **A failed push** is recorded on the story as `push_error`, and the story stays approved. `POST /stories/{id}/push` retries on the same thread, resuming from the node that failed, so a retry needs no new decision and can never bypass `approve`.
- **The export** copies the approved story as Markdown to `exports/stories/` in storage; a storage failure never undoes a push.

## Plane payload

| Field | Source |
|---|---|
| Title | The story's title |
| Description | The story rendered as HTML, with a « Pourquoi » section holding the problem, the statements of the cited needs and links to the feedback by key; no customer quote and no customer name |
| Priority | From the request's MoSCoW category: Must high, Should medium, Could low, Won't or no plan none |
| Labels | `rené` and the story's module, the module most of the cited needs name, as the backlog's own labels are written; found or created by name |
| Parent | The Plane work item the request matched, when it matched one |
| `external_source`, `external_id` | `po-copilot`, `story-<id>` |
| Estimate line | A line stating the story's estimate |

Once pushed, the story keeps the work item's id; its reference and page come from the backlog snapshot, which is null while Plane cannot be read.

## Related

- [The prioritize graph and the plan](/core/prioritization/): where the batch takes its requests.
- [Connectors](/core/connectors/): the Plane client and its idempotent writes.
- [Trust](/core/trust/): why Plane is written only after the PO decides.
- [Stories](/method/stories/): the INVEST checks and the approval step as a method.
