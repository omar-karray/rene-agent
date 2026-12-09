# René, the Product Owners' copilot

[![CI](https://github.com/omar-karray/thiga-po-copilot/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/omar-karray/thiga-po-copilot/actions/workflows/ci.yml)
[![Docs](https://img.shields.io/badge/docs-rene--docs-0b7285)](https://rene-docs.ok-demo.workers.dev)
![Status](https://img.shields.io/badge/status-public%20beta-7048e8)

René is an AI agent for the Product Owner of a SaaS. It reads customer feedback from every channel, groups it into
requests and themes, ranks them with RICE and MoSCoW into a plan, and drafts user stories that reach the backlog
(Plane) **only after the PO approves them**. Built for the Thiga *AI Product Builder* test.

**[Documentation](https://rene-docs.ok-demo.workers.dev)** (English and French) ·
**[Cadenza wiki](https://cadenza-wiki.ok-demo.workers.dev)** (the fictional company René works for) ·
the hosted beta is open to reviewers on invitation.

<!-- Screenshots of René go here (dashboard, prioritization, a story, the chat). -->

## What René does

| | |
|---|---|
| **Read** | Every e-mail, intake and Plane comment becomes the needs it holds, with the customer's own words as evidence. A message that tries to instruct the AI is flagged, never obeyed. |
| **Group** | Needs that say the same thing become requests; requests become themes, with their trend. Each need is checked against the product documentation: known limit, existing feature or new. |
| **Rank** | Code scores every feature request (RICE), sorts it into MoSCoW within the sprint capacity and lays out a plan over the next sprints, bugs in their own reserve. Every rank has its reason. |
| **Write** | René drafts the user story, its acceptance criteria and its estimate. The PO reviews it; only an approval creates the work item in Plane. |

A chat assistant, also René, answers on every screen from the same data, cites its sources, proposes changes the PO
decides on, and runs guided skills (`/analyser`, `/organiser`, `/point`).

## How it is built

```mermaid
flowchart LR
  subgraph sources [Feedback]
    mail[E-mail · Mailpit]
    plane_in[Intake and comments · Plane]
  end
  subgraph rene [René]
    graphs[LangGraph graphs<br/>analysis · prioritization · stories · chat]
    rules[Rules in code<br/>RICE · MoSCoW · capacity · triage]
    db[(Postgres + pgvector)]
  end
  llm[Model server<br/>self-hosted or Mistral API]
  po((Product Owner))
  backlog[Plane backlog]
  sources --> graphs
  graphs <--> llm
  graphs --> rules --> db
  graphs --> db
  db --> po
  po -- approves --> backlog
```

Five rules hold everywhere:

- **The model reads and writes; code computes.** No arithmetic, counting or sorting in a prompt: RICE, MoSCoW and the plan are pure, tested functions.
- **Every model call has a schema.** Structured output, validated, with one retry that feeds the error back.
- **Any OpenAI-compatible model server.** A self-hosted model by default (Gemma 4 on a Mac mini today), Mistral as the cloud option; anything sent to the cloud is pseudonymised first, and embeddings never leave the stack.
- **Evidence everywhere.** Every theme, score and story keeps the ids of the feedback that justify it.
- **Nothing reaches Plane without the PO.** Writes go through a LangGraph `interrupt()` that only the PO resumes.

**Stack:** Python 3.12, FastAPI, LangGraph, SQLAlchemy and Alembic, Postgres with pgvector · Next.js 16, React 19,
Tailwind, shadcn/ui · Plane (self-hosted), Mailpit, silo (S3) · Traefik, Docker Compose · Astro Starlight for the docs.
The reasons behind each choice are in [`docs/DECISIONS.md`](docs/DECISIONS.md).

## Run it

Prerequisites: Docker with **≥ 16 GB memory** (Plane is heavy), `make`, [`uv`](https://docs.astral.sh/uv/),
`openssl`, port 80 free on 127.0.0.1, and an OpenAI-compatible model server (LM Studio, llama.cpp, Ollama, vLLM) or
a Mistral API key.

```bash
git clone https://github.com/omar-karray/thiga-po-copilot.git && cd thiga-po-copilot
make setup        # secrets, the whole stack, Plane configured with no click; ~10 min the first time
```

Then set the model server in `.env` (`LOCAL_LLM_URL`, `LOCAL_LLM_MODEL`, or `MISTRAL_API_KEY`) and run
`make llm-check`. René is at http://copilot.localhost, the console at http://copilot.localhost/console, Plane at
http://plane.localhost, Mailpit at http://mail.localhost. `make help` lists every target.

## Quality

- `make test`: about 5,000 offline tests (domain rules, graphs on fake models, API, connectors on recorded fixtures).
- `make eval PROVIDER=local|mistral`: each model step measured on a gold set; René's chat benched question by question in the console.
- `make lint`: ruff, mypy, eslint, tsc, and a docs lint that blocks secrets, private addresses and real e-mails from the public sites.
- CI runs lint, tests and both doc sites on every push; CD deploys `main` to the server after CI passes, with a database dump and an automatic rollback.

## Repository

| Path | Content |
|---|---|
| [`api/`](api/) | FastAPI and LangGraph backend: analysis, prioritization, stories, the assistant, connectors |
| [`web/`](web/) | Next.js app (French by default, English switch) and the developer console |
| [`seed/`](seed/) | The fictional company Cadenza: customers, feedback, wiki, backlog |
| [`evals/`](evals/) | Gold sets and evaluation runners |
| [`infra/`](infra/) | Compose services, production overlay, deploy, backup and restore scripts |
| [`docs/`](docs/) | Architecture, decisions (ADRs), the build journal; [`docs/site/`](docs/site/) is the documentation site |

How it was built, step by step, with what was checked and what changed course: [`docs/JOURNAL.md`](docs/JOURNAL.md).

## About

Designed and built by Omar Karray. Cadenza, its customers, people and data are invented; every e-mail address uses
the reserved `.test` domain.
