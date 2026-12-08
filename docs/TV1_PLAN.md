# TV.1 plan: Prioritize v2 and Stories v2

Status: **approved** (owner, 2026-12-08: « ok all your recommendations go »: the 18 decisions of §4 as recommended, and the go for the lane; W0 starts once TC.29 is merged). Inputs are two read-only reviews by Opus agents:
- [`reviews/tv1-prioritize.md`](reviews/tv1-prioritize.md)
- [`reviews/tv1-stories.md`](reviews/tv1-stories.md)

The reviews hold the evidence (`file:line`), the full decision tables, the package maps and the UI sections. This
page holds what we build, in what order, and what the owner decides.

Two owner rules apply to the whole lane (2026-12-08):
- **Born clean.** The v2 code is written once, in its final packages `app/prioritization/` and `app/stories/`, shaped
  like `app/analysis/`. No later pass restructures it. The v1 files are deleted when v2 replaces them.
- **UI pass included.** The Priorisation and Stories screens are redesigned inside TV.1.

## 1. Why v2

Both stages were written before analysis v2 and still read v1 data:
- the model reads whole feedback texts cut at 1,500 characters;
- it does not read the needs, their verified quotes or their grounding;
- a story reads only the theme's first user problem.

**What the PO sees today:**
- Ranks 2 and 3 of the ranking are `wont`, because the plan covers one sprint: 40 points against about 303.
- Overrides are not logged and cannot be undone.
- A failed push to Plane leaves a story stuck in « approved » with no way to retry. The lead checked this in the code:
  `approve` saves the status before `push_to_plane` runs, and `resume_story` then refuses the story.
- A request that is already in the backlog gets a duplicate work item in Plane.

**Kept as it is, because it works:**
- RICE as pure code;
- the story draft's schema and checks;
- the INVEST loop;
- the relative estimate;
- the interrupt alone in its node;
- Plane idempotency by external id;
- René's story card, which shows the stored draft.

## 2. What v2 does

### Prioritization (`app/prioritization/`)
1. **Planning horizon.** The plan covers N sprints, minus a bug reserve. MoSCoW fills that capacity (the rule itself
   is unchanged), and code draws a « next sprint » cut line. On screen, Won't reads « Pas cet horizon ».
2. **Two lanes in one plan.** Features in MoSCoW order, RICE order inside each category. Bugs by severity, inside the
   reserve. The RICE rank stays as a column.
3. **The model reads needs.** It reads each need's statement, its verified quotes and its grounding, picked by code.
   The v1 module catalogue leaves the prompt.
4. **Incremental and audited.** Each request's judgment is stored with a fingerprint and the facts known at run time.
   A run judges only new or changed requests, and keeps what it judged if the provider drops. An explanation is
   flagged stale when any of those facts changes.
5. **Chained after the analysis.** A prioritization run starts when an analysis changes requests. The console's
   button stays.
