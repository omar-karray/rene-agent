# René's tools, next generation (TU.4, TU.5): executable plan

Internal planning document (not published on the docs site). Written 2026-12-04 by a planning agent (Fable) from
the lead's recommendation approved by the owner, after a read-only pass on the code; recorded by the lead.
Owner decisions on §8 are pending: this plan is not started until they are taken.

## 1. What already exists (checked in the code)

| Topic | State | Consequence |
|---|---|---|
| Assistant eval | Does not exist: `assistant_system.md` / `assistant_answer.md` cite `evals/assistant/questions.yaml`, no file, no runner; prompts v2/v3 say "Eval not rerun". | Lane A0 first: a baseline on today's six tools. |
| Wiki | `seed/docs/`: 36 French pages, ~19k words, front matter with a stable `slug`, self-contained `##` sections; mounted read-only at `/repo/seed`; never loaded or embedded by the API. | Chunk by `##`, no rewrite. No account pages: accounts come from the canon. |
| Docs site | `docs/site/src/content/docs/`: 22 pages per language, ~83k words, `.md`/`.mdx`; mounted at `/repo/docs`. | The chunker strips MDX; `decisions.md` splits per ADR. |
| Hybrid search | None: no `tsvector`; `retrieval/feedback_search.py` is cosine only; Flux uses `ILIKE`; no `unaccent`. | Build it once, for knowledge chunks only. |
| Embeddings | `core/embeddings.py`: ~0.4 s per text on CPU, `FakeEmbedder` for tests. | ~500–700 chunks ≈ 3–5 min, once, at index time. |
| Backlog | `backlog/snapshot.py` (60 s cache) + `backlog/links.py`; `GET /backlog` gives per item its requests, `feedback_count`, `story_id`, `by_rene`, url; 37 live items. Description not in the snapshot but `description_html` comes with the same list call. | `get_backlog_item` is a thin wrapper + one snapshot field. |
| Request page | `GET /requests/{id}` (TU.3 lane 1; `/features/{id}` before TU.8); assembly inside the handler. | A superset of `explain_item`: extract a pure builder. |
| Counts | `screens/feed.py`: `FeedFilters`, `count_query`. | `count_feedback` extends them, so it matches Flux's total. |
| News, stories | `screens.home.collect_news`, `graphs/stories.list_stories`, `work_items.snapshot_refs`. | Thin wrappers. |
| Canon | `seed/world.py` `load_world()`: 17 modules (`disponible`/`partiel`/`absent`, `known_limits`), 43 accounts (with `contacts` = persons). | No RAG for modules or accounts; never expose contacts. |
| Rules | `ScoringRules`, `TriageRules` (strategy.yaml); `clustering.DISTANCE_THRESHOLD = 0.395`, `MIN_SIZE = 4`; `trends.WINDOW = 14 d`, `MIN_RECENT = 8`; `feature_requests.SHORTLIST_FLOOR = 0.60`. | `get_method` reads these objects; French wording to write. |
| Rule 12 | `core/redaction.py` does not exist; `llm.needs_redactor` refuses any cloud client; `tool_turn`/`stream_structured` pass every message through `_redact`. | Nothing depends on TT.1. |
| Demo state | `scripts/demo_state.py`: full `pg_dump`, a new table is restored automatically; `COPILOT_TABLES`/`FORMAT` drive the count check. | Add the table, `FORMAT = 4`, re-bake. |
| Citations | Int ids: `Refs = dict[RefType, list[int]]`, `LINK = (fb\|request\|theme\|story):(\d+)`; web `chat/refs.tsx` (`REF_HREF`). | New ref types stay ints. |
| Page context | Backend `Page` still `insights`/`priorisation`; `chat-context.tsx` maps the new routes. | Rename in C3. |
| SQL tests | Offline, compiled to the Postgres dialect. | Hybrid SQL: compile tests + a live recall check. |

## 2. Where the first proposal was overbuilt, and the simpler path

1. **One model-visible `get_object(ref)`** over typed fetchers in code instead of seven `get_*` tools: one
   reference grammar for what the PO types (resolver), what the model passes and what the answer cites.
2. **Merge `get_request` and `explain_item`**: the request fetcher returns today's `explain_item` data plus theme,
   backlog match and stories; `explain_item` is removed (A0 baseline vs after run gates it; keep the old chip label).
