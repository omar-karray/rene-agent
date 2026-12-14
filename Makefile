# René (the brief's PO Copilot): developer entry points. `make help` lists them by section.
# A reviewer needs one command after `git clone`: `make setup`.
# Targets not built yet fail loudly with the task that will implement them (never a silent no-op).

SHELL := /bin/bash
COMPOSE := docker compose
UV_SCRIPT := uv run --quiet --script
WAIT_TIMEOUT ?= 900
# Read one key from .env without `include .env` (values may hold characters make would interpret).
env_value = $(shell grep -m1 '^$(1)=' .env 2>/dev/null | cut -d= -f2-)

.DEFAULT_GOAL := help
.PHONY: help user-add user-passwd user-unlock users setup release auth-activity auth-activity-help prereqs env bootstrap wait status doctor console llm-check secrets-rotate storage-check connectors-check pii-check \
        up down restart ps logs build \
        migrate db-check embeddings-pull embeddings-reembed embeddings-parity \
        knowledge-index knowledge-check knowledge-eval \
        plane-password \
        test lint lint-api lint-web docs docs-build docs-lint docs-deploy method-docs \
        cadenza cadenza-build cadenza-deploy \
        seed ingest analysis analysis-read analysis-ground reanalyze studio e2e eval eval-prioritization eval-stories eval-grounding eval-match eval-import eval-baseline \
        eval-assistant eval-intent eval-phrasing bench-resolve eval-analysis sweep-themes \
        demo-bake demo-reset \
        clean nuke

define todo
	@echo "not implemented yet: $(1) (see docs/TASKS.md)"; exit 1
endef

help: ## List targets by section
	@awk 'BEGIN {FS = ":.*## "} \
	  /^##@/ {printf "\n\033[1m%s\033[0m\n", substr($$0, 5); next} \
	  /^[a-zA-Z0-9_-]+:.*## / {printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)
	@echo

##@ Setup (a reviewer runs `make setup` once after git clone)

setup: ## Everything, idempotent: prereqs, env + up, wait, migrate, embedding model, bootstrap, status
	@$(MAKE) --no-print-directory prereqs
	@$(MAKE) --no-print-directory up
	@$(MAKE) --no-print-directory wait
	@$(MAKE) --no-print-directory migrate
	@$(MAKE) --no-print-directory embeddings-pull
	@$(MAKE) --no-print-directory bootstrap
	@$(MAKE) --no-print-directory status

prereqs: ## Check docker, uv, openssl, Docker memory and port 80
	@$(UV_SCRIPT) scripts/doctor.py prereqs

env: ## Create .env from .env.example and generate secrets (never overwrites a value)
	@./scripts/gen-env.sh

bootstrap: ## Configure the running stack: Plane admin, workspace, API key, webhook, SMTP (idempotent)
	@$(UV_SCRIPT) scripts/bootstrap.py

wait: ## Block until every service is healthy (WAIT_TIMEOUT=900 seconds)
	@$(UV_SCRIPT) scripts/doctor.py wait $(WAIT_TIMEOUT)

status: ## Health of every service, URLs, Plane config, .env keys (values never shown)
	@$(UV_SCRIPT) scripts/doctor.py status

doctor: status ## Alias of status

console: ## Open the developer console (live architecture, dataset review, tasks, journal, plan)
	@url=http://copilot.localhost/console; echo "Console: $$url"; \
	command -v open >/dev/null && open "$$url" || { command -v xdg-open >/dev/null && xdg-open "$$url" >/dev/null 2>&1; } || true

##@ Stack

up: env ## Build and start the whole stack (docker compose up -d --build)
	$(COMPOSE) up -d --build

down: ## Stop the stack (volumes and data kept)
	$(COMPOSE) down

restart: ## Restart one service or all (make restart S=copilot-api)
	$(COMPOSE) restart $(S)

ps: ## Raw docker compose status
	$(COMPOSE) ps

logs: ## Follow logs (make logs S=copilot-api)
	$(COMPOSE) logs -f --tail=100 $(S)

build: ## Build our images
	$(COMPOSE) build

##@ Database and embeddings (run inside copilot-api)

# Explicit, never at container start: a failed migration stops this command with its error instead of
# looping the API, and a restored demo dump is never migrated behind the PO's back (app/db/migrate.py).
# The .env's two sign-in accounts reach `ensure-env` on its stdin, read here: the passwords are never in the API
# container's environment (docker-compose.yml blanks them), and `ensure-env` refuses on a production stack.
migrate: ## Apply Alembic migrations + LangGraph's checkpoint tables, then the .env's sign-in accounts when missing (idempotent)
	$(COMPOSE) exec copilot-api python -m app.db.migrate
	@grep -E '^AUTH_(ADMIN|REVIEWER)_(USERNAME|PASSWORD)=' .env 2>/dev/null \
	  | $(COMPOSE) exec -T copilot-api python -m app.auth.accounts ensure-env

