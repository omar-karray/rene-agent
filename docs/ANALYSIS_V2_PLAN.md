# Analysis v2: feedback → needs → requests → themes (plan)

Internal plan (not published). Owner's notes: `docs/notesforv1.md` (2026-12-07). Owner's go on this plan's four
decisions: 2026-12-07. Status: **draft for review** (Fable review, then the owner's go per lane).

## 1. Why: where today's analysis loses information

Ingest is fine. Reading is mostly fine: René reads « filtres par type de notification » and « notifications par
SMS » in #843/#844, and « Google Drive » and « import Asana » in another. The loss happens after reading:

1. **Grouping is per feedback, not per need.** `embed_feedback` gives a feedback one vector (text + one need,
   ADR-032), `group_new_themes` clusters feedback. A feedback with two asks can join one theme only; a bug and a
   feature on the same subject land in one theme.
2. **Requests are carved out of themes.** `plan_requests` (`domain/requests.py`) makes at most two requests per
   theme (its feature asks, its bug reports). The writer sees a theme's representative needs and a few quotes, not
   every need, so it writes one request and drops the others: #141 « Personnaliser les résumés » lost SMS; the
   weekly summary request lost SMS; the Google Drive request lost Asana.
3. **What the evaluation of the G1 dataset showed** (owner's notes):
   - the PDF and Markdown exports fell into the Gantt PDF theme (40 → 53 items);
   - Spart AI's six themes merged into one feature theme: its S1 bug (wrong answers) is missing from triage;
   - the Discord « silent » bug and the automation running twice were absorbed into feature themes;
   - 32 themes instead of ~45: small themes merged with neighbours.

The reading holds the truth; grouping and writing throw it away. The fix is to make the **need** the unit.

## 2. Owner decisions (2026-12-07)

1. A theme may hold bugs and features of one subject, as **separate requests**; triage reads bug requests, so a
   bug is never hidden in a feature.
2. The **module** (product canon, `seed/world/product.yaml`) René tags on a need is a **soft signal** for
   grouping (it can raise or lower a similarity), not a hard border. Measured by the eval.
3. This plan is reviewed by a Fable agent before any builder starts.
4. Embeddings run on the self-hosted model server (lane started 2026-12-07); analysis v2 builds on it.

Later (phase 2, not this plan's builders): the human-in-the-loop analysis with René in the chat.

## 3. The model: four objects

| Object | What it is | Made by | Identity |
|---|---|---|---|
| **Feedback** | one customer message (unchanged) | ingest | `feedback.id` |
| **Need** (« besoin ») | one thing the product should do or stop doing, read in one feedback: a feature, a bug or a UX problem, with its own verbatim quote(s) | `read_feedback` (model) | `feedback_need.id` |
| **Request** (« demande ») | one need shared by customers, written as a title + description, of kind `feature` or `bug` | `plan_requests` (code groups, model writes) | `request.id`, stable |
| **Theme** | a subject that groups requests, with a label, a summary and its user problems | `group_themes` (code groups, model names) | `theme.id`, stable |

Backbone: **feedback → needs → requests**. Themes are a layer **over requests**: a theme holds one or more
requests; a request is in at most one theme. A feedback reaches a theme only through its needs' requests.

A feedback with no need (praise, a how-to question, billing, churn risk) has a **nature** and no need; it is
counted and searchable, never grouped.

## 4. Data contract (migration 0014)

Goal: new tables for the new unit, and **the tables downstream code reads keep their meaning** (prioritize,
triage, stories, insights, Flux, the assistant, the console: ~20 modules read `theme`, `feedback_theme`,
`request`, `evidence`).

### New: `feedback_need`
| Column | Type | Notes |
|---|---|---|
| `id` | int PK | |
| `feedback_id` | FK feedback, cascade | |
| `position` | smallint | order in the reading; unique with `feedback_id` |
| `kind` | `feature` \| `bug` \| `ux` | `ux` becomes a `feature` request (as today) |
| `statement` | text ≤ 200 | French, one capability or one defect, never two |
| `quotes` | JSONB list[str], 1–3 | verbatim excerpts, checked by code against `raw_text` |
| `module` | str null | a canon module key, or null; checked by code against the canon |
| `embedding`, `embedding_model` | vector(768), str | statement + quotes, embedded as a *document* |
| `request_id` | FK request null | set by `plan_requests`; null = open need |
| `read_run_id` | FK run | the run that read it |

### Changed
- `feedback`: `kind` becomes **derived by code** from the reading: the needs' kind when they all share one,
  `mixed` when they differ (new `FeedbackKind.MIXED`), the nature when there is no need (`question`, `praise`,
  `churn_risk`, `other`). `feature_requests` (JSONB) stays, derived (statements of feature/ux needs), for the
  readers that use it. `key_quote` stays: the first need's first quote, or the reading's quote for a feedback with
  no need. `embedding` stays the feedback's own text vector (used by `search_feedback`).
- `request`: **drop** `UniqueConstraint(theme_id, kind)` (a theme holds many requests); add `centroid`
  vector(768) (mean of its needs, unit-normalised) and `origin` (`auto` \| `po`, default `auto`, for phase 2).
  `kind` stays `feature` \| `bug`; `theme_id` stays, now set by `group_themes`.
- `evidence`: **drop** the unique constraint on `feedback_id` (a feedback with two needs backs two requests);
  PK stays `(request_id, feedback_id)` so Reach still counts a request's accounts once; add `need_id` FK
  (the need behind it); `quote` = that need's first quote.
- `theme`: add `user_problems` JSONB list[str] (1–4); keep `user_problem` = the first (compat); `centroid` = mean
  of its requests' centroids; add `origin` (`auto` \| `po`).
- `feedback_theme`: unchanged shape, **derived**: rewritten by `group_themes` from needs → requests → theme, so
  trends, counts and Flux read it as before.

Migration 0014 is additive except the two dropped constraints. Derived data is disposable (the owner has
already reset it; « pipeline re-runnable from the console »), so no backfill of old themes or requests.

## 5. Three automated graphs, one job each

Step names are verb + object, the same in code, console and docs (TC.11). Each graph is a LangGraph graph with its
own run row; `run_analysis` chains them: **read → plan requests → group themes**.

### 5.1 `read_feedback`: feedback → needs
`load_unread_feedback` → `read_feedback` (model, chunked loop as today) → `check_readings` (code) →
`embed_needs` (model server) → `save_readings` → loop / END.

- **Schema `FeedbackReading`** (structured output, one retry with the error, rule 2):
  `language`, `sentiment` (-1..1), `urgency` (1..3), `suspicious_instruction`, `nature`
  (`needs` \| `question` \| `praise` \| `churn_risk` \| `other`), `needs: list[Need]` (0–6), where
  `Need = {kind: feature|bug|ux, statement, quotes: list[str] 1..3, module: str|null}`.
- **Prompt `read_feedback` v-next** (French, rubric): one need = one thing to build or fix (« filtres par type »
  and « SMS » are two needs; « Google Drive » and « import Asana » are two); a bug is a defect of something that
  exists; a quote is copied, never rephrased; the module is chosen from the canon's list given in the prompt
  (key + name + one line), or null. The customer text stays delimited data (rule 11).
- **`check_readings`** (pure): quotes must be verbatim substrings of the text (whitespace, quotes and case
  normalised; a failing quote is dropped, a need left without a quote is sent back in the retry), statements
  deduplicated within a feedback, unknown module → null, the derived `kind`, `feature_requests`, `key_quote`.
- **`embed_needs`**: one vector per need (statement + quotes) and the feedback's text vector, through the
  configured `Embedder` (embeddings lane); server down → the needs are saved without vectors and the run stops
  before grouping (no grouping on a partial set).
- A flagged feedback (`suspicious_instruction`) keeps its needs for counts, but its quotes never reach a writing
  or naming prompt (as today).

### 5.2 `plan_requests`: needs → requests (+ backlog)
`load_open_needs` → `attach_to_requests` (code) → `group_new_needs` (code) → `write_requests` (model) →
`match_to_backlog` (code shortlist + model) → `save_requests`.

- **`attach_to_requests`** (pure): an open need joins an existing request of its kind when its cosine to the
  request's centroid ≥ `ATTACH_SIMILARITY`; the module is a soft term (same module +δ, different known modules
  −δ). A request keeps its title (stable for the PO); its evidence grows.
- **`group_new_needs`** (pure, `domain/clustering.py` average linkage, deterministic): the remaining needs,
  **within one kind family** (bug apart from feature/ux), at `NEED_DISTANCE`; a group may be a single need.
- **`write_requests`** (model, one call per group, rule 2): input = **every need** of the group (id, kind,
  statement, module, up to 2 quotes, never a flagged item's quote). Output `RequestPlan = {requests:
  [{title, description, need_ids}]}`, 1..4 requests. **Code checks the partition**: every need id exactly once,
  no unknown id; else one retry naming the missing or doubled ids; still wrong → each uncovered need becomes its
  own request titled by its statement (code), and the run records it. This is the check that would have kept
  SMS and Asana.
- **`match_to_backlog`**: shortlist by code = request centroid vs Plane work items embedded on **title +
  description** (cached by content hash), top 3 above the floor; the model says which one, if any, is the same
  need (prompt `match_to_backlog`, unchanged contract, `analysis/requests/match.py` logic reused). Then the same fold as
  today: two new requests matched to one work item merge into one (code).
- **`save_requests`**: requests (centroid, kind), `feedback_need.request_id`, evidence rows per (request,
  feedback) with the need's quote, backlog checks; one transaction.

### 5.3 `group_themes`: requests → themes
`load_unthemed_requests` → `assign_to_themes` (code) → `group_new_themes` (code) → `name_themes` (model) →
`save_themes`.

- **`assign_to_themes`** (pure): a request joins an existing theme when close to its centroid
  (`THEME_ATTACH_SIMILARITY`, module soft term). A theme's label is never rewritten by the automated run.
- **`group_new_themes`** (pure): average linkage over request centroids at `THEME_DISTANCE`; a theme may hold a
  single request. Bugs and features of one subject may share a theme (decision 1).
- **`name_themes`** (model): from the requests' titles, descriptions and kinds (+ a few non-flagged quotes):
  `label`, `summary`, `user_problems` (1–4, one sentence each, the customer's problem, never a solution, no
  figure). Same guard as today: a label too close to another theme's is refused once.
- **`save_themes`**: themes, `request.theme_id`, and the derived `feedback_theme` rewritten in one transaction.

**Status (2026-12-07, lane T, ADR-069): built, offline-tested, not yet run live.** As §13 amends it: a theme
needs ≥ 2 requests or ≥ `MIN_FEEDBACK` (4) feedback (no single-request theme from one voice); `theme.centroid` in
feedback space; module δ = 0. The label guard refuses the same significant words in any order, not only the
same text. A group named invalid twice is not saved (retried next run). A provider lost in `plan_requests` now
ends the run before themes. `THEME_DISTANCE` = 0.45 and `THEME_ATTACH_SIMILARITY` = 0.55 are provisional until
`make sweep-themes` runs on the first full analysis; `make eval-analysis` holds the themes checks (count,
requests per theme, family and topic purity) only, the other §6 checks are still to come.

### 5.4 Thresholds: measured, not guessed
`NEED_DISTANCE`, `ATTACH_SIMILARITY`, `THEME_DISTANCE`, `THEME_ATTACH_SIMILARITY` and the module δ are tuned
**after the first live reading**, by a sweep on the stored need vectors against the dataset's gold (no model
call), as ADR-032 did. Targets: each gold topic (`seed/data/feedback.json` `theme`, 50 real topics) recovered
as one request at ≥ 0.8 recall and purity; no bug topic merged into a feature request; themes close to the
gold's natural groupings (Spart AI, Discord, MCP, API, search, export…). The ADR records the plateau, not a point.

## 6. Evaluation: `make eval-analysis`

Reads the database after a run and scores it against `seed/data/feedback.json` (gold `theme`, `kind`,
`expected_outcome`, `backlog_match`); no model call. Also runnable on the old pipeline's last state for a before
/ after. Reported in `evals/analysis/report.md`.

- **Coverage (invariant):** every need of a non-flagged feedback is in exactly one request.
- **Requests vs gold topics:** recovered topics (≥ 0.8 recall and purity), split topics, merged topics.
- **The traps:** `export_project_pdf` and `export_markdown_broken` not inside the Gantt PDF request;
  `spart_ai_wrong_answers`, `discord_silent`, `automation_double_run` each a **bug** request that triage lists;
  the notification digest's « SMS » and « filtres » in two requests; Google Drive and Asana in two.
- **Bugs:** gold `bug_triage` items whose needs land in bug requests (recall).
- **Backlog:** `match:BL-xx` items whose request matches that work item (accuracy); `new_feature` items not
  falsely matched.
- **Themes:** count, and how many requests per theme; no figure judged by a model.

## 7. Code layout: `api/app/analysis/`

Small files, one job each; pure logic apart from I/O; graphs only wire nodes.
```
api/app/analysis/
  __init__.py
  context.py          # AnalysisContext: sessions, router, embedder, clock, world (canon), settings
  vectors.py          # centroid, cosine, normalise (pure)
  reading/
    schema.py         # FeedbackReading, Need, Nature (Pydantic)
    check.py          # verbatim quotes, dedupe, derived kind (pure)
    read.py           # the read node (prompt render, structured call, retry)
    store.py          # save_readings
  requests/
    attach.py         # need → existing request (pure)
    group.py          # needs → groups (pure)
    write.py          # RequestPlan call + partition check (pure check, model call apart)
    backlog.py        # shortlist (pure) + decide (model), reuses analysis.requests.match
    store.py          # save_requests
  themes/
    group.py          # attach + group requests (pure)
    name.py           # naming call
    store.py          # save_themes + derived feedback_theme
  graphs/
    read_feedback.py  # wiring only
    plan_requests.py
    group_themes.py
    pipeline.py       # run_analysis: the three in order; `python -m app.analysis.graphs.pipeline`
```
Prompts stay files in `api/app/prompts/` (rule 6): `read_feedback` (new major version), `write_requests` (new),
`name_themes` (new), `match_to_backlog` (unchanged). `make analyze` runs the pipeline; `make reanalyze` resets
derived data first. The old `app/graphs/analyze*.py`, `request_store/write/llm.py` are removed at cutover (same
merge), `analysis/requests/match.py` keeps its matching logic. Console graph layouts (`graph-layouts.json`) get the three
graphs, and their drift test follows.

## 8. Console: an Analysis page

`/console/analysis` (English, ADR-025):
- **Run**: « Reset analysis », « Run analysis » (the three graphs in order), or one stage alone; refused while a
  run is open; each stage's live graph (TC.12 components).
- **Outputs, per stage**: readings (needs per feedback; filters: mixed, flagged, no need, failed reading);
  requests with their needs and the partition check (a badge when a need was recovered by code); themes with
  their requests and user problems.
- **Logs**: the stage's model calls (existing call log), retries, timings, and the last `eval-analysis` summary.

## 9. Downstream: what must keep working (tests guard it)

Prioritize (requests + evidence accounts → Reach; theme for trend), triage (bug requests), stories (a
request), insights / themes routes and trends (`feedback_theme`), Flux filters (`kind` now may be `mixed`),
the assistant's tools (themes, requests, counts by theme and kind), the console reset, the demo bake. The
contract above keeps their tables; each builder runs `make test` and fixes what the change touches.

## 10. Lanes and order (this morning)

0. **Lead, before builders (~45 min):** migration 0014 and models; `analysis/reading/schema.py`,
   `analysis/context.py`, `vectors.py`; every pure function's signature with its docstring (stubs); the three
   prompts' outlines. Snapshot it. Then merge the embeddings lane first (it owns the `Embedder`).
1. **Lane R — reading:** `reading/*`, `graphs/read_feedback.py`, prompt `read_feedback` vNext, tests.
2. **Lane Q — requests:** `requests/*`, `graphs/plan_requests.py`, prompt `write_requests`, backlog shortlist on
   title + description, tests (partition check first).
3. **Lane T — themes:** `themes/*`, `graphs/group_themes.py`, prompt `name_themes`, derived `feedback_theme`,
   tests.
4. **Lane C — console + eval:** `/console/analysis`, graph layouts, `evals/analysis/` + `make eval-analysis`.
5. **Lead, after merge:** cutover (old analyze removed, `make analyze` = pipeline), `make migrate`, live
   reading on the model server (measure its time), the threshold sweep, the full run, `make eval-analysis`
   before / after, `make demo-bake`, ADR, docs EN + FR (understand page rewritten), journal.

Builders never call a model, docker, migrations or evals (as before); the lead runs everything live.

## 11. Phase 2 (after this plan): analysis with René, the human in the loop

Same nodes, an assistant graph with `interrupt()` at each decision: for new feedback René proposes its needs,
then requests (attach or new, with the partition), then a theme; the PO accepts, edits or splits. The PO may also
rename a theme or move a request. PO decisions are stored (`origin = po`) and the automated graphs respect them
(never relabel, never move a PO-placed request). Planned separately once v2 is measured.

## 12. Risks

| Risk | Mitigation |
|---|---|
| The model splits needs inconsistently | rubric with the owner's examples; `eval-analysis` traps; one retry |
| Too many tiny requests | single-need groups allowed but measured; attach threshold tuned; Reach ranks them low |
| Thresholds overfit the gold | report the plateau; note it in the ADR, as ADR-032 did |
| Live reading time on 486 items | measured on the first run; chunked loop resumes after a stop |
| Downstream breaks | the contract keeps tables; `make test` per lane; the lead's e2e after cutover |
| Two lanes in one file | ownership by folder; shared stubs written by the lead first |

## 13. Changes after the Fable review (2026-12-07): these override §4–§10 where they differ

The review (read-only, against the code and the gold) confirmed the direction and found where the plan would
give wrong numbers or cost the morning. The literal cause of the SMS loss: `write_requests.md` v2, « si le besoin
mélange plusieurs demandes, écris celle qui revient le plus ».

**Data and meaning**
- `feedback.kind` keeps today's vocabulary (the first need's kind, or the nature): Reach (`scoring.py`
  `not_a_request`), triage (`triage.py`), outcome, routes read it through evidence. « Mixed » is a derived boolean
  exposed by the API (`feedback_need` count of kinds > 1), not a new enum value, for now.
- The need's kind is what those readers should use: evidence gets the need kind (or a join on `feedback_need`), and
  Reach / triage / outcome switch to it. A lane owns these readers (lane D below).
- `evidence` is **derived** from `feedback_need.request_id`, rewritten by `save_requests` (like `feedback_theme`):
  one row per (request, feedback), the quote from the need of lowest `position`. No `need_id` column.
- `feedback_need.request_id` `ON DELETE SET NULL`; `domain/reset.py` scopes gain needs (grouping nulls
  `request_id`, reading deletes rows); `scripts/demo_state.py` `COPILOT_TABLES` lists `feedback_need` (rule 13).
- Drop by their real names: unique index `ix_evidence_feedback_id` (0008), `uq_request_theme_id_kind` (0011).
- `screens.feed.requests_of` and `screens.feedback` assume one request per feedback: return lists.
- Needs without a vector are re-embedded by `embed_needs` selecting `embedding IS NULL`.
- No `origin` columns until phase 2; `ux` folds into `feature` at need level (two need kinds: `feature`, `bug`).
- Schema: `nature` is valid only when `needs` is empty (code check); churn stays a boolean beside the needs.

**Grouping and writing**
- No new attach maths and no `analysis/vectors.py`: `clustering.assign` and `cluster(min_size=1)` per kind
  family, a request's need vectors as its members (ADR-041 identity, same result from zero or incrementally).
- One request per cluster, written from **all its distinct statements**, with the « write the most frequent »
  rule removed. The model partitions only a **low-cohesion** cluster (`Cluster.cohesion`), on at most ~15
  buckets of near-identical statements (short keys), never 40 raw ids. Fallback: an uncovered bucket joins the
  nearest written request of its cluster; total failure = one request for the cluster (today's behaviour),
  recorded. Never singletons from a failure.
- Flagged feedback: neither its quotes nor its **statements** reach a write or naming prompt; its needs are placed
  by code; a flagged-only group makes no request. Statements are delimited and defused like customer text.
- The ADR states that the model now proposes membership inside a low-cohesion cluster, checked by code.
- Module: stored, δ = 0; tested offline in the sweep (including « theme = majority module »), turned on only if
  the eval says so.
- Bug policy: every bug need reaches triage; `bug_request_min_accounts` becomes dead: removed, and
  `domain/method.py` updated.

**Backlog**
- No fold: several requests may point at one work item (BL-27 must not swallow four requests).
- Matching unchanged: titles (measured better than descriptions, `analysis/requests/match.py`), `SHORTLIST_SIZE = 5`, the
  parent hint; the 0.60 floor re-measured because the query vector changes. `evals/match.py` ported.

**Themes**
- Minimum support: ≥ 2 requests or ≥ `MIN_SIZE` feedback, else `theme_id` NULL.
- `Theme.centroid` stays in feedback space for its readers (`screens.catalog`, `stories_draft` order members by
  `Feedback.embedding`): computed from the member feedback vectors, not the needs'.
- `assistant_canon`, `outcome` (`unthemed` = feedback with needs but no theme), `console.graphs`, `e2e/checks.py`
  (request level, not `(theme, kind)`) updated by lane D.

**Runs**
- One parent `analyze` run (one run id, one trace, the console's plumbing unchanged) whose three nodes are the
  three compiled subgraphs, each also runnable alone.

**Evaluation**
- The owner's SMS/filters and Drive/Asana texts are not in the gold (they come from generated feedback #843/#844;
  the Drive quotes are gold `howto`/`question`/`noise`, Drive attachments exist per the canon). Add
  `evals/analysis/cases.yaml`: ~10 multi-need texts with expected needs and « must not share a request » pairs.
- Scoring with one gold topic per feedback: recall of topic T = share of its feedback with a need in the best
  request; purity over needs, a secondary need neutral (listed apart for the owner); needs per feedback reported
  (≫ 1.3 = over-splitting); kind correct when the gold kind is among the need kinds; noise leak (noise items with a
  need, and which requests they pollute); dropped voices (gold-topic items with no need, by channel: comments
  without a subject are the risk, so the reading gets the parent work item's title as delimited context).
- Theme families: a report-only key-prefix map (`spart_ai_*`, `discord_*`, `mcp_*`…), no gold claim.

**Order (replaces §10)**
1. Lead: migration 0014 with the fixes above, the reading schema, the stubs (store protocols and fakes, the
   dataclasses between stages, the `analysis.requests.match.Need` adapter, reset scopes, the parent graph, read-endpoint
   response models). Owner of the shared files: `models.py`, `vocabulary.py`, `clustering.py`, `console/reset.py`,
   `main.py`, `Makefile`, graph layouts and their test.
2. Lane R alone: reading prompt and schema; `evals/run.py` ported; the lead tests it live on a stratified 40 +
   the cases, freezes the prompt, then starts the full read (the long pole: ~30–60 min).
3. While it reads: lane Q (requests), lane E (eval-analysis, cases), lane D (downstream readers, reset, e2e,
   feed/feedback routes, method).
4. Lead: the `NEED_DISTANCE` sweep on stored vectors against the gold, then requests, then the eval.
5. Themes (lane T) last, then the console Analysis page, the module test, ADR, docs, bake.

**Embeddings (decision 4) do not gate v2.** v2 is built on the `Embedder` protocol. If the server embedder is
merged and its re-embed and parity are done **before** the full read starts, the read uses it and every
threshold is tuned once; otherwise v2 runs on today's embedder and the swap is its own measured step (it moves
0.395, 0.80, 0.60 and the knowledge index).

## 14. Grounding: each need checked against the product's documentation (owner, 2026-12-07; overrides §5, §10, §13 where they differ)

**Why.** The live read of 20 (run #276) read the three Asana import limits (#584, #592, #616) as bugs: the reading
prompt's catalogue says what exists and drops the canon's `known_limits` on purpose, so « the import does not bring
my attachments » looked like a broken feature. The owner rejected patching the prompt with more text: « the pro way
». Extraction and judgment are two jobs. **Reading** extracts what the customer asks, in their words; **grounding**
judges each need against the product's documentation, the wiki's sections already embedded in the knowledge index
(ADR-052, ADR-055), and keeps the sections as evidence (rule 5). The same retrieval serves René's chat
(`search_wiki`): one knowledge service, two consumers, and grounding verdicts become objects René can cite.

**Pipeline.** `read_feedback` → **`ground_needs`** (new stage, its own compiled subgraph, a node of the parent
`analyze` run) → `plan_requests` → `group_themes`.

**Contract (lead, migration 0015, ADR-059).** On `feedback_need`: `resolution` ∈ `exists | known_limit | shipped |
defect | new` (NULL = not grounded), `grounding` JSONB (`sections` retrieved with scores, `cited` chunk ids,
`read_kind`, `skipped`, `reason`), `grounded_run_id`. `vocabulary.REQUESTABLE = {known_limit, defect, new}`: only
those needs become requests; `exists` (a how-to question) and `shipped` (already released) are answered by the
documentation and never reach the backlog. Grounding may correct `kind` (a documented limit is a `feature`;
`read_kind` keeps the reading's).

**Stage `ground_needs`** (`app/analysis/grounding/`): `load_ungrounded_needs` → `retrieve_sections` (code) →
`judge_needs` (model) → `save_groundings`.
- **One knowledge service** (`app/retrieval/`): extract the search René's `search_wiki` uses into a service with a
  typed API (`search(source, lang, query_vector | text, k)` → hits with chunk id, page, heading, excerpt, score),
  used by the assistant tool and by grounding; the tool's behaviour unchanged (its tests prove it).
- **Retrieval per need, by code**: the need's statement (+ quotes) embedded as a **query** (EmbeddingGemma's query
  prompt; the sections are documents), cosine over the **wiki** source (French, the product's documentation; never
  the docs site), top `GROUND_K` (start 4) sections. Deterministic: no model decides whether to search.
- **Code skips the model** when the best score is below `GROUND_FLOOR` (measured, not guessed): `resolution =
  defect` if read as bug else `new`, `skipped: true`.
- **`judge_needs`** (model, rule 2): one call per feedback, all its needs with their retrieved sections (delimited,
  trusted product text; the customer's quotes delimited as untrusted, rule 11). Output per need: `resolution`,
  `cited` (⊂ the retrieved ids, checked by code, one retry feeding the error back), `reason` (one French
  sentence), `kind`. Rubric in the prompt `ground_needs.md` (French, versioned): exists = the documentation
  describes the capability as available (the customer asks how / cannot find it); known_limit = documented as a
  limit or a missing part; shipped = a release note gives it; defect = documented as working, the customer says it
  fails; new = nothing documents it.
- **Reading prompt v5**: the catalogue's feature descriptions leave the reading (no product knowledge in
  extraction); the module keys stay as a label list. The rule « a question about an existing feature is not a
  need » moves to grounding (`exists`). A how-to with no ask at all stays `nature: question` at reading.
- **`feedback.kind`** (derived by code): from the grounded needs; all `exists`/`shipped` → `question`.

**Evaluation (lane G owns it, the former lane E).**
- Retrieval: gold need → section pairs (`evals/analysis/grounding.yaml`): recall@k and MRR, as the knowledge eval;
  `GROUND_K` and `GROUND_FLOOR` chosen from it.
- Verdicts: `evals/analysis/cases.yaml` extended: #584 / #592 / #616 `known_limit` (feature, citing the
  known-limits or integrations section); #353 / #459 `exists`; #595 **one** need (API-token governance: see and
  revoke, owner 2026-12-07); the Gantt PDF multipage (#556, #461) against the export limit.
- Reported per run: resolutions by count, skipped share, seconds per need.

**Lanes now (from snapshot after the contract):**
- **G — grounding + eval:** knowledge service, `grounding/*`, `graphs/ground_needs.py`, the parent graph's new node,
  prompt `ground_needs` v1, reading prompt v5, the evals above, `make analysis-ground [IDS=] [LIMIT=]`.
- **Q — requests:** §5.2/§13 as written, consuming only needs with `resolution ∈ REQUESTABLE` (a NULL-resolution
  need is not yet requestable); `plan_requests` stage.
- **D — downstream:** §9/§13 readers (Reach, triage, routes, e2e, Flux, reset, method, the assistant's canon) move
  from `feedback.kind` to needs and requests; the assistant can read a need's resolution and cited sections
  (`get_object` on a feedback shows them), so René can say « limite connue, voir la section ».
- **T — themes:** after Q.
