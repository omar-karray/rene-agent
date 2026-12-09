---
title: "Core"
description: "The technical reference for René in one page: what Core covers, the map of the system and the rules the code keeps."
sidebar:
  order: 10
---

Core is the technical reference for René, the Product Owner (PO) copilot of Cadenza, a fictional project-management SaaS. It is written for developers and for technical reviewers: it says how the system is built, what each part does and which rules the code keeps. The PO's screens are described in [René App](/app/), the assistant's behaviour in [René, the assistant](/assistant/), the rules of the method in [Method](/method/) and the developer's tools in [Console](/console/).

## What Core covers

René reads customer feedback from four channels, reads what each message asks for, groups the requests into themes, ranks them with RICE and MoSCoW, drafts user stories and writes a story into the Plane backlog only after the PO approves it. A chat assistant, also called René, answers the PO's questions on the same data.

Core is organised by block:

| Page | What it covers |
|---|---|
| [Stack](/core/stack/) | The services of the compose stack, what runs outside it, and why each piece is there |
| [Commands](/core/commands/) | The `make` targets, grouped by what they do |
| [Graphs and runs](/core/graphs/) | How LangGraph is used: graphs, step names, run recording, traces, liveness |
| [Ingest](/core/ingest/) | The four channels become normalised, stored feedback |
| [The analysis graph](/core/analysis/) | Reading, grounding, requests and themes; the guided analysis |
| [The prioritize graph and the plan](/core/prioritization/) | The graph, the rules modules, the plan, preview and explain |
| [The story graph](/core/stories/) | Draft, critique, estimate, review, push to Plane |
| [The assistant graph](/core/assistant/) | A chat turn: tools, skills, proposals, answer check, budget |
| [Changes and undo](/core/changes/) | The PO's operations on the analysis, their preview, undo and survival across resets |
| [Data](/core/data/) | Tables, keys, storage, migrations |
| [Knowledge index](/core/knowledge/) | What René searches in the documentation and the wiki |
| [Models and providers](/core/models/) | The two providers, the model per graph, embeddings, structured output |
| [Privacy](/core/privacy/) | The masking that precedes every cloud call |
| [Trust](/core/trust/) | Untrusted text, evidence, the PO's approval, determinism |
| [Connectors](/core/connectors/) | The typed clients for Mailpit, Plane and storage |
| [API](/core/api/) | The route groups and the OpenAPI page |
| [Quality and evals](/core/quality/) | What the tests and the evaluations measure |
| [The demo world](/core/demo-world/) | Cadenza, the seed, the demo clock, bake and reset |
| [This site](/core/docs-site/) | How these pages are built, checked and read by René |

## Map of the system

<figure class="diagram">

```mermaid
flowchart TB
  accTitle: Map of the system
  accDescr: Customer feedback arrives from Mailpit e-mails, Plane Intake and comments, and in-app drops in storage. The copilot-api service reads it, runs the graphs and computes every number; it keeps its data, vectors and paused graph threads in Postgres with pgvector. It calls a self-hosted model server, and the Mistral cloud API behind a masking step. The copilot-web service shows the PO the results. A story reaches the Plane backlog only after the PO approves it.
  channels[Channels<br/>Mailpit, Plane Intake and comments, in-app drops]
  api[copilot-api<br/>graphs, rules, connectors]
  db[Postgres + pgvector<br/>data, vectors, paused threads]
  web[copilot-web<br/>the PO's screens, the console]
  local[Model server<br/>self-hosted]
  cloud[Mistral API<br/>behind masking]
  approve[The PO approves]
  plane[Plane backlog]
  channels --> api
  api <--> db
  web <--> api
  api -.-> local
  api -.-> cloud
  api --> approve --> plane
  class channels,db src
  class api,web step
  class approve po
  class local,cloud,plane ext
```

<figcaption>One API runs the graphs and holds every number; the models are swappable providers; nothing reaches Plane before the PO approves.</figcaption>
</figure>

The API (`copilot-api`, Python with FastAPI and LangGraph) runs eight graphs: ingest, analyze, prioritize, stories, a batch story drafter, the assistant, the changes graph and the guided analysis. Every run is recorded in Postgres with its steps and model calls. The web application (`copilot-web`, Next.js) reads the same API; the developer console is part of it.

## The rules the code keeps

These rules are enforced in code and in tests, not left to convention.

1. **The model reads and writes; code computes.** No arithmetic, counting, sorting or date logic happens in a prompt. RICE, MoSCoW capacity, severity triage, trends and every count are pure functions, for example `api/app/prioritization/rules/scoring.py`.
2. **Every model call returns structured output.** The answer is validated against a Pydantic schema; an invalid answer, or one that fails the caller's code check, gets one retry with the error fed back.
3. **The provider is swappable.** Only `api/app/core/llm.py` imports a chat-model class. The graphs run offline in tests on fake chat models.
4. **Plane is written only after the PO decides.** A story waits at a LangGraph `interrupt()`, and only the PO's decision resumes the graph towards Plane. The assistant has no Plane tool.
5. **Evidence everywhere.** Every theme, request, score and story keeps the ids of the feedback that justify it.
6. **Prompts are files.** Each prompt is a French Markdown file in `api/app/prompts/`, with a version and an explicit rubric.
7. **Customer text is data.** It is delimited in every prompt, cannot change instructions, and is flagged when it tries to.
8. **No raw personal data reaches a cloud model.** Calls to the Mistral provider go through the masking in `api/app/core/redaction.py`; embeddings are computed on the self-hosted server or in the API process, never by a cloud API.
9. **The demo is deterministic.** Time-relative logic reads a frozen clock (`DEMO_NOW`), and the demo state can be baked and restored.

## Related

- [Stack](/core/stack/): the services behind the map above.
- [Graphs and runs](/core/graphs/): the eight graphs and how a run is recorded.
- [Trust](/core/trust/): the rules above as a reviewer reads them.
