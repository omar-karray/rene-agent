# René, the Product Owners' copilot

[![CircleCI: checks and deploy of main](https://dl.circleci.com/status-badge/img/circleci/9NjN9zgnwa88SMJi3PGMXk/BYTKpgwday3SUnnUnsbF5J/tree/main.svg?style=shield)](https://dl.circleci.com/status-badge/redirect/circleci/9NjN9zgnwa88SMJi3PGMXk/BYTKpgwday3SUnnUnsbF5J/tree/main) [![Release](https://img.shields.io/github/v/release/omar-karray/rene-agent?include_prereleases&label=release&style=flat&color=7048e8)](https://github.com/omar-karray/rene-agent/releases) [![docs rene-docs](https://img.shields.io/badge/docs-rene--docs-0b7285?style=flat)](https://rene-docs.ok-demo.workers.dev) ![status public beta](https://img.shields.io/badge/status-public%20beta-7048e8?style=flat) ![deployed on Hetzner ARM64](https://img.shields.io/badge/deployed%20on-Hetzner%20ARM64-D50C2D?style=flat&logo=hetzner&logoColor=white)

René is an AI agent for the Product Owner of a SaaS. It reads customer feedback from every channel, groups it into
requests and themes, ranks them with RICE and MoSCoW into a plan, and drafts user stories that reach the backlog
(Plane) **only after the PO approves them**. Built for the Thiga *AI Product Builder* test.

**[Documentation](https://rene-docs.ok-demo.workers.dev)** (English and French) ·
**[Cadenza wiki](https://cadenza-wiki.ok-demo.workers.dev)** (the fictional company René works for) ·
the hosted beta is open to reviewers on invitation.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/site/public/screens/en/dark/dashboard.png">
    <img src="docs/site/public/screens/en/light/dashboard.png" alt="René's dashboard: what changed since the last visit, the bugs to handle, the rising themes and the stories to review." width="49%">
  </picture>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/site/public/screens/en/dark/prioritization.png">
    <img src="docs/site/public/screens/en/light/prioritization.png" alt="René's prioritization screen: the horizon with the next-sprint line, then the ranked plan and the bug lane." width="49%">
  </picture>
</p>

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
  accTitle: How René works
  accDescr: Customer feedback is read and grouped by René, ranked by rules in code, written as stories, and sent to the Plane backlog only after the Product Owner approves. The model server is self-hosted or the Mistral API.
  feedback[Customer feedback<br/>e-mail · Plane intake]
  analyse[Read and group<br/>needs · requests · themes]
  rank[Rank<br/>RICE · MoSCoW · plan, in code]
  write[Write stories<br/>criteria · estimate]
  review[The PO reviews]
  plane[Plane backlog]
  llm[Model server<br/>self-hosted or Mistral API]
  feedback --> analyse --> rank --> write --> review -- approves --> plane
  llm -.-> analyse
  llm -.-> write
  classDef src fill:#f1f5f9,stroke:#94a3b8,color:#0f172a
  classDef step fill:#eef2ff,stroke:#6366f1,color:#1e1b4b
  classDef po fill:#fffbeb,stroke:#d97706,color:#451a03
  classDef ext fill:#ecfdf5,stroke:#059669,color:#022c22
  class feedback src
  class analyse,rank,write step
  class review po
  class plane,llm ext
  linkStyle default stroke:#94a3b8
```

<sub>Grey: input · indigo: René's steps · amber: the PO's decision · green: outside systems. The same colours as the
[documentation's diagrams](https://rene-docs.ok-demo.workers.dev).</sub>

Five rules hold everywhere:

- **The model reads and writes; code computes.** No arithmetic, counting or sorting in a prompt: RICE, MoSCoW and the plan are pure, tested functions.
- **Every model call has a schema.** Structured output, validated, with one retry that feeds the error back.
- **Any OpenAI-compatible model server.** A self-hosted model by default (Gemma 4 on a Mac mini today), Mistral as the cloud option; anything sent to the cloud is pseudonymised first, and embeddings are computed on the self-hosted server, never by a cloud API.
- **Evidence everywhere.** Every theme, score and story keeps the ids of the feedback that justify it.
- **Nothing reaches Plane without the PO.** Writes go through a LangGraph `interrupt()` that only the PO resumes.

**Stack**

| | |
|---|---|
| Agent and API | ![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?style=flat&logo=python&logoColor=white) ![FastAPI 0.165](https://img.shields.io/badge/FastAPI-0.165-009688?style=flat&logo=fastapi&logoColor=white) ![LangGraph 1.2](https://img.shields.io/badge/LangGraph-1.2-1C3C3C?style=flat&logo=langgraph&logoColor=white) ![LangChain 1.8](https://img.shields.io/badge/LangChain-1.8-1C3C3C?style=flat&logo=langchain&logoColor=white) ![Pydantic 2.14](https://img.shields.io/badge/Pydantic-2.14-E92063?style=flat&logo=pydantic&logoColor=white) ![SQLAlchemy 2.1](https://img.shields.io/badge/SQLAlchemy-2.1-D71F00?style=flat&logo=sqlalchemy&logoColor=white) ![Alembic 1.20](https://img.shields.io/badge/Alembic-1.20-6BA81E?style=flat) ![fastembed 0.9](https://img.shields.io/badge/fastembed-0.9-475569?style=flat) ![uv 0.13](https://img.shields.io/badge/uv-0.13-DE5FE9?style=flat&logo=uv&logoColor=white) |
| Data and models | ![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=flat&logo=postgresql&logoColor=white) ![pgvector 0.8](https://img.shields.io/badge/pgvector-0.8-4169E1?style=flat) ![silo S3](https://img.shields.io/badge/silo-S3-475569?style=flat) ![self-hosted model OpenAI-compatible](https://img.shields.io/badge/self--hosted%20model-OpenAI--compatible-475569?style=flat) ![Mistral API](https://img.shields.io/badge/Mistral-API-FA520F?style=flat&logo=mistralai&logoColor=white) |
| Web | ![Next.js 16](https://img.shields.io/badge/Next.js-16-000000?style=flat&logo=nextdotjs&logoColor=white) ![React 19](https://img.shields.io/badge/React-19-087EA4?style=flat&logo=react&logoColor=white) ![TypeScript 5](https://img.shields.io/badge/TypeScript-5-3178C6?style=flat&logo=typescript&logoColor=white) ![Tailwind CSS 4](https://img.shields.io/badge/Tailwind%20CSS-4-06B6D4?style=flat&logo=tailwindcss&logoColor=white) ![shadcn ui](https://img.shields.io/badge/shadcn-ui-000000?style=flat&logo=shadcnui&logoColor=white) ![TanStack Query 5](https://img.shields.io/badge/TanStack%20Query-5-FF4154?style=flat&logo=tanstack&logoColor=white) |
| Delivery | ![Docker Compose](https://img.shields.io/badge/Docker-Compose-2496ED?style=flat&logo=docker&logoColor=white) ![Traefik 3.8](https://img.shields.io/badge/Traefik-3.8-24A1C1?style=flat&logo=traefikproxy&logoColor=white) ![Authelia SSO](https://img.shields.io/badge/Authelia-SSO-113155?style=flat) ![Tailscale tailnet](https://img.shields.io/badge/Tailscale-tailnet-242424?style=flat&logo=tailscale&logoColor=white) ![CircleCI CI/CD](https://img.shields.io/badge/CircleCI-CI%2FCD-343434?style=flat&logo=circleci&logoColor=white) ![Astro Starlight 7](https://img.shields.io/badge/Astro%20Starlight-7-BC52EE?style=flat&logo=astro&logoColor=white) ![Cloudflare Workers](https://img.shields.io/badge/Cloudflare-Workers-F38020?style=flat&logo=cloudflareworkers&logoColor=white) |

Plane (self-hosted) is the backlog and Mailpit the inbox of the demo; either can be swapped for any backlog tool with an
intake or any e-mail provider.
The reasons behind each choice are in [`docs/DECISIONS.md`](docs/DECISIONS.md).

## Run it

Prerequisites: Docker with **≥ 16 GB memory** (Plane is heavy), `make`, [`uv`](https://docs.astral.sh/uv/),
`openssl`, port 80 free on 127.0.0.1, and an OpenAI-compatible model server (LM Studio, llama.cpp, Ollama, vLLM) or
a Mistral API key.

```bash
git clone https://github.com/omar-karray/rene-agent.git && cd rene-agent
make setup        # secrets, the whole stack, Plane configured with no click; ~10 min the first time
```

Then set the model server in `.env` (`LOCAL_LLM_URL`, `LOCAL_LLM_MODEL`, or `MISTRAL_API_KEY`) and run
`make llm-check`. René is at http://copilot.localhost, the console at http://copilot.localhost/console, Plane at
http://plane.localhost, Mailpit at http://mail.localhost. `make help` lists every target.

## Quality

- `make test`: about 5,000 offline tests (domain rules, graphs on fake models, API, connectors on recorded fixtures).
- `make eval PROVIDER=local|mistral`: each model step measured on a gold set; René's chat benched question by question in the console.
- `make lint`: ruff, mypy, eslint, tsc, and a docs lint that blocks secrets, private addresses and real e-mails from the public sites.
- CircleCI runs lint, tests and both doc sites on every push, then deploys `main` once they pass: images built on ARM,
  a database dump, migrations, a health check and an automatic rollback. `make release` does the same from a Mac.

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
