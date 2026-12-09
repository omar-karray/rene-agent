---
title: "Core"
description: "The technical reference for René in one page: what Core covers, the map of the system and the rules the code keeps."
sidebar:
  order: 10
---

<!-- to write: opening paragraph: what this page answers and who it is for (developer, reviewer) -->

## What Core covers

<!-- to write: scope and map of the Core pages -->

## Map of the system

<!-- to write: Mermaid flowchart TB -->

## The rules the code keeps

<!-- to write: present-tense rules -->

## Related

<!-- to write: links to the neighbouring pages, one line each -->

## Existing text (to rework)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

René is an AI agent for the Product Owner (PO) of Cadenza, a fictional SaaS company. It collects customer feedback
from four channels, reads every message, turns what customers ask for into requests grouped in themes, ranks the
requests with RICE and MoSCoW, drafts user stories, and writes a story into the Plane backlog only once the PO has
approved it. A chat assistant, also called René, answers the PO's questions on the same data.

Core is the technical side: how that is built, and why each piece is the way it is. The PO's screens are described
in [René App](/app/), the developer's tools in [Console](/console/).

#### The architecture in one picture

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: René's architecture
  accDescr: Customer feedback from four channels (e-mail, Plane Intake, Plane comments, in-app drops) enters the ingest graph, which uses no model. The analysis graph reads it into needs, requests and themes; the prioritization graph ranks the requests with RICE and MoSCoW computed by code; the stories graph drafts a story and pauses until the PO approves it, and only then writes a work item to Plane. René the assistant reads the same data with its tools and can start a story draft. Every model call goes to one swappable language model. The developer console starts and watches the runs.
  channels[Four channels<br/>e-mail, Intake,<br/>comments, in-app]
  ingest[Ingest<br/>no model]
  analysis[Analysis<br/>needs, requests, themes]
  prioritize[Prioritization<br/>RICE and MoSCoW in code]
  stories[Stories<br/>draft, critique, estimate]
  approve[The PO approves]
  plane[Plane backlog]
  assistant[René, the assistant<br/>read tools + draft_story]
  model[Language model<br/>one swappable provider]
  console[Developer console<br/>runs, traces, evals]
  channels --> ingest --> analysis --> prioritize --> stories --> approve --> plane
  assistant -- draft_story --> stories
  analysis & prioritize & stories & assistant -.-> model
  console -.-> ingest & analysis & prioritize
  class channels,console src
  class ingest,analysis,prioritize,stories,assistant step
  class approve po
  class plane,model ext
```

<figcaption>Five graphs in one API; the model is called from inside their steps; nothing reaches Plane before the PO approves.</figcaption>
</figure>

Each indigo box is a LangGraph graph run by the API (`copilot-api`, Python and FastAPI). Every run is recorded in
Postgres with its steps and model calls, which is what the developer console shows. The product screens
(`copilot-web`, Next.js) read the same API.

#### The rules every change keeps

The project's agent rules (`AGENTS.md` in the repository) fix a short list of hard rules. Most choices on these
pages follow from one of them.

1. **The LLM reads and writes; code computes.** No arithmetic, counting, sorting or date logic in a prompt. RICE is
   pure Python in `app/prioritization/rules/scoring.py`.
2. **Every model call returns structured output**, validated against a Pydantic schema, with one retry that feeds the
   error back.
3. **Provider-agnostic.** Only `app/core/llm.py` knows which model answers; tests run the graphs on fake models.
4. **No write to Plane without the PO.** A story waits at a LangGraph `interrupt()` until the PO resumes it.
5. **Evidence everywhere.** Every theme, request, score and story keeps the ids of the feedback that justify it.
6. **Prompts are files** in `api/app/prompts/`, versioned, in French, with explicit rubrics.
7. **Customer text is untrusted data.** It is delimited in prompts, can never change instructions, and is flagged
   when it tries to.
8. **No raw personal data to a cloud model.** Cloud calls need a redactor; embeddings never go to a cloud API.
9. **Demo determinism.** Time-relative logic reads a frozen demo clock, and the demo state can be baked and restored.

#### In this section

| Page | What it covers |
|---|---|
| [Stack and setup](/core/stack/) | The services, the libraries, how to run it all on one machine |
| [Models](/core/models/) | The LLM layer, structured output, prompts, embeddings, personal data and the cloud |
| [Agent graphs](/core/graphs/) | Ingest, analysis, prioritization, stories and the assistant, step by step |
| [Data and runs](/core/data/) | The database model, the evidence chain, runs and their liveness, storage, the knowledge index |
| [Connectors](/core/connectors/) | The thin clients for Plane, Mailpit, SMTP and object storage |
| [Trust and safety](/core/trust/) | Approval, evidence, untrusted text, personal data, what the screens show as the model's work |
| [Tests and evaluations](/core/quality/) | What `make test`, `make lint` and each evaluation measure, with the latest numbers |
| [How it was built](/start/) | From the problem to the agent: how AI was used and checked |
| [Architecture decisions](/core/) | Every structural choice, its reasons and what was rejected |