# René's sign-in accounts (ADR-122) on the running stack. The password is asked twice in the terminal, never an
# argument, never printed. NAME and EMAIL are optional; GROUP is admins or reviewers. The values travel as
# exported variables the shell quotes (`$(value …)`: never expanded by make, never spliced into the recipe's
# text), and ACCOUNT is checked against the username's characters before anything runs.
user-add user-passwd user-unlock: export RENE_ACCOUNT = $(value ACCOUNT)
user-add: export RENE_GROUP = $(or $(value GROUP),reviewers)
user-add: export RENE_NAME = $(value NAME)
user-add: export RENE_EMAIL = $(value EMAIL)
define check_account
	@[[ "$$RENE_ACCOUNT" =~ ^[A-Za-z0-9._@-]{1,64}$$ ]] \
	  || { echo 'usage: make $@ ACCOUNT=<username> (1 to 64 of A-Z a-z 0-9 . _ @ -)'; exit 2; }
endef

user-add: ## Create a sign-in account: make user-add ACCOUNT=<username> GROUP=admins|reviewers [NAME="…"] [EMAIL=…]
	$(check_account)
	$(COMPOSE) exec copilot-api python -m app.auth.accounts add "$$RENE_ACCOUNT" --group "$$RENE_GROUP" \
	  --name "$$RENE_NAME" --email "$$RENE_EMAIL"

user-passwd: ## A new password for an account (asked twice; its sessions end): make user-passwd ACCOUNT=<username>
	$(check_account)
	$(COMPOSE) exec copilot-api python -m app.auth.accounts passwd "$$RENE_ACCOUNT"

user-unlock: ## Lift an account's sign-in lock (its recent failures cleared): make user-unlock ACCOUNT=<username>
	$(check_account)
	$(COMPOSE) exec -T copilot-api python -m app.auth.accounts unlock "$$RENE_ACCOUNT"

users: ## List the sign-in accounts (no password, no hash)
	$(COMPOSE) exec -T copilot-api python -m app.auth.accounts list

# Embeddings (ADR-055): EmbeddingGemma on the self-hosted model server by default (EMBEDDINGS_BACKEND=server),
# in process as the fallback (EMBEDDINGS_BACKEND=local). The fallback's files are the only model download
# (~1.2 GB into the copilot-models volume); the API then loads them from the volume only. Run by `make setup`.
embeddings-pull: ## Download the in-process fallback's embedding model once into the copilot-models volume, then time it
	$(COMPOSE) exec copilot-api python -m app.core.embeddings pull

# After a switch of EMBEDDINGS_BACKEND (or EMBEDDINGS_MODEL): vectors of two runtimes are never mixed.
embeddings-reembed: ## Re-embed every feedback, theme centroid and knowledge section with the configured embedder (one run)
	$(COMPOSE) exec copilot-api python -m app.retrieval.reembed

embeddings-parity: ## Server vs in-process vectors on a fixed seed sample: cosine and nearest-neighbour agreement
	$(COMPOSE) exec -T -e PYTHONPATH=/app copilot-api python /repo/evals/embeddings/parity.py

db-check: ## Schema at head and in sync, vector insert + nearest neighbours, checkpoint round trip, embedding timings
	$(COMPOSE) exec copilot-api python -m app.db.check

# The knowledge index (ADR-052): the Cadenza wiki (seed/docs) and the docs site pages, never docs/*.md (rule 14).
# Incremental: only new or changed sections are embedded (configured embedder). Also from the console's Runs page.
knowledge-index: ## Index the wiki and docs site sections for René's search (incremental, recorded as a run)
	$(COMPOSE) exec copilot-api python -m app.console.knowledge index

knowledge-check: ## The knowledge index against the pages now: stale, missing, orphan rows (non-zero when stale)
	$(COMPOSE) exec copilot-api python -m app.console.knowledge check

knowledge-eval: ## Recall@5 on the gold queries: cosine only, full text only, hybrid (read-only, no LLM call)
	$(COMPOSE) exec -T -e PYTHONPATH=/app copilot-api python /repo/evals/knowledge/run.py

##@ Plane

