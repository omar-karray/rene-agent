# PO Copilot

An AI agent that helps the Product Owner of a SaaS **understand** multichannel customer feedback, **decide** priorities
(RICE / MoSCoW) and **formalize** user stories, then push them to Plane **after human approval**.
Built for the Thiga *AI Product Builder* technical test.

> Status: early build (milestone M0). The plan lives in [`docs/PLAN.md`](docs/PLAN.md).

## Quick start

Requirements: Docker Desktop (≥ 12 GB memory), `make`, `uv`, `pnpm`, `openssl`.

```bash
make env     # create .env and generate secrets; then fill the empty values (LLM, R2, Plane)
make up      # build and start the stack
make ps      # every service should be healthy
```

| URL | Service |
|---|---|
| http://copilot.localhost | PO Copilot UI (`/api/*` → API) |
| http://mail.localhost | Mailpit (email channel) |
| http://traefik.localhost | Traefik dashboard |

More services (Plane, BookStack, Prefect) join the stack task by task, see [`docs/TASKS.md`](docs/TASKS.md).

## Repository layout

| Path | Content |
|---|---|
| `api/` | FastAPI + LangGraph backend (Python 3.12, uv) |
| `web/` | Next.js frontend (TypeScript, pnpm) |
| `seed/` | Hand-curated gold dataset and seed scripts |
| `evals/` | LLM evals, local vs Mistral |
| `infra/` | Postgres init, compose sketch of the services still to come |
| `scripts/` | Dev helpers |
| `docs/` | Brief, architecture, plan, decisions (ADRs), journal, demo playbook |

## Documentation

- [Architecture](docs/ARCHITECTURE.md) · [Plan](docs/PLAN.md) · [Decisions](docs/DECISIONS.md) · [Tasks](docs/TASKS.md) · [Journal](docs/JOURNAL.md)
- Rules for coding agents: [`AGENTS.md`](AGENTS.md) (`CLAUDE.md` is a symlink to it).
