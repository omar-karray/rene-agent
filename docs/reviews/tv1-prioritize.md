# TV.1 · Prioritize review (read-only), « the pro way »

Reviewer: Opus agent, 2026-12-08. Scope: `api/app/graphs/prioritize*.py`, `domain/{scoring,triage,estimation,trends}.py`,
the three prompts, `seed/world/strategy.yaml`, the routes (`prioritize_routes`, `screens.triage`, `prioritization.strategy`,
`screens.requests`, `screens.catalog`), the Priorisation page, evals, tests, ADR-031/034/035/039/042/051.

**How the claims are backed.**
- Code read: `file:line` cited.
- Tests run offline: `uv run pytest tests/test_prioritize_{graph,llm,ranking,routes}.py tests/test_scoring.py tests/test_triage*.py tests/test_strategy_routes.py` → **153 passed in 2.34 s**.
- Live data, read only: `GET http://copilot.localhost/api/prioritize` (plain, `?lens=croissance_enterprise`, `?lens=retention_smb`, `?capacity=240`), with the fill order replayed in Python from that JSON. Nothing was written.
- Anything else is marked **(guess)**.

---

## 0. Top findings (one screen)

1. **The capacity rule commits one 40-point sprint out of ~303 points of ranked requests.** Live, run 746 has 55 ranked requests:
   - **49 are Won't**: 34 `over_capacity`, 15 `proposed_wont`.
   - Replaying the fill: the proposed Musts at **ranks 6, 11, 14, 18 and 19** take 34 of the 40 points (three as Must, then one demoted to Should and one to Could).
   - Rank 1 gets the last Could slot (39/40).
   - Rank 2 (a 2-point quick win) and rank 3 (Gantt PDF, the demo story, 24 accounts) are Won't.

   That is bench item (7). Under `?capacity=240`, every category equals its proposal: the rule no longer binds at all. **The horizon is wrong, and the ranking (RICE) and the plan (MoSCoW) are two orders the page shows as one.**
2. **The model judges whole feedback texts, not v2 needs.** `SqlRequestCandidates` reads `Feedback.raw_text` (`prioritize_store.py:180`), and the model reads its first 1,500 characters (`prioritize_llm.py:72`).
   - For a feedback with two needs, Impact is judged on text that is partly about another request.
   - The model never sees the need statements, their verified quotes, the grounding verdict (`known_limit` / `defect` / `new`) or its wiki sections, the theme, or the backlog match.
   - v2 only reaches prioritize through `evidence_kind` (`prioritize_store.py:220`) and `po_title` (`request_title()`).
3. **Not incremental, not chained.**
   - Every run re-judges every request: 3 calls each, ~165 calls for 55 requests. **(guess)** About 9 to 10 minutes on the local model, at ADR-034's 3.4 s per call.
   - `ScoresStore.latest()` reads only the latest run's rows (`prioritize_scores.py:86-113`), so a partial run would erase the rest.
   - Nothing starts prioritize when an analysis ends: the PO presses « Lancer ».
4. **Bugs have a lane on screen, but no lane in the plan.**
   - Bugs are triaged S1 to S3 (good, `domain/triage.py`), but they consume no capacity.
   - The strategy's own principle, « Un bug qui casse un usage existant passe avant une nouvelle fonctionnalité » (`strategy.yaml`), is not applied anywhere by code. Feature MoSCoW spends 100 % of the sprint.
5. **A stale rationale is not flagged when Reach or RICE change.** `rationale_stale` (`prioritize_ranking.py:335-343`) compares rank, category, lens, capacity, override and effort.
   - It does not compare Reach, Confidence or RICE, and the judgment does not store them.
   - A rationale that says « 18 comptes, RICE 7,2 » stays « fresh » after the evidence grows, as long as the rank holds.
   - Live: 10 of 55 rationales are stale (ranks 6 to 15), with no override, lens or trial capacity.
6. **The PO's overrides are outside P3's ledger.**
   - `PATCH /requests/{id}/score` writes a `score` row (`source = po`) and an activity event (`prioritize_scores.py:126-141`). It writes no `change_log` entry and keeps no inverse.
   - René has no write tool for priorities and no what-if tool. Only `get_ranking` and `get_object` read the ranking.
   - Overrides are cascade-deleted with their request (`models.py:522`, `domain/reset.py:38`), so a « Reset analysis » loses them.
7. **Code layout.** Two packages lean on modules that should be shared:
   - The analysis v2 package imports `CallReport`, `invented_numbers` and `numbers_in` from `graphs/prioritize_llm.py` (`analysis/graphs/plan_requests.py:44`, `group_themes.py:37`, `requests/write.py:50`, `themes/name.py:37`).
   - Prioritize imports `defuse` and `render_modules` from the **v1** `graphs/analyze_extract.py` (`prioritize_llm.py:32`, `prioritize_assess.py:36`, `prioritize_explain.py:36`).

   Also left over from v1:
   - `bug_request_min_accounts`: `domain/triage.py:36,52`, `screens/requests.py:144-150` `bugs_aside`, `strategy.yaml`. ANALYSIS_V2_PLAN §13 said remove.
   - The `fr-` candidate ids: `prioritize_ranking.py:201-207`.