plane-password: ## Set the Plane admin password interactively (Plane's reset_password)
	@email='$(call env_value,PLANE_ADMIN_EMAIL)'; [[ -n "$$email" ]] || { echo "PLANE_ADMIN_EMAIL is empty in .env"; exit 1; }; \
	echo "Resetting the Plane password of $$email (keep PLANE_ADMIN_PASSWORD in .env in sync if you change it)"; \
	$(COMPOSE) exec plane-api python manage.py reset_password "$$email"

##@ Connectors (checked from inside copilot-api)

llm-check: ## From inside copilot-api: health of every provider + one real structured call on the active one
	$(COMPOSE) exec copilot-api python -m app.core.llm

secrets-rotate: ## New SECRETS_KEY: re-seal every console provider key, then write .env and restart the API (ADR-121)
	@new=$$(openssl rand -hex 32); old_version=$$(grep -m1 '^SECRETS_KEY_VERSION=' .env | cut -d= -f2); \
	version=$$(( $${old_version:-1} + 1 )); \
	$(COMPOSE) exec -T -e NEW_SECRETS_KEY=$$new -e NEW_SECRETS_KEY_VERSION=$$version \
	  copilot-api python -m app.console.rotate_keys || exit 1; \
	for kv in SECRETS_KEY=$$new SECRETS_KEY_VERSION=$$version; do k=$${kv%%=*}; \
	  if grep -q "^$$k=" .env; then sed -i.bak "s|^$$k=.*|$$kv|" .env && rm -f .env.bak; else echo "$$kv" >> .env; fi; \
	done; \
	$(COMPOSE) up -d copilot-api; echo "master key now at version $$version (.env updated, API restarted)"

storage-check: ## From inside copilot-api: health of both storage backends + a put/get/list/delete round trip
	$(COMPOSE) exec copilot-api python -m app.core.storage

connectors-check: ## From inside copilot-api: read-only round of the Plane and Mailpit clients
	$(COMPOSE) exec copilot-api python -m app.connectors

pii-check: ## From inside copilot-api: every Mistral call of the call log scanned for names, e-mails, phones, URLs (0 expected)
	$(COMPOSE) exec copilot-api python -m app.console.privacy

##@ Development

# Test workers (pytest-xdist): one per core here. CI sets it to its machine's size, because `auto` reads the host's
# cores inside a container and starts far more workers than the container's memory holds.
TEST_WORKERS ?= auto

test: ## Unit + graph tests, offline, TEST_WORKERS in parallel (a plain `uv run pytest` runs them in one)
	cd api && uv run pytest -n $(TEST_WORKERS)

# CI (.circleci/config.yml) calls these same targets, one job per part, so local and CI cannot diverge.
lint: ## ruff (api + scripts + infra + evals), mypy, eslint, tsc, docs lint (docs site + Cadenza wiki)
	@$(MAKE) --no-print-directory lint-api
	@$(MAKE) --no-print-directory lint-web
	@$(MAKE) --no-print-directory docs-lint
	@$(MAKE) --no-print-directory cadenza-build

lint-api: ## ruff check + format check (api, scripts, infra, evals), mypy (app + the eval runners)
	cd api && uv run ruff check . ../scripts ../infra ../evals && uv run ruff format --check . ../scripts ../infra ../evals
	cd api && uv run mypy && uv run mypy ../evals/run.py && uv run mypy ../evals/stories/run.py \
	  && uv run mypy ../evals/prioritization/run.py && uv run mypy ../evals/intent/run.py \
	  && uv run mypy ../evals/match.py && uv run mypy ../evals/baseline/run.py && uv run mypy ../evals/knowledge/run.py \
	  && uv run mypy ../evals/embeddings/parity.py && uv run mypy ../evals/analysis/themes.py

lint-web: ## eslint + tsc (web)
	cd web && pnpm lint && pnpm typecheck

##@ Docs site (public, French: docs/site, Astro Starlight; deployed by Workers Builds, see docs/site/README.md)

docs: ## Docs site dev server (http://localhost:4321)
	cd docs/site && pnpm install --frozen-lockfile && pnpm dev

# Generated from api/app/domain/method.py (the rules' numbers as the code reads them); `make test` fails while stale.
method-docs: ## Write the reference page « René's method » (EN + FR) from the code's rules (offline, no stack)
	cd api && uv run python -m app.screens.method

docs-build: ## Build the static site into docs/site/dist, then run the docs lint (fails closed, as in the deploy)
	cd docs/site && pnpm install --frozen-lockfile && pnpm run build

