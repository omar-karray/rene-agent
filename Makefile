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
.PHONY: help setup prereqs env bootstrap wait status doctor console llm-check storage-check connectors-check pii-check \
        up down restart ps logs build \
        migrate db-check embeddings-pull embeddings-reembed embeddings-parity \
        knowledge-index knowledge-check knowledge-eval \
        plane-password \
        test lint lint-api lint-web docs docs-build docs-lint docs-deploy method-docs \
        cadenza cadenza-build cadenza-deploy \
        seed ingest analyze analysis analysis-read analysis-ground reanalyze studio e2e eval eval-grounding eval-report eval-match eval-baseline eval-assistant \
        eval-analysis sweep-themes \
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
migrate: ## Apply Alembic migrations + LangGraph's checkpoint tables (idempotent; run after a pull)
	$(COMPOSE) exec copilot-api python -m app.db.migrate

# Embeddings (ADR-055): EmbeddingGemma on the self-hosted model server by default (EMBEDDINGS_BACKEND=server),
# in process as the fallback (EMBEDDINGS_BACKEND=local). The fallback's files are the only model download
# (~1.2 GB into the copilot-models volume); the API then loads them from the volume only. Run by `make setup`.
embeddings-pull: ## Download the in-process fallback's embedding model once into the copilot-models volume, then time it
	$(COMPOSE) exec copilot-api python -m app.core.embeddings pull

# After a switch of EMBEDDINGS_BACKEND (or EMBEDDINGS_MODEL): vectors of two runtimes are never mixed.
embeddings-reembed: ## Re-embed every feedback, theme centroid and knowledge section with the configured embedder (one run)
	$(COMPOSE) exec copilot-api python -m app.reembed

embeddings-parity: ## Server vs in-process vectors on a fixed seed sample: cosine and nearest-neighbour agreement
	$(COMPOSE) exec -T -e PYTHONPATH=/app copilot-api python /repo/evals/embeddings/parity.py

db-check: ## Schema at head and in sync, vector insert + nearest neighbours, checkpoint round trip, embedding timings
	$(COMPOSE) exec copilot-api python -m app.db.check

# The knowledge index (ADR-052): the Cadenza wiki (seed/docs) and the docs site pages, never docs/*.md (rule 14).
# Incremental: only new or changed sections are embedded (configured embedder). Also from the console's Runs page.
knowledge-index: ## Index the wiki and docs site sections for René's search (incremental, recorded as a run)
	$(COMPOSE) exec copilot-api python -m app.console_knowledge index

knowledge-check: ## The knowledge index against the pages now: stale, missing, orphan rows (non-zero when stale)
	$(COMPOSE) exec copilot-api python -m app.console_knowledge check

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

storage-check: ## From inside copilot-api: health of both storage backends + a put/get/list/delete round trip
	$(COMPOSE) exec copilot-api python -m app.core.storage

connectors-check: ## From inside copilot-api: read-only round of the Plane and Mailpit clients
	$(COMPOSE) exec copilot-api python -m app.connectors

pii-check: ## From inside copilot-api: every Mistral call of the call log scanned for names, e-mails, phones, URLs (0 expected)
	$(COMPOSE) exec copilot-api python -m app.pii_check

##@ Development

test: ## Unit + graph tests, offline
	cd api && uv run pytest

# CI (.github/workflows/ci.yml) calls these same targets, one job per part, so local and CI cannot diverge.
lint: ## ruff (api + scripts + infra + evals), mypy, eslint, tsc, docs lint (docs site + Cadenza wiki)
	@$(MAKE) --no-print-directory lint-api
	@$(MAKE) --no-print-directory lint-web
	@$(MAKE) --no-print-directory docs-lint
	@$(MAKE) --no-print-directory cadenza-build

lint-api: ## ruff check + format check (api, scripts, infra, evals), mypy (app + the eval runners)
	cd api && uv run ruff check . ../scripts ../infra ../evals && uv run ruff format --check . ../scripts ../infra ../evals
	cd api && uv run mypy && uv run mypy ../evals/run.py && uv run mypy ../evals/stories/run.py \
	  && uv run mypy ../evals/match.py && uv run mypy ../evals/baseline/run.py && uv run mypy ../evals/knowledge/run.py \
	  && uv run mypy ../evals/assistant/run.py ../evals/assistant/oracles.py ../evals/assistant/scoring.py \
	    ../evals/assistant/focus.py \
	  && uv run mypy ../evals/embeddings/parity.py && uv run mypy ../evals/analysis/themes.py