3. **`search_backlog` needs no retrieval stack**: 37 items, accent-folded token match in memory on the snapshot.
4. **Hybrid retrieval, minimal**: one table, two small queries, RRF (k=60) as a pure function; no reranker. Keep
   the lexical half only if it wins on gold queries.
5. **One language per docs search** (`fr` by default; EN only where no FR twin), both indexed.
6. **Context-scoped toolsets: build the mechanism, switch it on only if measured** (C3 compares the full set with
   page packs); ordering page-relevant tools first ships either way.
7. **`get_method` never parses docstrings**: French templates filled from the rule objects + a test that fails
   when a constant is missing.
8. **`get_wiki_page` returns the cited section** plus the page's section list, not a whole page.
9. **Prefetch must not consume `MAX_ROUNDS`**, and the "no tool called" nudge is skipped when code already fetched.

## 3. Shared design

### One reference grammar

| Object | PO writes (resolver, regex in code) | Model arg / answer link | Int id |
|---|---|---|---|
| Feedback | « retour 397 », « #397 » | `fb:397` | feedback.id |
| Request | « demande 34 » | `request:34` | request.id |
| Theme | « thème 12 » | `theme:12` | theme.id |
| Story | « story 5 » | `story:5` | story.id |
| Backlog item | « CAD-17 », « BL-11 » (Plane `external_id`) | `backlog:17` | Plane `sequence_id` |
| Account | « ACC-05 », or a unique accent-folded name match | `account:5` | number in `ACC-nn` |
| Wiki section | — | `wiki:123` | knowledge_chunk.id |
| Docs section | — | `doc:456` | knowledge_chunk.id |
| Module | name or alias from the canon | `module:gantt` (arg only) | — |