# The site's `pnpm run build` is `astro build && python3 ../../scripts/docs_lint.py src public dist`: the same build
# as the deploy, so the lint always runs on a fresh dist and a failure stops `make lint` like it stops a deploy.
docs-lint: docs-build ## Fresh build + scan of sources and dist: secrets, private IPs/hosts, real e-mails, the brief

# A release from this machine (infra/prod/release.sh, docs/DEPLOY.md): the script CircleCI's deploy job runs, for
# when CI is down or too slow. HOST is your SSH alias for `deployer` on the server; RENE_REGISTRY e.g. ghcr.io/<github-owner>.
release: ## Build René's images here (linux/arm64), push them, deploy HEAD: make release RENE_REGISTRY=ghcr.io/<owner> HOST=<ssh-alias> [STEP=images|ship|all|load|offline]
	@test -n "$(RENE_REGISTRY)" -o "$(STEP)" = ship || { echo "usage: make release RENE_REGISTRY=ghcr.io/<owner> HOST=<ssh-alias> [STEP=images|ship|all|load|offline]"; exit 2; }
	RENE_REGISTRY=$(RENE_REGISTRY) bash infra/prod/release.sh $(or $(STEP),all) $(HOST)

# Who signed in to the beta (infra/prod/auth-activity.sh): René's record of every attempt (`auth_attempt`, ADR-122), read on
# the server over SSH, nothing deployed for it. René's Activity page has what people changed; the sign-ins stay with the gate.
auth-activity: ## Who signed in to the beta, when, failures: make auth-activity HOST=<ssh-alias> [DAYS=7] [WHO=<user>] [LIMIT=50]
	@if [ -z "$(HOST)" ]; then $(MAKE) --no-print-directory auth-activity-help; \
	else ssh $(HOST) 'bash -s -- $(or $(DAYS),7) "$(WHO)" $(or $(LIMIT),50)' < infra/prod/auth-activity.sh; fi

auth-activity-help: ## What make auth-activity shows, its options and examples
	@printf '%s\n' \
	  "make auth-activity: who signed in to the beta, and when (René's own record, auth_attempt, read over SSH, read-only)" \
	  "" \
	  "  make auth-activity HOST=<ssh-alias> [DAYS=7] [WHO=<user>] [LIMIT=50]" \
	  "" \
	  "  HOST   your SSH alias for deployer on the server (required)" \
	  "  DAYS   how far back, in days (default 7)" \
	  "  WHO    one username only (default: everyone)" \
	  "  LIMIT  how many of the latest attempts to list (default 50)" \
	  "" \
	  "Prints, in UTC:" \
	  "  1. one line per person: successful and failed sign-ins, first and last successful one" \
	  "  2. the latest attempts, newest first: when, who, outcome (ok, invalid), IP" \
	  "     who is <unknown> for a name no account has (what was typed is never kept); a lock shows as five invalid" \
	  "     in a row (refusals are not recorded; rows older than 2026-12-12 may say locked or throttled)" \
	  "" \
	  "Reading the IP: 172.18.0.1 is the server itself (our own checks); an outside address is a real visit." \
	  "" \
	  "A server on a release before René's own sign-in (migration 0035, ADR-122) has no record yet: the command" \
	  "says so and points to Authelia's log; the deploy that brings 0035 creates it (sign-ins from then on)." \
	  "Several accounts one second apart are a script checking them, not people." \
	  "" \
	  "Examples:" \
	  "  make auth-activity HOST=<ssh-alias>" \
	  "  make auth-activity HOST=<ssh-alias> DAYS=2 WHO=<username>" \
	  "  make auth-activity HOST=<ssh-alias> DAYS=30 LIMIT=200" \
	  "" \
	  "What people changed in René (runs, accepted changes, stories) is in the console's Activity page, with their name."

# Quick fix without a PR: the same build and lint as Workers Builds, then an upload to the same Worker from this machine.
# The next push to main redeploys from Git, so commit the fix as well or it disappears.
docs-deploy: docs-build ## Deploy the docs site now from this Mac (build, lint, wrangler deploy); commit the fix too
	@test -n "$(call env_value,CLOUDFLARE_ACCOUNT_ID)" \
	  || { echo "CLOUDFLARE_ACCOUNT_ID is not set in .env (see: wrangler whoami)"; exit 1; }
	cd docs/site && CLOUDFLARE_ACCOUNT_ID=$(call env_value,CLOUDFLARE_ACCOUNT_ID) pnpm exec wrangler deploy
	@git status --short docs/site | grep -q . && echo "Reminder: docs/site has uncommitted changes; commit them before the next push to main." || true

