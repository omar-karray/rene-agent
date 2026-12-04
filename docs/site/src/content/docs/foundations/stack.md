---
title: Stack and infrastructure
description: A single docker compose stack, a single HTTP entry point, one command to install everything.
---

The whole demo runs on a laptop, in **a single docker compose stack, with no profiles**: the product (René)
and the simulated company (Plane, Mailpit, storage) start together. The local language model runs alongside, on a
dedicated Mac mini on the local network.

## Overview

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: The stack at a glance
  accDescr: The browser reaches every service through Traefik, the single HTTP entry point, at http://*.localhost addresses. Behind it: copilot-web (Next.js), copilot-api (FastAPI and LangGraph), Plane (backlog and Intake), Mailpit (e-mail) and the silo console (S3 storage). copilot-api uses Postgres with pgvector, the silo S3 storage shared with Plane, the local model on the Mac mini (an OpenAI-compatible server) and the Mistral API in the cloud, behind pseudonymization.
  browser[Browser<br/>http://*.localhost]
  traefik[Traefik<br/>single HTTP<br/>entry point]
  web[copilot-web<br/>Next.js]
  api[copilot-api<br/>FastAPI<br/>+ LangGraph]
  plane[Plane<br/>backlog, Intake]
  mailpit[Mailpit<br/>e-mail]
  console[silo console<br/>S3 storage]
  postgres[Postgres<br/>+ pgvector]
  silo[silo S3<br/>shared with Plane]
  local[Local model<br/>Mac mini, OpenAI-<br/>compatible server]
  mistral[Mistral API<br/>cloud, behind<br/>pseudonymization]
  browser --> traefik
  traefik --> web & api & plane & mailpit & console
  api --> postgres & silo & local & mistral
  class browser,traefik,postgres,silo,console src
  class web,api step
  class plane,mailpit,local,mistral ext
```

<figcaption>One compose stack behind one entry point; only copilot-api talks to the data and the models.</figcaption>
</figure>

## The services

| Service | Role | Why this choice |
|---|---|---|
| **Traefik** v3 | Single HTTP entry point, readable `*.localhost` addresses | No port juggling across seven interfaces; the UI and the API share the same origin (no CORS); each route is declared next to its service |
| **Postgres 16 + pgvector** | Product data, embeddings, LangGraph graph state | One database for everything: the data volume is small, a dedicated vector database would be disproportionate |
| **copilot-api** | FastAPI (Python 3.12) + LangGraph: the agent's graphs, connectors, computations | Explicit graphs give inspectable steps, a persisted human pause and streaming |
| **copilot-web** | Next.js, TypeScript, Tailwind, shadcn/ui | The PO's interface, in French |
| **Plane** v1.5.1 | Cadenza's project management tool: backlog, *Intake* queue, comments, webhooks | A real open-source tool with an API: stories land in a real backlog. It keeps its own Postgres 15 database so that its migrations never touch ours |
| **Mailpit** | The e-mail channel: a test SMTP server with a read API | A real protocol, no external account |
| **silo** | S3-compatible storage, shared by Plane and René | See [Storage](/foundations/storage/) |

Every image is pinned to a precise version and every service has a health check.

## Local addresses

| Address | Service |
|---|---|
| `http://copilot.localhost` | René (interface; `/api/*` leads to the API) |
| `http://plane.localhost` | Plane |
| `http://mail.localhost` | Mailpit |
| `http://storage.localhost` | Storage console |
| `http://traefik.localhost` | Traefik dashboard |

Recent browsers resolve `*.localhost` to the local machine: no `hosts` file to edit. Between services, calls go
through Docker's internal network, never through Traefik.

## One command for a reviewer

```bash
git clone <the repository> && cd thiga-po-copilot
make setup
```

`make setup` checks the prerequisites (Docker, memory, port 80 free), creates the configuration file with generated
secrets, builds and starts the stack, waits for every service to be healthy, then **configures Plane without a
single click**: admin account, `cadenza` workspace, API key, webhook to our API, Plane's e-mails routed to Mailpit.
The command is idempotent: it can be rerun at any time and duplicates nothing. First run: about ten minutes, mostly
image downloads.

Other commands: `make status` (the state of each service, never printing a secret), `make test`, `make lint`,
`make down` (stops the stack and keeps the data).

## Continuous integration

On every push, GitHub Actions runs in parallel **the same `make` targets as on a local machine**, with no secret, no
database and no language model: `make lint-api` and `make test` (ruff, mypy, unit and graph tests, offline),
`make lint-web` (eslint, TypeScript), `make docs-lint` and `make cadenza-build` (both sites built, then passed
through the publication filter). The evaluations call the real models: they remain a phase-exit gate run locally
(see [Evaluations](/foundations/evaluations/)).

## System health

The API separates two questions, with two addresses:

- **`/api/health/live`**: "is the process responding?". Immediate answer, no dependency queried. This is the
  container's health check: a slow Plane or a Mac mini that is switched off must never restart the API or block the
  interface from starting.
- **`/api/health`**: "can the product serve?". Seven checks run in parallel, each cut off at 3.5 s: database,
  active storage, Mailpit, Plane, local model, Mistral, replay. Each check returns a state (`ok`, `degraded`, `down`
  or `disabled`), its latency and a short detail in French, never a secret.

Three dependencies are **required**: the database, the active storage and the active model provider. If one of them
is down, the overall state is `down` and the API answers 503 (with the same detailed report). Mailpit, Plane and the
inactive providers are not required: without them ingestion or sending to Plane degrades, but the application still
serves, hence a `degraded` state and a 200 response. Mistral shows as `disabled` until pseudonymization exists: that
is a choice, not an outage, and it does not count toward the overall state. The same probes feed the developer
console: one piece of code for both screens.

## Measurements

- The first five core services of the stack fit in about 140 MB of memory; Plane is the heaviest, hence the
  recommendation to allocate 16 GB to Docker.
- Streaming (Server-Sent Events) goes through Traefik without buffering: one event per second received at
  +0.00 / 0.98 / 1.98 / 2.99 / 3.99 s.
- `make setup` on an already warm stack: 15 s.
- `/api/health`: 0.5 s when everything responds; 3.5 s with the local model, the storage and Mailpit made
  unreachable at the same time (addresses that never answer).
