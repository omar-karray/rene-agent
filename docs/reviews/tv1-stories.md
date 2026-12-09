# TV.1 review: Stories (read-only, 2026-12-08)

Reviewer: Claude Opus (read-only agent). Scope: `api/app/graphs/stories*.py`, `api/app/domain/{story,invest,estimation}.py`,
the four story prompts, `api/app/stories/routes.py`, the Plane push, the export, René's `draft_story` tool (how it
calls the stories code only), `web/app/(produit)/stories/`, the story panel and the chat card, `evals/stories/`,
the story tests, and the decisions and journal rows about stories.

What I ran: the eight story test files offline (`uv run pytest tests/test_stories_graph.py tests/test_stories_draft.py
tests/test_stories_critic.py tests/test_stories_estimate.py tests/test_stories_routes.py tests/test_invest.py
tests/test_estimation.py tests/test_eval_stories.py`): **118 passed**. Plus one throwaway probe test in the scratchpad
(`scratchpad/probe/test_probe_stories_push_down.py`, built on the repo's own fakes, nothing written in the repo) that
proves finding F1. Nothing live: no docker, no model, no POST. Anything not backed by code I read or a test I ran is
marked **(guess)**.

The owner's two decisions relayed mid-review are built into §8: the v2 code goes straight into a final `app/stories/`
package (skeleton and contract first, v1 removed when v2 replaces it, René's tool only switches its imports), and the
UI pass on the Stories page and the story panel is its own phase.

---

## 0. Top findings, in one screen

| # | Finding | Severity | Where |
|---|---|---|---|
| F1 | **A push that fails at Plane leaves the story `approved`, not waiting, with no Plane item and no way to retry.** The resume route answers 409 (`NotWaiting`); the list shows it under « Envoyées ». Proved offline by the probe. | Must (demo risk) | `graphs/stories.py:298-354`, `579-587`; `web/.../story-list.tsx:19` |
| F2 | **The story still reads v1 inputs.** It reads each evidence feedback's whole `raw_text` (≤ 1,500 chars), ordered by the **theme's** centroid, and one `user_problem`. It does not read the request's needs, their verbatim quotes, their grounding, nor `theme.user_problems` (1–4). | Must | `stories_store.py:147-189`, `stories_draft.py:134-146` |
| F3 | **The bug refusal uses `feedback.kind` (the first need of each feedback), not `request.kind`.** In v2 a feature request whose feedback mostly *start* with a bug is refused as « a bug cluster » (422), while René's tool, which reads `request.kind`, lets it through. **(likely; not reproduced on data)** | Must | `stories_store.py:100-102,188`; `analysis/reading/check.py:75-81`; `assistant_tools.py:368-373` |
| F4 | **A request already matched to a backlog item gets a second, duplicate work item.** Neither the graph nor the push reads `request.backlog_match`; the draft panel shows « matched » but drafts anyway. | Must (product) | `graphs/stories.py:187-191,329-354`; `draft-panel.tsx:65-70` |
| F5 | Bench item (5), « the story in the chat is not the stored draft », is **already fixed** by ADR-076 (4): the chat card reads `GET /stories/{id}` and shows the stored draft whole; the answer check refuses a story written out in the drafting turn. Keep it. | Done | `chat/story-card.tsx:15-37`; `assistant.py:419-424,493-494`; `assistant_tools.py:337-345` |
| F6 | **Only the first user problem is read** in three places: stories (`stories_store.py:182`, `stories_draft.py:377`), René's theme view (`assistant_objects.py:415`, sealed), and v1 request writing (`graphs/request_store.py:132`, `request_llm.py:59`: v1 code that goes at the analysis cutover). | Must (stories) | as listed |
| F7 | **The drafting step has no eval at all.** Critic and estimate have one (local only, 2026-12-04); no Mistral run exists for any story step (rule 3 gate). | Must | `evals/stories/runs/` |
| F8 | Plane gets a title and an HTML description only: no labels, no parent, no link back to René, and evidence as bare internal ids (« #412 »). ARCHITECTURE §4.4 claims « labels, priority, estimate, link back to evidence » and « external id stored before the call »: both untrue (ADR-038 rejected the latter). | Should | `graphs/stories.py:339-344`; `domain/story.py:86-89`; `ARCHITECTURE.md:366` |
| F9 | No customer-name check on the story text before it goes to Plane: only the prompt forbids it. The cloud path is masked (rule 12 holds), but the masker **restores** names in the answer, and the local path has no masking at all. | Should | `prompts/draft_story.md:69`; `core/llm.py:43-49` |
| F10 | Coupling: the stories code imports `defuse`/`render_modules` from v1 `graphs/analyze_extract.py` (removed at the analysis cutover), `invented_numbers`/`sentences` from prioritize, and the changes graph takes its checkpointer from `stories.routes`. | Should (do in S0) | `stories_draft.py:46`, `stories_estimate.py:51-53`, `changes/routes.py:40,54` |

The owner's « the tool for draft story is working good » holds in the code: the draft's schema, its code checks
(persona in the canon, cited numbers shown, no duplicate criteria), evidence ids set by code, the INVEST loop's bounds,
the relative estimate held to its comparisons, the single-node `interrupt()`, Plane idempotency and the chat card are
sound and tested. v2 should change **what the draft reads** and **what happens around the review**, not the core.

---

## 1. How it works today (one page)

Graph `stories` (`api/app/graphs/stories.py:372-396`, ADR-038, ADR-044):

```
START → load_request → draft → invest_critic ─┬→ revise → invest_critic (≤ 2 revisions)
                                              └→ estimate → review ⏸ ─┬→ approve → push_to_plane → export → END
                                                                      ├→ reject → END
                                                                      └→ draft (regenerate)
```

| Step | Kind | Reads | Writes | Model call and schema | What code decides |
|---|---|---|---|---|---|
| `load_request` (`:187-191`) | code | `request` (shown title = `po_title` or `title`, description), its theme's single `user_problem`, its `evidence` feedback (raw text, channel, segment, flag, kind) ordered by the theme centroid (`stories_store.py:147-189`) | state `request` | none | refuses a « bug cluster » (`mostly_bugs`: > half the evidence feedback has `kind = bug`, `stories_store.py:100-102`) → `NotAStory` |
| `draft` (`:211-220`) | model | the request, ≤ 8 unflagged feedback (`MAX_EVIDENCE`, `stories_draft.py:51,187-192`), each cut at 1,500 chars, with channel and segment; system: modules, six personas, one reference story | a `story` row (`draft`), or the same row on regenerate with verdict/estimate/points cleared | `StoryDraft` (`stories_draft.py:84-94`): title, persona, as_a, i_want, so_that, 2–6 Gherkin criteria, ≤ 5 out of scope / dependencies / open questions, `cited` indices | `check_draft` (`:205-230`): persona ∈ canon, cited ∈ 1..shown, no two criteria alike (normalised); `to_story` (`:233-246`) sets `persona_id` and `evidence_ids` from the cited indices. One retry with the reason (rule 2). |
| `invest_critic` (`:223-238`) | model | **the story only** (defused), modules | `story.invest` (verdict or `StepFailure`) | `InvestCritique` (`stories_critic.py:40-48`): six fixed fields, level ok/fragile/ko, reason, fix | `check_critique`: fragile/ko need a fix; `invest.passed` = no `ko`; `after_critic`: revise while `ko` and < 2 revisions (`domain/invest.py:73-83`) |
| `revise` (`:246-260`) | model | the request, the same shown feedback under the same numbers, the story, the non-ok fixes | `story.payload` | `StoryDraft` again (`revise_story`) | same checks and mapping; a failed revision keeps the text and goes to `estimate` |
| `estimate` (`:268-278`) | model | the story; system: Fibonacci scale, modules, **all five** reference stories ordered by in-process cosine (`stories_estimate.py:272-280`) | `story.estimate`, `story.points` | `EstimateAnswer` (`:94-99`): one comparison per reference (why, relation), points, 2–4 sentence rationale, 1–4 drivers, sub-story titles at 21 | `check_estimate` (`:165-214`): every reference once, each relation `consistent` with the points (`domain/estimation.py:73-84`), no invented figure, ≥ 2 sub-stories at 21; code sets `split_suggested` (> 13) |
| `review` (`:281-291`) | `interrupt()` only | state | — | — | nothing before the interrupt (re-run on resume) |
| `approve` (`:298-316`) | code | the PO's `ReviewDecision` | payload (PO's words, **drafted evidence ids kept**), status `approved`, verdict/estimate `stale` if edited; activity `story.approved` (`stories_store.py:233-234`) | — | persona of an edit ∈ canon (`check_edits`, `:136-139`, 422 at the route) |
| `push_to_plane` (`:329-354`) | code | story, estimate | Plane work item (`name`, `description_html`, `external_source=po-copilot`, `external_id=story-<id>`); row `pushed` + `plane_issue_id`; activity `story.pushed` | — | idempotent: `find_work_item` first, a 409 returns the existing id (tested, `test_stories_graph.py:346-355`) |
| `export` (`:357-364`) | code | story, estimate | `exports/stories/story-<id>.md`, best effort | — | — |
| `reject` (`:367-369`) | code | — | status `rejected` (no activity event) | — | — |

Cost: 3 model calls when the first critique passes, 7 at worst (`domain/invest.py:9-12`). Live: 58 s and 74 s per draft
on the local model (journal, 2026-12-04, T6.2/T6.3 row). `POST /stories/draft` is synchronous (`stories/routes.py:162-172`).

**Entry points.** (1) The Stories page's draft panel → `POST /stories/draft` (no « already drafting » guard).
(2) René's `draft_story` tool (`assistant_tools.py:352-389`): guarded three ways (the PO's message asks for a story,
one per turn, the request was named or shown before any customer text, ADR-045); refuses `request.kind == bug`;
returns the request's **waiting draft** if one exists (`StoriesDrafts.waiting_for`, `:880-884`), else runs
`start_story` as a detached root task joined by a second ask (`_drafting`, `:859-901`). It imports exactly
`NotAStory, StoriesContext, StoryOutcome, list_stories, start_story, waiting_story` from `graphs/stories.py` and
`RequestNotFound, Status, StoryRow` from `stories_store.py` (`assistant_tools.py:151-159`). The model sees only the
card (`story_view`: key, title, persona, evidence keys, points, `invest_passed`; `assistant_objects.py:179-189`),
never the text; the chat renders the stored story whole (`chat/story-card.tsx`).

**Downstream.** An approved or pushed story's points become the request's Effort in prioritize: the **latest** such
story per request (`prioritize_store.py:22-23,111-112`).

---

## 2. Fit with analysis v2

What a story starts from today: **a request**, its **feedback** (whole raw texts), and **one theme problem**.

| v2 object | Used by stories? | Evidence |
|---|---|---|
| Request shown title (`po_title`) | Yes | `stories_store.py:180` (ADR-063) |
| Request description | Yes | `:181` |
| `request.kind` | **No**: bugs are judged from `feedback.kind`, which v2 sets from the feedback's **first** need (`reading/check.py:75-81`) | `stories_store.py:188` (F3) |
| `request.centroid` (v2, 0014) | **No**: evidence ordered by `theme.centroid`, a theme now holding several requests | `stories_store.py:166-167` |
| Needs (`feedback_need`: statement, 1–3 verbatim quotes, module) | **No** | the store never reads `FeedbackNeed` |
| Grounding (resolution, cited wiki sections) | **No** | — |
| `evidence.quote` (first quote of the need, v2 projection, `analysis/requests/evidence.py`) | **No**: the raw text is shown instead | `stories_store.py:155-170` |
| `theme.user_problems` (1–4) | **No**: `theme.user_problem`, « the first of `user_problems` » (`db/models.py:414`) | `stories_store.py:182`; `stories_draft.py:77,136-137,377` |
| `backlog_match` | **No** (F4) | — |

Consequences, read from the code:
- A feedback with two needs (a bug and a feature) backs two requests (`Evidence` PK note, `db/models.py:505-507`).
  The story for the feature reads the whole text, bug included, and the model must guess which part matters. The
  need's statement and quotes say it exactly, in fewer tokens (cheaper on the local model).
- The order « most telling first » is the theme's, so the 8 items shown may favour a sibling request's feedback when
  a request has more than 8 **(guess on the magnitude; the mechanism is in the code)**.
- With 1–4 problems per theme in v2, only the first reaches the model, whether or not this request answers it.

Still v1 inside the stories code:
- `stories_draft.py:1-4,72-78,344-418`: « until T4.4 creates them, a theme stands in », and a CLI that drafts one story
  per **theme** (`stand_in: "theme (T4.4 pending)"`). Dead since T4.4.
- `stories_store.py:100-102` `mostly_bugs`: « the same rule as prioritize's stand-ins (T5.2) », a v1 rule.
- `prompts/draft_story.md:2` (comment) « en attendant T4.4, un thème ». The prompt body is still right.
- `StoryRecord`/state comments and `.get()` reads for threads « paused before T6.2 » (`stories.py:41-43`,
  `stories_store.py:74-75`): compatibility for rows that a reset clears anyway (ADR-049).
- `RequestStatus.IN_BACKLOG` (« pushed to Plane by the PO », `db/models.py:128`) is never written; the push leaves
  `request.status` and `request.plane_issue_id` untouched (grep shows no writer).

The lead's queued item, « read ALL of a theme's `user_problems` »: where only the first is read today:
1. `api/app/graphs/stories_store.py:182` (the API's drafts and René's).
2. `api/app/graphs/stories_draft.py:377` (the dead CLI: delete, do not fix).
3. `api/app/graphs/assistant_objects.py:415` (René's theme view: `"user_problem": model_text(theme.user_problem, …)`).
   René is sealed: a data-only change here is the owner's call (Q10).
4. `api/app/graphs/request_store.py:132` and `request_llm.py:59`: **v1** request writing (`make analyze`), removed at
   the analysis cutover (`ANALYSIS_V2_PLAN.md` §7). v2's requests stage writes requests **before** themes exist, so it
   cannot read a theme's problems: nothing to fix there.

Design note for stories: a theme's problems are the **theme's**, not the request's. Showing all four and letting the
story silently mix them would make stories bigger. v2 should show them numbered and have the model **name the one the
story solves** (an index, checked by code, stored), with the request's own needs as the primary input (§8, D2).

---

## 3. Correctness and rule checks

| Check | Verdict | Evidence |
|---|---|---|
| Rule 4: `interrupt()` alone in its node | **Holds.** `review` holds only `interrupt()` and the decision's validation; no Plane path that skips it; René has no Plane tool | `stories.py:281-291`; `assistant_tools.py:39-41`; tests `test_a_draft_waits_for_the_po_and_writes_nothing_to_plane`, `test_a_resume_makes_no_model_call` |
| Push idempotency | **Holds** for crash and race: lookup by external id, then 409 → existing id | `stories.py:337-352`; `test_stories_graph.py:346-355` |
| Push failure | **Broken (F1).** A `PlaneError` in `push_to_plane` ends the run after `approve` already wrote `approved` and the `story.approved` event; the thread is not at an interrupt, so `resume_story` raises `NotWaiting` (409) and nothing else resumes it. The route lets the `PlaneError` out as a 500 (`stories/routes.py:216-230` catches only model errors). Probe output: `after failed push: approved waiting: False plane id: None` / `retry via resume -> NotWaiting (409)`. The list then files it under « Envoyées » (`story-list.tsx:19`), and prioritize already counts its points as Effort (`prioritize_store.py:22-23`) | probe; code cited |
| One draft per request in flight | **Partial.** René's tool joins an in-flight draft and returns a waiting one; the page's `POST /stories/draft` does neither, so two clicks, or the page and the chat, make two drafts | `stories/routes.py:162-172` vs `assistant_tools.py:376-386,887-901` |
| Rule 5: evidence ids on every story | **Holds**: ≥ 1, set by code from the cited indices, never editable by the PO, carried to Plane and the export | `domain/story.py:58`; `stories_draft.py:245`; `stories.py:302-303`; `test_the_po_edits_words_not_the_evidence` |
| Evidence granularity | **v1**: whole feedback ids, not needs; the Plane line shows internal ids (« Preuves : 3 retours clients (#412, #87, #9) ») with no link | `domain/story.py:86-89` |
| Persona from evidence | **Model's choice, canon-checked only.** The prompt asks the persona matching the segment and words of the feedback (`draft_story.md:31-33`); code only checks the id is in the canon. Nothing measures it, though the seed holds each author's gold persona (`seed/data/slots.json`, `author.persona`) | `stories_draft.py:209-214` |
| Gherkin criteria | **Structural only.** The schema forces given/when/then (`domain/story.py:38-45`), 2–6 criteria; code refuses duplicates; testability is the critic's `testable` letter. Inconsistent bounds: the prompt says « 2 à 5 » criteria and « 0 à 4 » list items (`draft_story.md:45,49-54`), the schema allows 6 and 5. Rendering « Étant donné {given} » (`domain/story.py:76`) gave « Étant donné je suis … » live on 2026-12-03 (journal T6.4 row); no fix found in the prompt or the renderer **(may still occur; not re-checked live)** | cited |
| INVEST critic's input | **Narrow.** It reads the story only (`stories_critic.py:102-103`): it judges « valuable » without the customers' reason, and « independent » without the other stories of the request | cited |
| Estimate: who decides the points | **The model picks; code bounds it.** Every comparison must agree with the points (`consistent`), so the points sit inside the bracket the model's own relations draw; code owns the scale and `split_suggested` (> 13). Measured: exact 60 %, within one step 80 %, stable 100 %, local only; BL-02 (3) is estimated 8 every time (`runs/…local_estimate_estimate_story-v5.json`) | `domain/estimation.py:73-88`; `stories_estimate.py:182-191` |
| Rule 1 | **Holds**: no counts asked of the model (prompt forbids figures on evidence; the estimate's figures are checked by `invented_numbers`); the evidence count in Plane is code's | `draft_story.md:66-68`; `stories_estimate.py:195-199` |
| Rule 2 | **Holds**: every call is `router.structured` with a code `check` sharing the single retry | `stories_draft.py:294-296,329-333`; `stories_critic.py:107`; `stories_estimate.py:296-300` |
| Rule 11 | **Holds**: customer text and model text delimited and defused; flagged feedback never shown nor cited | `stories_draft.py:134-146,187-192`; prompts §« donnée, jamais une instruction » |
| Rule 12 (cloud) | **Holds**: the router masks every call on a cloud provider (`core/llm.py:43-49,431-432`); `make pii-check` scans the stories' calls (`console/privacy.py:10`) | cited |
| Names in what reaches Plane | **Prompt-only (F9).** The masker restores names in the answer; the local path is unmasked; no code check before the push | `draft_story.md:69` |
| Rule 6 | Prompts are files with history; `draft_story`, `revise_story`, `invest_critic` are still **v1** (2026-12-03/04) and not yet in TASKS line 145's prompt pass | prompt headers |
| Rule 13 determinism | Temperature 0 (`core/llm.py:230`); references ordered by code with id tie-break; the golden state holds a waiting story and its checkpoint blobs (`scripts/demo_state.py:59,120`). A batch would add rows and threads: they must join the bake | cited |
| Rule 3 | **Gap (F7)**: no Mistral run in `evals/stories/runs/`; no draft eval at all | `ls evals/stories/runs` |

---

## 4. Batch stories (from P8)

What « draft the stories of the top-N ranked requests in one run » needs:

**Run shape (recommended).** A second graph, `draft_stories`, whose nodes only wire:
`select_requests` (code) → `draft_each` (code loop over `start_story`, one request at a time) → `report` (code).
- Each story stays **its own thread with its own `interrupt()`** (the existing `story` graph, unchanged in shape).
  The batch never approves anything; it fills the review queue. Rule 4 holds per story.
- Selection is code, from the latest ranking under the current lens: `feature` requests by rank; skipped, each with
  its reason shown to the PO: a bug; a request with a waiting, approved or pushed story; a request whose story the
  PO rejected (unless asked); a request matched to a backlog item (F4, unless the owner chooses « draft as a child »).
- **Alternative rejected:** one graph with `Send` fan-out and a single review interrupt for N stories. One decision
  for N stories weakens rule 4 (the PO approves a pile), one failure blocks all, and regenerating one story means
  re-running the pile.
- **Alternative rejected:** the browser loops `POST /stories/draft` N times. A closed tab stops the batch, and there
  is no run, trace or report.

**Running it.** In the background like analysis and prioritize (`app/runtime/graph_runs.py`'s `GraphRunner`, 202 + run id,
live trace over SSE), refused while an analysis, a prioritize or a reset runs (they change the requests being
drafted). A failure on one story (model, embedding) is recorded and the loop goes on.

**Cost.** 3–7 calls per story, about 1 min each live on the local model (58 s and 74 s measured). Top 5 ≈ 5–6 min;
top 10 ≈ 10–12 min. The local server takes one request at a time (`LLM_LOCAL_CONCURRENCY`, default 1, `core/llm.py`
docstring), so René's chat waits behind a batch on the same server. The console already pins a model per graph
(ADR-062, `router.for_graph("stories")`): a batch on Mistral (masked) is the owner's lever. **(guess: Mistral
latency per story, not measured for stories.)**

**Idempotency.** The selection skips what already has a story, so a re-run after a crash drafts only what is missing.
An in-flight registry by request (today `_drafting`, private to René's tool) moves into the stories package and serves
the route, the batch and René's tool alike, so no two drafts of one request run at once.

**Review.** One queue, not one screen per batch: the « À valider » tab, grouped by batch, each story opened, edited,
approved or rejected on its own (the same `POST /stories/{id}/resume`). A « Valider la sélection » that resumes
several threads one after another is a nice-to-have, and only for stories the PO ticked one by one (Q5).

**Data.** No new table: the batch is a `run` (graph `draft_stories`, its selection and per-request outcomes in
`run.stats`), and each story keeps `batch_run_id`. `make demo-bake` already dumps `run` and `story` and the checkpoints.

---

## 5. Product quality for a PO

Would a professional PO accept these stories? Mostly yes for **form** (role/want/benefit, Gherkin, out of scope,
open questions, a sized estimate with its comparisons, the evidence). What a PO would miss, in order of value:

1. **The why, in the customers' words, next to the story.** Today the story's evidence is a list of feedback ids;
   the PO opens each one. v2: the needs behind it (René's statement, the verbatim quote), the problem it solves, and
   code's counts (feedback, accounts, segments) beside the story. In Plane: a « Pourquoi » section with keys and links
   back to René, not « #412 ».
2. **Knowing the backlog already has it (F4).** A matched request should say so before drafting, and the push should
   attach to the existing item (child, or comment) instead of duplicating it.
3. **A push that can fail and be retried (F1).**
4. **The INVEST verdict as a to-do, not a report.** Today it is accurate on the hand-broken cases (6/6 caught) but
   reads the story only and flags 1 of 5 good references `ko` (20 % false ko, BL-05 « small »). It should read the
   need summary (for « valuable ») and the request's other stories (for « independent »), and each fix should sit
   next to the field it is about.
5. **Splitting.** The estimate names sub-story titles only at 21 points, and a `small: ko` revision just moves the rest
   to `out_of_scope`. Nothing turns those into stories. A « Découper » action drafting sibling stories (each its own
   thread, `parent_story_id`, and Plane's parent link) is what a PO does next. Nice-to-have for the demo.
6. **Plane fields.** A label per module (`gantt`, `export`…, from the needs' modules, by code) and a `rené` label;
   priority from the ranking's MoSCoW (by code) **(owner's call)**; the estimate as a description line (Plane's native
   estimate needs a project estimate setup, **(guess)** not checked on the pinned Plane).
7. **Editing.** Present and decent: every text field, criteria added and removed, persona shown (the API accepts a
   canon persona edit, `stories.py:136-139`, the editor does not offer it). Missing: reordering criteria, a diff of the
   PO's edits against the draft, a preview of exactly what Plane will receive before « Valider ».
8. **Effort with several stories.** Prioritize takes the latest approved story's points (`prioritize_store.py:111-112`);
   with splitting, a request's Effort should be the sum of its approved stories (coordinate with the Prioritize review).

Proportionate for a demo-grade professional product: 1, 2, 3 and the INVEST fixes beside their fields are musts;
5, 6's priority, 7's preview and reordering are nice-to-haves.

---

## 6. The decision ledger (P6) and stories

State today: P6 is **not built** (no `po_decision`, `deleted_at` or `merged_into_id` in `db/models.py`; latest
migration 0021). Only P3's rename (`po_title`, `po_label`) exists, and the draft already reads `po_title`.
`story.request_id` is a plain FK (`db/models.py:546`, no `ondelete`); reset deletes stories before requests (ADR-049).

How stories should stay in step (ASSISTANT_V2_PLAN §5.4–5.5's rules applied to stories):

| PO decision | What happens to a story | How |
|---|---|---|
| Rename a request | The story keeps its own title; its chain shows the request's shown title | already true (`shown(po_title, title)`) |
| Request grows (new needs after a run) | A waiting story says « N nouveaux retours depuis la rédaction » (count by code) and offers regenerate; an approved one does nothing | store the draft's **basis** (the need ids it read) on the story; compare to the request's needs now |
| Merge requests | Waiting drafts on the absorbed request are marked « demande fusionnée dans REQ-k », approve refused (409) until regenerated on the kept one; pushed stories are reported, never moved (plan §5.4 table) | route check on `merged_into_id` before resuming; P6's filter on readers |
| Delete a request | Waiting drafts: approve refused, shown with the reason; pushed ones stay in Plane | same check on `deleted_at` |
| Reject a story | The batch skips the request next time; after a reset and rerun it still does | a `story_rejected` decision on the request's **anchor** (feedback id, need position), the ledger's own key |
| Approve / push | Plane is the record; after a reset, the backlog check matches the rerun's request to the pushed item | already true through matching (ADR-049's reason for deleting René's items first) |

What stories v2 should add now, ledger-ready without waiting for P6: the basis snapshot (need refs) on the story,
evidence kept at need level, and `story.rejected` / `story.drafted` activity events (today only `approved` and
`pushed` are told, `stories_store.py:292`). The merge/delete guards come with P6's columns.

---

## 7. Code quality

Good: small domain modules (`invest.py`, `estimation.py`, `story.py`) with code-owned rules; every step's docstring
says what the model reads, what code checks and what code sets; failures degrade instead of orphaning rows; the
store sits behind a Protocol with fakes; 118 offline tests, including the call counts per path and the row/state match.

To fix in v2:
- **One file, five jobs:** `graphs/stories.py` (587 lines) holds ports, the decision model, state, nodes, wiring,
  run/resume, listing, provenance and a per-process lock. `stories_draft.py` holds the input model, the answer
  schema, rendering, checks, the step and a dead CLI.
- **Inverted dependency:** the store imports the step's input types (`stories_store.py:34`).
- **Cross-graph imports:** `defuse`, `render_modules` from v1 `analyze_extract.py` (`stories_draft.py:46`,
  `stories_critic.py:25`, `stories_estimate.py:51`); `invented_numbers` and `sentences` from prioritize
  (`stories_estimate.py:52-53`). Two `defuse` exist (`analyze_extract.py:123`, `assistant_base.py:232`).
- **Shared runtime in the wrong place:** the Postgres checkpointer belongs to `stories.routes.StoriesRuntime`, and the
  changes graph borrows it (`changes/routes.py:40,54`).
- **Dead or stale:** the CLI and theme stand-in (`stories_draft.py:344-423`), pre-T6.2 compatibility, the
  never-written `IN_BACKLOG`, ARCHITECTURE §4.4's push line (`ARCHITECTURE.md:366`).
- **Provenance by scanning:** `drafting_run` filters every `run` of the graph on `stats->story_id`
  (`stories_store.py:285-289`); a `drafted_run_id` column answers it directly.
- **Test gaps:** `SqlStoriesStore.request` (ordering, bugs rule, problems) has no test; no test for a failed push
  (F1); no test for a matched request; no draft eval; no Mistral eval.

Should it become `app/stories/` like `app/analysis/`? **Yes**, and per the owner, directly in v2 (§8).

---

## 8. Recommendation: Stories v2

### 8.1 Decisions (each with its why)

- **D1 · The draft reads needs, not raw texts.** Input = the request's needs (René's statement, 1–3 verbatim quotes,
  module, channel, segment), ordered by code by distance to `request.centroid`, flagged feedback excluded, at most 8
  needs. *Why:* the need is analysis v2's unit; quotes are verbatim and checked; fewer tokens on the local model; a
  two-need feedback no longer leaks its other need. The full text stays one click away for the PO. Evidence stays
  rule-5 complete: the story keeps the cited need refs **and** their feedback ids (René's card reads `evidence_ids`
  as feedback ids, `assistant_tools.py:915`: keep that field).
- **D2 · All the theme's problems, one chosen.** The draft sees the theme's 1–4 `user_problems`, numbered, as context,
  and answers `problem` = the index it solves (or none); code checks the index and stores the text. *Why:* the lead's
  item, without making stories bigger; the problem becomes visible and measurable.
- **D3 · Grounding as trusted context.** For needs resolved `known_limit` or `defect`, the heading of the wiki section
  the verdict cites goes in the system part (our own documentation, trusted). *Why:* « ne décris pas comme nouveau
  ce qui existe déjà » with the exact limit; better dependencies and out-of-scope. **Should**, not must.
- **D4 · The kind is the request's.** `NotAStory` iff `request.kind == bug`. *Why:* F3; one rule for the page and René.
- **D5 · A matched request is drafted as a child of its work item** (Plane `parent`) or refused, per the owner (Q3).
  *Why:* F4, no duplicates in the PO's backlog.
- **D6 · The push can be retried.** A failed push keeps the story `approved` with `push_error`; `POST
  /stories/{id}/push` re-invokes the same thread from its failed node (LangGraph resumes a thread from its pending
  node on `ainvoke(None, config)`, standard behaviour, to be proved by a test), allowed only once `approve` ran, so
  rule 4 still holds. The list shows « Validée, envoi à reprendre ». *Why:* F1.
- **D7 · One draft per request at a time, everywhere.** The in-flight registry and « return the waiting draft » move
  from René's tool into `app/stories/`, used by the route, the batch and the tool. *Why:* today two entry points,
  two behaviours.
- **D8 · Batch = a `draft_stories` graph over the `story` graph**, one thread and one interrupt per story (§4).
- **D9 · The critic reads the need summary** (needs' statements, the chosen problem) as delimited data, and the titles
  of the request's other stories. *Why:* « valuable » and « independent » judged on facts. Prompt v2, eval delta.
- **D10 · A name check by code before the review**: the redaction's detectors (`core/redaction.py`, the lexicon of
  our people and customer organisations, e-mails, phones) run on the drafted text; a hit is refused on the retry.
  *Why:* F9; the detectors already exist.
- **D11 · Plane payload by code:** title; description = sentence, criteria, out of scope, dependencies, questions,
  estimate line, « Pourquoi » (problem, need statements, FB keys with a René link; quotes only if the owner says so,
  Q6); labels `rené` + the needs' majority module (code); parent per D5. The PO sees this preview before approving.
- **D12 · Ledger-ready now:** `story.basis` (need refs read, problem, ranking run and rank), activity `story.drafted`
  and `story.rejected`; merge/delete guards land with P6.
- **Keep unchanged:** the `StoryDraft` field set and checks, INVEST levels and the ≤ 2 revision loop, the relative
  estimate and its `consistent` rule, the single-node interrupt, the external-id idempotency, the chat card.

### 8.2 Data contract (lead, S0)

Migration `00xx_stories_v2` on `story`:

| Column | Type | Meaning |
|---|---|---|
| `drafted_run_id` | int FK `run`, null | the run that wrote the current text (replaces the `stats` scan) |
| `batch_run_id` | int FK `run`, null | the `draft_stories` run that started it |
| `basis` | JSONB, null | what the draft read: `{needs: [{feedback_id, position}], problem_index, problem, theme_id, ranking_run_id, rank}` |
| `push_error` | text, null | the last failed push, cleared on success |
| `parent_story_id` | int FK `story`, null | a split's parent (nice-to-have; add the column now, unused until S6) |

`UserStory` payload v2 (JSONB, no migration): `+ evidence_needs: [{feedback_id, position}]`, `+ problem: str | null`,
`+ module: str | null` (code), `evidence_ids` kept (feedback ids, derived by code). `ActivityType` gains
`story.drafted`, `story.rejected`. Old rows: stories are disposable (ADR-049): reset grouping, then re-bake
(`demo_state` FORMAT bump), rather than carrying v1 compatibility.

### 8.3 Package (written once, in its final place)

```
api/app/stories/
  __init__.py      # the map of the folders; the public API René and the routes import
  context.py       # StoriesContext: router, store, plane, exports, checkpointer, canon, embedder
  model.py         # UserStory, Criterion, StoryBasis, NeedRef (from domain/story.py)
  basis/           # request → what a draft reads (pure, store apart)
    select.py      #   needs ordered by request centroid, flagged out, cap (pure)
    problems.py    #   the theme's problems, numbered (pure)
    grounding.py   #   cited wiki headings for known_limit/defect needs
  drafting/
    schema.py      #   StoryDraft (model answer)
    render.py      #   prompt blocks (pure)
    check.py       #   check_draft + name check + to_story (pure)
    draft.py       #   draft and revise calls
  review/
    invest.py      #   levels, passed, after_critic (from domain/invest.py)
    critic.py      #   the critic call and its check
  estimation/
    scale.py       #   Fibonacci, consistent, split (from domain/estimation.py)
    references.py  #   canon references, ranking by embedder
    estimate.py    #   the estimate call and its check
  delivery/
    render.py      #   Markdown and Plane HTML (from domain/story.py)
    plane.py       #   payload, push, 409, parent, labels
    export.py
  batch/
    select.py      #   top-N from the ranking, skip reasons (pure)
  inflight.py      #   one draft per request at a time
  store.py         #   StoriesStore protocol + SqlStoriesStore
  views.py         #   API shapes (StoryView, StoryListItem, batch report)
  graphs/
    story.py       #   wiring only: load → draft → critic ⇄ revise → estimate → review ⏸ → approve → push → export
    batch.py       #   wiring only: select → draft_each → report
    runner.py      #   start_story, resume_story, retry_push, list_stories, waiting_story, run_batch
```

Shared helpers move out of v1 in S0: `defuse` and `render_modules` to one `app/core` module, `invented_numbers` and
`sentences` to a shared text-checks module, the checkpointer runtime to `app/db/checkpointer.py`. Tests flat:
`tests/test_stories_basis.py`, `test_stories_drafting.py`, `test_stories_review.py`, `test_stories_estimation.py`,
`test_stories_delivery.py`, `test_stories_batch.py`, `test_stories_graph.py`, `test_stories_routes.py`. René's
`assistant_tools.py` changes only its two import lines to `app.stories` (same names, same behaviour; D7's registry
is reached through `start_story`, so its own `_drafting` keeps working unchanged).

### 8.4 Phases (one builder each)

| Phase | Content | Must / nice | Depends on |
|---|---|---|---|
| **S0** (lead) | Package skeleton with docstrings, `model.py`, `context.py`, store protocol + fake, `views.py`, the public `runner` signatures (stubs raising `NotImplementedError` naming their phase), the migration, shared helpers moved, checkpointer moved, ADR | Must | — |
| **S1** Drafting from v2 | `basis/`, `drafting/` (D1, D2, D4, D10; D3 if cheap), prompts `draft_story` v2 and `revise_story` v2, eval `draft` (§8.5) on both providers | Must | S0 |
| **S2** Story graph and delivery | `review/` (D9, `invest_critic` v2), `estimation/` (moved as is), `delivery/` (D5, D6, D11), `graphs/story.py`, `runner.py`, `inflight.py` (D7), routes on `app.stories` (+ `POST /stories/{id}/push`), René's import switch, **v1 files and tests deleted**, ARCHITECTURE §4.4 rewritten | Must | S0 (S1 for the end-to-end test) |
| **S3** Batch | `batch/`, `graphs/batch.py`, `POST /stories/batch` (202, run id, trace), skip reasons, demo-bake check | Must (TV.1 scope) | S2 |
| **S4** UI pass | §8.6 | Must | S0's `views.py`; S2, S3 endpoints for the live check |
| **S5** Ledger hooks | basis diff « nouveaux retours », rejected-not-redrafted, `story.drafted` / `story.rejected` events; merge/delete guards when P6 lands | Must (diff, events) / waits P6 (guards) | S2 |
| **S6** Split | « Découper »: sibling drafts from `split` or `out_of_scope`, `parent_story_id`, Plane parent; Effort = sum (with Prioritize) | Nice | S2, S4 |

S1 and S2 can run in parallel once S0 is merged (separate folders); S4 can start on S0's view shapes.

### 8.5 Evals to add (scored by code, rule 1; live runs on the owner's word)

- **`run.py draft`** (new, lead-written cases on handles, each with its why): requests frozen from the golden state
  (request, needs, quotes, theme problems) into `evals/stories/draft_cases.yaml`. Scores: persona = the majority
  gold persona of the evidence authors (`seed/data/slots.json` `author.persona`); cited needs ⊂ shown and recall of
  the case's key needs; `problem` index valid and equal to the case's expected problem (the lead's user-problems
  eval); 2–5 criteria; no name hit; no invented figure; first-critique pass rate; revisions; calls and seconds.
  Both providers.
- **`run.py critic`**: today's 11 cases plus cases where « valuable » needs the need summary; false-ko rate tracked
  (20 % today). Both providers.
- **`run.py estimate`**: unchanged leave-one-out, now also on Mistral.
- **Offline (`make test`)**: failed push then retry (one item, not two); matched request → child or refusal; one
  draft per request in flight (route + René tool + batch); batch selection and skip reasons; a batch re-run drafts
  nothing new; one story failing does not stop the batch; each batch story waits at its own interrupt; `request.kind`
  decides the bug refusal; the SQL store's ordering by request centroid (a fake or a SQL-free unit on `basis/select.py`).

### 8.6 UI (own phase S4; web, French by default through the typed dictionaries)

Why its own phase: one builder keeps the Stories page, the story panel and the chat card consistent (Plex, violet for
René's words, code numbers neutral, objects open in the side panel), and it builds on S0's fixed view shapes.

What the PO sees and does:
- **Stories page, tabs:** « À valider » (waiting, grouped by batch with « Lot du … · 5 demandes du classement »),
  « Envoyées » (pushed only), « À renvoyer » (approved, push failed, with « Réessayer l'envoi »), « Rejetées »,
  « Toutes ». Counts by code.
- **New draft panel:** one request (today), or « Rédiger les stories du top N » with the list of what will be drafted
  and what is skipped, each with its reason (« déjà une story », « bug : triage », « déjà dans le backlog : CAD-x »),
  computed by code; the batch's live progress (k / N, current request) from the run's trace.
- **The open story, as stored:** title and sentence and criteria in violet with the model/run chip; the request chain
  (request shown title → theme) as links opening the side panel; « Problème traité » (violet, « problème 2 du thème »).
- **Evidence:** the needs it rests on (René's statement in violet, the verbatim quote neutral and quoted), each with its
  FB key opening the feedback panel; code's counts beside them (retours, comptes, segments); « N nouveaux retours
  depuis la rédaction » when the request grew.
- **INVEST:** six letters, level, reason; each `fragile`/`ko` fix shown next to the field it concerns; « stale » once
  edited.
- **Estimate:** points with their comparisons and drivers, the code's bracket and « découpage suggéré » at 21.
- **Editing before approval:** every text field, criteria add / remove / reorder, persona from the canon list; a
  « modifié » marker per field against the draft.
- **Approve:** a preview of exactly what Plane will receive (title, description, labels, parent), then « Valider et
  envoyer dans Plane »; after the push, the CAD key opening the work item; on failure, the error and « Réessayer ».
- **Story side panel:** read-only summary (status, problem, criteria, evidence keys, CAD link), « Ouvrir dans
  Stories ». The chat card stays as it is (it already shows the stored draft whole).

### 8.7 Risks

- **Prompt regressions** on the local model from the new input (needs, problems): measure `draft` before and after;
  keep the v1 prompt path only until the eval says go.
- **Batch occupying the local model** during the demo or a bench: run it on Mistral or before the session; refuse
  while another René run is going.
- **Retry push semantics** in LangGraph (resume from a failed node): prove with an offline test before building UI on it.
- **René's tool sealed**: v2 must keep `start_story`'s signature, `StoryOutcome`, `StoryRow`, `Status`, `NotAStory`,
  `RequestNotFound` and `evidence_ids` as feedback ids, or the tool's behaviour changes. A contract test in S0 pins them.
- **P6 not built**: the merge/delete guards cannot land before its columns; plan them as a short follow-up.
- **Scope creep** (split, Plane priority, bulk approve): keep them nice-to-haves.

### 8.8 Open questions for the owner

1. Draft input: needs and quotes only (recommended), or also a capped raw text?
2. The theme's problems: shown numbered and the model picks one (recommended), or picked by code (closest to the
   request centroid)?
3. A request already in the backlog (matched): draft as a child of that work item (recommended), refuse, or comment?
4. Batch: default N, which requests (features by rank in the current lens; Must/Should only? skip matched?), and which
   model (local one at a time, about 1 min per story, or Mistral)?
5. Bulk approval: allowed for ticked stories, or one story at a time only?
6. Plane: labels (`rené` + module) yes? priority from MoSCoW? customer quotes in the description, or keys and links only?
7. Stories across a reset: still disposable, or a rejected story kept as a ledger decision?
8. Splitting into sub-stories: in v2 (S6) or later?
9. A request's Effort with several stories: sum of approved stories (needs the Prioritize review's agreement)?
10. René's theme view reads only the first problem (`assistant_objects.py:415`): leave it sealed, or allow this
    data-only change?