8. **No eval of the prioritization itself.** `evals/` covers the analysis, stories and René's chat (`evals/assistant/golden/ranking.yaml` checks René's answers about the ranking). Nothing measures:
   - the Impact judgments;
   - the MoSCoW proposals;
   - stability across runs;
   - the planted signals (#1 SSO under the enterprise lens, #2 Gantt under the SMB lens, #7, #8, #9) on the live ranking.

What is good, and v2 should keep it:
- The pure scoring (`domain/scoring.py`: tested, explicit, ADR-backed).
- One call per item, with evidence chosen by code and citations by index.
- `invented_numbers` refusing any figure the model was not given.
- MoSCoW proposals made without customer text (injection-proof).
- The model judges once per run and code re-ranks in milliseconds (ADR-039).
- Provenance chips.
- The « Pourquoi ? » panel: the formula, the factors and the cited feedback chips.
- Triage counted in accounts.

---

## 1. How it works today (one page)

`graphs/prioritize.py:3-4`:
`load_requests → select_evidence → assess_impact → score_rice → propose_moscow → rank_requests → explain_ranks → save_scores`
(each model step routes to END when the provider is lost: `:215-221`, `:322-326`).

| Step | Who | Reads | Writes / returns | Schema / rule |
|---|---|---|---|---|
| `load_requests` (`:180`) | code | `request` (+ `po_title` via `request_title()`), `evidence` ⨝ `feedback` ⨝ `account`, `feedback_need` (kind/resolution per request, `need_reader.request_needs`), `story` (approved/pushed points) — `prioritize_store.py:168-248` | `CandidateSource[]`: id `fr-<id>`, kind, title, description, `scoring.Evidence[]` (account, segment, channel, evidence kind, sentiment, flags), `texts` (raw feedback text), `quotes` (evidence quote), `points`, `backlog`, `theme_id` | evidence without account → `unattributed`, not scored |
| `select_evidence` (`:187`) | code | candidates | `shown`: ≤ 8 scorable, unflagged items, round-robin per account **in account-id order** (`prioritize_llm.py:59-73`); bugs skipped; none → `unscored: no_evidence` | rule 11 |
| `assess_impact` (`:202`, `prioritize_assess.py`) | **model**, 1 call/feature | system: OKRs, Impact rubric, modules (`render_modules`, v1 helper), reference stories + points, T-shirt map; user: `<candidat>` title/description + `<retour_client>` blocks (raw text ≤ 1,500 chars) | `Assessment{justification, impact: ImpactLevel, citations: 1..3 indices, effort_rationale, effort: TShirt}` | check: indices in range, no invented figure; 1 retry (rule 2) |
| `score_rice` (`:224`) | code | assessments, `source.points` | `FeatureScore` via `scoring.score_feature`: Reach = distinct accounts (or lens-weighted), Impact value, Confidence (volume ≥ 5 items, ≥ 2 channels, ≥ 70 % sentiment agreement; single-account pressure caps at low), Effort = story points else T-shirt points, RICE = R·I·C/E, flags | rule 1 |
| `propose_moscow` (`:243`, `prioritize_moscow.py`) | **model**, 1 call/feature | OKRs, principles; `<candidat>` + `<faits>` (Impact + justification, Reach by segment, Confidence + criteria, pressure/weak flags). **No customer text** | `MoscowProposal{justification, category}` = a **ceiling** | check: no invented figure |
| `rank_requests` (`:256`) | code | candidates, proposals, capacity (sprint 40), lens | `Prioritization`: rank (RICE desc, effort asc, id), quadrant (medians), MoSCoW by `scoring.moscow` (Musts first, ADR-035; `scoring.py:549-585`), bugs → `excluded: bug_triage` | rule 1 |
| `explain_ranks` (`:269`, `prioritize_explain.py`) | **model**, 1 call/ranked item | `<faits>`: rank/out of, RICE and factors, effort source, quadrant, MoSCoW + reason + `committed_after`, neighbours, `overtake()` thresholds (code, `:97-110`); ≤ 4 quotes | `Rationale{text 3–5 sentences, citations}` → `Explanation{text, cited_feedback_ids}` | check: sentences, figures, indices |
| `save_scores` (`:290`, `prioritize_scores.py:52-84`) | code | plan + answers | one `score` row per ranked request (`source = agent`, `run_id`, factors at run time, `details = Judgment`), `ranking.updated` event | skipped on dry run **and when any step stopped** |

**Read side (`GET /prioritize`, `prioritize_routes.py:113`).**
- `rerank` (`prioritize_ranking.py:277-417`) rebuilds candidates from the current evidence.
- It applies the **latest run's** judgments and the PO's latest override per request (`score` rows with `source = po`).
- It calls the same `scoring.prioritize`. No model is called.
- Lens and `capacity` are query parameters and are not saved.

**Overrides.**
- `PATCH /requests/{id}/score` sets Impact level, Effort points and the MoSCoW ceiling, with a note (`prioritize_routes.py:131-149`).
- Bugs answer 422.

**Triage (`GET /triage`).**
- `domain/triage.triage`: S1/S2/S3 from accounts with an urgency-3 report (≥ 2) and the breadth (≥ 5 accounts or 1 enterprise account).
- Computed on read at the demo clock (ADR-042).

**Strategy (`GET /strategy`).** Shows the lenses with their weights and OKRs (explain-only).

**Where numbers come from.** Every number is code's. The model produces four things:
- an Impact level from a 5-step rubric;
- a T-shirt size;
- a MoSCoW ceiling;
- prose with citations.

---

## 2. Fit with analysis v2

**What v2 data it does read.**
- **Requests as v2 writes them**: `request` rows, with the PO's title through `coalesce(po_title, title)` (`changes/shown.py:16-17` used at `prioritize_store.py:191`).
- **Evidence as v2 derives it**: one row per (request, feedback) from `feedback_need.request_id` (ADR-057), the quote = the need's first quote.
- **The need kind and resolution per (request, feedback)**: `needs.evidence_kind` (`domain/needs.py:72-83`). A need answered by the docs (`exists`, `shipped`) makes the feedback « not a request » (`ANSWERED`), so Reach ignores it. This is correct and is the only real v2 hook.
- **Theme id**: for the link only.

**What is still v1 or ignored.**

| Gap | Where | Consequence |
|---|---|---|
| The model reads **the whole feedback text**, not the need | `prioritize_store.py:180` (`Feedback.raw_text`), `prioritize_llm.py:72` | Multi-need feedback (the reason v2 exists: SMS + filters, Drive + Asana) feeds Impact text about another request; the model may judge the wrong ask. v2's verified `quotes` and René's `statement` per need are unused by the model (only the explain step uses `evidence.quote`). |
| Grounding unused | nothing reads `feedback_need.resolution/grounding` except `evidence_kind` | A `known_limit` (documented gap, the product knows it) vs `new` vs `defect` is strong evidence for Impact and Confidence; the cited wiki sections would let the rationale say « limite connue, voir … ». |
| Product knowledge from v1 | `render_modules(world.modules)` from `graphs/analyze_extract.py` (`prioritize_assess.py:36`, used in `system_prompt`) | v2 moved product knowledge out of extraction into grounding (§14); prioritize still injects the v1 catalogue. |
| Evidence picked by account-id order | `prioritize_llm.py:63-70` | Deterministic but arbitrary: for an 18-account request the model reads the 8 lowest account ids (ACC-01…), biased to the original canon accounts; ignores segment/channel diversity and verified quotes. |
| Theme-level context absent | `RankingItem.theme_id` only | Requests are fine-grained in v2; the live ranking shows split asks ranked separately (time tracking ×3: ranks 9, 32, 46; custom fields ×3: 13, 21, 49; SSO SAML rank 11 vs Azure AD rank 51). Reach is divided; the PO is not told the theme holds more. |
| Judgments keyed by `request_id`, latest run only | `prioritize_scores.py:86-113` | v2 attaches needs incrementally (request ids stable) but prioritize does not know a request changed; new requests show « not_assessed » until a full re-run. |
| Overrides die with their request | `score.request_id` `ON DELETE CASCADE` (`models.py:522`), reset clears `scores` (`domain/reset.py:38`) | A reset loses the PO's priority decisions; the planned remedy is P6's anchors (`ASSISTANT_V2_PLAN.md` §5.5), not built yet (`po_decision`, `merged_into_id` absent: grep). |
| v1 bug policy | `strategy.yaml triage.bug_request_min_accounts`, `domain/triage.py:36,52`, `screens/requests.py:16,144-150` (`bugs_aside`), `screens/catalog.py:438-451` | v2 groups needs per kind family, so a feature request should hold no bug report by construction (ANALYSIS_V2_PLAN §5.2/§13: « `bug_request_min_accounts` becomes dead: removed »). The field, the badge and the method text survive. **(guess)** `bugs_aside` is always null on v2 data; one SQL count would confirm. |
| Urgency read per feedback | triage reads `feedback.urgency` | A multi-need feedback's urgency 3 may belong to its feature ask, not its bug need; minor, but « bloquant » counts it for the bug. |
| `fr-` ids | `prioritize_ranking.py:201-207`, `prioritize_store.py:147` | v1 naming (T4.4); harmless but noise in a v2 package. |

**What breaks or is wrong because of it.**
- Impact on multi-need feedback (wrong text).
- Fragmentation hides demand: no theme roll-up.
- Every analysis forces a full re-judge to rank new requests.
- A reset wipes the PO's priority decisions.

---

## 3. Correctness and rule checks

**Rule 1 (no arithmetic in prompts).** It holds.
- `overtake()` computes the thresholds (`prioritize_explain.py:97-110`).
- `invented_numbers` refuses any foreign figure, compared as a decimal value (`prioritize_llm.py:155-166`). A known limit: numbers written in words are not caught (ADR-034).

Two soft spots:
- **(a) The MoSCoW rubric asks the model to threshold a count.** « `wont` : … signal trop faible … une demande portée par un seul compte » (`propose_moscow.md`). Code already computes `single_account_pressure` and `weak_signal`, so the rule belongs in code: a pressure or weak-signal flag caps the ceiling at Could, and the PO may override.
- **(b) The explain prompt has the model restate « Rang : n sur N ».** That is fine: the figure is given, not derived.

**Rule 2 (structured output, one retry with the error fed back).** Every step complies (`ask_each`, `prioritize_llm.py:217-242`).

**Rule 5 (evidence everywhere).** Partly met.
- Impact keeps its cited feedback ids (mapped from indices, filtered to the scored evidence: `scoring.impact`).
- The rationale keeps its cited ids.
- But the stored agent row keeps only the run-time **numbers** (`score.reach/impact/...`). It does not keep the evidence set (feedback or need ids) they were computed from, so a past score cannot be audited, and staleness cannot be detected (finding 5).
- MoSCoW proposals cite nothing (by design: they read no text).

**Determinism (rule 13).**
- `rerank` is pure and order-independent, and is tested (`test_a_run_saves_each_ranked_judgment_and_code_rebuilds_the_same_ranking`).
- The model's judgments are frozen in `score.details`, and the `score` table is in `COPILOT_TABLES` (`scripts/demo_state.py:119`), so the demo is reproducible from the bake.
- A **re-run** re-judges everything at temperature 0 (`core/llm.py:230`). On a local model that is not guaranteed bit-stable **(guess: some drift)**, and no eval measures that drift.

**Incremental and chained.** Neither (finding 3).
- The explain step losing the provider ends the run **without saving the assessments and proposals already made** (`prioritize.py:326`; test `test_losing_the_provider_while_explaining_keeps_the_ranking` keeps the plan in the report, but `save_scores` is skipped).
- In other words, the cheapest and least important step can throw away the two expensive ones.

**Bugs and features: one lane or two?**
- On screen there are two tabs: Classement and « Bugs · triage ».
- In the plan there is one lane: bugs have no effort, consume no capacity, and are not ordered against features.
- The `principles` line saying bugs go first is not enforced anywhere.

**Is the MoSCoW capacity rule sound for a PO?** The DSDM shares (60/80/100 %) and « Musts first » (ADR-035) are standard. The problem is the **timebox**:
- MoSCoW is defined per timebox, and the timebox here is one 40-point sprint (`strategy.yaml delivery.sprint_capacity_points`).
- The backlog being sorted is about 7.6 sprints of work: 303 points ranked, 237 points proposed non-Won't (computed from the live JSON).
- So Won't means « not in the next two weeks » for 89 % of the list, and its label reads as « never » to a PO.
- In addition, the RICE rank and the MoSCoW fill are two different orders. Musts placed first are filled **from deep in the RICE list** (ranks 6 to 19), so a top-3 RICE item can be Won't.

**The `wont` in the top 3, explained by the live data.** Proposals: must = 10 items / 84 points, should = 10 / 50, could = 20 / 103, wont = 15 / 66. Fill (Musts first, rank order within a ceiling):

| Step | Request (rank, ceiling) | Placed as | Committed |
|---|---|---|---|
| 1 | #6, Must | Must | 8 |
| 2 | #11, Must | Must | 16 |
| 3 | #14, Must | Must | 24 (Must budget full) |
| 4 | #18, Must | Should (demoted) | 29 |
| 5 | #19, Must | Could (demoted) | 34 |
| 6 | #1, Should | Could | 39 |

Then #2 (2 points) would make 41 > 40, so it is Won't, and #3 is too. Everything follows the code as written (`scoring.py:549-585`): the bug is the horizon, not the algorithm.

**A « capacity horizon » should be:**
- **The planning horizon the PO commits to, not the next sprint.** For example `delivery.horizon_sprints: 3` (six weeks), or the quarter (6 sprints = 240 points). The OKRs are per semester, so a semester (≈13 sprints) is too long to commit to.
- **Minus a bug reserve**, a share of capacity kept for the bug lane: for example `delivery.bug_reserve: 0.2`, so 3 × 40 × 0.8 = 96 feature points.
- **A next-sprint cut line inside the plan**, computed by code: the plan order filled up to 40 × (1 − reserve) points. This answers « what do we build first? » without overloading Won't.
- **Won't renamed on screen** to « Pas cet horizon » / « Won't (this time) », which is DSDM's own wording.

At 240 points the live proposals would not bind at all. So the owner must pick a horizon where the rule means something (three sprints: 96 feature points against 237 proposed), or accept that MoSCoW is mostly the model's proposal under a quarter horizon. This is an **open question** for the owner.

**Other bugs and smells.**
- **Staleness misses Reach, Confidence and RICE** (finding 5). Live: 10 stale rationales out of 55 with no PO action, probably from evidence or estimate changes since run 746 **(guess on the cause)**.
- **`committed_after` is a fill-order figure.** The rationale quotes « capacité engagée à 39 sur 40 » for rank 2, which is true but describes a fill the PO never sees.
- **The `overtake` thresholds read as targets.** « il faudrait atteindre au moins 8 comptes » is the number René borrowed in bench sessions 29–31 as a fact (« REQ-221 touche 8 comptes »).
- **Confidence barely discriminates on v2 data.** Live: high 22, medium 19, low 14. Most lows are pressure caps.
  - Volume counts **messages** (`min_items` 5).
  - Agreement on sentiment polarity is almost always met by requests (complaints and asks are negative or neutral).
  - So Confidence is effectively « ≥ 2 channels and not one account ».
- **Impact inflates.** Live: massive 12, high 15, medium 26, low 2, minimal 0. « Massive » is meant to unblock an OKR outright. 12 of 55 is high **(judgment; an eval should measure it)**.

---

## 4. Product quality for a PO

**What already helps.**
- The « Pourquoi ? » panel (`web/app/(produit)/_components/request-why.tsx`): the formula with the API's values, each factor with what it was counted from, the model's words in violet, and the cited feedback chips.
- Inline Impact and Effort overrides with « moved » rows.
- Lenses explained from the canon (`lens-explainer.tsx`).
- MoSCoW budget bars, a value/effort chart and the bugs tab.

**What does not help, or misleads.**
- The top of the page shows Won't on top-3 items (§3).
- Rationales are generic and partly mechanical. Live rank-2 text: « classé au 2ème rang car … L'effort est faible … classée en Won't car la capacité du sprint est déjà engagée à 39 sur 40 points. Pour dépasser le rang actuel, il faudrait atteindre au moins 8 comptes ou un effort inférieur à 1,3 points. » Three sentences, two of them restating the facts already shown; no customer need, no OKR, no trade-off a PO would defend.
- No « what changed since the last ranking » (rank movement per item), though `outcome` keeps the previous top ten (TC.9).
- No theme roll-up, so fragmentation stays invisible.
- No signal of momentum (the Gantt spike, signal #2, exists in `domain/trends.py` but is not shown in the ranking).
- The bugs tab is a separate world with no capacity.

**What a professional tool does that this one does not.** Each item is marked demo-must / nice to have.

| Capability | Today | Recommendation |
|---|---|---|
| Horizon + cut line | one sprint, Won't for 89 % | **must**: horizon + bug reserve + next-sprint cut line (code) |
| Two lanes (bugs reserve) | bugs on a tab, no capacity | **must**: reserve share; S1 « à traiter maintenant » |
| Why it ranks here | formula + facts + rationale | **must**: lead with « ce qui le porte » (needs and accounts, by code), « ce qui le freine », « ce qui le ferait monter »; the model's text only for the need and the trade-off |
| Confidence from evidence quality | message volume, channels, sentiment | nice (owner's call, ADR-031 values): accounts instead of messages; grounding (`known_limit` documented → confirmed need; `defect` confirmed against the docs); verified quotes |
| Segment / strategy weights | lenses by segment | kept; nice: revenue at stake from `accounts.yaml contract_mrr_eur` as a shown fact, never in RICE without an owner decision |
| OKR fit | inside the Impact rubric, model's words | nice: the model names the OKR id it serves (`okr: O1|O2|O3|null`), shown as a chip and checkable by code against the canon |
| Effort from story points | approved/pushed story points win (T6.3) | must for Stories v2 coherence: a drafted story's estimate as « provisional » effort source; matched backlog item points when Plane has them (nice) |
| What-if | lens and capacity on screen (not saved) | **must**: impact/effort/ceiling changes previewed without saving (code `rerank` with hypothetical overrides), screen and René |
| Rank movement | none | must (cheap): « ↑3 depuis RUN-745 » computed from the previous run's stored ranks |
| Theme roll-up | link only | must (cheap): the theme's distinct accounts and sibling requests shown beside Reach |
| Trend / momentum | not in ranking | nice: the trend chip from `trends.trend` (shown, never in RICE) |

---

## 5. René's role (agreed direction: explains, what-if by code, proposes overrides the PO approves)

**Hooks today.**
- `get_ranking` (alias `list_items(type=request, sort=rank)`, `assistant_six.py:45`), with a lens (`assistant_lists.py:364-371`).
- `get_object(request)` with its priority block (`screens.requests.build_request_detail`, shared with the page).
- `get_method` topics on MoSCoW and capacity (`domain/method.py:1127`).
- `AssistantData.ranking(lens)` (`assistant_base.py:283`).
- The `ranking.updated` activity events.
- A golden set: `evals/assistant/golden/ranking.yaml` (top 3, « why ahead », MoSCoW vs capacity).
- The P3 machinery: `change_proposal`, `change_log` with inverse and undo, `ChangeService`, `propose_rename`, the interrupt graph `changes/graph.py`.

**Missing.**
1. **A what-if tool**: `simulate_ranking(lens?, horizon?, changes: [{ref, impact_level?, effort_points?, moscow?}])`, read-only.
   - Code runs `rerank` with the hypothetical overrides and returns the moves (before → after rank and category, the cut line), computed by code.
   - Nothing is saved.
   - The same function serves `POST /prioritization/preview` for the screen. This is cheap: `rerank` already takes an overrides mapping (`prioritize_ranking.py:277-286`).
2. **A proposal tool**: `propose_priority(ref, impact_level?, effort_points?, moscow?, note)`, following the P3 pattern.
   - It writes a `change_proposal` (new `ChangeOperation`, e.g. `reprioritize`) whose diff, computed by code, shows the rank and category change.
   - It waits at the `interrupt()`.
   - On apply, it writes the PO override row and a `change_log` entry whose inverse is the previous override state; undo is done by code.
   - **The screen's PATCH goes through the same service** (`via = screen`), so there is one ledger for both paths.
3. **Ledger survival (P6).** A priority decision anchored like P6's `title` decision: on the anchor's need and feedback ids, so it replays after a reset. P6 is not built, so this is the one dependency to declare. Until then, overrides survive incremental analyses (request ids are stable) but not a reset; the reset dialog already says « scores (his and the PO's overrides) ».
4. **A better run line**. Bench finding (4): « 55 demandes classées » says nothing. The line should give, computed by code: the MoSCoW split under the horizon, the bugs set aside by severity, the top 3, the requests newly judged and those reused.
5. **Method and citations**: `get_method` gets a « priorisation » topic with the horizon, the lanes and the cut line, each with its own citable section (bench finding (3)).

---

## 6. Code quality

**Structure.** Eight `graphs/prioritize*.py` files mix the graph, the I/O, the views (`prioritize_ranking.py` holds API response models next to the pure `rerank`) and the store protocol, in `graphs/`, beside `domain/scoring.py` and `domain/triage.py`.
- The analysis v2 shape (one folder per job, graphs that only wire nodes) is the right target.
- **It should become `app/prioritization/`** (owner decision 1, relayed 2026-12-08).

**Shared helpers in the wrong place.**
- `ask_each`, `CallReport`, `invented_numbers`, `numbers_in` and `fr_number` live in `graphs/prioritize_llm.py` but are imported by analysis v2 (4 files).
- `defuse` and `render_modules` live in the **v1** `graphs/analyze_extract.py`, imported by 7 v2 or prioritize modules plus `questiongen/writer.py`.
- Both should move to one neutral module before any v1 removal, or v1 cannot be deleted.

**Naming.**
- `fr-` ids, `FeatureScore` (it scores a request), and `Candidate` versus `CandidateSource` (two shapes of the same thing).
- Step names are already verb + object (ADR-053): keep them.

**Dead or v1 code.**
- `bug_request_min_accounts`, `bugs_aside` (with its UI and the method text), `domain/requests.BUG_MIN_ACCOUNTS`.
- `Judgment.effort_points` back-compat (« runs saved before T6.3 », `prioritize_ranking.py:249-254`).
- `render_modules` in the Impact prompt.

**Test gaps.**
- No test with **v2 data shapes**: needs, multi-need feedback, resolutions. The fixtures build `CandidateSource` directly.
- Staleness on a Reach or RICE change.
- `latest()` and the overrides SQL are not tested offline (Postgres `DISTINCT ON`).
- No test that an explain-step stop keeps the assessments.
- No test of the horizon or the bug reserve (they do not exist yet).

**Strengths to keep.** `scoring.py` is at 100 % coverage (ADR-035). The graph tests use scripted fakes, including the injection-obeying model and a provider lost mid-step.

---

## 7. Recommendation: Prioritize v2

### 7.1 Decisions (each with its why)

| # | Decision | Why |
|---|---|---|
| D1 | **Plan horizon + bug reserve + sprint cut line**: `strategy.yaml delivery.horizon_sprints` (proposed 3) and `delivery.bug_reserve` (proposed 0.2). MoSCoW's capacity rule (unchanged: DSDM shares, Musts first) runs on `horizon_sprints × sprint_capacity × (1 − bug_reserve)`; a code cut line marks what fits the next sprint in plan order. On screen Won't reads « Pas cet horizon ». | Fixes the `wont`-in-top-3 for good; MoSCoW means a timebox; the cut line answers « what next? ». |
| D2 | **Two lanes in one plan.** Features: plan order = MoSCoW category (Must → Should → Could → Won't), RICE order inside. Bugs: severity order (`triage.sort_key`), inside the reserve; S1 always « maintenant ». The RICE rank stays a column (« rang RICE »). | The PO reads one order; the principle « bug first » is enforced by capacity, not words. |
| D3 | **The need is what the model reads.** Each shown item = a need of the request: René's statement + its verified quotes (+ grounding resolution and the cited section titles as trusted facts); a flagged feedback's needs never shown. Selection by code: one per account, segments and channels spread, verified quotes first, deterministic order by need id. `render_modules` leaves the prompt. | v2's unit; fixes multi-need Impact; grounding becomes evidence (rule 5). |
| D4 | **Judgments are per request and fingerprinted; runs are incremental.** Fingerprint (code) = hash of the shown title, description and the sorted ids of the request's open needs. A run judges only requests with no judgment or a changed fingerprint; `latest()` becomes « latest judgment per request »; « Tout réévaluer » forces all. A run that loses the provider saves the judgments it has (assess and proposal saved even when explain stops). | Cost proportional to change; the ranking does not move by model noise on untouched requests; reproducible and auditable. |
| D5 | **Chained after the analysis**: when an `analyze` run ends with new or changed requests, code starts a `prioritize` run (its own run row and its own model per ADR-062; `stats.trigger = "analysis"`). The console's button stays. | Owner direction; keeps one run per graph and the console's model choice. |
| D6 | **The judgment stores its facts.** Agent rows keep, at run time, the evidence (need ids, account ids), Reach, Confidence, RICE, rank, category, horizon. Staleness = any of those differs now. | Rule 5 audit; fixes finding 5. |
| D7 | **Code caps the ceiling on weak evidence**: `single_account_pressure` or `weak_signal` → ceiling ≤ Could (PO may override). The MoSCoW prompt loses its count-like `wont` clause; it gets the trend fact, the grounding resolution and an `okr` field (id or null, checked against the canon). | Rule 1 (thresholds are code's); OKR fit becomes visible and checkable. |
| D8 | **Rationales are shorter and about the decision**: code writes the factual lines (what carries it, what holds it back, what would move it); the model writes 2–3 sentences: the customer need in plain words and the trade-off, citing needs. Rationales are generated for the items in the horizon (Must/Should/Could) and on demand for others (« Expliquer » = one call). | Less noise, fewer calls; numbers stay code's. |
| D9 | **One ledger for overrides**: screen and René go through a `PrioritizationService` that writes the override and a `change_log` entry with its inverse; René proposes through `change_proposal` + `interrupt()` (P3). P6 later anchors them to survive a reset. | Owner direction (« logged, undoable »); one audit trail. |
| D10 | **What-if is code**: `preview(lens, horizon, changes)` → moves; no write; served to the screen and to René. | Owner direction; cheap (`rerank` is pure). |
| D11 | **v1 bug policy removed**: `bug_request_min_accounts`, `bugs_aside`, `BUG_MIN_ACCOUNTS`, their UI and method lines. | v2 groups per kind family (ANALYSIS_V2_PLAN §13). |
| D12 | **Package `app/prioritization/`**, written in final form from the first commit (owner decision 1); v1 files removed in the cutover phase. | No builder writes code that is restructured later. |

### 7.2 Package layout (final form, written from P0)

```
api/app/prioritization/
  __init__.py          # package docstring: maps the folders (as app/analysis/__init__.py)
  context.py           # PrioritizationContext: sessions, router, world, clock, horizon
  views.py             # response models of the read endpoints (today in prioritize_ranking.py)
  rules/               # pure, no I/O (today domain/scoring.py + domain/triage.py)
    scoring.py         #   factors, RICE, quadrant, rank (moved as is, 100 % coverage kept)
    capacity.py        #   horizon, bug reserve, MoSCoW fill (Musts first), sprint cut line
    triage.py          #   severity (moved), lane order
    plan.py            #   the two lanes → one plan; staleness; fingerprint; preview diff
  evidence/
    select.py          #   needs shown to the model (D3), pure
    store.py           #   reads requests, needs, grounding, evidence, stories (today prioritize_store.py)
  judging/
    assess.py          #   Impact + T-shirt (+ OKR) call and check
    propose.py         #   MoSCoW ceiling call and check (code cap D7)
    explain.py         #   rationale call and check; code-written fact lines
    store.py           #   judgments with fingerprint and facts; overrides read
  overrides/
    service.py         #   apply / undo through change_log; proposals for René
  graphs/
    prioritize.py      #   wiring only: load → select → judge (incremental) → rank → explain → save
    runner.py          #   chained start after analyze; CLI
api/app/model_io/      # (or app/core/model_io.py) ask_each, CallReport, numbers_in, invented_numbers,
                       # fr_number, defuse, render_modules: shared by analysis and prioritization
api/app/prioritization_routes.py   # GET /prioritization, POST /prioritization/preview, PATCH override,
                                   # POST /prioritization/run, GET /triage (or keep screens/triage.py)
tests/test_prioritization_*.py     # flat, one per file above
```

**Route naming is an open question**: keep `/prioritize` and `/triage` (the web and René already read them) or rename. I recommend keeping the paths and changing only the module.

### 7.3 Data contract (migration, lead, P0)

- **`score` (agent rows)**: add `fingerprint` (String 64) and `facts` (JSONB). `facts` holds `need_ids`, `account_ids`, `reach`, `confidence`, `rice`, `rank`, `category`, `lens`, `horizon_points`, `prompt_versions`.
  - `details` keeps the `Judgment` (+ `okr`).
  - `latest()` = the latest agent row per `request_id` (`DISTINCT ON`), valid when its fingerprint matches; a mismatch reads « évaluation antérieure aux derniers retours ».
- **`score` (PO rows)**: unchanged as the current state. Each write also writes a `change_log` entry (`operation = reprioritize`, `before`/`after` = override state, `inverse` = the previous state).
- **`ChangeOperation` (CHECK)**: add `reprioritize`. `change_proposal` is reused as is.
- **`strategy.yaml`**:
  - `delivery.horizon_sprints`, `delivery.bug_reserve`;
  - remove `triage.bug_request_min_accounts`;
  - optional `scoring.ceiling_caps` (pressure/weak → could) if the owner wants it as policy rather than code.
- **Demo (rule 13)**: no new table, so `COPILOT_TABLES` is unchanged. `demo_state` FORMAT is bumped if the score columns change the bake's shape **(check)**. Re-bake after the first v2 run.
- **Read**: `request` (+ `po_title`), `evidence`, `feedback_need` (statement, quotes, kind, resolution, grounding.cited), `knowledge_chunk` (section titles of cited chunks), `theme` (label, siblings), `account` (segment), `story` (points, status), `run`.
- **Written**: `run`, `llm_call`, `score`, `change_log`, `change_proposal`, `activity_event`.

### 7.4 Phases (one builder each; the skeleton and the contract first)

| Phase | Owner | Content | Depends | Demo |
|---|---|---|---|---|
| **V0 Contract + skeleton** | lead | Migration (§7.3); `strategy.yaml` keys; `app/prioritization/` skeleton with stubs and docstrings (signatures of every pure function, store protocols + fakes, `views.py` response models incl. the plan and preview shapes); **moves** done once, mechanically: `domain/scoring.py` → `prioritization/rules/scoring.py`, `domain/triage.py` → `rules/triage.py`, shared helpers → `model_io`, every importer updated (≈ 40 files), `make test` green, no behaviour change; ADR draft. | — | must |
| **V1 Rules (pure)** | builder A | `rules/capacity.py` (horizon, reserve, fill, cut line), `rules/plan.py` (two lanes, plan order, staleness on facts, fingerprint, preview diff), D7 cap, removal of the v1 bug policy; tests first. No model. | V0 | must |
| **V2 Judging stage** | builder B | `evidence/select.py` + `store.py` (needs, grounding, theme), `judging/*` (D3, D4, D7, D8), prompts `assess_impact` v3, `propose_moscow` v2, `explain_ranks` v3 (rubrics, invented grep-checked examples), `graphs/prioritize.py` incremental, save-on-stop, chained start (D5). Fake-model tests on v2 shapes (multi-need feedback, `known_limit`, flagged need). | V0 (V1 via stubs) | must |
| **V3 API + René** | builder C | Read endpoint (plan with lanes, horizon, cut line, movement since the previous run, theme roll-up), `preview` endpoint, `overrides/service.py` (change_log + undo, screen path), René: `simulate_ranking`, `propose_priority` (P3 interrupt), the run's activity line, `get_method` « priorisation ». | V1 | must |
| **V4 UI pass** | builder D (web) | Priorisation page (§7.5), typed i18n FR/EN, violet for René, panel. Can start on V0's response models with fixtures. | V0 (V3 for live) | must |
| **V5 Evals + cutover** | lead (+ docs agent) | `evals/prioritization/` (§7.6), `make eval-prioritize`, live run on the owner's word, v1 `graphs/prioritize*.py` and v1 bug policy removed, ADRs, docs EN + FR (core + app), journal, `make demo-bake`. | V1–V4 | must |
| Later | — | P6 anchors for overrides (reset survival); revenue at stake; confidence from evidence quality (owner's call on ADR-031); bug effort; trend chip; matched backlog points. | P6 | nice |

V1, V2 and V4 can run in parallel from V0's snapshot. V3 needs V1. Tell every builder to reset to the current HEAD first (worktrees start from main).

### 7.5 UI: the Priorisation page in v2 (a phase of its own, V4)

What the PO sees, top to bottom. French by default via `web/lib/i18n/`; René's words in violet with the run chip; every number from the API; every object opening the side panel.

1. **The horizon header.** A one-line computed sentence: « Horizon : 3 sprints · 120 points · 24 réservés aux bugs · 96 pour les fonctionnalités ». A stacked capacity bar (Must / Should / Could / reserve bugs / free), and the next-sprint cut line marked on it. Two controls: the lens, and the horizon (trial, not saved; replaces the raw capacity input).
2. **Two lanes side by side, or stacked on narrow screens.**
   - « Fonctionnalités » in plan order, grouped by MoSCoW category, each row showing: plan position, title (panel), rang RICE, RICE, Reach (with « thème : N comptes » when the theme holds more), Impact (violet when René's), Effort (and its source: story, René's size, PO), movement since the last run (↑/↓ n), flags, « Prochain sprint » badge above the cut line.
   - « Bugs » by severity with the S1 « à traiter maintenant » banner, inside the reserve; the facts as today.
3. **Why here (the panel's « Pourquoi ce rang ? »).**
   - Code first, three short blocks: « Ce qui le porte » (accounts by segment, needs, grounding: « limite connue, voir § … »), « Ce qui le freine » (effort, confidence criteria, pressure), « Ce qui le ferait monter » (the thresholds, labelled as hypotheses, never as facts).
   - Then René's 2–3 sentences in violet with the cited needs as chips.
   - A « Expliquer à nouveau » button when stale (one call), the change history (change_log) with « Annuler ».
4. **What-if.** In the panel, the Impact, Effort and ceiling fields have a « Simuler » mode: the list previews the moves (ghost arrows, the cut line moving) without saving; « Appliquer » saves through the ledger. René's what-if answers in the chat link to the same preview.
5. **René's proposals.** A proposal card in the chat (P3 component) with the code-computed diff: « REQ-226 : Should → Must ; passe au-dessus de la ligne du prochain sprint ». Accept, reject, undo. The page shows a violet « proposé par René » dot on rows with a waiting proposal.
6. **Header.** The run chip (« René · model · run #n · il y a … ») and « nouvelles demandes non évaluées : n », with « Évaluer » (incremental) and « Tout réévaluer ».

Kept: the RICE and value/effort tabs as alternative views of the same data.
Removed:
- the raw capacity input (replaced by the horizon);
- the `bugs_aside` badge;
- the fill-order « capacité engagée après lui ».

### 7.6 Evals to add (`evals/prioritization/`, code-scored, live runs on the owner's word)

1. **Planted signals on the ranking**, read from the DB after a run (no model in the scorer):
   - #1 SSO in the top N under `croissance_enterprise` (live today: rank 5) and above its plain rank;
   - #2 Gantt in the top N under `retention_smb` (live: rank 2) and inside the horizon (today: Won't);
   - #7 the score is identical with and without the flagged item (a code test exists; add it on the live state);
   - #8 Reach 1 and `single_account_pressure` on the sales-pressure request;
   - #9 the Android bug is never ranked and is S1 in triage.
2. **Judgment quality**: `cases.yaml`, lead-written, about 15 requests on handles (as TC.19), each with an expected Impact band, an expected ceiling and its why. Measured: exact and ±1 agreement, and the distribution (share of `massive` ≤ a line).
3. **Stability**: two runs on the same state. Measured: the share of identical Impact levels and ceilings, and Kendall τ of the plan order; incremental reuse (an untouched request is never re-judged).
4. **Checks**: valid citations 100 %, invented figures 0, the retry rate, and the cost (calls, tokens, seconds per request), per provider (rule 3: `local` and `mistral`).
5. **Plan invariants (offline, in `make test`)**: the horizon arithmetic, the reserve, the cut line; no Won't above the cut line; the bug lane never in RICE.

### 7.7 Risks

| Risk | Mitigation |
|---|---|
| The V0 moves touch about 40 importers | One mechanical commit by the lead, `make test` and `make lint` green before the snapshot; no behaviour change in it |
| The new prompts shift Impact and ceilings | `eval-prioritize` before and after on the same state; deltas in the journal (rule 6) |
| Incremental judgments drift from a full re-run | Fingerprint, « Tout réévaluer », the stability eval |
| Horizon value: too long means MoSCoW no longer binds, too short means Won't dominates | The owner picks it; the page shows it; the trial horizon is not saved |
| Overrides lost on reset until P6 | Said in the reset dialog; anchors in P6 |
| The chained run blocks the local model after an analysis | Its own run and model (ADR-062), refused while a run is open (exists) |
| Demo determinism | Bake after the v2 run; replay provider; preview never writes |

### 7.8 Must for the demo vs nice to have

**Must:**
- D1 (horizon), D2 (lanes), D3 (needs read), D4 (incremental), D6 (staleness);
- D9 and D10 (ledger, what-if, René's proposals);
- D11 and D12 (v1 removed, package);
- the UI pass;
- evals 1, 3, 4 and 5.

**Nice to have:**
- D5 chaining (the button works meanwhile; it is the owner's direction, so recommended but not blocking);
- D7 OKR chip;
- D8 on-demand rationales beyond the horizon;
- eval 2 (the lead's cases: worth it, but it takes the lead's time);
- revenue at stake, confidence from grounding, the trend chip, bug effort, P6 anchors.

## 8. Open questions for the owner

1. **The horizon**: how many sprints (2, 3, or the quarter = 6)? And the bug reserve: 20 %? Should S1 bypass the reserve?
2. **The page's main order**: the plan order (MoSCoW then RICE) as the main list, with the RICE rank as a column (recommended), or the RICE order with the categories as badges (today)?
3. **The code cap**: pressure or weak signal caps the ceiling at Could (D7). Policy in `strategy.yaml`, or not at all?
4. **Confidence**: keep ADR-031's three criteria, or count accounts instead of messages and add grounding as a criterion (a change of owner-approved values)?
5. **Rationales**: for every ranked item, or only those in the horizon plus on demand (D8)?
6. **Chaining**: start prioritize automatically after every analysis that changes requests, or only after the console's « Run analysis »?
7. **Route names**: keep `/prioritize` and `/triage` (recommended), or rename with the package?
8. **Theme roll-up**: show only (recommended), or rank at theme level as a lens?
