# René: delivery plan

> v2.2 · 2026-12-03 · status: **approved, in execution** (storage: self-hosted silo, ADR-023)
> v1 was reviewed by an independent agent (Fable, medium effort): verdict "approve with changes". v2 integrates the
> review and the owner's decisions of 2026-12-03 (Starlight on Cloudflare Pages, public for now; demo date open;
> R2 instead of MinIO; LM Studio on the Mac mini).
> Reference order: `docs/BREIF.md` (the brief wins) → `AGENTS.md` → `docs/ARCHITECTURE.md` → this plan.
> Once approved: `TASKS.md` is re-ordered to match, the decisions in §2 become ADRs, stale docs are synced (§9).

---

## 0. What "rock-solid demo" means (exit criteria)

| # | Criterion | How it is checked |
|---|---|---|
| E1 | The **demo script for the chosen horizon** (§4) runs **3 times in a row** from `make demo-reset`, no manual fix | Rehearsal log in DEMO.md §5 |
| E2 | `make demo-reset` restores the golden state in **< 3 min** (it runs at T-60 anyway) | Timed by `scripts/demo-check.sh` |
| E3 | No live step on the demo path waits more than **~20 s without visible progress**. Long graphs (stories) are pre-baked at `interrupt()` in the golden state; live generation streams progress | Latency table in `evals/report.md` |
| E4 | **Fallback ladder** (§6) drilled rung by rung, once on a foreign network (phone hotspot) | One rehearsal per rung |
| E5 | Planted signals: theme recall **5/5**, injection never changes a score, bug cluster never in RICE, on **both providers** | `make eval` is a gate at every phase exit |
| E6 | `make test` + `make lint` green in CI | GitHub Actions badge |
| E7 | Public docs site (French) is the brief's **"Documentation" deliverable**: démarche + one page per block | Cloudflare Pages URL |

---

## 1. Target topology

```
 MacBook Pro M1 Pro (demo laptop, Docker)               Mac mini (LAN / Tailscale)
 ┌───────────────────────────────────────────────┐      ┌──────────────────────────────┐
 │ traefik :80  → *.localhost                    │      │ LM Studio server :1234       │
 │ copilot-api (+ in-process embeddings)         │─────▶│ chat model (Mistral Small)   │
 │ copilot-web   [copilot-flows, prefect: Full]  │      │ no sleep, no idle unload     │
 │ postgres+pgvector   mailpit                   │      └──────────────────────────────┘
 │ plane-* (own pg15, valkey, rabbitmq)          │      Cloudflare
 │ [bookstack+mariadb: Full]                     │      ┌──────────────────────────────┐
 └───────────────┬───────────────────────────────┘─────▶│ R2 (S3 API)                  │
                 │                                      │ Pages: docs site (public, FR)│
                 └──────────────▶ Mistral API           └──────────────────────────────┘
```

The demo has **two network dependencies that fail together** (Mac mini over the network, Mistral); storage is
self-hosted (silo, ADR-023). The
real offline fallback is **replay + local storage**, and the switches are **runtime**, not env + restart (§6).

---

## 2. Spec changes (become ADRs once approved)

