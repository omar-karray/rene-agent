# René

[![CI](https://github.com/omar-karray/thiga-po-copilot/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/omar-karray/thiga-po-copilot/actions/workflows/ci.yml)

**René, the Product Owners' copilot at Cadenza** (the brief's "PO Copilot"; the name is ADR-048, the repo, services
and hostnames keep `copilot`). An AI agent that helps the Product Owner of a SaaS **understand** multichannel customer feedback, **decide** priorities
(RICE / MoSCoW) and **formalize** user stories, then push them to Plane **after human approval**.
Built for the Thiga *AI Product Builder* technical test.

> Status: early build (milestone M0). The plan lives in [`docs/PLAN.md`](docs/PLAN.md).

## Quick start (reviewers: one command)

Prerequisites: Docker Desktop with **≥ 16 GB memory** (Plane is heavy), `make`, [`uv`](https://docs.astral.sh/uv/),
`openssl`, and port 80 free on 127.0.0.1. `pnpm` is only needed for `make lint`.

```bash
git clone <this repo> && cd thiga-po-copilot
make setup
```

`make setup` is idempotent (run it again any time). It checks the prerequisites, creates `.env` with generated
secrets, builds and starts the stack, waits until every service is healthy, configures Plane with no click
(admin, workspace `cadenza`, API key, webhook to our API, e-mail to Mailpit) and prints a status report.
First run: ~10 minutes, mostly image downloads. Details: [`docs/PLANE.md`](docs/PLANE.md).

| URL | Service |
|---|---|
| http://copilot.localhost | René UI (`/api/*` → API) |
| http://copilot.localhost/console | Developer console (English, local only): live architecture, dataset review, tasks, journal, plan (`make console`) |
| http://mail.localhost | Mailpit (e-mail channel; Plane's own mails are tagged `plane`) |
| http://plane.localhost | Plane (the SaaS's backlog), admin console at `/god-mode/` |
| http://storage.localhost | Silo console (S3 storage) |
| http://traefik.localhost | Traefik dashboard |

`*.localhost` resolves to 127.0.0.1 in modern browsers and curl; no `/etc/hosts` change is needed.

**Credentials** live in `.env` (never committed, never printed): Plane login `PLANE_ADMIN_EMAIL` /
`PLANE_ADMIN_PASSWORD`; silo console `S3_ACCESS_KEY_ID` / `S3_SECRET_ACCESS_KEY`. `make status` shows which keys are
set without showing values. The LLM keys (`LOCAL_LLM_*`, the older `LMSTUDIO_*` still read, and `MISTRAL_*`) are
filled by hand; the console's Settings → Providers shows which are set and tests each connection.

Useful targets (`make help` lists them all): `make status` · `make logs S=plane-api` · `make down` (keeps data) ·
`make plane-password` · `make test` · `make lint` · `make clean` (caches only) · `make nuke` (deletes all data, asks
first).

**CI** ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)): on every push and pull request, three parallel jobs
run the same make targets as above, offline, with no secrets: `api` (`make lint-api`, `make test`), `web`
(`make lint-web`), `docs` (`make docs-lint`, `make cadenza-build`). `make e2e` and `make eval` need the stack and
an LLM, so they stay local.

## Repository layout

| Path | Content |
|---|---|
| `api/` | FastAPI + LangGraph backend (Python 3.12, uv) |
| `web/` | Next.js frontend (TypeScript, pnpm) |
| `seed/` | Hand-curated gold dataset and seed scripts |
| `evals/` | LLM evals, local vs Mistral |
| `infra/` | Container-side files: Postgres init, Plane bootstrap, compose sketch of the services still to come |
| `scripts/` | Host-side helpers: `gen-env.sh`, `bootstrap.py`, `doctor.py` (status/wait), spikes |
| `docs/` | Brief, architecture, plan, decisions (ADRs), journal, demo playbook |

## Documentation

- [Architecture](docs/ARCHITECTURE.md) · [Plan](docs/PLAN.md) · [Decisions](docs/DECISIONS.md) · [Tasks](docs/TASKS.md) · [Journal](docs/JOURNAL.md)
- Public docs site (French, Astro Starlight): [`docs/site/`](docs/site/README.md), `make docs` / `make docs-build` / `make docs-lint`.
- Rules for coding agents: [`AGENTS.md`](AGENTS.md) (`CLAUDE.md` is a symlink to it).
