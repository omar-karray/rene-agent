# TASKS — build plan for coding agents

Ordered by phase as in `docs/PLAN.md` (v2.1). Task ids are unchanged from the first version, so the journal and ADRs
still match. Status: `[ ]` open · `[~]` in progress · `[x]` done. One task = one PR-sized change.
Horizon tag: **C** Core (~3 wk) · **P** Pro (~5 wk) · **F** Full (~8 wk) · **S** stretch. Stopping at any horizon must
leave a complete, rehearsed demo; never start a task of a later horizon while one of an earlier horizon is open.
Every phase exit: eval gate on both providers (D10), `make demo-bake`, journal entry.

## P0 — Foundations and risk spikes
- [x] **T0.1** `C` Git repo, layout (`api/ web/ seed/ evals/ infra/ scripts/ docs/`), Makefile (honest stubs), `.env.example`, `make env` (secrets), README; docs synced with PLAN v2.1.
- [x] **T0.2** `C` Core compose: Traefik ≥ v3.6.1 (only entry point, `*.localhost`), postgres+pgvector (DBs copilot/prefect), mailpit, copilot-api stub (`/health`, `/debug/sse`), copilot-web stub. Pinned tags, healthchecks. Check: every URL answers, SSE streams through Traefik.
- [x] **T0.3 / S1** `C` Plane spike: pinned release in the stack (plane-db pg15, migrator, api, worker, beat, web, space, admin, live, proxy, valkey, rabbitmq), no bucket. `docs/PLANE.md` (admin, workspace `cadenza`, API key). Prove by script: project, work item, intake, comment; **rate limit**; **backdating**; **webhook to `copilot-api` incl. Intake**. Fallbacks named; Plane fails in 1.5 d → Vikunja ADR.
- [x] **S2** `C` (`app/core/storage.py`, `make storage-check`; `copilot-storage` volume to add to T9.4) `Storage` interface (`s3`, `local`, runtime switch, best-effort writes), round-trip against silo from the api container (R2 = same backend, other endpoint).
- [x] **S3** `C` (GO for live local stories; `reasoning_effort="none"`; unreachable host fails in ~3 s; embeddings = embeddinggemma-300m; cloud = `mistral-medium-2604`) LLM spike: structured output (`json_schema`) local (Mac mini) + Mistral, throughput, unreachable-host behaviour; choose the embeddings model and the dated Mistral id; go/no-go for live local stories.
- [x] **S4** `C` (14 French pages; `scripts/docs_lint.py` in `make lint` and in the build, fail closed; Worker `thiga-po-copilot` at https://thiga-po-copilot.ok-demo.workers.dev behind Access, preview URLs off; Workers Builds on `main` green (root `docs/site`, build `pnpm install --frozen-lockfile && pnpm run build`, deploy `npx wrangler deploy`, branch builds off); `make docs-deploy` for quick fixes. Open, before sharing with Thiga: an Access policy that allows the jury's e-mails (the one-time PIN is not sent today, only the Cloudflare-account login works)) Docs site: Starlight in `docs/site/` (FR), block pages, docs lint, Cloudflare Workers (static assets) + Workers Builds (ADR-021 amended; was Pages).
- [x] **T0.4** `C` (`/health` = readiness: 7 checks run concurrently, 3.5 s cap each, 200 ok/degraded, 503 when a required one (db, active storage, active LLM) is down; `/health/live` = liveness for the Docker healthcheck; probes shared with `/system/overview` in `app/probes.py`) FastAPI skeleton grows: settings (pydantic-settings), `/health` checking db, storage, mailpit, plane, LM Studio, Mistral.
- [x] **T0.5** `C` Next.js skeleton grows: shadcn, layout with nav + header model badge, API client, health page. Done: product shell in `app/(produit)/` (nav with "À venir" pages, model badge from `/health/llm`, discreet console link), bilingual FR/EN UI with a switch (French default, localStorage, typed dictionaries in `web/lib/i18n/`), shared `request()` in `web/lib/api.ts` (503 + JSON = data), `/etat` page on the `/health` contract.
- [x] **TC.1** `C` Developer console at `/console` (English, local only, no public docs page): live architecture overview (`/system/overview`), dataset review for T2.2 (`seed/review/decisions.json`), tasks, journal, plan & docs (whitelisted, never the brief). `make console`, URL in `make status`.
- [x] **TC.2** `C` (ADR-026) Console Playground at `/console/playground`: chat with the active model (no tools, no product data), streamed (`POST /llm/playground`, SSE: token / done / error), system prompt, stop, per-answer metrics (provider, model, first token, seconds); replay and locked Mistral refused (409).
- [x] **TC.3** `C` (owner go, 2026-12-03) Console "Graphs & runs" at `/console/graphs`: data counts + themes, each graph drawn from the compiled graph (`get_graph().draw_mermaid()`, rendered with Mermaid in the browser), runs with time and model calls per node (`app/graphs/recorder.py`, in `run.stats.steps`), eval report in Plan & docs (`evals/` mounted read-only).
- [x] **TC.4** `C` (owner go, 2026-12-03) LLM call log: every model call of a graph run as the provider received it (after redaction) and as it answered, in local Postgres (`llm_call`, `llm_system_prompt` once per distinct text; migration 0004), written as each call ends (`app/graphs/calls.py`, a LangChain callback handler next to the step recorder); console: click a run's model-call count to read its calls, instructions on demand. To cover in T9.4 (`make demo-bake`).
- [x] **TC.5** `C` (owner go, 2026-12-03) LangGraph Studio, local: `make studio` → `https://smith.langchain.com/studio/?baseUrl=http://localhost` (Chrome: allow local network access once); the same compiled graphs bound to the live context by code (`app/studio.py`, ADR-033), no tracing, loopback only; Studio runs land in the `run` table with `source: studio`, their steps and, for analyze, their model calls.
- [x] **TB.0** `C` One-command reviewer setup: `make setup` (prereqs → env + up → wait → bootstrap → status), idempotent `make bootstrap` (Plane admin, workspace, API key, webhook, SMTP → Mailpit, no click), `make status`, `plane-password`, `clean`, guarded `nuke`. Verified live + from zero (journal).
- [ ] **TB.1** `C` Free-agent baseline (½ d): one ReAct agent on 10 seed items, JSON validity and failures measured.

## P1 — Walking skeleton (golden path, thin, 10 seed items)
- [x] **T1.1** `C` (ADR-024; per-request header and run storage come with the graphs) `app/core/llm.py`: provider factory (local / mistral / replay), runtime switch, `structured(model, schema, prompt)` with retry-on-validation-error, run metrics.
- [x] **T1.2** `C` (`app/core/embeddings.py`: fastembed 0.9.1 supports `google/embeddinggemma-300m` natively (ONNX export not gated), 768 d, document/query prompts of the model card, one text per call (padding measured slower); `FakeEmbedder` (feature hashing) for tests; model in the `copilot-models` volume, downloaded only by `make embeddings-pull` (in `make setup`), loaded with `local_files_only` at runtime; onnxruntime telemetry off. The volume is a cache, not demo state: T9.4 needs not dump it) In-process embeddings (`fastembed`, fixed dimension), fake embeddings for tests (ADR-020).
- [x] **T1.3** `C` (`app/db/models.py`, `session.py`, `migrations/` (config in `pyproject.toml`, no alembic.ini), revision `0001`; HNSW cosine index on `feedback.embedding`; vocabularies as VARCHAR + CHECK; `make migrate` explicit, called by `make setup`, never at container start; `make db-check`) SQLAlchemy models + Alembic (ARCHITECTURE §5, stable theme identity), pgvector index.
- [x] **T1.4** `C` (`app/db/checkpointer.py`: `AsyncPostgresSaver` on a psycopg pool, tables set up by `make migrate`; interrupt → resume tested offline on the in-memory saver and live in `make db-check`; wiring into the API lifespan comes with the first graph, T6.4) `PostgresSaver` checkpointer (psycopg3).
- [x] **T3.1** `C` `MailpitClient`, `PlaneClient`, `Storage` + respx fixtures. *(Storage done in S2; Plane/Mailpit facts in `docs/PLANE.md`; `make connectors-check`.)*
- [x] **T3.2** `C` `ingest` graph (parallel fetch → normalize → dedupe → upsert → archive raw). `/ingest/run`. *(`make ingest`; accounts via `make seed T=accounts`; migration 0002; owner confirmed account matching by e-mail domain (ADR-027) and same-author dedupe, earliest kept (ADR-028).)*
- [x] **T4.1** `C` (`app/domain/insight.py` schema + verbatim quote grounding in code, `app/graphs/analyze_extract.py` `extract_insights`, `prompts/extract_feedback.md` v3 with the canon's module catalogue rendered by code (ADR-029), router `check` hook sharing the single retry; batch size 1 chosen by measurement vs 5; full local run v3: kind 97.8 % (v2 96.3 %), JSON 99.3 % first try / 99.6 % after retry, injection 1/1; urgency left untuned on purpose (ADR-030)) Extraction node + prompt + `FeedbackInsight` schema, batched, customer text delimited.
- [x] **T4.2** `C` (`app/domain/clustering.py`: average linkage, cosine 0.41, min 4, on text + need vectors; `app/graphs/analyze.py`: extract ⇄ embed in chunks of 25, cluster the residual, `name_themes` with `prompts/name_theme.md` v1, save themes + links; migration 0003; `make analyze`; live: 11 themes, 5/5 signals + 6/6 organic, 0 noise; ADR-032) Clustering (deterministic, seeded) + theme naming node (thin; incremental in P3).
- [x] **T5.1** `C` (`app/domain/scoring.py`, 100 % line + branch coverage; rules in `strategy.yaml` `scoring:`, validated by `world.py`; Effort in story points; MoSCoW budgets 60/80/100 % cumulative, LLM proposal = ceiling; suspicious and bug evidence excluded from every factor; values confirmed by the owner, ADR-031) `scoring.py`: reach, confidence, RICE, value/effort, MoSCoW capacity rule (code, D9). 100 % unit coverage.
- [x] **T6.1** `C` (owner go, 2026-12-03; `app/domain/story.py`, `app/graphs/stories_draft.py`, `prompts/draft_story.md` v1; live: 11/11 personas as the scenario expects, all valid on the first attempt) `UserStory` schema, draft prompt (persona from evidence, Gherkin AC).
- [x] **T6.4** `C` (`app/graphs/stories.py`, `stories_store.py`, `stories_routes.py`, 10 graph + 8 route tests; Plane idempotency by external id, ADR-038; live: story 1 drafted in 11.7 s (run 26), approved → CAD-185 (run 27), a second approval 409, one `po-copilot` item in Plane, `exports/stories/story-1.md` in storage) `interrupt()` alone in its node + `/stories/draft` + `/stories/{id}/resume` → idempotent `push_to_plane` + Markdown export to storage.
- [x] **T7.0** `C` (agent; `app/catalog_routes.py` `GET /themes` + `GET /features` (T4.5 part), Insights / Priorisation / Stories pages on TanStack Query, every string in `lib/i18n` FR+EN; checked with headless screenshots on live data; the write paths (re-run, override, draft, approve) left for the owner's click-through) Three bare pages: themes, ranking, story editor with *Valider*.
- [ ] **T9.5** `C` Replay provider keyed by `(graph, node, entity)` + `make record` (re-recorded at every gate).
- [ ] **G1** `C` Exit: reset → seed → ingest → themes → ranking → story → approve → item in Plane, both providers. Dry run #1, slide storyboard v1, backup video v0.

## P2 — Gold set, evals, determinism (dataset as code: `docs/DATASET.md`)
- [x] **T2.0** `C` World canon `seed/world/*.yaml` (company, product, personas, strategy, 25 accounts, 25 backlog items incl. 5 reference stories) + schema, derived facts and integrity validators (`api/app/seed/world.py`). Drafted by Claude, **signed off by the owner 2026-12-03**.
- [x] **T2.1** `C` (273 items; `gold_queries.json` still open) `seed/scenario.yaml` (9 planted signals + noise as specs, dates relative to `DEMO_NOW`) + generator: code expands specs into slots, the LLM writes only the French text (structured output); output frozen in `seed/data/*.json`. Plus `gold_queries.json`.
- [~] **TS.0** `C` (code done: the 30 `seed/docs` pages built in place (no copy) + a home page, "Entreprise fictive" notice on every page, fail-closed build with the docs lint on `seed/docs` + sources + dist, `make cadenza` / `cadenza-build` (in `make lint`) / `cadenza-deploy`; deployed with `make cadenza-deploy` to the Worker `cadenza-wiki` (https://cadenza-wiki.ok-demo.workers.dev), **public for now by owner decision**, linked from the docs site; open: Access on its workers.dev address (owner, later)) Cadenza wiki: Starlight site of the fictional company in `seed/site/` (FR), a Cloudflare Worker with static assets uploaded from the owner's Mac. BookStack (TS.2) stays the live wiki at Full.
- [ ] **T2.2** `C` `seed/labels.json` derived from the slots by code; **owner reads every generated text** (fix / reject), outcome in the journal.
- [x] **T2.3** `C` (`app/seed/load.py`, `make seed [T=plane]`: storage 51 drops, Mailpit 98 mails over SMTP, Plane CAD 25 backlog + 79 intake + 45 comments; sender and date relayed on a first line `De : Name <email> · 2026-11-02 09:30+01:00` (`app/connectors/relay.py`, owner decision), read back by ingestion; idempotent, measured live; demo-bake coverage of Mailpit, `drops/` and plane-db is T9.4's) `seed_mailpit.py` (dates over 8 weeks), `seed_plane.py` (rate-limit aware), `seed_storage.py`. `make seed`, idempotent.
- [ ] **T2.4** `P` (owner idea, 2026-12-03; owner shapes it) More customer sources beyond the support inbox, Intake, comments and in-app: e.g. App Store / Play Store reviews, reaching the agent as drops in storage like in-app comments.
- [~] **T9.1** `C` (local done: `make eval PROVIDER=local [LIMIT=40|all] [BATCH=n]`, seeded stratified order, `evals/runs/*.json` + `report.json` + `report.md`; urgency exact and within one level; Mistral refuses until TT.1; theme recall 5/5 signals + 6/6 organic on the live T4.2 run (scorer still in scratch, to move into `evals/run.py`), backlog matching T4.4) `evals/run.py` v1: theme recall, kind accuracy, JSON validity, latency, cost → `evals/report.md`, both providers.
- [x] **T9.4** `C` (`scripts/demo_state.py`; bake 9 s / 4.7 MB in `infra/backups/demo`, reset 31–37 s measured ×4; Plane uploads covered by the silo volume copy; Prefect added with TS.1) `make demo-bake` / `make demo-reset` (< 3 min): copilot + plane-db + prefect dumps, Plane valkey flush + restart, Mailpit volume, storage golden prefix (silo `po-copilot` bucket + the `copilot-storage` volume of the `local` backend), `DEMO_NOW`.
- [x] **T9.6** `C` (`.github/workflows/ci.yml`: jobs api / web / docs in parallel on the same make targets as local (`lint-api` + `test`, `lint-web`, `docs-lint` + `cadenza-build`), offline, no secrets, actions pinned by SHA; proven in a clean clone with cold caches and no `.env`; README badge. **First real run happens on the owner's push**) GitHub Actions (lint + test), badge.
- [ ] **TH.1** `C` (human) 30-min conversation with a real PO: validate pains and the time figures.

## P3 — Depth of the three blocks + trust
- [ ] **T4.3** `C` Incremental clustering + trends & spike detection on `DEMO_NOW` (pure code, unit-tested, ADR-022).
- [x] **T4.4** `C` (`domain/feature_requests.py` + `graphs/feature_*.py`, prompts `match_backlog` / `write_feature_request` v1, migration 0005, ADR-037; analyze `gather_requests → match_backlog → write_requests → save_requests`; prioritize on real requests; live run 25: 17 requests in 51 s, the 11 theme requests all right, precision 6/6, recall 6/10 (4 small residual requests kept new); open: Teams (signal #8) unscored until TT.3 attributes the account) Feature-request extraction + backlog matching (planted signal #5).
- [ ] **TR.2** `P` Backlog matching v2: top-5 vector shortlist + structured LLM judge; precision/recall in evals.
- [ ] **TT.4** `C` Bug triage path (severity, affected accounts), excluded from RICE (signal #9).
- [ ] **TT.2** `C` Prompt-injection guard: `suspicious_instruction` flag, badge, excluded from scoring (signal #7).
- [ ] **TT.3** `C` `single_account_pressure` detection + effect on Confidence + display (signal #8).
- [ ] **TT.1** `C` PII redaction/restoration on the Mistral path + eval check on recorded payloads.
- [x] **T5.2** `C` (owner go, 2026-12-03; agent build, lead review; `app/graphs/prioritize*.py`, prompts `assess_impact` / `propose_moscow` / `explain_score` v1, ADR-034; dry run on theme stand-ins `python -m app.graphs.prioritize --dry-run`, writes only the run log; live run 22: 30/30 calls valid, 103 s) `llm_assess` (Impact rubric + justification + citations), `moscow` node (LLM proposes, code enforces), `explain` node.
- [x] **T5.3** `C` (`graphs/prioritize_ranking.py` (pure re-rank), `prioritize_scores.py` (SQL), `save_scores` node, `app/prioritize_routes.py`, migration 0006, ADR-039; 10 ranking + 6 route tests; live run 28: 45 calls, 140 s, 15 judgments saved; `GET /prioritize` 36 ms; SSO effort override 7th → 2nd, cleared back) `/prioritize`, `PATCH /features/{id}/score` (PO override, instant re-rank, no LLM).
- [ ] **TT.5** `P` Strategy lens (segment weights + Impact rubric) from an OKR seed file; BookStack source in Full (TS.6).
- [ ] **T6.2** `C` INVEST critic + revise loop (max 2).
- [ ] **T6.3** `C` Relative estimation against nearest estimated stories (= TR.4) + split suggestion > 13 pts. Golden state holds a story thread paused at `interrupt()`.
- [~] **T4.5** `C` (`/analysis/run` + `/runs/{id}/trace` done: `app/analysis_routes.py`, background run, one at a time (409), run id at once (202); `/themes` and `/features` done with T7.0 (`app/catalog_routes.py`); `/feedback` open) `/analysis/run` with SSE progress, `/themes`, `/feedback`, `/features`.

## P4 — Product UX
- [ ] **T7.1** `C` Insights screen (theme cards, sparkline, spike badge, quotes, drill-down).
- [ ] **T7.2** `C` Prioritization screen (editable table, framework switch, capacity, "Pourquoi ?" drawer, quadrant chart).
- [ ] **T7.3** `C` Stories screen (editor, INVEST badges, approve/regenerate/reject, Plane link).
- [ ] **T7.4** `C` Réglages: runtime provider + storage toggles, health, model badge in header.
- [~] **TT.8** `C` (trace + console live panel done: `app/graphs/trace.py` (`TraceHub`, `TraceHandler`: node start/end with numeric counts, model calls, names and numbers only), console "Live run" with Run analyze; per-run latency in `run.stats.steps` (TC.3); product panel with T7.x, cost once a paid provider runs) Live graph trace panel (SSE of node events) + cost/latency per run.
- [ ] **G4** `C` Exit: the horizon's demo script clickable without a terminal; dry run #2 timed.

## P5 — Live moments and extras
- [ ] **TS.4** `C` `POST /simulate/inject` (templates) + "Injecter un signal" button (D7).
- [ ] **T8.2** `P` Plane webhook (or polling fallback) → ingest + triage single item.
- [ ] **TT.6** `P` Sprint proposal (`/sprint/propose`, knapsack in code + screen *Proposition de sprint*).
- [ ] **TT.7** `P` Home "Depuis votre dernière visite" + time-saved counter.
- [ ] **T8.0** `C` (owner decision, ADR-026; right after G1) Assistant v0 in the console, to test the agent along the build: `search_feedback`, `get_themes`, `get_ranking` as they exist, more tools as their graphs land; becomes T8.1/T7.5 in the product.
- [ ] **T8.1** `F` Chat `assistant` (verify `create_react_agent` vs LangChain 1.x `create_agent`), 6 tools, write behind interrupt.
- [ ] **T7.5** `F` Chat drawer (SSE, tool-call chips).
- [ ] **TR.5** `F` FastMCP at `/mcp`; `propose_to_plane` returns an approval URL only. Client: MCP Inspector or Claude Desktop via `mcp-remote`.
- [ ] **T8.3** `F` Weekly digest email via Mailpit SMTP.
- [ ] **TS.1** `F` Prefect server (DB `prefect`) + `copilot-flows`; bookstack + mariadb in the stack.
- [ ] **TS.5** `F` Scheduled flows: `ingest_and_analyze`, `reprioritize` (snapshots), `sync_backlog`, `weekly_digest`, `run_evals`.
- [ ] **TS.2** `F` `BookStackClient` + `make seed-docs`: vision, OKR, 3 personas, 2 PRDs (FR, human-reviewed).
- [ ] **TS.6 / TR.3** `F` Strategy context from BookStack (heading chunker, citations in Impact rationales); approved stories → PRD page (behind the same interrupt).
- [ ] **TR.1** `F` Hybrid feedback search (`tsvector('french')` + pgvector + RRF), recall@10 in evals.

## P6 — Hardening, slides, rehearsal
- [ ] **T9.2** `C` E2E test of the full pipeline (`make e2e`).
- [ ] **T9.3** `C` Démarche page (FR) on the docs site from `JOURNAL.md` + `DECISIONS.md` + eval report.
- [ ] **T9.7** `C` Feature freeze; warm-up script; fallback drills incl. phone hotspot; slides; backup video; dry run #3; Q&A sheet with real numbers.

## Stretch
- [ ] **TS.3** `S` Scenario file + LLM-generated `simulate_activity` flow, tagged `source=sim`, freeze switch.
- [ ] **TT.9** `S` Weak-signal flow (3 accounts to interview + invitation draft, HITL); close-the-loop replies move to `P` if time allows.
- [ ] **T8.4** `S` Langfuse tracing.
- [ ] **TR.6** `S` Plane MCP server in the chat via `langchain-mcp-adapters`.
- [ ] **TR.7** `S` Reranker, only if TR.1 recall@10 < 0.8.