##@ Cadenza wiki (the fictional company's wiki: seed/site, Astro Starlight on seed/docs; a Cloudflare Worker, see seed/site/README.md)

cadenza: ## Cadenza wiki dev server (http://localhost:4322)
	cd seed/site && pnpm install --frozen-lockfile && pnpm dev

# `pnpm run build` is `astro build && python3 ../../scripts/docs_lint.py ../docs src public dist`: the seed pages, the
# site sources and the built site are all scanned, and a finding fails the build (part of `make lint`).
cadenza-build: ## Build the wiki into seed/site/dist, then run the docs lint on seed/docs, sources and dist (fails closed)
	cd seed/site && pnpm install --frozen-lockfile && pnpm run build

# Upload to the Worker `cadenza-wiki` by hand (Workers Builds also deploys it from main): this Mac's tree is published.
# First time: Cloudflare Access goes on the Worker's workers.dev address BEFORE the real site (seed/site/README.md).
cadenza-deploy: cadenza-build ## Publish the wiki now from this Mac (build, lint, wrangler deploy to the cadenza-wiki Worker)
	@test -n "$(call env_value,CLOUDFLARE_ACCOUNT_ID)" \
	  || { echo "CLOUDFLARE_ACCOUNT_ID is not set in .env (see: wrangler whoami)"; exit 1; }
	cd seed/site && CLOUDFLARE_ACCOUNT_ID=$(call env_value,CLOUDFLARE_ACCOUNT_ID) pnpm exec wrangler deploy

##@ Data and demo

seed: ## Load the Cadenza dataset into accounts, storage, Mailpit and Plane (idempotent; make seed T=plane for one)
	$(COMPOSE) exec copilot-api python -m app.seed.load $(T)

ingest: ## Run the ingest graph: the four channels into the feedback table (idempotent; same as POST /ingest/run)
	$(COMPOSE) exec copilot-api python -m app.ingest.graph

# Analysis v2 (ADR-056), the only analysis since TC.39. `analysis-read` runs the reading stage alone:
# each unread feedback into its needs, checked, embedded, saved. LIMIT=20 reads a stratified sample (channels in
# proportion, fixed seed), IDS=806,844 only these, AGAIN=1 reads the given ids again (their needs replaced).
# `analysis` runs the whole `analyze` graph (the console's « Run analysis »), with the same options.
analysis-read: ## Analysis v2, reading only: make analysis-read [LIMIT=20] [IDS=806,844] [AGAIN=1]
	$(COMPOSE) exec copilot-api python -m app.analysis.graphs.read_feedback \
	  $(if $(LIMIT),--limit $(LIMIT)) $(if $(IDS),--ids $(IDS)) $(if $(AGAIN),--again)

# `analysis-ground` runs the grounding stage alone (ADR-059): each read need judged against the Cadenza wiki
# (the knowledge index: `make knowledge-index` first). Same options: AGAIN=1 grounds the given ids again.
analysis-ground: ## Analysis v2, grounding only: make analysis-ground [LIMIT=20] [IDS=584,592] [AGAIN=1]
	$(COMPOSE) exec copilot-api python -m app.analysis.graphs.ground_needs \
	  $(if $(LIMIT),--limit $(LIMIT)) $(if $(IDS),--ids $(IDS)) $(if $(AGAIN),--again)

analysis: ## Analysis v2, the whole run (reading, grounding, then requests and themes): make analysis [LIMIT=20] [IDS=…] [AGAIN=1]
	$(COMPOSE) exec copilot-api python -m app.analysis.graphs.pipeline \
	  $(if $(LIMIT),--limit $(LIMIT)) $(if $(IDS),--ids $(IDS)) $(if $(AGAIN),--again)

# TC.9, ADR-049: the console's « Reset analysis », same code (app/console/reset.py). Shows what it clears and keeps,
# asks to type "reanalyze" (FORCE=1 skips the question), then clears; refused while a run is in progress.
reanalyze: ## Clear what René derived (themes, requests, scores, stories, his Plane items), keep the feedback [SCOPE=grouping|reading] [FORCE=1]
	@scope='$(or $(SCOPE),grouping)'; [[ "$$scope" == grouping || "$$scope" == reading ]] \
	  || { echo "usage: make reanalyze [SCOPE=grouping|reading] [FORCE=1]"; exit 2; }; \
	$(COMPOSE) exec -T copilot-api python -m app.console.reset --scope "$$scope" --preview || exit 1; \
	if [[ -z "$(FORCE)" ]]; then \
	  read -r -p 'Type "reanalyze" to confirm: ' answer && [[ "$$answer" == reanalyze ]] || { echo "aborted"; exit 1; }; \
	fi; \
	$(COMPOSE) exec -T copilot-api python -m app.console.reset --scope "$$scope"

