---
title: "Commands"
description: "The make targets of the repository, grouped by what they do."
sidebar:
  order: 30
---

This page lists the `make` targets a developer uses, grouped by purpose. `make help` prints the same list with its own section titles. Targets that say "inside `copilot-api`" run in the API container, so they need the stack to be up.

## Setup

| Target | What it does |
|---|---|
| `make setup` | Runs everything once and idempotently: prerequisites, `.env`, the stack, the wait for health, migrations, the embedding model, Plane's configuration and a status report |
| `make prereqs` | Checks Docker, `uv`, `openssl`, Docker memory and port 80 |
| `make env` | Creates `.env` from `.env.example` and generates secrets; it never overwrites a value |
| `make bootstrap` | Configures the running stack: Plane admin, workspace, API key, webhook and SMTP |
| `make wait` | Waits for every service to be healthy (`WAIT_TIMEOUT`, 900 seconds by default) |
| `make status` | Shows the health of every service, the URLs and which `.env` keys are set, never their values; `make doctor` is an alias |
| `make console` | Opens the developer console |

## Sign-in and keys

| Target | What it does |
|---|---|
| `make user-add ACCOUNT=<username> GROUP=admins\|reviewers [NAME="…"] [EMAIL=…]` | Creates a sign-in account |
| `make user-passwd ACCOUNT=<username>` | Sets a new password, asked twice; the account's sessions end |
| `make user-unlock ACCOUNT=<username>` | Lifts an account's sign-in lock by clearing its recent failures |
| `make users` | Lists the sign-in accounts, with no password and no hash |
| `make secrets-rotate` | Makes a new `SECRETS_KEY`, re-seals every console provider key, writes `.env` and restarts the API |

See [Sign-in, sessions and roles](/core/sign-in/).

## Stack

| Target | What it does |
|---|---|
| `make up` | Builds and starts the whole stack (`docker compose up -d --build`) |
| `make down` | Stops the stack and keeps its data |
| `make restart S=copilot-api` | Restarts one service, or all of them without `S` |
| `make ps` | Shows the compose status |
| `make logs S=copilot-api` | Follows the logs of one service |
| `make build` | Builds René's images |
| `make plane-password` | Sets the Plane admin password interactively |

## Data

| Target | What it does |
|---|---|
| `make migrate` | Applies the Alembic migrations and LangGraph's checkpoint tables, then creates the two sign-in accounts named in `.env` when they are missing; idempotent, run after every pull |
| `make seed` | Loads the Cadenza dataset into the accounts table, storage, Mailpit and Plane; idempotent (`make seed T=plane` loads one target) |
| `make ingest` | Runs the ingest graph: the four channels into the `feedback` table |
| `make analysis` | Runs the whole `analyze` graph; `LIMIT=20`, `IDS=…` and `AGAIN=1` narrow or repeat it |
| `make analysis-read` | Runs the reading stage alone, with the same options |
| `make analysis-ground` | Runs the grounding stage alone, with the same options |
| `make reanalyze` | Clears what René derived (themes, requests, scores, stories and his Plane items) and keeps the feedback; `SCOPE=grouping` or `reading` |
| `make embeddings-pull` | Downloads the in-process embedding model once into the `copilot-models` volume |
| `make embeddings-reembed` | Recomputes every vector with the configured embedder, in one recorded run |
| `make embeddings-parity` | Compares the two embedding runtimes on a fixed sample |
| `make knowledge-index` | Indexes the wiki and the docs site sections for René's search |
| `make knowledge-check` | Compares the index with the pages: stale, missing and orphan rows (non-zero when stale) |
| `make studio` | Opens LangGraph Studio on the live graphs, locally, with tracing off |

## Tests and lint

| Target | What it does |
|---|---|
| `make test` | Runs the unit and graph tests, offline (`pytest -n auto` in `api/`: one worker per core) |
| `make lint` | Runs `lint-api`, `lint-web`, the docs lint and the Cadenza wiki build |
| `make lint-api` | Runs ruff (check and format), and mypy in strict mode on the API and the evaluation runners |
| `make lint-web` | Runs eslint and the TypeScript check |
| `make db-check` | Checks that the schema is at head and in sync, a vector insert and nearest-neighbour query, and a checkpoint round trip |
| `make llm-check` | Checks every provider and makes one real structured call on the active one |
| `make storage-check` | Checks both storage backends with a put, get, list and delete round trip |
| `make connectors-check` | Runs a read-only round of the Plane and Mailpit clients |
| `make pii-check` | Scans every Mistral call of the call log for names, e-mails, phone numbers and URLs (0 expected) |
| `make e2e STAGE=prepare\|run\|check\|restore` | Runs the whole chain from a seeded, never-analysed state and checks it against the labels |

