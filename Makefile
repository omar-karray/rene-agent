# PO Copilot: developer entry points. `make help` lists them.
# Targets not built yet fail loudly with the task that will implement them (never a silent no-op).

SHELL := /bin/bash
COMPOSE := docker compose
PROVIDER ?= local

.DEFAULT_GOAL := help
.PHONY: help env up down ps logs build test lint seed e2e eval demo-bake demo-reset

define todo
	@echo "not implemented yet: $(1) (see docs/TASKS.md)"; exit 1
endef

help: ## List targets
	@grep -E '^[a-zA-Z0-9_-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

env: ## Create .env from .env.example and generate secrets (idempotent)
	@./scripts/gen-env.sh

up: env ## Start the whole stack (docker compose up -d --build)
	$(COMPOSE) up -d --build

down: ## Stop the stack (volumes kept)
	$(COMPOSE) down

ps: ## Service status and health
	$(COMPOSE) ps

logs: ## Follow logs (make logs S=copilot-api)
	$(COMPOSE) logs -f --tail=100 $(S)

build: ## Build our images
	$(COMPOSE) build

test: ## Unit + graph tests, offline
	cd api && uv run pytest

lint: ## ruff, mypy, eslint, tsc
	cd api && uv run ruff check . && uv run ruff format --check . && uv run mypy
	cd web && pnpm lint && pnpm typecheck

seed: ## Seed Mailpit, Plane, storage
	$(call todo,T2.3)

e2e: ## Full pipeline against the running stack
	$(call todo,T9.2)

eval: ## LLM evals: make eval PROVIDER=local|mistral
	$(call todo,T9.1)

demo-bake: ## Snapshot the current state as the golden demo state
	$(call todo,T9.4)

demo-reset: ## Restore the golden demo state
	$(call todo,T9.4)