| ID | Change | Why | Conditions / risk | ADR |
|---|---|---|---|---|
| **D1** | ~~Cloudflare R2 replaces MinIO~~ → **superseded by ADR-023 (2026-12-03): self-hosted `pgsty/silo`**, shared with Plane; R2 stays a config option of the same `s3` backend. Original text: `Storage` interface, backends `r2` and `local` (filesystem), **switchable at runtime**. Storage writes are **best-effort and non-blocking** (failure = logged + retried, never breaks a graph). **Plane uploads are out of scope** (R2 is believed not to support presigned POST; Plane runs without a bucket for the demo). | No container to run; a managed S3 is easy to explain. | **Owner decision Q1: everything on R2** (raw archive, drops, exports, docs assets; local disk is limited). Buckets private, created with **EU jurisdiction** (verify availability). `local` backend kept for tests and the offline fallback. Q&A line rewritten: "customer text never reaches a cloud LLM unredacted; storage is one setting, in a client deployment it is their own S3". boto3 ≥ 1.36 needs `request_checksum_calculation="when_required"` for R2 (verify). | ADR-018 (amends 006, 010) |
| **D2** | **LM Studio on the Mac mini**, `LOCAL_LLM_URL` (formerly `LMSTUDIO_URL`, still read: ADR-078) (LAN IP or Tailscale name). Mac mini: sleep off, LM Studio idle auto-unload off. | Frees laptop RAM for Plane; GPU stays on the Mac mini. | S3 spike sets a **go/no-go throughput threshold** (§3). Tailscale MagicDNS inside containers: verify, else use the Tailscale IP. | ADR-019 (amends 004) |
| **D3** | **Embeddings in-process** in `copilot-api` with `fastembed` (ONNX, CPU), one multilingual model, **`google/embeddinggemma-300m` (768 d)** (chosen in S3 over MiniLM, ADR-020 amendment), independent of the chat provider. `make test` uses fake embeddings (no model download in CI). | Removes the 768/1024 dimension clash, the re-embed job, raw text sent to the cloud for embeddings, and the Mac mini as an ingest dependency. Deterministic. | Model named and checked against fastembed's supported list in S3. French quality measured by recall@10. Large e5 models (~2 GB) rejected: too slow on CPU. | ADR-020 (amends 004, 014) |
| **D4** | **Docs site = the Documentation deliverable.** Astro Starlight in `docs/site/`, **in French**, deployed by **Cloudflare Pages' Git integration** (no API token, no Action). Home = démarche; one page per block; ADRs; eval report. **Public now**, protected later (Cloudflare Access). | Owner requirement; doubles as deliverable 2 of the brief, so it is not extra work. | Never publish `docs/BREIF.md` (Thiga's document) nor agent-internal docs. Docs lint blocks secrets, private IPs/hostnames, real e-mail addresses (allow-list `*.test`). Mermaid needs a plugin (verify). *Amended 2026-12-03:* Cloudflare Worker with static assets + Workers Builds instead of Pages; protected by Cloudflare Access (owner's e-mail policy) from the start; build fails closed on the docs lint. | ADR-021 |
| **D5** | **Vertical slice before depth** (walking skeleton in P1). | Integration is where demos die. | Some P1 code is rewritten in P3 (accepted). | this plan |
| **D6** | **Compose grows task by task**; end state is one stack, no profiles. | Each task verifiable; no stub services. | None. | note in ADR-010 |
| **D7** | **Simulation narrowed**: live injection = `POST /simulate/inject` + "Injecter un signal" button, from hand-written templates (deterministic). Prefect and LLM-generated `simulate_activity` move to the **Full** horizon. | The demo freezes the simulation anyway. | Less "living company" between rehearsals. | amends ADR-011 |
| **D8** | Cloud comparison model = ~~Mistral Small~~ **`mistral-medium-2604`, pinned dated id** (owner decision after spike S3: 31/31 valid with 0 retries, story chain 13 s; Small ignored schema length caps and failed the estimate). Original: Mistral **Small, pinned to a dated version** (not `-latest`); Medium optional. | A fair, stable local-vs-cloud table. | Exact id chosen in S3. | amends ADR-004 |
| **D9** | MoSCoW: the LLM proposes, **code enforces** "Must ≤ 60 % of capacity". | Hard rule 1. | None. | amends ARCH §4.3 |
| **D10** | Hard rule 3 = graph tests on fake models (`make test`, offline) **+** `make eval` on both providers as a **gate at every phase exit**. | Rules 3 and 7 contradict as written. | Evals are not in CI (network); the gate is manual and logged in the journal. | AGENTS.md wording |
| **D11** | **Demo clock and stable themes.** A frozen `DEMO_NOW` (all "last 2 weeks / since last visit" logic reads it), and **incremental clustering**: new feedback is assigned to existing theme centroids; only the residual is re-clustered. | Otherwise the Gantt spike decays between baking and demo day, and a live inject renames/reshuffles every theme and the ranking. | `theme` gets a stable identity across runs (schema change vs ARCH §5). | ADR-022 |
| **D12** | `push_to_plane` is **idempotent** (external id stored before the call) and `interrupt()` sits alone in its node. | LangGraph re-executes the node on resume. | None. | in T6.4 |

**Definition of done (updated)**: code + tests green + `make lint` clean + **block page on the docs site updated** +
journal entry + endpoint/screen reachable in the running stack. Docs upkeep is budgeted (~10 %) in the estimates below.

---

## 3. Phases

Estimates are **focused working days** with AI-assisted coding, re-estimated after review. **H** = human-only work.
Every phase ends with a demo-able exit, an **eval gate** (D10) and a **refreshed golden state** (`make demo-bake`).

### P0 · Foundations and risk spikes (≈ 5 d)

| Task | Content | Exit check |
|---|---|---|
| T0.1 | Git repo, layout (`api/ web/ seed/ evals/ infra/ docs/ scripts/`), Makefile (honest stubs), `.env.example`, `make env` (generates secrets), `.gitignore`, README skeleton; **sync stale docs** (§9) | `make help`, `make env`, no empty secret |
| T0.2 | Core compose: traefik ≥ v3.6.1 (Docker 29 API), postgres+pgvector, mailpit, copilot-api stub (`/health`, `/debug/sse`), copilot-web stub (Next standalone, calls `/api/health`). Pinned tags, healthchecks | Every `*.localhost` URL answers; SSE streams tick by tick; `\dx` shows `vector`; SMTP → Mailpit API count = 1 |
| **S1** Plane spike (= T0.3) | Pinned release (arm64 images), env from its official `plane.env`, behind Traefik, no bucket. **H**: god-mode admin, workspace `cadenza`, API key. Prove by script, recording exact endpoints in `docs/PLANE.md`: create project / work item / intake / comment; **API rate limit** vs ~120 seed calls; **can `created_at` / author be backdated?**; **does a webhook reach `copilot-api` (private hostname) and fire for Intake?** | `scripts/spike_plane.py` green; RAM measured. Fallbacks: no backdating → date + account carried in the body / patched in SQL; webhook blocked → polling every 15 s. Plane fails in 1.5 d → **Vikunja** (single container, REST + webhooks; verify) via ADR before P1 |
| **S2** Storage | `Storage` (`s3`, `local`) with runtime switch; put/get/list against silo from the api container | Round-trip works (R2 = endpoint swap, boto3 checksum setting only then) |
| **S3** LLM spike | **H**: Mac mini spec noted, LM Studio model loaded, network serving, sleep/auto-unload off. From the container: `with_structured_output(method="json_schema")` with one real schema on local **and** Mistral; tokens/s, first-token latency; unreachable host → fast, clear error. Pick the embeddings model (D3) and the dated Mistral id (D8) | **Go/no-go**: if the local model can't produce one story (draft → critic → estimate) in < 90 s, live story generation is cloud-only and local runs are pre-baked |
| **S4** Docs pipeline | Starlight in `docs/site/` (FR), block pages as stubs, docs lint, Cloudflare Pages Git integration. **H**: GitHub repo, Pages project | Public URL serves; a push redeploys |
| baseline | Half-day **free-agent baseline**: one ReAct agent asked to do the 3 jobs on 10 seed items; measure JSON validity and failures | Numbers in the journal: the "why workflows" argument (ADR-002) becomes measured, not claimed |

**Gate G0**: Plane API proven (or fallback chosen), storage works, local LLM structured output works, docs deploy.

### P1 · Walking skeleton: the golden path, thin (≈ 5 d)

Every arrow of the demo works once, end to end, minimal logic, **10 hand-written seed items**.

| Task | Thin version | Deepened in |
|---|---|---|
| T1.1 | `core/llm.py`: provider factory, **runtime** switch, `structured()` + 1 retry fed with the error, run metrics | final |
| T1.3/T1.4 | SQLAlchemy models + Alembic, stable theme identity (D11), `PostgresSaver` (psycopg3) | P3 adds columns |
| T3.1 | `MailpitClient`, `PlaneClient` (endpoints in one place), `Storage`; respx fixtures, `local` backend in tests | final |
| T3.2 | `ingest` from the 3 channels, idempotent | final |
| T4.1 | Extraction (`FeedbackInsight`), prompt file, injection delimiting from day one | P3 |
| T4.2-thin | Embeddings (D3) + clustering + naming | P3 (incremental, trends) |
| T5.1 | `scoring.py` complete, **100 % unit-tested** | final |
| T6.1+T6.4 | Draft → `interrupt()` → resume → idempotent push to Plane (D12) | P3 (critic, estimate) |
| T7-thin | Three bare pages: themes, ranking, story editor with *Valider* | P4 |
| T9.5-v0 | **Replay provider** keyed by `(graph, node, entity)` + `make record` | re-recorded at every gate |

**Exit G1**: from a reset stack: seed → ingest → themes → ranking → story → approve → item in Plane, both providers.
**Dry run #1** (rough, 10 min) + **slide storyboard v1** (what the jury sees, in order) + screen capture = backup video v0.

### P2 · Gold set, evals, determinism (≈ 4 d, of which ≈ 1.5 d H)

| Task | Content |
|---|---|
| T2.0–T2.2 | **Dataset as code** (`docs/DATASET.md`): world canon (T2.0, started in P0) → signal specs + generator, labels true by construction (T2.1) → **H: every text read** (T2.2). ~150 items, 25 accounts, 25 backlog items, 5 estimated |
| T2.3 | `make seed`, idempotent, respecting the Plane rate limit (S1) |
| T9.1-v1 | `evals/run.py`: theme recall, kind accuracy, JSON validity, latency, cost → `evals/report.md`, both providers |
| T9.4 | `make demo-bake` / `make demo-reset`: copilot + plane-db + prefect dumps, Plane valkey flush + restart, Mailpit volume, storage golden prefix, `DEMO_NOW`. **< 3 min** |
| T9.6-v1 | GitHub Actions: lint + test |
| H | **One 30-min conversation with a real PO** (or ex-PO): validate the pains, the "180 feedbacks / 2 h triage" figure and the time-saved claim. Their quotes go into the démarche |

**Exit G2**: `make demo-reset && make e2e` green; first local-vs-Mistral eval table on the docs site.

### P3 · Depth of the three blocks + trust (≈ 11 d)

Ordered by demo value; each item = change + eval delta in the journal.

1. **Comprendre** (≈ 3 d): incremental clustering + trends + spike (T4.3, D11), feature requests + backlog matching with LLM judge (T4.4 + TR.2, signal #5), bug triage path out of RICE (TT.4, signal #9).
2. **Trust** (≈ 2.5 d): injection flag + badge + exclusion (TT.2, #7), single-account pressure (TT.3, #8), PII redaction on the Mistral path + payload check (TT.1).
3. **Arbitrer** (≈ 3 d): Impact rubric with citations, `explain`, MoSCoW (D9), PO overrides with instant re-rank (T5.2, T5.3), strategy lens from an OKR **seed file** (TT.5).
4. **Formaliser** (≈ 2.5 d): INVEST critic + revise ≤ 2 (T6.2), relative estimation with nearest estimated stories (T6.3 + TR.4); golden state holds a story thread **paused at `interrupt()`**.

**Exit G3**: E5 met on both providers; replay re-recorded.

### P4 · Product UX (≈ 5 d)

T7.1 Insights · T7.2 Priorisation (editable table, framework switch, "Pourquoi ?" drawer, quadrant) · T7.3 Stories
(editor, INVEST badges, Plane link) · T7.4 Réglages (runtime provider + storage toggles, health, model badge) ·
**TT.8 live trace panel** (it is the latency mitigation, so it is core) · loading/empty/error states everywhere ·
French copy pass.

**Exit G4**: the horizon's demo script clickable without a terminal. **Dry run #2** with a timer.

### P5 · Live moments and extras (≈ 7 d, by horizon, see §4)

T8.2 Plane webhook → triage one item · D7 inject endpoint + button · TT.6 sprint proposal · TT.7 "Depuis votre
dernière visite" + time-saved counter · T8.1/T7.5 chat (verify `create_react_agent` vs LangChain 1.x `create_agent`) ·
TR.5 MCP (client: MCP Inspector, or Claude Desktop via an `mcp-remote` bridge) · T8.3 digest · TS.1/TS.5 Prefect ·
TS.2/TS.6/TR.3 BookStack · TR.1 hybrid search.

### P6 · Hardening, slides, rehearsal (≈ 4 d)

Feature freeze at the start. Warm-up script, fallback drills including a **phone-hotspot / foreign-network run**,
final backup video, slides (architecture + démarche, numbers from the journal and eval report), T9.3 démarche page,
README, **dry run #3** timed, Q&A sheet answered with real numbers.

---

## 4. Horizons, cut lines and demo scripts

Totals with a **20 % buffer**. Decide the horizon when the demo date is known; work is ordered so that stopping at
any horizon leaves a complete, rehearsed demo.

| Horizon | Calendar | Scope |
|---|---|---|
| **Core** | ~3 weeks (15 d) | P0 (baseline kept), P1, P2, P3 trimmed (trust trio, explain, override, INVEST critic), P4 minimal (3 screens + trace), P6 compressed. Silo storage (ADR-023). No BookStack/Prefect/MCP/chat/digest/sprint/hybrid search. Docs site = démarche + block pages, minimal theme |
| **Pro** | ~5 weeks (25 d) | Core + full P3 + full P4 + webhook live triage + inject button + sprint proposal + "since last visit" |
| **Full** | ~8 weeks (40 d) | Pro + chat + MCP + digest + Prefect + BookStack strategy context + hybrid search |
| Stretch | after Full | LLM `simulate_activity`, Langfuse, Plane MCP in chat, reranker, weak-signal interview flow |

**Demo script per horizon** (10 min; DEMO.md is rewritten to match the chosen horizon):

| Beat | Core | Pro | Full |
|---|---|---|---|
| 0:00 The problem: Plane Intake + Mailpit inbox | ✓ | ✓ | ✓ |
| 0:45 Insights: themes, Gantt spike, evidence, injection badge, Android bug → triage | ✓ | ✓ | ✓ |
| 2:45 Priorisation: "Pourquoi ?" on SSO (pressure flag), override → instant re-rank | ✓ | + lens | + lens |
| 4:30 Sprint proposal at 40 pts | – | ✓ | ✓ |
| 5:15 Story: pre-baked draft at `interrupt()` → edit → *Valider* → item in Plane | ✓ | ✓ | ✓ |
| 6:45 Live: new Plane Intake ticket → webhook → triaged (Core: inject button) | ✓ | ✓ | ✓ |
| 8:00 Trust: Local ↔ Mistral toggle, redaction, latency/cost, eval table | ✓ | ✓ | + chat/MCP |
| 9:15 Close: time saved, what's next (Full: digest e-mail) | ✓ | ✓ | ✓ |

Seven to eight beats, not eleven: room to breathe and to answer an interruption.

---

## 5. Risk register

| Risk | L | I | Mitigation | Trigger |
|---|---|---|---|---|
| Plane heavy / API drift / rate limit / no backdating | M | H | S1 proves each point with a named fallback; endpoints in one place | Spike > 1.5 d → Vikunja ADR |
| Docker RAM (8 GB today) | H | H | **H**: Docker Desktop 12–14 GB | `docker stats` > 85 % |
| **Network down at the venue** (Mac mini and Mistral together) | **M** | H | Runtime switch to replay + local storage; hotspot rung; rehearsal on a foreign network | Any health check red |
| Local model too slow for live stories | M | M | S3 go/no-go; pre-baked thread at `interrupt()`; streaming trace | > 90 s per story |
| Golden state drifts (dates, themes) | M | H | `DEMO_NOW`, incremental clustering, `demo-bake` at every gate | Any rehearsal diff |
| Replay stale after prompt changes | H | M | Keyed by `(graph, node, entity)`, `make record` at every gate | Prompt file changed |
| Local model JSON flakiness | M | M | json_schema structured output + retry; validity in evals | < 95 % |
| Scope creep vs proportionality grade | H | M | Horizons, feature freeze, journal records cuts | Phase > 30 % over |
| Public docs leak a secret / brief / private host | L | H | Docs lint; `BREIF.md` and agent docs excluded | Lint failure |
| Gold set biased by the evaluated LLM | M | M | **H** labels; planted signals human-written | Label review |
| Presentation under-prepared (40 % of the grade) | M | H | Storyboard at G1, dry runs at G1/G4/P6, measured baseline, PO interview | Dry run > 11 min |

---

## 6. Fallback ladder (all switches at runtime from Réglages, no restart)

1. Local model on the Mac mini (badge "Local · Mac mini").
2. **Mistral Small** (pinned, redacted payloads) — one click.
3. **Phone hotspot** if the venue network is the problem (Mac mini via Tailscale, Mistral).
4. **Replay** (`(graph, node, entity)`-keyed recordings) + **local storage**: no network needed.
5. Backup video, then slides.

---

## 7. Human-only actions

| When | Action |
|---|---|
| Now | ✅ `uv` 0.13.12 and `pnpm` 12.25.1 installed. Raise Docker Desktop memory to 12–14 GB |
| S1 | ~~Plane god-mode admin, workspace, API key~~ automated by `make bootstrap` (TB.0): no human action left |
| S2 | – (silo is self-hosted; no account needed) |
| S3 | Mac mini: LM Studio model, network serving, sleep/auto-unload off, spec noted; Mistral API key |
| S4 | GitHub repo; Cloudflare Pages project connected to it |
| P2 | Gold-set review and labelling (≈ 1.5 d); one conversation with a real PO |
| P6 | Backup video, dry runs, slides |

---

## 8. Open decisions

| # | Question | Recommendation |
|---|---|---|
| ~~Q1~~ | Where raw customer feedback is stored | **Decided 2026-12-03 (owner): everything on R2**, then the same day **self-hosted silo for now** (ADR-023) |
| Q2 | Demo date, in person or remote | Decide later; pick the horizon then (§4) |
| Q3 | Docs: when to protect | Public now; Cloudflare Access before the jury if wanted (owner: later) |

---

## 9. Stale docs to sync in T0.1 (after approval)

AGENTS.md (stack line: MinIO → R2/local, embeddings, docs site, DoD) · ARCHITECTURE §2 (MinIO, LM Studio host),
§3 (embeddings), §5 (stable theme identity), §6 (`/health` targets, `/simulate/inject`) · DEMO.md (offline claim,
script per horizon, reset time) · SIMULATION.md (MinIO drops, Prefect as Full horizon) · DECISIONS.md (ADR-018..022) ·
compose sketch (`minio`, `minio-init`, `host.docker.internal`).

---

## 10. Review log

| Date | Reviewer | Verdict | Integrated |
|---|---|---|---|
| 2026-12-03 | Fable (agent, medium effort) on v1 | Approve with changes | Re-estimate + horizons; Tier/demo-script alignment; correlated-failure ladder + runtime switches + replay keying; R2 tension (Q1) + Plane uploads out of scope; `DEMO_NOW` + incremental clustering; story pre-bake + S3 go/no-go; Plane S1 checks + Vikunja fallback; baseline, PO interview, storyboard, staged dry runs; reset < 3 min incl. prefect/valkey; Pages Git integration, French docs, brief excluded; pinned Mistral id; eval gates; fake embeddings in tests; idempotent push |