## Evals

| Target | What it does |
|---|---|
| `make eval PROVIDER=local\|mistral` | Scores the reading step on the gold set; `CASES=1` scores the multi-need cases, read then grounded |
| `make eval-grounding` | Scores grounding retrieval on gold pairs, with embeddings only |
| `make eval-analysis` | Scores the saved themes against the gold families, with no model call |
| `make sweep-themes` | Sweeps `THEME_DISTANCE` on the stored request centroids, with no model call |
| `make eval-match VARIANT=shortlist\|v1\|v2` | Scores backlog matching on the live data: the code shortlist (no calls), or the model judge |
| `make eval-intent PROVIDER=local\|mistral [REPEAT=3] [LIMIT=n]` | Scores René's intent read, the router, on its labelled messages |
| `make eval-phrasing PROVIDER=local\|mistral [REPEAT=3] [LIMIT=n]` | Scores the same read on the PO's typed style |
| `make eval-import` | Loads the step-eval runs kept before the console's history into it, once; idempotent, and lists what it cannot map |
| `make eval-prioritization PROVIDER=… KIND=assess\|moscow\|explain` | Scores the prioritization model steps |
| `make eval-stories PROVIDER=… KIND=draft\|critic\|estimate` | Scores the story model steps |
| `make eval-assistant SET=… MODELS=local,mistral` | Asks René a question set, a session per model, and scores the answers by layer; `LIMIT`, `REPEAT`, `MODE`, `WRITES=1` and `STRICT=1` narrow or change the run |
| `make eval-assistant SESSION=<id> ONLY=not_pass` | Asks again, in an existing session, the turns selected (a preset or `"q01 q05"`) |
| `make bench-resolve [SOURCE=golden\|golden:ranking\|questions\|focus\|writes]` | Resolves the lead-written question sets on today's data, with no model call |
| `make eval-baseline` | Gives a free agent the same job as the workflow, to compare |
| `make knowledge-eval` | Measures recall of the knowledge search on gold queries, with no model call |

See [Quality and evals](/core/quality/) for what each evaluation measures.

## Release and server

| Target | What it does |
|---|---|
| `make release RENE_REGISTRY=<registry> HOST=<ssh-alias> [STEP=images\|ship\|all\|load\|offline]` | Builds René's images (linux/arm64), pushes them and deploys the current commit to a server |
| `make auth-activity HOST=<ssh-alias> [DAYS=7] [WHO=<user>] [LIMIT=50]` | Shows who signed in to a server, when, and the failures, read over SSH from `auth_attempt`; read-only |
| `make auth-activity-help` | Says what `auth-activity` shows, its options and examples |
| `make help` | Lists the targets by section |

## Demo state

| Target | What it does |
|---|---|
| `make demo-bake` | Snapshots the running stack as the golden demo state: both databases, Mailpit, storage and `DEMO_NOW` |
| `make demo-reset` | Restores the golden state in under three minutes, then prints the time and a health summary; `FORCE=1` skips only the check for a run in progress |
| `make clean` | Removes caches and build output; keeps the environment, `.env` and all data |
| `make nuke` | Stops the stack and deletes every data volume, after a typed confirmation |

## Docs

| Target | What it does |
|---|---|
| `make docs` | Runs the docs site dev server on port 4321 |
| `make docs-build` | Builds the static site into `docs/site/dist`, then runs the docs lint |
| `make docs-lint` | Builds fresh and scans sources and output for secrets, private addresses, real e-mails and diagram style |
| `make docs-deploy` | Builds, lints and deploys the site from the local machine |
| `make method-docs` | Writes the generated method reference page, in both languages, from the code's rules |
| `make cadenza`, `make cadenza-build`, `make cadenza-deploy` | Serve, build and publish the Cadenza wiki |

## Related

- [Stack](/core/stack/): the services these targets start and check.
- [The demo world](/core/demo-world/): what `seed`, `demo-bake` and `demo-reset` handle.
- [This site](/core/docs-site/): what the docs targets do.
