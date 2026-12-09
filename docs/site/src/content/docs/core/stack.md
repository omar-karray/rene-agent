---
title: "Stack"
description: "The services René runs on, their images and addresses, and why each one is there."
sidebar:
  order: 20
---

<!-- to write: opening paragraph: what this page answers and who it is for (developer) -->

## Services

<!-- to write: table: service, image and version, role, address -->

## Why each

<!-- to write: justification -->

## Our code

<!-- to write: api, web, docs -->

## Outside the stack

<!-- to write: model server, cloud API -->

## Related

<!-- to write: links to the neighbouring pages, one line each -->

## Existing text (to rework)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

Everything runs on one machine, in **one docker compose stack with no profiles**: René itself and the simulated
company it works for (Plane, Mailpit, object storage) start together with one command
([ADR-010](/core/#the-simulated-environment)). The language model is the one piece outside the stack: it
runs on a model server we host, or behind a cloud API (see [Models](/core/models/)).

#### The services

| Service | Image (pinned) | Role |
|---|---|---|
| `traefik` | Traefik v3.8 | The only HTTP entry point: `*.localhost` names, routes declared as labels on each service ([ADR-013](/core/#the-simulated-environment)) |
| `postgres` | pgvector 0.8.7 on Postgres 16 | René's data, vectors and paused graph threads, in one database ([ADR-007](/core/#the-data)) |
| `copilot-api` | built from `api/` | FastAPI and LangGraph: the graphs, the connectors, the computations |
| `copilot-web` | built from `web/` | Next.js: the PO's screens and the developer console |
| `silo`, `silo-init` | `pgsty/silo` | S3-compatible storage, shared with Plane; the one-shot init creates René's bucket ([ADR-023](/core/#storage)) |
| `mailpit` | Mailpit v1.34 | The e-mail channel: an SMTP server with a read API ([ADR-006](/core/#the-simulated-environment)) |
| `plane-*` | Plane v1.5.1 | Cadenza's backlog tool: work items, Intake, comments, webhooks; its own Postgres 15, Valkey and RabbitMQ, so its migrations never touch René's database ([ADR-005](/core/#the-simulated-environment)) |

Every image tag is pinned and every service has a health check. Traefik listens on port 80 of the loopback
interface only; Postgres (5433) and SMTP (1025) are published on loopback for developer tools.

The original plan also had Prefect for scheduling and BookStack for the wiki. Neither is part of the stack today:
Cadenza's wiki is a static site in the repository, which René searches through its
[knowledge index](/core/data/#the-knowledge-index).

#### Who talks to whom

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Who talks to whom
  accDescr: The browser reaches every service through Traefik at http://*.localhost addresses: copilot-web, copilot-api, Plane and Mailpit. copilot-api alone talks to Postgres with pgvector, to the silo S3 storage shared with Plane, to the self-hosted model server for chat and embeddings, and to the Mistral cloud API, which stays locked until personal data can be redacted.
  browser[Browser<br/>http://*.localhost]
  traefik[Traefik<br/>single entry point]
  web[copilot-web<br/>Next.js]
  api[copilot-api<br/>FastAPI + LangGraph]
  plane[Plane<br/>backlog, Intake]
  mailpit[Mailpit<br/>e-mail]
  postgres[Postgres<br/>+ pgvector]
  silo[silo S3<br/>shared with Plane]
  server[Model server<br/>self-hosted, chat<br/>and embeddings]
  mistral[Mistral API<br/>cloud, locked]
  browser --> traefik
  traefik --> web & api & plane & mailpit
  api --> postgres & silo & server & mistral
  api --> plane & mailpit
  class browser,traefik,postgres,silo src
  class web,api step
  class plane,mailpit,server,mistral ext
```

<figcaption>One entry point for the browser; only copilot-api talks to the data, the tools and the models.</figcaption>
</figure>

| Address | Service |
|---|---|
| `http://copilot.localhost` | René's screens; `/api/*` goes to the API, `/console` to the developer console |
| `http://plane.localhost` | Plane |
| `http://mail.localhost` | Mailpit |
| `http://storage.localhost` | The storage console (the S3 API stays internal) |
| `http://traefik.localhost` | Traefik's dashboard |

The screens and the API share one origin, so there is no CORS to configure. Between services, calls use Docker's
internal network, never Traefik. Server-sent events (the live run traces, the chat) pass through Traefik unbuffered.

#### What René is built with

| Part | Libraries | Why |
|---|---|---|
| API | Python 3.12 with `uv`, FastAPI, LangGraph with its Postgres checkpointer, LangChain core with `langchain-openai` and `langchain-mistralai` | Explicit graphs give inspectable steps, a persisted pause for the PO and streaming ([ADR-001](/core/#the-agent)) |
| Data | SQLAlchemy 2, Alembic, psycopg 3, pgvector | One database for rows, vectors and graph state |
| Clients | `httpx` (Plane, Mailpit, model server), `boto3` (S3), `fastembed` (in-process embeddings, the fallback) | Thin typed clients, see [Connectors](/core/connectors/) |
| Web | Next.js 16 (App Router), React 19, TypeScript, Tailwind 4, shadcn/ui, TanStack Query 5, Recharts 3; pnpm | The PO's screens in French by default, English with a switch ([ADR-025](/core/#trust-and-the-demo)) |
| Quality | pytest, respx, ruff, mypy (strict), eslint, tsc | See [Tests and evaluations](/core/quality/) |
| This site | Astro Starlight, served by Cloudflare | Bilingual, English the reference ([ADR-036](/core/#trust-and-the-demo)) |

#### Running it

Prerequisites: Docker with at least 12 GB of memory (16 GB recommended: Plane is the heavy part), `uv`, `openssl`,
and port 80 free. Then, once after cloning:

```bash
make setup
```

`make setup` checks the prerequisites, creates `.env` with generated secrets (it never overwrites a value), builds and
starts the stack, waits for every service to be healthy, applies the migrations, downloads the fallback embedding
model, configures Plane without a click (admin, workspace, API key, webhook, e-mail to Mailpit) and prints the
status. It is idempotent: it can be run again at any time.

| Command | What it does |
|---|---|
| `make env` | Create `.env` and generate its secrets |
| `make up` / `make down` | Build and start the stack / stop it, data kept |
| `make status` | Health of every service, the addresses, which `.env` keys are set (never their values) |
| `make migrate` | Alembic migrations, plus LangGraph's checkpoint tables |
| `make seed` | Load the fictional Cadenza dataset into the accounts table, storage, Mailpit and Plane |
| `make ingest` | Run the ingest graph: the four channels into the `feedback` table |
| `make analysis` | Run the analysis graph (the same run as the console's Analysis action) |
| `make test` | Unit and graph tests, offline |
| `make lint` | ruff, mypy, eslint, tsc and the docs lint |
| `make studio` | LangGraph Studio on the live graphs, locally, with tracing off ([ADR-033](/core/#the-agent)) |
| `make demo-bake` / `make demo-reset` | Snapshot the golden demo state / restore it |

`make help` lists every target, grouped by section. The developer console runs most of these from buttons: see
[Console](/console/).

#### Health

The API answers two questions at two addresses. `/api/health/live` says whether the process answers: it checks
nothing external, so a slow Plane or an unreachable model server never marks the container unhealthy.
`/api/health` says whether the product can serve: one check per dependency, run concurrently and each bounded in
time. The database, the active storage and the active model provider are required (503 when one is down); Mailpit,
Plane and the inactive providers only degrade the answer (200, `degraded`). Details are short French texts for the
screens, never a secret or a host name.