6. **What-if by code, never saved.** One `preview` serves both the screen and René.
7. **Overrides through the change log.** They are undoable, whether they come from the screen or from René's
   proposals (P3's pattern). P6's ledger later makes them survive a reset.
8. **Removed:** the v1 bug policy (`bugs_aside`, `bug_request_min_accounts`) and the cross-imports with v1 analysis
   files.

### Stories (`app/stories/`)
1. **The draft reads needs.** It reads the request's needs and their quotes, ordered by the request's centroid,
   without flagged feedback, at most 8. `evidence_ids` stays as feedback ids, because René's card reads them that way.
2. **All the theme's problems.** The theme's 1 to 4 problems are shown numbered. The model names the one the story
   solves, and code checks and stores it.
3. **The bug refusal uses `request.kind`**, the same rule on the page and in René's tool.
4. **A request already in the backlog** is drafted as a child of its work item.
5. **A failed push can be retried.** `POST /stories/{id}/push` resumes the same thread from its failed node, and only
   after approval, so rule 4 holds. The list shows « Validée, envoi à reprendre ».
6. **One draft per request at a time**, from the page, a batch or René.
7. **The critic reads the needs behind the story.**
8. **Code checks for customer names before review**, with the redaction detectors.
9. **Code builds the Plane payload:** labels, parent, keys and links. The PO sees a preview of it before approving.
10. **Batch:** a `draft_stories` graph drafts the top N requests of the plan, one thread and one interrupt per story.
    It runs in the background with its trace, skips any request already handled (each skip with its reason), and
    drafts nothing twice when re-run.
11. **Ready for the ledger:** `story.basis` records what the draft read, and two activity events are added,
    `story.drafted` and `story.rejected`.

### Shared between the two
- A request's **Effort**: the PO's own value when she set one; otherwise the sum of its approved stories'
  points; otherwise René's size.
- `story.basis` records the ranking run and rank a story was drafted from.
- Two helper modules leave the v1 files:
  - the model-call helpers (`ask_each`, `CallReport`, `defuse`, `render_modules`);
  - the text checks (`invented_numbers`, `numbers_in`, `fr_number`).

  The analysis, prioritization and stories packages all import them from there.

## 3. Phases

The tooling Q pass (TC.29) must be merged first, because W0 moves modules that René's code imports.

| Wave | Phase | Who | Content | Depends on |
|---|---|---|---|---|
| **W0** | Contract + skeletons | lead | One migration for both stages: `score.fingerprint`, `score.facts`, `change_log` op `reprioritize`, and `story.drafted_run_id` / `batch_run_id` / `basis` / `push_error` / `parent_story_id`. The `strategy.yaml` keys. Both package skeletons with docstrings, stub signatures, store protocols and fakes, and `views.py` shapes. The mechanical moves: `domain/scoring.py` and `triage.py` into `prioritization/rules/`, the shared helpers, the checkpointer. A contract test pins what René's story tool relies on. `make test` green, with no behaviour change. ADR draft. | TC.29 merged |
| **W1** | V1 · planning rules | builder | horizon, reserve, cut line, two lanes, staleness, fingerprint, preview diff, weak-signal cap; pure code, tests first | W0 |
| | V2 · judging | builder | evidence selection from needs, judging (`assess_impact` v3, `propose_moscow` v2, `explain_ranks` v3), incremental graph, save on stop, chaining | W0 |
| | S1 · drafting | builder | `basis/`, `drafting/` (needs, problems, name check), `draft_story` v2, `revise_story` v2, the new `draft` eval | W0 |
| | S2 · story graph + delivery | builder | `review/` (`invest_critic` v2), `estimation/` (moved), `delivery/` (Plane payload, parent, retry), `graphs/story.py`, one draft per request, routes, René's import switch, v1 story files deleted | W0 |
| **W2** | V3 · API + René | builder | plan endpoint, `preview`, override service (change log + undo), René's `simulate_ranking` and `propose_priority`. **A golden bench before merge**, because the tooling is sealed. | V1 |
| | S3 · batch | builder | `draft_stories` graph, `POST /stories/batch`, skip reasons, demo-bake check | S2 |
| | UI · Priorisation + Stories | one builder | both screens, the story panel and the proposal card, so the two stay consistent (review §7.5 and §8.6) | W0 shapes; V3 and S3 for the live check |
| **W3** | Evals, cutover, docs | lead + docs agent | `evals/prioritization/` (planted signals, stability, checks, cost), story `draft` / `critic` / `estimate` evals on both providers, v1 prioritize files deleted, ADRs, docs EN + FR, journal; `demo-bake` on the owner's word | all |
| Later | S5 guards, S6 split | — | merge and delete guards when P6 lands; splitting a story into sub-stories | P6 |

**Builders:** four in W1 and three in W2, each in a worktree reset to the lead's snapshot. Live evals run only on the
owner's word.

## 4. Owner decisions (approved as recommended, 2026-12-08)

### Prioritization
1. **Horizon:** 3 sprints (120 points), a 20 % bug reserve, and S1 bugs always in. *Or 2 sprints, or 6 (a quarter).*
2. **Main list order:** the plan order, with the RICE rank as a column. *Or the RICE order with category badges, as
   today.*
3. **Weak-signal cap:** one account or little evidence caps the ceiling at Could, as a rule in `strategy.yaml`.
4. **Confidence:** count accounts instead of messages, and add the grounding. *This changes values the owner approved
   in ADR-031.*
5. **Explanations:** written for requests in the horizon, and on demand for the others (one call each).
6. **Chaining:** a prioritization run after every analysis that changes requests.
7. **Addresses:** keep `/prioritize` and `/triage`.
8. **Theme roll-up:** shown only, not used to rank.

### Stories
9. **Draft input:** needs and quotes only. The full text stays one click away for the PO.
10. **Problem choice:** the model picks one of the numbered problems, and code checks it.
11. **A request already in the backlog:** drafted as a child of its work item.
12. **Batch:** N = 5, features in plan order inside the horizon, skipping bugs, requests with a story and requests
    already in the backlog. The model is the console's per-graph choice.
13. **Approval:** one story at a time; bulk approval later.
14. **Plane:** a `rené` label plus the module, priority from MoSCoW, keys and links; no customer quotes in Plane.
15. **Reset:** rejected stories stay disposable until P6, then become a ledger decision.
16. **Splitting into sub-stories:** later (S6).
17. **Effort:** the sum of approved stories.
18. **René's theme view reads all the problems.** This is a model-visible change, so it goes into V3's golden bench,
    the one bench for all of TV.1's René changes.

## 5. Risks

| Risk | Mitigation |
|---|---|
| New prompts shift the scores and stories | Evals before and after on the same state; deltas in the journal (rule 6) |
| W0 moves touch about 40 importers | One mechanical commit by the lead, gates green, no behaviour change |
| Batch or chained runs tie up the local model | Each is its own run with its own model; refused while another run is open |
| The retry-push semantics in LangGraph | Proven by an offline test before any UI is built on it |
| René's sealed tools | A contract test in W0; one golden bench in V3 for every René change |
| Overrides lost on reset until P6 | Said in the reset dialog; anchored when P6 lands |
| Demo determinism | Re-bake after the first v2 runs; preview never writes |