# LangGraph Studio (TC.5): the dev server runs inside copilot-api (same code, network, models volume), reached
# at http://localhost through Traefik (127.0.0.1 only; the host Studio accepts by default). Its packages
# (`studio` dependency group) are not in the image: the first step installs them into the running container
# (again after each rebuild) and makes
# the server's state folder `/app/.langgraph_api` writable for the runtime user. No data
# leaves the machine: tracing and CLI analytics are off for this process. Ctrl-C stops it.
studio: ## LangGraph Studio, local: open https://smith.langchain.com/studio/?baseUrl=http://localhost (no tracing)
	$(COMPOSE) exec -u root copilot-api sh -c 'uv sync --locked --inexact --no-dev --group studio --no-install-project \
		&& install -d -o copilot /app/.langgraph_api'
	$(COMPOSE) exec -e LANGSMITH_TRACING=false -e LANGGRAPH_CLI_NO_ANALYTICS=1 copilot-api \
		langgraph dev --config langgraph.json --host 0.0.0.0 --port 2024 --no-browser --no-reload

# G1 / T9.2: the whole chain from zero on the local model, stage by stage (scripts/e2e.py, api/app/e2e).
e2e: ## Whole chain from zero, checked against the labels: make e2e STAGE=prepare|run|check|restore
	@test -n "$(STAGE)" || { echo "usage: make e2e STAGE=prepare|run|check|restore"; exit 2; }
	@$(UV_SCRIPT) scripts/e2e.py $(STAGE)

# TC.32 (ADR-095): every step eval runs in copilot-api (database, embedder and model servers at hand) through
# `python -m app.evalruns run <kind>`, the same command the console's Utilities page launches; the runner
# records the run in the `eval_run` table (the console's history) and prints its JSON, kept here as the export:
# <folder>/<time>_<kind>[_<provider>].json (the container mounts evals read-only). One local job at a time: a
# local run is refused while the self-hosted server is busy (a graph run, the bench, another local eval).
# $(1) kind, $(2) folder, $(3) the run's parameters, $(4) a suffix for the file name.
REVISION = $(shell git rev-parse --short HEAD 2>/dev/null)$(shell test -n "$$(git status --porcelain 2>/dev/null)" && echo +dirty)
define eval_kept
	@out=$(2)/$$(date -u +%Y%m%dT%H%M%SZ)_$(1)$(4).json; \
	  $(COMPOSE) exec -T -e PYTHONPATH=/app -e EVAL_EXPORT=$$out -e EVAL_REVISION=$(REVISION) copilot-api \
	    python -m app.evalruns run $(1) $(3) > $$out.part \
	  && mv $$out.part $$out && echo "→ $$out" || { rm -f $$out.part; exit 1; }
endef

eval: ## Reading step on the gold set: make eval PROVIDER=local|mistral [LIMIT=40|all] [CASES=1: the multi-need cases, read then grounded]
	@test -n "$(PROVIDER)" || { echo "usage: make eval PROVIDER=local|mistral [LIMIT=40|all] [CASES=1]"; exit 2; }
	$(call eval_kept,$(if $(CASES),analysis.cases,analysis.read),evals/runs,--provider $(PROVIDER) $(if $(LIMIT),--limit $(LIMIT)),_$(PROVIDER))

# TV.1 W3: prioritization v2's three model steps on planted cases (evals/prioritization/cases.yaml), each through
# its production function, scored by code. One call per case per round (a retry is a second call); REPEAT=3 for
# the stability; LIMIT=n the kind's first n cases.
eval-prioritization: ## Prioritization v2's model steps: make eval-prioritization PROVIDER=local|mistral KIND=assess|moscow|explain [REPEAT=3] [LIMIT=n]
	@test -n "$(PROVIDER)" -a -n "$(KIND)" || { echo "usage: make eval-prioritization PROVIDER=local|mistral KIND=assess|moscow|explain [REPEAT=n] [LIMIT=n]"; exit 2; }
	$(call eval_kept,prioritization.$(KIND),evals/prioritization/runs,--provider $(PROVIDER) $(if $(REPEAT),--repeat $(REPEAT)) $(if $(LIMIT),--limit $(LIMIT)),_$(PROVIDER))

