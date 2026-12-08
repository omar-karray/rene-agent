# P6 and P7 grounded in the code (review)

Read-only review, 2026-12-08, on `main` at `886b45c`. Sources: `docs/ASSISTANT_V2_PLAN.md` §5.4–5.8, §6, §8;
ADR-063 (`docs/DECISIONS.md:69`), ADR-086/087/088; `docs/TV1_PLAN.md`; `docs/reviews/tv1-*.md`; the code below.
ADR-065 is cited by the plan but **does not exist yet**. Only one command was run: `uv run pytest
tests/test_changes_service.py -q`, which passed 22 tests.

**In one paragraph.** P3 built the hard part: proposal, interrupt, apply, change log, inverse, undo, idempotency and
stale targets. The code also already holds what §5.5 treats as the ledger's job. **Incremental runs never move what
the PO placed.** A placed need is never re-grouped, a themed request is never re-themed, and a run never writes the
PO's title. **Only a reset loses the PO's work.** So P6 is much smaller than §5.5 suggests. It needs four operations
on P3's pattern, plus a reset that keeps what the PO shaped. P7 is one guided graph over stage functions that already
take explicit lists. Neither phase needs a skill framework.

## 1. Already built (with proof)

| # | What | Proof |
|---|---|---|
| B1 | Proposal → `interrupt()` → apply, alone in its node; resumed by `POST /proposals/{id}/decision` | `api/app/graphs/changes.py:66-69` (interrupt only), `:122-139` (resume, per-proposal lock); `api/app/changes_routes.py:97` |
| B2 | Apply in one transaction: `FOR UPDATE`, `stale` when the target changed, a decided proposal returns its outcome | `api/app/changes/service.py:255-295` |
| B3 | Change log with actor, via, thread, before / after / **inverse**; undo by code, once, newest first; an activity event in the same transaction | `service.py:202-206`, `:330-361`; `api/app/db/models.py:667-692` (`proposal_id` unique, `undoes_id` unique) |
| B4 | Rename from the screen (`rename_now`, actor `po`, via `screen`) and history with « Annuler » | `service.py:308-328`; `changes_routes.py:77-122`; `web/app/(produit)/_components/changes.tsx` |
| B5 | One shown title, `coalesce(po_title, title)`, and an AST guard: no run writes `po_title` / `po_label` | `api/app/changes/shown.py:16-21`; `api/tests/test_changes_guard.py:1-12`; `models.py:424`, `:464` |
| B6 | The vocabulary already lists every operation: `rename, merge, move, delete, place, reanalyse, reprioritize` (the last one came with TV.1's migration 0022) | `api/app/domain/vocabulary.py:23`; `migrations/versions/20261208_0022_tv1_contract.py` |
| B7 | René's single write tool `propose_rename`, behind `ASSISTANT_WRITES` (off), with three guards (intent, target, title); the chat card offers Appliquer / Modifier / Ignorer; a typed « oui » / « non » is read by code | `api/app/assistant/tools/writes/rename.py:104-122`; `tools/sets/toolset.py:83-95`; `core/settings.py:67-69`; `domain/changes.py:231`; `web/app/(produit)/_components/chat/proposal-card.tsx:28` |
| B8 | **The incremental pipeline already respects the PO.** Only needs with `request_id IS NULL` are open. A join writes `request_id` only where it is NULL. A request is themed only where `theme_id IS NULL`. Joining keeps the saved request's title and the theme's label | `api/app/analysis/requests/store.py:140`, `:240`; `api/app/analysis/themes/store.py:185`; `analysis/graphs/plan_requests.py:11-12`; ADR-069 (« joining never rewrites a label ») |
| B9 | §5.8 at the level of the pure functions. Reading and grounding take ids. The requests and themes functions take explicit lists | `analysis/reading/select.py:48-60` (`Selection.ids`, `again`); `graphs/read_feedback.py:87-98`; `graphs/ground_needs.py:79-83`; `requests/group.py:67` (`attach`), `:91` (`new_groups`); `themes/group.py:68`, `:93` |
| B10 | René is ready for redirects. The `merged_into` port exists and `get_items` already reads it, but the live adapter returns `{}` | `assistant/tools/ports.py:177-179`; `tools/live.py:266-267`; `tools/readers/items.py:443` |
| B11 | René's focus has a `skill` slot, reserved and always None | `assistant/memory/focus.py:76` |
| B12 | Two reset scopes, `grouping` and `reading`. The change log survives a reset; `po_title` / `po_label` die with their rows | `domain/reset.py:31-48`; `console_reset.py:89-97`, `:203-231`; `web/app/console/runs/reset-dialog.tsx:25-30` |
| B13 | Eleven « Write invariants » scenarios, validated offline. They have no runner | `evals/assistant/writes.yaml:3-7`; `api/tests/test_eval_writes.py` |
| B14 | The golden bench can hold write questions: `tools` expectations, and `writes: true` as an opt-in | `evals/assistant/golden/README.md:8-27` |
| B15 | P4's activity feed is live; a change records `change.applied` / `change.undone` | `service.py:190-199`; `api/app/activity/` |

**Not built:** `po_decision`, `deleted_at`, `merged_into_id`, `feedback.reading_frozen_at`, `app/skills/`,
`start_skill`, any operation beyond rename, the scenario runner, and the ADR-065 text. TV.1 has landed its
migration 0022 only. Its packages `app/prioritization/` and `app/stories/` do not exist yet (W0 skeleton pending).

## 2. What is really left

**P6**

| Gap | Size |
|---|---|
| G1. Merge, move (a request to a theme), delete and place (a need to a request) as P3-style operations: pure draft + diff + inverse per operation, a multi-target inverse, store methods beyond naming (`ChangeTx` today knows `naming` / `set_own` only: `changes/store.py:84-128`) | M |
| G2. Recompute a touched request's centroid and evidence after merge or place. The functions exist (`requests/store.py:260`, `:277`) and should be reused rather than copied | S |
| G3. A reset that keeps what the PO shaped, plus a level that forgets it (D4) | S–M |
| G4. The pipeline honours the two new facts. `open_needs` skips excluded needs. The reading (`again`) and the `reading` reset skip frozen feedback | S |
| G5. Screen actions on the request and theme pages (Fusionner avec…, Déplacer vers…, « Pas une demande »), with history and undo for every operation, FR + EN | M |
| G6. The rerun-survival test, offline on fake models (decide → reset → analysis → the decisions hold), and ADR-065 | S |
| G7. René proposes merge, move and delete: three tools beside `rename.py`, one intent guard each, the chat card per operation, `merged_into` in `live.py`. **This touches René's sealed package** (TC.27, `docs/TASKS.md:34`) | M + bench |

**P7**

| Gap | Size |
|---|---|
| G8. Id-scoped services for the two later stages. `place(need_ids)` = `attach` against the saved requests, then `new_groups` + `write_requests` for what is left. Today the store protocol has no ids (`requests/store.py:68-90`) | S–M |
| G9. The guided graph: a queue in state, then read → ground → place for each feedback, one `interrupt()` per proposal, stop and resume where it left off. It runs over G8 and reading/grounding on ids, and applies through G1's service (actor `rene`, via `chat` or `screen`) | M |
| G10. The guided UI: the queue, the current feedback, the proposal card (reused from P3), progress, « Arrêter » / « Reprendre » | M |
| G11. Offline scenario tests (accept, edit, reject, skip, stop, resume) on fake models, end state checked by code | S |

## 3. Simplifications

1. **Replace the replayed ledger with « keep what the PO shaped ».** §5.5 rebuilds anchors after a reset: it
   re-creates requests and themes from need positions, then replays seven decision types into the clustering. B8
   shows that incremental runs already treat placed needs, themed requests and their titles as fixed points. Only
   `CLEARED_ALWAYS` (`domain/reset.py:36-45`) erases them. So the simpler design is: a reset leaves PO-touched rows
   in place, and « Tout effacer » clears them. The facts become four columns instead of a table:
   - `request.po_kept_at` and `theme.po_kept_at`;
   - `feedback_need.excluded_at` (« pas une demande »);
   - `feedback.reading_frozen_at`.

   What we gain:
   - ids stay stable, so chips, Plane links and `story.request_id` (`models.py:554`, no `ondelete`) keep working;
   - a request is never re-created without its model-written description;
   - the survival test is trivially true.

   What we pay: a kept row keeps text written by an older run. That is intended, because the PO approved it.
2. **Seven decision types become three facts.**
   - `title` is already stored (`po_title`), and keeping the row keeps it.
   - `pin` and `theme_pin` are implied by B8 plus « kept ».
   - `tombstone` is `excluded_at`.
   - `frozen_reading` stays.
   - `kind` is dropped: no P6 operation changes a kind.
   - `must_link` / `cannot_link` are dropped. No P6 operation produces them (there is no split), and they would mean
     constrained clustering in `domain/clustering.py` for nothing.

   One cascade rule: keeping a theme keeps its requests, keeping a request keeps its needs, and a kept need freezes
   its feedback's reading. Otherwise a `reading` reset would empty a kept request.
3. **Hard delete with a snapshot instead of a soft delete.** A `deleted_at` / `merged_into_id` filter would have to
   go into about 25 reader files. That count was taken with grep, and the files include René's sealed `live.py`,
   `readers/canon.py`, `readers/counts.py` and `checks/oracles.py`, and the `graphs/prioritize_*` / `stories_*`
   files that TV.1 is rewriting. Instead:
   - merge and delete remove the row, and the change log keeps the row and its need ids in `before`;
   - undo re-inserts the row with the same id;
   - redirects are read from the log (the latest merge entry that has not been undone);
   - merge and delete are refused, with the reason, while the absorbed request holds a story or a PO priority. That
     refusal is TV.1's S5 guard (`TV1_PLAN.md:101`), so there is nothing to retrofit.
4. **Delete means « pas une demande ».** In §5.4 a delete sends the needs back to « not grouped yet ». The next run
   would then group them again into the same request, and the PO's delete would come back silently. Delete should
   exclude the needs instead (undoable). Moving the needs elsewhere is a merge or a place.
5. **No skill framework for two skills.**
   - `organiser-demandes` is four single-shot proposals, each with its own interrupt, which is exactly P3's graph.
     There is no queue, so there is no procedure.
   - `analyser-retours` is the only procedure: one LangGraph graph.

   Drop `SKILL.md` files, progressive disclosure, `start_skill` and model-made triggers until a third skill exists.
   The guided graph starts from a button or a command read by code, never from the model. That is also rule 11's
   safest reading. `focus.skill` stays reserved.
6. **No policy refactor.** The automated graphs are already « AutoApprove ». P7 adds `place` (G8) next to the
   stages, and its guided graph is the « AskPO » side. `plan_requests` / `group_themes` stay untouched. The rule
   that holds: the same pure functions are used on both sides.
7. **P7 stops at « place ».** A theme needs ≥ 2 requests or ≥ 4 feedback (ADR-069's support rule), so one guided
   feedback almost never forms a theme. The next automated run themes it. `reanalyse` with a `po_hint` means a
   change to the reading prompt plus an analysis eval, so it waits. « Relire » without a hint already exists
   (`Selection(again=True)`).
8. **The PO's answer:** buttons (apply, edit, reject, skip, stop) and the existing typed « oui » / « non ». A free
   question pauses the queue, René answers as usual, and « Reprendre » continues. No `question` branch is needed
   inside the graph.
9. **No live scenario runner.** `writes.yaml` is replayed offline through the real service, with the model's tool
   call taken from the scenario. The golden bench (B14) measures whether the model chooses the right tool. Live
   scenario runs on a scratch database would be a new piece of infrastructure.

## 4. Order and parallelism with TV.1

- **Can start now without touching TV.1's or René's files: P6a** (G1–G6).
  - Files: `app/changes/`, `domain/changes.py`, `domain/reset.py`, `console_reset.py`, the reading, requests and
    grounding stores, `changes_routes.py`, the request and theme pages, and the console reset dialog.
  - Two watch points:
    - TV.1 W0 moves `CallReport` / `defuse`, which the analysis graphs import (`plan_requests.py:44`). That move is
      mechanical; whoever merges second rebases.
    - TV.1 V3 adds `reprioritize` to `app/changes/`. **P6a should land first, with one module per operation**, so
      V3 adds `ops/reprioritize.py` into a ready slot and does not reshape the service a second time. V3 waits for
      V1 anyway.
- **Must wait for TV.1 V3:** René's write tools (G7).
- **Can the two share one golden bench?** Yes:
  - the mechanism is the same (`tools` + `writes: true`);
  - the gate is the same (TC.27);
  - the cost is a bench sitting on both models.

  The condition is that every René change is in one branch before the sitting. Otherwise it has to be re-run.
  The cleanest way: **one René builder** carries V3's René part (`simulate_ranking`, `propose_priority`, the
  theme problems) and P6's `propose_merge` / `propose_move` / `propose_delete` + `merged_into`. V3's API and
  service stay with the V3 builder.
- **P7 starts after P6a** (it applies through G1 and reads « kept » / « frozen »). It is independent of TV.1. As a
  Flux panel it touches no René file. A chat entry would go through the shared bench.
- **TV.1 hooks into P6a:** an applied `reprioritize` or a rejected story sets `request.po_kept_at`. That is how
  overrides and rejections survive a reset (TV.1 decision 15, `TV1_PLAN.md:128`). No ledger replay is needed.

## 5. Phases (one builder each, each in its final package)

| Phase | Final home | Content | Tests and evals | Golden bench |
|---|---|---|---|---|
| **P6a · The PO's changes, kept on reset** | `app/changes/` grows `ops/{rename,merge,move,delete,place}.py` (the pure draft, diff and inverse each; `domain/changes.py` keeps the shared rules); `app/changes/keep.py` (what a reset keeps); `domain/reset.py` gains its level; migration 0023 (the four columns of §3.1) | G1–G6 | tests first for every operation's rules and inverse; service on the fakes (`tests/changes_fakes.py`); survival test on fake models; the guard extended to the new columns; `writes.yaml` + offline replay. No prompt, so no model eval. `make eval-analysis` after a level-1 rerun, live, on the owner's word | No |
| **R · René tools v2.3** (with TV.1 V3's René part) | `app/assistant/tools/writes/{merge,move,delete}.py`; `tools/live.py`; the chat card per operation | G7 + V3's `simulate_ranking`, `propose_priority`, theme problems | `test_assistant_contract.py` fixture rewritten once, with a reason (ADR-088); one guard test per tool (intent, target, rule 11) | **Yes**: one bench, both models, new golden questions with `writes: true` for each proposal tool; `ASSISTANT_WRITES` turns on after it |
| **P7 · Analyse with the PO** | `app/analysis/guided/` (`queue.py`, `graph.py`, `routes.py`), and `place` in `app/analysis/requests/place.py` | G8–G11 | offline graph tests on fake models (accept, edit, reject, skip, stop, resume, double resume, a flagged feedback); `place` equal to `plan_requests` on the same needs (one property test) | No while it lives in a panel; yes if it gets a chat entry (join R's bench, or a later one) |

Docs (EN then FR) through the docs agent after each merge. ADR-065 is written in P6a and amended in P7.

## 6. Decisions for the owner

1. **Ledger shape.** Keep PO-shaped rows through a reset, using four columns (recommended), or §5.5's replayed
   `po_decision` table with anchors rebuilt? *Why the recommendation:* runs already never undo the PO (B8); keeping
   rows is less code, keeps ids stable, and makes the survival test trivially true.
2. **Reset levels.** Keep `grouping` / `reading` and add one checkbox, « oublier aussi les décisions de la PO »
   (off by default, so the PO's work is kept) (recommended), or replace the scopes with D4's two levels? The
   owner's experiments with prompts tick the box.
3. **Merge and delete.** Hard delete with a snapshot in the log, undo re-inserts, refused while a story or a PO
   priority is attached (recommended), or soft delete with a filter in about 25 readers, René's sealed ones
   included?
4. **What « Supprimer » means.** « Pas une demande »: the needs are excluded and never grouped again (recommended).
   The alternative is the plan's version, where the needs go back to « not grouped yet » and the next run brings
   the request back.
5. **Skills.** No framework now: `organiser-demandes` = the propose tools on P3's graph, `analyser-retours` = one
   guided graph started by code (recommended). Or the full §5.6 framework?
6. **Where « Analyser avec René » lives first, and the bench.** A Flux panel, plus one shared golden bench for TV.1
   V3 + P6's René tools carried by one René builder (recommended). The alternative is the chat command
   `/analyser` now, which means a René change and a bench of its own.