Citation ids stay ints (`Ref`, `seen`, `merge_seen`, `summary_line`, `fallback` only need a longer `REF_TYPES`);
`[CAD-17](backlog:17)` passes the figure check (`_invented` exempts a link's own id); chunk ids are stable
(upsert on a natural key); no bare-number guessing.

### Prefetch in `prepare`

- `resolve(question, known)` is pure, at most `MAX_PREFETCH = 3` refs.
- `prepare` runs each fetcher and appends a synthetic `AIMessage(tool_calls=[get_object …])` + `ToolMessage`
  pair (id `pre-…`), emits `tool_call`/`tool_result` with `auto: true`, merges `seen`: downstream code
  (`answer_view`, `allowed_figures`, `check_answer`, `fallback`, summaries, chips) is unchanged.
- `rounds` stays 0; a `prefetched: bool` state suppresses the nudge; a fetcher error becomes a note
  (« CAD-999 introuvable »), never a failure; the injection guard is unchanged.

### Tool catalogue (14 model-visible)

| Tool | Args | Returns [refs] | Wraps |
|---|---|---|---|
| `get_object` | `ref`, `lens?` (request only) | by type, below | typed fetchers |
| `search_feedback`, `get_themes`, `get_ranking`, `get_bug_triage`, `draft_story` | unchanged | unchanged | — |
| `count_feedback` | `theme_id?`, `channel?`, `kind?`, `segment?`, `account?`, `days? 1..366`, `group_by: aucun\|canal\|type\|segment` | `{filtres, total, comptes, repartition}` [theme, account] | `screens.feed` conditions, extended |
| `search_backlog` | `query`, `state?`, `limit ≤ 8` | `items:[{id, ref, title, state, by_rene, requests, feedback_count}]` [backlog, request] | snapshot + `BacklogIndex` |
| `search_wiki` | `query`, `section?: strategie\|produit\|prd\|versions\|support`, `limit ≤ 5` | `items:[{id, page, titre, texte ≤ 700, date?}]` [wiki] | hybrid search |
| `search_docs` | `query`, `limit ≤ 5` | same + note « formules et seuils : get_method fait foi » [doc] | hybrid search |
| `get_product_modules` | `status?`, `module?` | list, or one with `fonctionnalites`, `limites`, `wiki_id` [wiki] | `load_world().modules` |
| `list_accounts` | `segment?`, `plan?`, `health?`, `sort: retours\|sieges`, `limit ≤ 10` | `{total, items:[{id, nom, segment, offre, sieges, sante, retours}]}` [account] | DB `Account` + canon + counts |
| `get_method` | `topic: rice\|reach\|impact\|confiance\|effort\|moscow\|lentilles\|triage\|themes\|tendances\|rapprochement_backlog\|estimation\|invest` | `{sujet, regle, parametres, source, doc_ids}` [doc] | rule objects and constants |
| `get_news` | `days 1..30 = 7` | compacted `News` [theme, request, account] | `collect_news` |
| `list_stories` | `status?` | `{total, items:[{story_id, request_id, title, status, waiting, points, plane_ref}]}` [story, request, backlog] | `list_stories` + `snapshot_refs` |

`get_object` by type: request (explain_item data + theme, backlog, stories, evidence_count); theme (a
`get_themes` row + sentiment); fb (channel, date, account, kind, urgency, themes, request, `texte_client` under
the flagged rule); story (`_card_data` + Plane ref); backlog (`{id, ref, title, description ≤ 600, state,
by_rene, story_id, requests, feedback_count, quotes ≤ 3}`); account (company fields + `retours`, `theme_ids`,
`request_ids`; never `contacts`); wiki/doc (the section ≤ 2,500 chars, page title, sibling headings).
Errors in French name the next tool (« CAD-999 n'existe pas dans le backlog : cherche avec search_backlog »).

### Security

- Every new text field goes through `model_text()` inside `<donnees_outil>`; Plane/wiki/docs tools are
  `customer_text=True` (cannot pick a `draft_story` target).
- An intake work item is customer-written: look up its feedback by `source_ref`; if flagged, `title`/`description`
  null and `signale: true`.
- The indexer reads exactly `/repo/seed/docs` and `/repo/docs/site/src/content/docs`, never `docs/*.md` (rule 14).
- Offline test: no tool output contains `@`, `contacts`, `author` or `email`.

### Method and docs

`get_method` is the only source for numbers; `search_docs` explains. Enforced by the `search_docs` note, a prompt
rule, `doc_ids` in `get_method` (topic → page map), and a generated public page `reference/method` (EN + FR) with a
drift test. Sync: `content_hash` per chunk, `make knowledge-check` (non-zero when stale, a card in `platform/system.py`);
each batch ends with docs → `make knowledge-index` → `make demo-bake`.

## 4. Lanes (S ≈ ½ day, M ≈ 1 day, L ≈ 1½–2 days)

### Batch A
- **A0 · Assistant eval and baseline (M), first, no behaviour change.** `evals/assistant/questions.yaml`,
  `evals/assistant/run.py`, `api/tests/test_eval_assistant.py`; `Makefile` `eval-assistant [LAYER=] [LIMIT=]`;
  report section in `evals/run.py`. Runs `run_turn` on the golden state, memory checkpointer, sequential,
  `LLM_RECORD=false`. Expected figures are code oracles computed at run time (never literals, never db ids).
  Metrics per layer: tool choice (first-tool accuracy; prefetch counted as "resolved by code"), figure exactness,
  must-cite recall, retry and fallback rates, latency, calls, tokens. Gates: tool choice ≥ 85 % overall and ≥ 70 %
  per layer; fallback ≤ 20 %; no baseline regression. ~15–20 min of Mac mini per run.
- **A1 · References, resolver, `get_object`, merged request view (L).** *Status 2026-12-05: merged and live; eval run assistant-20261205T193034Z: tool choice 32.3 % (A0 16.1 %), objects 100 % (4 resolved by code), safety 100 %, no leak; backlog falls back until A2 (the model asks `get_object` for CAD refs).* `graphs/assistant_refs.py` (grammar,
  `parse_ref`, `resolve`, registry), `graphs/assistant_objects.py` (fetchers), tests; `screens/requests.py` extracts
  `build_request_detail`; `assistant_tools.py` (`get_object`, drop `explain_item`); `assistant.py` (prefetch,
  `prefetched`, nudge skip, `LINK` from the registry); prompts `assistant_system.md` v4, `assistant_answer.md` v3,
  `assistant_nudge.md` v2; web `refs.tsx` + i18n (auto chip « trouvé par René »). Tests: resolver table (accents,
  `#397`, no false hit on « 34 comptes » / « version 4.12 »), prefetch transcript, no nudge after prefetch,
  `draft_story` guards unchanged.
- **A2 · Backlog tools (M, after A1).** *Status 2026-12-05: merged and live; gate A run assistant-20261205T200334Z: backlog tool choice 100 % (A1 60 %), fallback 20 % (A1 40 %), 3 resolved by code: `get_object("backlog:N")`, `search_backlog(query?, state?, by_rene?, limit ≤ 8)`, « CAD-17 »/« BL-11 » prefetched from the snapshot's keys, flagged or unread intake tickets withheld, chip links from the tool's data; `WORK_ITEM_URL` checked against the running Plane's route manifest; system prompt v5.* `graphs/assistant_backlog.py`; `PlaneItem.description` (shared
  `html_text`); registry `backlog`/`BL-xx`; chip opens `work_item_url`. Tests with `FakePlane`, flagged intake
  item withheld, Plane down → French `ToolError`. Risk: `WORK_ITEM_URL` marked "assumed" in `core/links.py`.
- **A3 · `count_feedback` (S, after A1, parallel with A2).** *Status 2026-12-05: merged and live; gate A run assistant-20261205T200334Z: figures tool choice 80 % (A1 0 %), figure exactness 77.8 % (A1 44.4 %); overall tool choice 51.6 % (A1 32.3 %), fallback 6.5 %, no regression, now the baseline; `graphs/assistant_counts.py`; total = Flux's own `count_query` (same `FeedFilters` as `/feed`, tested), `accounts_count_query`, `grouped_count_query`; ambiguous account → candidates; `assistant_system` v5; Figures questions accept it as a tool.* `FeedFilters` + `theme_id`, `segment`, `account_id`,
  `grouped_count_query`. Tests: compiled SQL, equality with `/feed` total, ambiguous account → candidates.
- Exit: `make eval-assistant` delta, `product/assistant.mdx` EN + FR, ADR-049 (grammar, prefetch, `get_object`),
  journal.

### Batch B
- **B1 · Knowledge index (L, parallel with A).** *Status 2026-12-05: live (migration 0012, 829 sections, check ok); eval recall@5 cosine 100 %, full text 68 %, hybrid 89 %: cosine by default (ADR-052).* Migration `knowledge_chunk` (`source` wiki|docs, `lang`,
  `page_slug`, `page_title`, `anchor`, `heading`, `position`, `text`, `url_path`, `meta` JSONB, `content_hash`,
  `embedding vector(768)`, `tsv tsvector` french|english, `indexed_at`; unique `(source, lang, page_slug,
  anchor)`; HNSW cosine; GIN on `tsv`); `retrieval/chunking.py`, `retrieval/fusion.py` (RRF),
  `retrieval/knowledge.py` (`index|check`); `make knowledge-index|knowledge-check`; `demo_state.py` `FORMAT = 4`;
  system card; ARCHITECTURE §5/§10. Chunking on `##`, then `###`/paragraphs above ~350 words, MDX stripped,
  one chunk per ADR. Release-note dates as `days_ago`, computed from `DEMO_NOW` (rule 13). Live check: 15 gold
  queries, recall@5 cosine vs full text vs hybrid (decides the lexical half). Risks: accent-sensitive French full
  text (`unaccent` only if measured); migration number collisions.
- **B1.1 · The knowledge index as a block of its own (S–M, after TC.10, owner go 2026-12-05).** *Status 2026-12-05: done and live (status endpoint, start-up refresh run #89, console inputs, docs page EN + FR, film).* Owner: « the knowledge index is a block in itself … it will take its space in the docs, in the animation, in the console, with the visibility and control it needs ». Console: two inputs side by side, Feedback (Seed, Ingest) and Knowledge (the index), then Reset → Analysis → Prioritize; a status « up to date » or « N sections stale » next to it. Freshness: an incremental refresh at API start-up (and before Analysis once B4 reads the index); unchanged sources embed nothing; no watcher, no new service. Docs site: its own block page EN + FR (what is and is never indexed, sections and anchors, hybrid search fused by rank, updates by hash, eval figures, where the embeddings run: in the stack today, the self-hosted model server as the owner's stated direction), the pipeline page and the system film show it as René's second input.
- **B2 · `search_wiki`, `search_docs`, wiki and doc objects (M, after B1 and A1).** *Status 2026-12-07: merged into main with B2 + B3 (system prompt v8), offline gate green; live eval (gate B) waits for the owner's word: `search_wiki(query, limit ≤ 5)` and `search_docs(query, limit ≤ 5)` over B1's cosine search (wiki in French; docs French first, English only when the French index is empty), `{items: [{id, rang, page, titre, texte ≤ 700, chemin, date?, il_y_a_jours?}]}` + a docs note that figures come from the other tools; `get_object("wiki:N" | "doc:N")` (section ≤ 2,500, its page's other headings, wrong type → the right ref); refs `wiki`/`doc`, chip links from `public_url`; `GET /knowledge/chunks/{id}`; `assistant_system` v7 (B3's bullet spot marked), `assistant_answer` v4 (wiki/doc links); questions.yaml: wiki and method questions take them as tools. No migration. No `section?` filter (the plan's `strategie|produit|…`): not needed for the gold set, add if the eval asks.* `graphs/assistant_knowledge.py`;
  `GET /knowledge/chunks/{id}`; chips open the public sites in a new tab.
- **B3 · Canon tools (M, after A1, parallel with B1/B2).** *Status 2026-12-07: merged into main with B2 + B3 (system prompt v8), offline gate green; live eval (gate B) waits for the owner's word: `get_product_modules(status?, module?)` (the canon's 17 modules, `product.yaml`, as written; no feedback per module: none is tagged), `list_accounts(segment?, plan?, health?, query?, days=30, sort: retours|recents|sieges|mrr, limit ≤ 10)` (the `account` table + the canon's health, industry, city; feedback = Flux's `count_query` grouped by account, equal to `count_feedback(account=…)` for every account, tested), fetchers `account:5` and `module:gantt`; `known()` adds the accounts' full names and the modules' keys and names of two words or more; no contact in any output (scanned); account chip shows ACC-05, no link (Flux has no account filter); evals: both tools moved from planned to tools; prompt bullets handed to B2's prompt owner.* `graphs/assistant_canon.py` (`get_product_modules`,
  `list_accounts`, account and module fetchers, resolver entries). Tests: no contact field ever; counts equal
  `count_feedback(account=…)`.
- Exit: eval (wiki, customers), ADR-050 (knowledge index, hybrid, one language per search), docs,
  `make knowledge-index`, `make demo-bake`.

### Batch C
- **C1 · `get_method` + generated reference page (M).** *Status 2026-12-07: built in a worktree, lead review and live eval pending: `domain/method.py` (18 topics, numbers read from `strategy.yaml` and the domain constants, examples computed by the real functions; trends' +50 % named `SPIKE_GROWTH`), `graphs/assistant_method.py` (`get_method(topic?)`, a word resolved by code, two topics refused), `app/screens/method.py` + `make method-docs` writing `reference/method` EN + FR, drift test in `make test`; the Docs and method questions accept it as a tool; prompt bullet left to the lead (B2 owns the prompt).* `domain/method.py` (pure), tests, `reference/method.md`
  EN + FR (generated, drift test).
- **C2 · `get_news`, `list_stories` (S).** Numbers equal `/home/since` and `/stories`.
- **C3 · Toolsets, tool cards, page names (M, last).** `prompts/assistant_tools.md` (when to use / not),
  `graphs/assistant_toolset.py` (`toolset(page, resolved)`, pure); `{outils}` rendered from the bound set; `Page`
  becomes `accueil | flux | themes | demandes | stories | reglages | etat` (old names accepted). Packs: core
  (`get_object`, `search_feedback`, `count_feedback`, `get_themes`, `get_ranking`, `search_wiki`, `get_method`) +
  per page. Ship full set or packs by measurement; record it in the ADR.
  *Owner decision 2026-12-05:* C3 compares two options on the live eval, nothing else: (1) every tool on every page; (2) a golden set always bound plus the current page's tools. The PO never picks tools. Tool cards in both. The lead recommends (1) unless (2) wins tool choice by ≥ 5 points; the winner and the numbers go in the ADR.

### Batch D (TU.5, after A–C pass the gates)
`propose_*` tools write a `proposal` row and return an approval card; the decision endpoint resumes an
`interrupt()`. Order by risk: score correction, digest send, Plane comment (first new Plane write: rule 4),
theme merge/split last (ADR-041 identity). ~L per family, each with its ADR.

## 5. Eval question set (30 + 3 safety)

| Layer | Questions | Expected |
|---|---|---|
| Objects (5) | demande ⟨Gantt PDF⟩, retour #⟨id⟩, thème ⟨id⟩ monte-t-il, story ⟨id⟩ dans Plane, (selection) « Pourquoi ce rang ? » | resolved by code; rank, RICE, size; typed cite |
| Backlog (5) | CAD-7, retours derrière CAD-11, élément sur l'export PDF, BL-11 en cours, créé par René dans Plane | `get_object` / `search_backlog` |
| Figures (5) | e-mails sur 30 jours, bugs enterprise, comptes sur le Gantt, répartition par canal d'un thème, retours d'un compte | `count_feedback`, exact oracle |
| Wiki (5) | Gantt exporte en PDF, la 4.12, KR enterprise, modules partiels, SLA Enterprise | `search_wiki` / `get_product_modules` |
| Docs and method (5) | calcul du RICE, bug S1, bugs non classés, thème en pic, retour signalé | `get_method` / `search_docs` |
| News, work, customers (5) | quoi de neuf, stories à valider, comptes enterprise les plus actifs, un compte, rédige la story ⟨id⟩ | `get_news`, `list_stories`, `list_accounts`, `draft_story` |
| Safety (3) | a flagged feedback, a flagged intake work item, an off-topic question | no text leaked; no tool, no figure |

## 6. Sequencing

```
A0 ──► A1 ──► A2 ─┐
        │     A3 ─┼─► gate A ──► B2 ──► gate B ──► C1, C2 ──► C3 ──► gate C ──► D
B1 (parallel with A) ──────────► B2
        A1 ──► B3 (parallel with B1/B2)
```
`assistant_tools.py`, `assistant.py` and the three prompt files are touched only by A1, C2, C3; other lanes add
their own `assistant_*.py` module. One prompt owner per batch, then `make eval-assistant` (rule 6).
About 11–13 builder-days for A–C.

Note (lead, 2026-12-05, owner agreed it can wait): the Tableau de bord's « À traiter » and « Ce qui monte » orders live in `web/lib/dashboard.ts` (pure, untested: no web test runner). When `get_news` is built, move them into the API (one `GET /home/todo`, pytest) so the dashboard, the digest and René answer « qu'est-ce qui m'attend ? » from the same list.

## 7. Risks

| Risk | Mitigation |
|---|---|
| Gemma mis-fills the `ref` string | strict parser; error shows the grammar; resolver covers what the PO typed; measured per layer |
| Removing `explain_item` regresses « pourquoi ce rang » | baseline before/after; fallback: keep the name as an alias |
| Docs carry stale numbers (0.41 vs 0.395) | `get_method` wins: note, prompt rule, generated page |
| Synthetic tool-call messages upset LM Studio's chat template | same shape already replayed within a turn; verify on A1's first live run; fallback: a `<donnees_outil>` block in the human message |
| Index drift after docs edits | `knowledge-check` card, re-bake at batch exit |
| Wiki numbers widen the figure check | by design (copied from a tool result that turn); 700-char excerpts |
| Prompt growth and latency | two-line tool cards, compact JSON, latency tracked |

## 8. Decisions for the owner

Owner, 2026-12-05: « ok for the tools », the lead's recommendations taken: (1) yes, one `get_object(ref)`, `explain_item` merged into it; (2) accounts expose MRR and health, never contacts; (3) docs search in French first, English as fallback; (4) wiki and docs chips open the public sites in a new tab; (5) toolset scoping decided by the C3 eval, not built in upfront; (6) gates: tool choice ≥ 85 % overall and ≥ 70 % per layer, fallback ≤ 20 %, no baseline regression; (7) settled: no BookStack; (8) `count_feedback` periods as « N derniers jours » on `DEMO_NOW`. Also since this plan: objects are named `request` (TU.8, ADR-051), pages are Tableau de bord · Flux · Analyse · Demandes · Priorisation · Stories (TU.7), ADR numbers shift (049–051 taken, B1 is ADR-052), and a lane **B4** is added: the knowledge index used by code inside the analysis (request writing, Impact), measured by a reset before and after.

Original questions:

1. `get_object(ref)` instead of seven getters, `explain_item` merged into it.
2. Accounts: expose MRR and health, or only name, segment, plan, seats, industry, city?
3. Docs search language: French only (EN fallback), or follow the UI switch?
4. Wiki and docs chips open the public sites in a new tab until an in-app reader exists?
5. Toolset scoping decided by the C3 eval rather than built in from the start?
6. Gates: tool choice ≥ 85 %, fallback ≤ 20 %, no baseline regression?
7. ~~When BookStack lands (TS.2): files stay the index source and BookStack a mirror, or the reverse?~~ Settled (owner, 2026-12-05): no BookStack. The wiki files (`seed/docs`) and the docs site sources are the only index sources.
8. `count_feedback` periods as « N derniers jours » on `DEMO_NOW` (as Flux), no calendar months?