# T6.2, T6.3, TV.1 S1: the stories graph's model steps (evals/stories/): the draft on requests frozen from the
# golden state, the INVEST critic on the canon's references and broken variants, the leave-one-out estimate.
eval-stories: ## Stories' model steps: make eval-stories PROVIDER=local|mistral KIND=draft|critic|estimate [REPEAT=3 (estimate)] [LIMIT=n]
	@test -n "$(PROVIDER)" -a -n "$(KIND)" || { echo "usage: make eval-stories PROVIDER=local|mistral KIND=draft|critic|estimate [REPEAT=n] [LIMIT=n]"; exit 2; }
	$(call eval_kept,stories.$(KIND),evals/stories/runs,--provider $(PROVIDER) $(if $(REPEAT),--repeat $(REPEAT)) $(if $(LIMIT),--limit $(LIMIT)),_$(PROVIDER))

# TC.36 (ADR-106): René's intent read (`read_intent`) on labelled French messages (evals/intent/cases.yaml), through
# the production read (code's rules, else one structured call), scored by code: intent per kind, a what-if's
# slots, the route, the fallback rate, the seconds per read. REPEAT=3 for the stability; LIMIT=n the first n.
eval-intent: ## René's intent read (router): make eval-intent PROVIDER=local|mistral [REPEAT=3] [LIMIT=n]
	@test -n "$(PROVIDER)" || { echo "usage: make eval-intent PROVIDER=local|mistral [REPEAT=n] [LIMIT=n]"; exit 2; }
	$(call eval_kept,assistant.intent,evals/runs,--provider $(PROVIDER) $(if $(REPEAT),--repeat $(REPEAT)) $(if $(LIMIT),--limit $(LIMIT)),_$(PROVIDER))

# Rev 2 (L1.3): the same read on the phrasing set (evals/intent/phrasing.yaml), the PO's typed style, the intent
# counted per labelled action.
eval-phrasing: ## René's intent read on the PO's typed style: make eval-phrasing PROVIDER=local|mistral [REPEAT=3] [LIMIT=n]
	@test -n "$(PROVIDER)" || { echo "usage: make eval-phrasing PROVIDER=local|mistral [REPEAT=n] [LIMIT=n]"; exit 2; }
	$(call eval_kept,assistant.phrasing,evals/runs,--provider $(PROVIDER) $(if $(REPEAT),--repeat $(REPEAT)) $(if $(LIMIT),--limit $(LIMIT)),_$(PROVIDER))

eval-grounding: ## Grounding retrieval on gold pairs (embeddings only, no LLM call): recall@k, MRR, the floor
	$(call eval_kept,analysis.grounding,evals/runs,,)