lint-web: ## eslint + tsc (web)
	cd web && pnpm lint && pnpm typecheck

##@ Docs site (public, French: docs/site, Astro Starlight; deployed by Workers Builds, see docs/site/README.md)

docs: ## Docs site dev server (http://localhost:4321)
	cd docs/site && pnpm install --frozen-lockfile && pnpm dev

# Generated from api/app/domain/method.py (the rules' numbers as the code reads them); `make test` fails while stale.
method-docs: ## Write the reference page « René's method » (EN + FR) from the code's rules (offline, no stack)
	cd api && uv run python -m app.method_docs

docs-build: ## Build the static site into docs/site/dist, then run the docs lint (fails closed, as in the deploy)
	cd docs/site && pnpm install --frozen-lockfile && pnpm run build

# The site's `pnpm run build` is `astro build && python3 ../../scripts/docs_lint.py src public dist`: the same build
# as the deploy, so the lint always runs on a fresh dist and a failure stops `make lint` like it stops a deploy.
docs-lint: docs-build ## Fresh build + scan of sources and dist: secrets, private IPs/hosts, real e-mails, the brief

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

# Upload to the Worker `cadenza-wiki` (no Git integration): what is on this Mac is what gets published.
# First time: Cloudflare Access goes on the Worker's workers.dev address BEFORE the real site (seed/site/README.md).
cadenza-deploy: cadenza-build ## Publish the wiki now from this Mac (build, lint, wrangler deploy to the cadenza-wiki Worker)
	@test -n "$(call env_value,CLOUDFLARE_ACCOUNT_ID)" \
	  || { echo "CLOUDFLARE_ACCOUNT_ID is not set in .env (see: wrangler whoami)"; exit 1; }
	cd seed/site && CLOUDFLARE_ACCOUNT_ID=$(call env_value,CLOUDFLARE_ACCOUNT_ID) pnpm exec wrangler deploy

##@ Data and demo

seed: ## Load the Cadenza dataset into accounts, storage, Mailpit and Plane (idempotent; make seed T=plane for one)
	$(COMPOSE) exec copilot-api python -m app.seed.load $(T)

ingest: ## Run the ingest graph: the four channels into the feedback table (idempotent; same as POST /ingest/run)
	$(COMPOSE) exec copilot-api python -m app.graphs.ingest

analyze: ## Run the analyze graph on the active model: extract, embed, cluster, name themes (idempotent)
	$(COMPOSE) exec copilot-api python -m app.graphs.analyze

# Analysis v2 (ADR-056), side by side with v1 until the cutover. `analysis-read` runs the reading stage alone:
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

# TC.9, ADR-049: the console's « Reset analysis », same code (app/console_reset.py). Shows what it clears and keeps,
# asks to type "reanalyze" (FORCE=1 skips the question), then clears; refused while a run is in progress.
reanalyze: ## Clear what René derived (themes, requests, scores, stories, his Plane items), keep the feedback [SCOPE=grouping|reading] [FORCE=1]
	@scope='$(or $(SCOPE),grouping)'; [[ "$$scope" == grouping || "$$scope" == reading ]] \
	  || { echo "usage: make reanalyze [SCOPE=grouping|reading] [FORCE=1]"; exit 2; }; \
	$(COMPOSE) exec -T copilot-api python -m app.console_reset --scope "$$scope" --preview || exit 1; \
	if [[ -z "$(FORCE)" ]]; then \
	  read -r -p 'Type "reanalyze" to confirm: ' answer && [[ "$$answer" == reanalyze ]] || { echo "aborted"; exit 1; }; \
	fi; \
	$(COMPOSE) exec -T copilot-api python -m app.console_reset --scope "$$scope"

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

eval: ## LLM evals (host, sequential): make eval PROVIDER=local|mistral [LIMIT=40|all] [CASES=1: the multi-need cases, read then grounded]
	@test -n "$(PROVIDER)" || { echo "usage: make eval PROVIDER=local|mistral [LIMIT=40|all] [CASES=1]"; exit 2; }
	cd api && PYTHONPATH=. uv run python ../evals/run.py --provider $(PROVIDER) \
	  $(if $(LIMIT),--limit $(LIMIT)) $(if $(CASES),--cases)

