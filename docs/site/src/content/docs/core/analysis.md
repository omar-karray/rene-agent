---
title: "The analysis graph"
description: "How the analyze graph and its subgraphs read, ground and group feedback into requests and themes, and how guided analysis works."
sidebar:
  order: 60
---

This page describes how René turns stored feedback into needs, requests and themes: the `analyze` graph with its four stages, and the guided analysis graph that does the same one feedback at a time with the PO deciding. It is written for developers and technical reviewers. The model reads and writes; code checks every quote, groups by vectors and counts.

The unit of analysis is the **need**: one thing the product should do or stop doing, read in one feedback, with its own verbatim quotes and its own vector. A feedback may hold several needs, so a message asking for two things feeds two requests. A **request** is a feature or a bug that one or more needs ask for; a **theme** is a group of related requests. A feedback reaches a request or a theme only through its needs.

## The analyze graph

`analyze` is one run, with one run id and one trace, whose nodes are four compiled stages. A stage that stops (the provider, the model server or the wiki index is unreachable) ends the run: nothing is grouped on a partial set.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: The analyze graph
  accDescr: Unread feedback goes through four stages in order. Reading turns each feedback into needs. Grounding judges each need against the Cadenza wiki. Planning groups open needs into requests and matches them to the Plane backlog. Grouping puts requests into themes and names them. Any stage that stops ends the run.
  feedback[Unread feedback]
  read[read_new_feedback<br/>needs, checked, embedded]
  ground[ground_needs<br/>judged against the wiki]
  plan[plan_requests<br/>requests, matched to the backlog]
  themes[group_themes<br/>themes, named]
  feedback --> read --> ground --> plan --> themes
  class feedback src
  class read,ground,plan,themes step
```

<figcaption>Four stages in order; each runs alone too, and a stop ends the run so nothing is grouped on a partial set.</figcaption>
</figure>

`POST /analysis/run` and `make analysis` start the graph. When an analysis ends having created or changed requests, a prioritization run starts after it. A run whose inputs are unchanged groups nothing and calls no model.

## Reading

Steps: `load_unread_feedback`, `read_feedback` (model), `check_readings` (code), `embed_needs` (model server), `save_readings`, repeated chunk by chunk of 25 feedback.

- One model call per feedback. The model returns 0 to 6 needs. Each need has 1 to 3 quotes copied from the text, a short statement in French, a kind (`feature` or `bug`) and the Cadenza module it concerns; the feedback also gets a language, a sentiment, an urgency and a flag when it tries to instruct the model. A feedback with no need gets a nature instead: question, praise or other.
- Code then checks the answer against the text. A need none of whose quotes is a copy of the customer's words is refused and fed back in the one retry. A single quote that is not a copy is dropped and counted. Needs with the same statement are merged, and a module that is not in the catalogue is cleared.
- Each need is embedded from its statement and quotes, and each feedback from its own text, on the model server. A comment under a Plane work item is read with that item's title as delimited context, since « Pareil chez nous » names no subject of its own.
- An item that stays invalid after the retry remains unread for the next run. If the model server is off, the readings are saved without vectors and the run stops before grouping.

A feedback the PO's changes froze (see [Changes and undo](/core/changes/)) is never read again.

## Grounding

Steps: `load_ungrounded_needs`, `retrieve_sections`, `judge_needs` (model), `save_groundings`.

**Grounding** checks each need against Cadenza's documentation. Code embeds the need as a query and retrieves its 4 nearest wiki sections, from the French wiki only. The model judges the need against those sections and returns one verdict:

| Verdict | Meaning | Becomes a request |
|---|---|---|
| `exists` | The documentation says the capability exists | no |
| `shipped` | A release note says it is delivered | no |
| `known_limit` | The documentation lists it as a known limit | yes, as a feature |
| `defect` | A documented capability that fails | yes, as a bug |
| `new` | Nothing in the documentation | yes |

A need whose best section scores below a floor of 0.45 is decided by code with no model call: `defect` when it was read as a bug, else `new`. The floor only spares calls; the model still judges anything above it. Each verdict keeps the ids of the sections it rests on. Grounding also re-derives the feedback's own kind: a feedback whose every need the documentation answers reads as a question.

## Requests

Steps: `load_open_needs`, `attach_to_requests`, `group_new_needs`, `write_requests` (model), `match_to_backlog` (code shortlist, model judge), `save_requests`.

- An open need is a need with a vector, no request, and a verdict that asks for something (`known_limit`, `defect`, `new`).
- `attach_to_requests` (code): an open need joins the saved request of its kind that clustering would have merged it into, which keeps the request's title while its evidence grows.
- `group_new_needs` (code): the rest are grouped per kind by average-linkage clustering on cosine distance, stopped at 0.395.
- `write_requests` (model): one call per group writes the request from all its statements. A group of low cohesion (below 0.85) is shown to the model as buckets of near-identical needs, and the model partitions it into 1 to 4 requests; code checks the partition covers every bucket exactly once, and completes it if the retry fails.
- `match_to_backlog`: code shortlists the 5 Plane work items closest to the request above a similarity of 0.60, plus the item a comment sits under; the model judges how each candidate relates to the need; code decides. The result and its reasons are stored with the request. If Plane is unreachable, the requests are saved unchecked and the next run matches them.

A flagged feedback's text never reaches a prompt; its needs are placed by code in the nearest written request.

## Themes

Steps: `load_unthemed_requests`, `assign_to_themes`, `group_new_themes`, `name_themes` (model), `save_themes`.

- `assign_to_themes` (code): a request joins the saved theme clustering would have merged it into (similarity at least 0.78); the theme keeps its name, the PO's included.
- `group_new_themes` (code): the rest, all kinds together, by average linkage at distance 0.22. A group needs at least 2 requests or 4 feedback, or its requests stay unthemed for the next run.
- `name_themes` (model): one call per new group writes a label, a summary and 1 to 4 user problems. Code checks that the label differs from the others and holds no figure the model was not given; a group still unnamed after the retry is not saved.
- `save_themes`: one transaction writes the themes, each request's theme and the derived feedback-to-theme links.

A theme is its row id, so ids, names and links survive new data.

## Guided analysis graph

The guided analysis places new feedback one at a time with the PO deciding each placement. It reads the same way and uses the same stages on one feedback, but the grouping is a proposal per feedback instead of a batch run.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: The guided analysis graph
  accDescr: The queue of unread feedback is loaded and the next feedback is picked. It is read, grounded and its needs placed. Each placement becomes a proposal; the PO decides it, and the graph goes to the next proposal or the next feedback. The PO can pause the session, and it also pauses when the model server stops answering.
  queue[load_queue<br/>pick_feedback]
  read[read_feedback<br/>ground_needs]
  place[place_needs<br/>propose_placement]
  decide[The PO decides<br/>await_decision]
  apply[apply_decision]
  pause[pause_session]
  queue --> read --> place --> decide --> apply
  apply --> place
  apply --> queue
  read -.-> pause
  apply -.-> pause
  class queue,read,place,apply step
  class decide,pause po
```