# Analysis v2 measured on the live data, no model call (ADR-069), then rendered on the host into
# evals/analysis/report.md.
define analysis_kept
	$(call eval_kept,$(1),evals/runs,,)
	@latest=$$(ls -t evals/runs/*_$(1).json | head -1); \
	  cd api && PYTHONPATH=. uv run python ../evals/analysis/themes.py report ../$$latest
endef

eval-analysis: ## Analysis v2's themes against the gold (0 model calls): count, requests per theme, family and topic purity
	$(call analysis_kept,analysis.themes)

sweep-themes: ## THEME_DISTANCE swept on the stored request centroids vs the gold families (0 calls): the plateau
	$(call analysis_kept,analysis.sweep)

eval-match: ## Backlog matching on the live data: make eval-match VARIANT=shortlist (0 calls)|v1|v2 (~24 calls, local)
	@test -n "$(VARIANT)" || { echo "usage: make eval-match VARIANT=shortlist|v1|v2"; exit 2; }
	$(call eval_kept,match.$(VARIANT),evals/runs,$(if $(filter-out shortlist,$(VARIANT)),--provider local),)

eval-import: ## Load the step-eval runs kept before TC.32 into the console's history, once (idempotent; lists what it cannot map)
	$(COMPOSE) exec -T -e PYTHONPATH=/app copilot-api python -m app.evalruns import

# TB.1: measured in copilot-api (database, Plane, model URL at hand); the JSON is kept on the host as
# evals/runs/<name>-<time>.json (the container mounts evals read-only).
define in_api_kept
	@out=evals/runs/$(1)-$$(date -u +%Y%m%dT%H%M%SZ)$(2).json; \
	  $(COMPOSE) exec -T -e PYTHONPATH=/app copilot-api python $(3) > $$out.part \
	  && mv $$out.part $$out && echo "→ $$out" || { rm -f $$out.part; exit 1; }
endef

eval-baseline: ## Free-agent baseline (TB.1): make eval-baseline [RUNS=3] (≤ 10 calls per run, + 10)
	$(call in_api_kept,baseline,,/repo/evals/baseline/run.py run --runs $(or $(RUNS),3))

# TC.32 (ADR-094): the lead's sources (evals/assistant/golden/*.yaml, questions.yaml, focus.yaml, writes.yaml)
# resolved on today's state, each written as its next version in evals/assistant/sets/ (0 model calls; refused
# while a pipeline run changes the state). The console's « Resolve on today's state » runs the same route.
# The bench CLI writes (it creates sessions, resolves sets): since ADR-122 a write must carry the gate's person,
# so it runs on the host through the loopback `ops` entry point (Remote-User: ops), like `make e2e`; the API's own
# port inside the container carries no person and is refused (403 session_required).
OPS_API ?= http://copilot.localhost:8081/api
BENCH_CLI := BENCH_API_URL=$(OPS_API) uv run --quiet --directory api python -m app.bench.cli

bench-resolve: ## Resolve René's lead sets on today's state: make bench-resolve [SOURCE=golden|golden:ranking|questions|focus|writes] (0 calls)
	$(BENCH_CLI) resolve $(if $(SOURCE),--source $(SOURCE))

# TC.32 (ADR-094, ADR-120): René's chat on the bench, sessions of the console (live on its screen), scored by
# the bench's code (René's checks) with the owner's gates. SET: a lead source (its latest resolved version;
# make bench-resolve first) or a set id. MODELS: a session each (one model per session). Kept as
# evals/runs/assistant-<time>.json (score and JSON export per session); STRICT=1 fails when a gate is not met.
# TC.34: SESSION=<id> asks again in that session, on its own model: ONLY a preset (not_answered, fail,
# partial, not_pass, not_asked, all) or questions ("q01 q05 q07-q09").
eval-assistant: ## René's chat on the bench, a session per model: make eval-assistant [SET=questions|golden|golden:<area>|focus|writes|qs-…] [MODELS=local,mistral] [LIMIT=5] [REPEAT=3] [MODE=auto] [WRITES=1] [STRICT=1] · again in a session: SESSION=<id> [ONLY=not_pass|"q01 q05"]
	@out=evals/runs/assistant-$$(date -u +%Y%m%dT%H%M%SZ).json; \
	  $(BENCH_CLI) run \
	    $(if $(SESSION),--session $(SESSION) --only "$(or $(ONLY),all)",--set $(or $(SET),questions)) \
	    $(if $(MODELS),--models $(MODELS)) $(if $(LIMIT),--limit $(LIMIT)) $(if $(REPEAT),--repeat $(REPEAT)) \
	    $(if $(MODE),--mode $(MODE)) $(if $(WRITES),--writes) \
	    $(if $(STRICT),--strict) > $$out.part; status=$$?; \
	  if [ -s $$out.part ]; then mv $$out.part $$out && echo "→ $$out"; else rm -f $$out.part; fi; \
	  test $$status -eq 0

# The snapshot lives in infra/backups/demo/golden (git-ignored: dumps hold password hashes and the Plane token);
# what it holds and why: scripts/demo_state.py. Reset refuses before touching anything if no bake exists, the
# images or DEMO_NOW differ from the bake, or a graph run is in progress (FORCE=1 skips that last check only).
demo-bake: ## Snapshot the running stack as the golden demo state (both databases, Mailpit, storage, DEMO_NOW)
	@$(UV_SCRIPT) scripts/demo_state.py bake

demo-reset: ## Restore the golden demo state (< 3 min), then print the time and a health summary [FORCE=1]
	@$(UV_SCRIPT) scripts/demo_state.py reset $(if $(FORCE),--force)

##@ Cleanup

clean: ## Remove caches and build output (keeps .venv, node_modules, .env and all data)
	rm -rf .ruff_cache .mypy_cache .pytest_cache api/.ruff_cache api/.mypy_cache api/.pytest_cache \
	       api/.coverage api/htmlcov web/.next web/out web/*.tsbuildinfo
	find . -name __pycache__ -type d -not -path '*/.venv/*' -not -path '*/node_modules/*' -prune -exec rm -rf {} +

nuke: ## DESTRUCTIVE: stop the stack and DELETE every data volume (asks to type "nuke")
	@echo "This stops project po-copilot and deletes ALL its volumes: Plane, Postgres, Mailpit, silo data."
	@echo ".env is kept: the next \`make setup\` re-registers the same Plane admin, API key and webhook secret."
	@read -r -p 'Type "nuke" to confirm: ' answer && [[ "$$answer" == nuke ]] || { echo "aborted"; exit 1; }
	$(COMPOSE) down -v --remove-orphans