eval-grounding: ## Grounding retrieval on gold pairs (host, embeddings only, no LLM call): recall@k, MRR, the floor
	cd api && PYTHONPATH=. uv run python ../evals/run.py --grounding

# Analysis v2 measured on the live data, no model call (ADR-069): run in copilot-api (database, Plane at hand),
# kept as evals/runs/analysis-themes[-sweep]-<time>.json, then rendered on the host into evals/analysis/report.md.
define analysis_kept
	@out=evals/runs/analysis-themes$(2)-$$(date -u +%Y%m%dT%H%M%SZ).json; \
	  $(COMPOSE) exec -T -e PYTHONPATH=/app copilot-api python /repo/evals/analysis/themes.py $(1) > $$out.part \
	  && mv $$out.part $$out && echo "→ $$out" || { rm -f $$out.part; exit 1; }; \
	  cd api && PYTHONPATH=. uv run python ../evals/analysis/themes.py report ../$$out
endef

eval-analysis: ## Analysis v2's themes against the gold (0 model calls): count, requests per theme, family and topic purity
	$(call analysis_kept,score,)

sweep-themes: ## THEME_DISTANCE swept on the stored request centroids vs the gold families (0 calls): the plateau
	$(call analysis_kept,sweep,-sweep)

eval-report: ## Re-render evals/report.md from the kept runs (extract, e2e, match, baseline, assistant): 0 model calls
	@cd api && PYTHONPATH=. uv run python ../evals/run.py --report

# TR.2 / TB.1: measured in copilot-api (database, Plane, model URL at hand); the JSON is kept on the host as
# evals/runs/<name>-<time>.json (the container mounts evals read-only), then the report is re-rendered.
define in_api_kept
	@out=evals/runs/$(1)-$$(date -u +%Y%m%dT%H%M%SZ)$(2).json; \
	  $(COMPOSE) exec -T -e PYTHONPATH=/app -e LLM_RECORD=false copilot-api python $(3) > $$out.part \
	  && mv $$out.part $$out && echo "→ $$out" || { rm -f $$out.part; exit 1; }
	@$(MAKE) --no-print-directory eval-report
endef

eval-match: ## Backlog matching on the live data: make eval-match VARIANT=shortlist (0 calls)|v1|v2 (~24 calls)
	@test -n "$(VARIANT)" || { echo "usage: make eval-match VARIANT=shortlist|v1|v2"; exit 2; }
	$(call in_api_kept,match,-$(VARIANT),/repo/evals/match.py $(VARIANT))

eval-baseline: ## Free-agent baseline (TB.1): make eval-baseline [RUNS=3] (≤ 10 calls per run, + 10)
	$(call in_api_kept,baseline,,/repo/evals/baseline/run.py run --runs $(or $(RUNS),3))

# TU.4 lane A0: René's real chat turn on the live data, one question at a time (~2 to 4 model calls each), the
# expected figures and objects computed by code at run time. Kept as evals/runs/assistant-<time>.json, then
# scored on the host into evals/assistant/report.{json,md}; BASELINE=1 makes a full run the baseline.
eval-assistant: ## René's chat, by layer: make eval-assistant [LAYER=objects] [LIMIT=5] [BASELINE=1] [SET=qs-…] [TOOLS=six] (~15-20 min)
	@out=evals/runs/assistant-$$(date -u +%Y%m%dT%H%M%SZ).json; \
	  $(COMPOSE) exec -T -e PYTHONPATH=/app -e LLM_RECORD=false copilot-api python /repo/evals/assistant/run.py run \
	    $(if $(LAYER),--layer $(LAYER)) $(if $(LIMIT),--limit $(LIMIT)) $(if $(SET),--set $(SET)) \
    $(if $(TOOLS),--tools $(TOOLS)) > $$out.part \
	  && mv $$out.part $$out && echo "→ $$out" || { rm -f $$out.part; exit 1; }; \
	  cd api && PYTHONPATH=. uv run python ../evals/assistant/run.py report ../$$out $(if $(BASELINE),--save-baseline)
	@$(MAKE) --no-print-directory eval-report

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