<figcaption>Each placement waits for the PO at an interrupt; a pause resumes where it stopped.</figcaption>
</figure>

- `load_queue` and `pick_feedback` (code) list the unread feedback, oldest first, and take the next; feedback with nothing to propose is passed over, at most 3 in one step before the session pauses and the panel resumes it.
- `read_feedback` and `ground_needs` run the stages above on that one feedback, with the same prompts, checks and retries.
- `place_needs` (code, and the model for a new request) turns the feedback's open needs into drafts: a need into a saved request, or a new request written by the model.
- `propose_placement` writes the next draft as a proposal through the changes service.
- `await_decision` is an `interrupt()` and nothing else. `apply_decision` applies the PO's choice (apply, edit a new request's title, ignore), passes the rest of the feedback, or pauses.
- `pause_session` is an `interrupt()` that « Reprendre » resumes where the session stopped.

Only `apply_decision` writes data the PO shapes, and only on her resume. The model never resumes anything: the panel's buttons do, and the chat's messages that code reads. Routes: `GET /analysis/guided`, `POST /analysis/guided/start`, `/decision` and `/resume`.

## Constants

| Constant | Value | Where |
|---|---|---|
| Feedback per chunk | 25 | `analysis/context.py` |
| Needs per feedback, quotes per need | 0 to 6, 1 to 3 | `analysis/reading/schema.py` |
| Wiki sections per need, similarity floor | 4, 0.45 | `analysis/grounding/retrieve.py` |
| Need grouping distance, attach similarity | 0.395, 0.605 | `analysis/requests/group.py` |
| Cohesion below which the model partitions a group | 0.85 | `analysis/requests/group.py` |
| Backlog shortlist size and floor | 5, 0.60 | `domain/requests.py` |
| Theme grouping distance, attach similarity | 0.22, 0.78 | `analysis/themes/group.py` |
| Minimum feedback for a theme | 4 | `domain/clustering.py` |
| Feedback passed over in one guided step | 3 | `analysis/guided/graph.py` |

## Related

- [Ingest](/core/ingest/): where the unread feedback comes from.
- [The prioritize graph and the plan](/core/prioritization/): what ranks the requests next.
- [Knowledge index](/core/knowledge/): the search grounding reads through.
- [Changes and undo](/core/changes/): how the PO's changes interact with a new run.
- [Understanding feedback](/method/understanding-feedback/): the same flow explained as a method.
