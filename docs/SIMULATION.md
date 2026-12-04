# Simulated company environment

Everything runs in ONE docker compose stack. The split below is conceptual, for the presentation:

- **The product**, PO Copilot (`copilot-api`, `copilot-web`): what Thiga grades.
- **The simulated company**, Cadenza (Plane, BookStack, Mailpit, Prefect + `copilot-flows`): a living environment so
  the agent works on something that moves.

> Scope by horizon (`docs/PLAN.md` §4, D7): Core/Pro ship only **live injection** (`POST /simulate/inject` + the
> "Injecter un signal" button, hand-written templates). Prefect, BookStack and LLM-generated activity belong to Full.

| Tool | Plays the role of | Agent reads | Agent writes (after PO approval) |
|---|---|---|---|
| Plane | Backlog, Intake tickets, comments | work items, intake, comments, webhooks | user stories as work items |
| BookStack | Product wiki (Notion/Confluence stand-in) | vision, OKRs, personas, PRDs → context for Impact scoring | PRD per approved feature, release notes |
| Mailpit | Support/sales inbox | customer emails | weekly PO digest |
| Prefect | Ops/automation team | – | schedules flows that call the api |

## BookStack setup
1. Generate the app key once: `docker run --rm --entrypoint /bin/bash lscr.io/linuxserver/bookstack:latest appkey` → `BOOKSTACK_APP_KEY` (verify the command for the pinned image tag).
2. Log in at http://wiki.localhost with the image's default admin (see image docs), change the password, give the admin role the "Access system API" permission, create an API token → `BOOKSTACK_TOKEN_ID` / `BOOKSTACK_TOKEN_SECRET`.
3. `make seed-docs` creates the shelf "Cadenza Produit" with books: *Vision & OKR*, *Personas*, *PRD*, *Release notes*.

## Prefect flows (`./flows`, served by `copilot-flows`)
Prefect decides **when** things run; LangGraph decides **how** the agent reasons. Flows only call the api or the
connectors. No LLM decision logic lives in a flow, and HITL stays in LangGraph.

| Flow | Schedule | Does |
|---|---|---|
| `simulate_activity` | every `SIM_INTERVAL_MINUTES` (10) | Faker for accounts, names and timestamps + local LLM for French feedback text, driven by the scenario file → sends emails (Mailpit SMTP), creates Intake tickets and comments (Plane API), drops in-app comments (storage `drops/`) |
| `inject_signal` | manual, with params `signal`, `count`, `segment` | Demo button: "+15 Gantt export requests from SMB accounts" |
| `ingest_and_analyze` | every 15 min | `POST /ingest/run`, wait for its end (both answer 202 at once: follow `GET /runs/{id}/trace` to `done`), then `/analysis/run` |
| `reprioritize` | nightly 02:00 | `POST /prioritize`, store the ranking snapshot → "what moved" |
| `sync_backlog` | hourly | Plane + BookStack → local cache for backlog matching and strategy context |
| `weekly_digest` | Monday 08:00 | Digest email to the PO via Mailpit |
| `run_evals` | nightly + manual | `evals/run.py` on both providers → `evals/report.md` |

## Rules
1. **The hand-written gold set (`seed/data`, `seed/labels.json`) is never touched by the simulation.** Generated data is tagged `source=sim` and excluded from evals.
2. **Freeze switch:** `SIM_ENABLED=false` (or `PUT /settings/sim`) makes `simulate_activity` a no-op. Freeze before the demo and use `inject_signal` on purpose.
3. Every flow is idempotent and retried by Prefect (3 retries, backoff).
4. The scenario file (`seed/scenarios/*.yaml`) defines signals, weights per segment and drift over time, so the simulation is reproducible with a seed.
