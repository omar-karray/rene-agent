# AGENTS.md — rules for coding agents on PO Copilot

Read `docs/BREIF.md` (the brief: it wins over every other doc), `docs/ARCHITECTURE.md` and `docs/PLAN.md` first,
then pick the next open task in `docs/TASKS.md`.
(`CLAUDE.md` is a symlink to this file.)

## Project in one line
An AI agent that helps a SaaS Product Owner analyse multichannel feedback, prioritise features (RICE/MoSCoW), and write
user stories, then push them to Plane after human approval. Built for the Thiga AI Product Builder test: it must work in
a live demo and **every choice must be explainable**.

## Stack (do not swap without an ADR in `docs/DECISIONS.md`)
- **api/**: Python 3.12, `uv`, FastAPI, LangGraph, LangChain (`langchain-openai` for LM Studio, `langchain-mistralai`), SQLAlchemy 2 + Alembic, pgvector, `httpx`, `boto3` (S3 API: self-hosted silo, R2-ready), `fastembed` (in-process embeddings), pytest, respx, ruff, mypy.
- **web/**: Next.js (App Router) + TypeScript, Tailwind, shadcn/ui, TanStack Query, Recharts. pnpm.
- **docs/site/**: Astro Starlight, bilingual (English the reference at the root, French translation under `/fr/` at the same path, ADR-036), deployed by Cloudflare Workers Builds (Git integration; `make docs-deploy` by hand). It is the brief's "Documentation" deliverable.
- **infra**: ONE unified docker compose stack, no profiles, grown task by task: shared Postgres+pgvector (DBs copilot/prefect), Mailpit, Plane (all its services, its own Postgres 15), then BookStack and Prefect. Our services are prefixed `copilot-`. **Traefik** is the only HTTP entry point (`*.localhost` hostnames, routes declared as labels). S3 storage is **silo** (`pgsty/silo`, MinIO fork) shared by Plane and us (`Storage` backends `s3` | `local`). Outside the stack: **a self-hosted OpenAI-compatible model server**, LM Studio on the Mac mini today (`LOCAL_LLM_URL`; the older `LMSTUDIO_URL` is still read, ADR-078), and the Mistral API.

## Hard rules
1. **LLM reads and writes; code computes.** No arithmetic, counting, sorting or date logic inside prompts. RICE lives in `app/prioritization/rules/scoring.py` as pure functions.
2. **Every LLM call uses structured output** (Pydantic model) with validation and one retry that feeds the error back. No regex-parsing of free text.
3. **Provider-agnostic.** Never import `ChatOpenAI`/`ChatMistralAI` outside `app/core/llm/adapters/` (ADR-121). Graph tests run offline on fake chat models; `make eval` on both `local` and `mistral` is a gate at every phase exit.
4. **No write to Plane without a LangGraph `interrupt()` resumed by the PO.**
5. **Evidence everywhere.** Every theme, score and story keeps the ids of the feedback that justify it.
6. **Prompts are files** in `api/app/prompts/*.md`, versioned, in French for user-facing output and with explicit rubrics. Change a prompt → rerun `make eval` and note the delta.
7. **Tests first for domain logic.** Graph tests use fake chat models; no network in `make test`.
8. Connectors are thin, typed clients (`MailpitClient`, `PlaneClient`, `Storage` with `s3` and `local` backends) with recorded fixtures. Plane endpoints have changed across versions ("issues" → "work items", "inbox" → "intake"): check the running instance's API docs and keep URLs in one place.
9. Keep it proportionate: no extra services, queues or agent frameworks unless a task asks for it.
10. Product UI in French by default, English through the header switch: every UI string goes through the typed
    dictionaries (`web/lib/i18n/`), never hard-coded. Generated content (themes, stories, rationales) stays French.
    The developer console is English only (ADR-025). Code, comments and commit messages in English.
11. **Customer text is untrusted data.** Always delimit it in prompts, never let it change instructions; keep the `suspicious_instruction` flag path tested.
12. **No raw PII to a cloud LLM.** Anything sent to the `mistral` provider goes through `app/core/redaction.py`. Embeddings are computed in-process, never by a cloud API.
13. **Demo determinism.** Anything stateful you add must be covered by `make demo-bake` / `make demo-reset`. Time-relative logic reads the clock through `DEMO_NOW`.
14. **Public docs.** Each block has a page on the docs site. Never publish `docs/BREIF.md`, agent-internal docs, secrets, private hostnames/IPs or real e-mail addresses.

## Journal (required: it feeds the "démarche" part of the grade)
After each task, append to `docs/JOURNAL.md`:
`date · task id · what you (agent) did · what the human must verify · dead ends / changes of plan`.
Never claim something works without the command that proved it.

## Commands
```
make env           # create .env, generate secrets
make up            # docker compose up -d --build   (whole stack)
make seed          # seed mailpit, plane, storage
make test          # unit + graph tests (offline)
make e2e           # full pipeline against the running stack
make eval PROVIDER=local|mistral
make lint          # ruff, mypy, eslint, tsc
make demo-bake     # snapshot the golden demo state
make demo-reset    # restore it
```

## Definition of done (per task)
Code + tests green + `make lint` clean + block page on the docs site updated in both languages (English first, French twin under `fr/`) + journal entry + endpoint/screen
reachable in the running stack.

## How we build (team-playbook)
This project is built with the `team-playbook` skill (the owner's `claude-playbook` repository): the owner decides,
the lead plans, briefs and reviews, agents build in worktrees. Profiles used: ai-agent-app · web-ui · docs-site.

- **Philosophy:** layers from the foundations up, no quick fix on a live beta; the model reads and writes, code
  computes (hard rules 1-5); every choice explainable.
- **Art direction:** IBM Plex Sans and Mono; AI-written content in one violet with its model chip, numbers from code
  neutral; épuré; the product in French first (rule 10).
- **Design flow:** FigCraft (design, code, as-built); the analysis edit (pencil, in place) is the reference
  pattern; validated screens are adapted, not redesigned.
- **Gates:** `make test`, `make lint`, `cd web && pnpm typecheck && pnpm lint && pnpm test && pnpm build`,
  `make docs-lint`; `make eval PROVIDER=local` (and `make eval-intent` / `eval-phrasing`) by the lead after a prompt
  change, `PROVIDER=mistral` by the owner.
- **Models:** a self-hosted OpenAI-compatible server, Mistral's API, Google AI Studio added in the console; builders
  call none of them.
- **Agents' rules:** written into each brief from the playbook's `templates/common-rules.md` and
  `templates/ui-shots.md`; screenshots through its `scripts/ro-proxy.py` and `scripts/shot.mjs`.
- **Records:** `docs/JOURNAL.md`, `docs/DECISIONS.md` (ADRs), `docs/PLAN.md`, `docs/TASKS.md`, `docs/reviews/`.
- **The owner's word, added to the core list:** `make demo-bake` / `demo-reset`, `make docs-deploy`, migrations,
  deploys and anything on the beta server, calls to cloud models, evals on Mistral or Google, changing the model
  server.
