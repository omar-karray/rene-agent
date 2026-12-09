---
title: "Stack"
description: "The services René runs on, their images and addresses, and why each one is there."
sidebar:
  order: 20
---

This page lists every service of the docker compose stack, the code René adds to it, and the two things that run outside it: the model server and the Mistral API. It is written for developers who run or extend the stack. Everything runs on one machine, in a single compose stack with no profiles: `make up` starts René, Plane and every support service together, and every image tag is pinned.

## Services

| Service | Image and version | Role | Address |
|---|---|---|---|
| `traefik` | Traefik 3.8 | The only HTTP entry point; routes are declared as labels on each service | `http://traefik.localhost` (dashboard) |
| `postgres` | `pgvector/pgvector` 0.8.7 on Postgres 16 | René's rows, vectors and paused graph threads, in one database | loopback port 5433 for developer tools |
| `mailpit` | Mailpit 1.34 | The support inbox: an SMTP server with a read API; also receives Plane's own mail | `http://mail.localhost`, SMTP on loopback port 1025 |
| `silo`, `silo-init` | `pgsty/silo` (S3 API) | Object storage shared with Plane; the one-shot `silo-init` creates René's bucket | `http://storage.localhost` (console only) |
| `copilot-api` | built from `api/` (Python 3.12) | FastAPI and LangGraph: the graphs, the connectors, every computation | `http://copilot.localhost/api/` |
| `copilot-web` | built from `web/` (Next.js) | The PO's screens and the developer console | `http://copilot.localhost` |
| `plane-*` | Plane 1.5.1 | Cadenza's backlog tool: work items, Intake, comments, webhooks | `http://plane.localhost` |
| `plane-db`, `plane-redis`, `plane-mq` | Postgres 15, Valkey 7.2, RabbitMQ 3.13 | Plane's own database, cache and task queue | internal network only |

Plane runs as several services: `plane-web`, `plane-space`, `plane-admin`, `plane-live`, `plane-api`, `plane-worker`, `plane-beat`, `plane-migrator` (a one-shot) and `plane-proxy`, which Traefik routes `plane.localhost` to.

Traefik listens on port 80 of the loopback interface only. The S3 API of silo stays on the internal network; only its console is routed. Every long-running service has a health check, and `copilot-api` waits for Postgres, Mailpit and the bucket before it starts.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Who talks to whom
  accDescr: The browser reaches copilot-web, copilot-api, Plane and Mailpit through Traefik. Only copilot-api talks to Postgres with pgvector, to the silo S3 storage shared with Plane, to Plane and Mailpit, to the self-hosted model server, and to the Mistral cloud API.
  browser[Browser]
  traefik[Traefik<br/>single entry point]
  web[copilot-web]
  api[copilot-api]
  db[Postgres + pgvector]
  silo[silo S3<br/>shared with Plane]
  plane[Plane]
  mailpit[Mailpit]
  server[Model server<br/>self-hosted]
  mistral[Mistral API]
  browser --> traefik
  traefik --> web
  traefik --> api
  traefik --> plane
  traefik --> mailpit
  api --> db
  api --> silo
  api --> plane
  api --> mailpit
  api -.-> server
  api -.-> mistral
  class browser,traefik,db,silo src
  class web,api step
  class plane,mailpit,server,mistral ext
```

<figcaption>One entry point for the browser; only copilot-api talks to the data, the tools and the models.</figcaption>
</figure>

The screens and the API share one origin (`copilot.localhost`, with `/api` going to the API and the prefix stripped), so no CORS configuration exists. Between services, calls use Docker's internal network and never go through Traefik. Server-sent events (live run traces, the chat) pass through Traefik unbuffered.

## Why each

- **Traefik** is the single front door. A service opts in with labels, so adding one never edits a central proxy file, and every hostname is a `*.localhost` name that needs no DNS.
- **Postgres with pgvector** holds rows, vectors and graph state in one database. At a few thousand rows, a separate vector database would add a service without adding capability, and one transaction can write a request, its evidence and its vector together.
- **Mailpit** is the e-mail channel: it receives customer mails and the weekly digest, and exposes them over an HTTP API, so the stack has no external mail dependency.
- **silo** gives an S3 API that Plane needs anyway. René uses the same service through a `Storage` interface with an `s3` and a `local` backend, so another S3 endpoint is a configuration change.
- **Plane** is the backlog the PO already uses. Its migrations and queues stay in its own Postgres 15, Valkey and RabbitMQ, so they never touch René's database.
- **copilot-api** and **copilot-web** are separate so the API can run graphs and long model calls independently of page rendering.

## Our code

| Part | Built with |
|---|---|
| `api/` | Python 3.12 with `uv`; FastAPI; LangGraph with its Postgres checkpointer; LangChain core with `langchain-openai` (the self-hosted server) and `langchain-mistralai`; SQLAlchemy 2 with Alembic and psycopg 3; pgvector; `httpx` for Plane, Mailpit and the model server; `boto3` for S3; `fastembed` for in-process embeddings; pytest, respx, ruff and mypy in strict mode |
| `web/` | Next.js 16 (App Router), React 19, TypeScript, Tailwind 4, shadcn/ui, TanStack Query 5, Recharts 3; pnpm |
| `docs/site/` | Astro Starlight, bilingual, built to static files and served by a Cloudflare Worker; see [This site](/core/docs-site/) |
| `seed/site/` | The Cadenza wiki: an Astro Starlight site built from `seed/docs/`; see [The demo world](/core/demo-world/) |

The API answers two health questions. `GET /health/live` says whether the process answers and checks nothing external, so a slow Plane or an unreachable model server never marks the container unhealthy. `GET /health` says whether the product can serve: one check per dependency, run concurrently, each bounded in time. The database, the active storage backend and the active model provider are required (a failure answers 503); Mailpit, Plane and the inactive providers only degrade the answer (200 with a `degraded` status). The details are short texts, never a secret or a host name.

Running the stack needs Docker with at least 12 GB of memory (16 GB recommended, since Plane is the heavy part), `uv`, `openssl` and a free port 80. `make setup` checks these, then builds and starts the stack and configures it; see [Commands](/core/commands/).

## Outside the stack

Two systems answer language-model calls and are not part of the compose stack:

- **The model server** is a self-hosted OpenAI-compatible server: LM Studio on a Mac mini in the demo. It serves the chat model and, by default, the embedding model. Changing it means changing a URL and a model id in the settings.
- **The Mistral API** is the cloud provider. It receives masked text only; see [Privacy](/core/privacy/).

See [Models and providers](/core/models/) for how a graph chooses between them.

## Related

- [Commands](/core/commands/): the `make` targets that start, check and reset the stack.
- [Connectors](/core/connectors/): the typed clients for Plane, Mailpit and storage.
- [Data](/core/data/): what Postgres and the bucket hold.
