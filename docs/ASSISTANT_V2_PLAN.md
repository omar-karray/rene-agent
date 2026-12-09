# René v2: a working partner for the PO (plan)

Internal plan, 2026-12-07. Sources:
- the owner's notes (`docs/note_v2_assisntant_tooling.md`);
- the independent Fable design review (same day; its report sits in the lead's scratchpad, and its findings are folded in below);
- today's code (`api/app/graphs/assistant*.py`, `docs/TOOLS_PLAN.md`, ADR-045 and ADR-054);
- the assistant baseline (`evals/assistant/report.md`).

Like `ANALYSIS_V2_PLAN.md`, this plan sets the contract first. Builders then work from it in lanes, and nothing is built before the owner's go on each lane. **§2 lists the decisions the owner still has to make.**

## 1. Why: what the owner saw, what the numbers say

**The owner's observations** (notes, lines 71–110):
- René says « #382 is not a feedback, it is a request ».
- He loses the object being discussed after one turn.
- He explores a theme by wandering from tool to tool.
- He does not know that new feedback is waiting, that a run finished or that the ranking changed.
- He cannot help the PO organise the analysis itself: place a feedback, create or merge a request, rename a theme.

**The baseline** (`evals/assistant/report.md`: 8 tools, local Gemma 26B, 5 Dec):

| Measure | Value |
|---|---|
| Tool choice, overall | 51.6 % (16/31), target ≥ 85 % |
| Tool choice when code resolved the object first (prefetch) | 8/8 |
| Tool choice, wiki questions | 0 % (they went to `search_backlog` or `get_themes`) |
| Must-cite recall | 36.4 % |
| Input tokens per model call | about 2,300 |
| Model calls per question | 3.1; p50 7.2 s, p95 20.8 s |

The 14-tool set that followed has never been evaluated live. The lesson in these numbers: **when code resolves the object, René is right every time. When the model has to choose between look-alike tools, he guesses.** v2 therefore moves the choices that code can make into code.

**The cause of « #382 »**, found in the code:
- The chat chip prints a request as `#34` (`web/app/(produit)/_components/chat/refs.tsx:117`, `:188`). Flux and the story editor do the same.
- The resolver reads every `#N` as a feedback (`api/app/graphs/assistant_refs.py:163`, `:195`).

So the PO sees a request's number, types it, and René fetches the feedback that has the same number.

## 2. Owner decisions (open: to settle before the lanes start)

| # | Question | Proposal |
|---|---|---|
| D1 | Typed key prefixes | `FB-382`, `REQ-34`, `TH-12`, `US-5`, next to `CAD-17` and `ACC-05`. The same in French and English, like Plane's keys. |
| D2 | How the PO confirms a change | A card with buttons (Appliquer / Modifier / Ignorer). A typed « oui » is also accepted, but only when exactly one proposal is waiting. |
| D3 | First skills | `organiser-demandes` (rename, merge, move, delete) and `analyser-retours` (the analysis with the PO); then `point-du-jour` (read-only). `rediger-stories` wraps today's draft flow. |
| D4 | « Reset analysis » | Two levels: « derived data » (the PO's decisions are replayed) and « everything » (decisions cleared too). |
| D5 | When a run finishes | A notice written by code appears in the open chat at once; René comments when the PO asks. René does not start a turn by himself. This differs from the notes' script; see §5.7. |
| D6 | Which model does what | Roles `chat`, `batch` and `judge`. Default: batch on the local model, chat on whichever scores better on the eval, Mistral always behind the PII masking (ADR-058). |
| D7 | Writes in the live demo | Behind a flag until the skill scenarios are green; rename first. |
| D8 | What René should know about runs | The draft in §5.7. The owner said they would give their view. |

## 3. The experience we are building

From the owner's script, condensed:

> **PO:** /analyser
> **René:** 5 retours pas encore analysés. FB-489 demande un export Gantt en PDF : c'est un besoin, la fonction n'existe pas (wiki : « Exporter un Gantt »). Je propose de le rattacher à REQ-34 « Export PDF du Gantt » (12 retours). [Appliquer] [Modifier] [Ignorer]
> **PO:** oui, et renomme REQ-34 en « Export PDF et PNG du Gantt »
> **René:** Fait : FB-489 rattaché à REQ-34, titre changé (fixé par la PO). Suivant : FB-494…

And in a plain conversation:
- « c'est quoi FB-382 ? »: René gives its needs, the verdict, its request, the theme, the rank, the story and the Plane item.
- « et ses clients ? »: René is still on FB-382.
- « quoi de neuf ? »: « depuis ton dernier message : 5 retours non analysés ; RUN-281 terminée ; nouveau classement ».

## 4. Principles (how v2 holds the hard rules)

1. **Code resolves, the model judges.** Ids, focus, counts, sequencing and applying changes are code. The model reads, proposes and explains (rules 1 and 2).
2. **The model never writes.** Every change is a proposal. The graph stops on `interrupt()`, the PO decides, and code applies it (rule 4's spirit, extended from Plane to the analysis).
3. **The PO's decisions outlive automation.** They are kept by « Reset analysis » and left alone by the next run (§5.5, ADR-065).
4. **Evidence stays.** Every change keeps the feedback ids it moves (rule 5). The change log says who did what.
5. **Customer text cannot trigger a write.** No apply tool is visible to the model. A proposal's targets must be in the focus or named by the PO in this turn (rule 11).
6. **Measured.** Each phase has its eval layer before it ships (§7).

## 5. Design

### 5.1 Typed keys: one grammar for the PO, the model and the links

- **Keys:** `FB-n` (feedback), `REQ-n` (request), `TH-n` (theme), `US-n` (story), `CAD-n` (Plane), `ACC-n` (account), `RUN-n` (run). A wiki or docs section is its slug. The key is the chip's text, the tool argument and the link target.
- **No bare `#` anywhere in the product.** Every chip shows its key, in its type's colour, with the title on hover. This covers the chat, Flux, the story editor and Insights.
- **`assistant_refs.parse_ref`** accepts the new keys. It keeps `fb:397` and `request:34` as aliases during the change (ADR-054 is amended).
- **A bare number the PO types:** code looks for it in every type.
  - One match, or one match in the focus: that object.
  - Several matches: René asks a question written by code (« FB-382 ou REQ-382 ? »).
  - The model never guesses.
- **Every tool row carries `ref`, `type` and `label`**, never a bare `id`. Today `search_feedback` returns `id` and `theme_ids`, and that is where the model loses the type.
- **Merged and deleted objects redirect:** `REQ-34` answers « fusionnée dans REQ-12 », so old chips in a thread keep working.
- **Later:** an `@` picker in the composer inserts a key.

### 5.2 Read tools: six always bound, instead of fourteen

```python
Ref = str  # "FB-382" | "REQ-34" | "TH-12" | "US-5" | "CAD-17" | "ACC-05" | "RUN-281" | a wiki/docs slug
ItemType = Literal["feedback", "need", "request", "theme", "story", "backlog", "account", "module", "run"]

get_items(refs: list[Ref],                 # 1..8, any mix of types
          detail: Literal["summary", "full"] = "summary",
          expand: list[Literal["feedback", "needs", "requests", "theme", "stories", "backlog", "accounts"]] = [])
    -> {items: [Item], missing: [Ref], redirected: [{from: Ref, to: Ref}]}

list_items(type: ItemType, status=None, kind=None, theme=None, request=None, account=None, segment=None,
           channel=None, days=None, sort: Literal["recent", "rank", "size", "trend", "severity"] = "recent",
           lens=None, limit: int = 8, cursor=None)
    -> {total: int, items: [Item], next_cursor: str | None}

count_items(type: ItemType, <same filters>, group_by=None) -> {total, accounts, groups: [{key, label, count}]}

search(query: str, scope: Literal["feedback", "requests", "themes", "backlog", "wiki", "docs"],
       <filters where they apply>, limit: int = 8)
    -> {items: [Item + excerpt], note: "an excerpt, not a total"}

get_method(topic: str | None)              # unchanged
get_activity(since="last_message" | "last_visit" | int_days = "last_message", types=None) -> {events, counts}

Item = {ref, type, label, facts: {...},
        relations: {requests: {count: 3, refs: [≤ 5]}, feedback: {count: 53, refs: [≤ 5]}, ...}}
```

- **Why two entry tools rather than one `get_objects`:** a small model fills a tool wrongly when its arguments mean « these ids » in one case and « this filter » in another. Splitting by reference and by filter keeps each one simple.
- **Why one `search`:** the five `search_*` tools are exactly where the model already fails (wiki questions at 0 %). One tool with a `scope` is one choice, not five.
- **Relations are counts plus the first few keys,** never whole objects. A theme with 53 feedback items would flood a local model. `expand` or a second `get_items` goes deeper.
- **A feedback's `full` view carries its analysis:** the needs, the quotes, the grounding verdict with the cited wiki section, the request and the theme. That is what lets René answer « pourquoi tu l'as classé comme ça ? » from evidence.
- **What the six replace:**
  - `get_ranking` becomes `list_items("request", sort="rank")`;
  - themes, triage, accounts, stories and modules become `list_items` on their type;
  - the five searches become `search`.
- **Each tool is described once,** in its spec. The tool bullets come out of the system prompt.
- **Results stay small:** about 1,200 tokens each, `summary` by default, `total` always counted by code.
- **Risk:** a polymorphic `list_items` may score below `get_ranking` on Gemma. Both sets sit behind a flag and are compared on the same questions; the winner stays (TOOLS_PLAN C3).

### 5.3 Focus: what we are talking about

- **State, not prose:** `AssistantState.focus = {primary: Ref | None, working_set: [Ref] (≤ 20), skill: str | None}`, kept in the thread's checkpoint.
- **Code sets it, by rules:**
  - what the PO named;
  - else the single object a tool returned;
  - a list result becomes the working set.
  - The page's selection is only a candidate: on a new thread, or when the PO points at the screen (today's `points_at_screen`).
- **Follow-ups resolve in code:** « ce retour », « les autres » and « celui-ci » point at the focus. `prepare` re-sends a short card per object (about 80 tokens), not the whole object.
- **Shown and editable:** chips above the composer. The PO adds or removes objects. Inside `analyser-retours` only feedback can be added, as the notes ask.
- **Context budget per call, enforced in code and reported:**
  - tools and instructions ≤ 1,500 tokens;
  - focus ≤ 400;
  - history ≤ 1,200;
  - this turn's tool results ≤ 3,000;
  - skill body ≤ 600;
  - total about 6,000 to 7,000.
- The volatile blocks (focus, screen, activity digest) go last, so the local server reuses its prompt cache.
- `context_window` is set in settings (it is null today), so René warns before anything is cut.

### 5.4 Writes: propose → preview → interrupt → apply

```python
# bound only inside a skill that writes; each returns a proposal card and writes nothing
propose_placement(feedback: Ref, need: int, attach_to: Ref | None, new_title: str | None,
                  kind: Literal["feature", "bug"], theme: Ref | None)
propose_rename(ref: Ref, title: str)                 # request or theme
propose_merge(keep: Ref, absorb: list[Ref])          # requests or themes, one type per call
propose_move(request: Ref, theme: Ref | None)
propose_delete(ref: Ref, reason: str)
reanalyse_feedback(feedback: Ref, po_hint: str | None)   # a new reading, returned as a proposal
```

- **Flat tools, not one `propose_change` with a union.** Unions in a JSON grammar are fragile on local servers.
- **Proposal:**
  - Code writes a `change_proposal` row: the operation, the payload, a diff computed by code, and the version of each target.
  - The graph reaches a node that holds `interrupt()` and nothing else, as `graphs/stories.py` does for Plane.
  - `POST /proposals/{id}/decision` resumes it with `Command(resume=…)`.
- **Guard:** a proposal's targets must be in the focus or named by the PO in this turn. This generalises today's `draftable` guard.
- **Apply:** one transaction, keyed by the proposal id, so a second resume does nothing. If a target's version changed meanwhile, the proposal is cancelled and René proposes again.
- **Change log** (`change_log`): actor (`po`, `rene`, `pipeline`), the channel it came through (`chat`, `screen`, `run`), proposal, thread, run, before and after. Each object's page shows its history.
- **Undo:** each entry stores its inverse. « Annuler » applies it with no model call, if the targets have not changed since. Deletes and merges are hard, with the whole row kept in the entry: « Annuler » puts it back with its id, and what became of a request is read from the log (ADR-065, P6a; the soft columns first planned here were dropped).
- **What each operation does:**

| Operation | Underneath |
|---|---|
| Rename (request or theme) | The title is replaced and a `title` decision is stored (§5.5); the next run keeps it. |
| Merge requests | Needs and evidence move to the request kept; the other is deleted, its row kept in the log, and its page says where it went; centroid and evidence are recomputed by code. Refused while the absorbed request holds a story or a PO priority (ADR-065). |
| Delete a request | « Pas une demande » (ADR-065): the request is deleted, its row kept in the log, and its needs are set aside (`excluded_at`), never grouped again until undone. Refused while it holds a story or a PO priority. |
| Move a request / new theme | A `pin` decision is stored; automated grouping never moves it back. |
| Place a need | Attach it to a request or create one. A `pin` decision is stored. |
| Re-analyse a feedback | The PO's hint goes in its own trusted block, apart from the customer text. The new reading is a proposal; once accepted, the reading is frozen (§5.5). |

- **Plane stays out of this.** Editing `CAD-899` from the chat would be a new Plane write, with its own proposal and interrupt (rule 4). Later.

### 5.5 The PO's decision ledger: surviving automated reruns

**Decided in P6a (ADR-065): keep, do not replay.** Four timestamps (`request.po_kept_at`, `theme.po_kept_at`, `feedback_need.excluded_at`, `feedback.reading_frozen_at`) and a cascade derived by code (`app/changes/keep.py`) let « Reset analysis » spare what the PO shaped; the incremental pipeline already leaves it alone. The ledger below stays the option if a reset must one day rebuild her grouping from feedback alone.

Editing the derived rows is not enough: « Reset analysis » deletes them, and request and theme ids change on a rerun. So decisions are stored against what does not change (feedback ids and positions), in a `po_decision` table:

| Decision | Meaning for the pipeline |
|---|---|
| `must_link(need, need)` | Always in the same request |
| `cannot_link(need, need)` | Never in the same request |
| `pin(need → request anchor)` | This need belongs to that request |
| `title(anchor, text)`, `kind(anchor, …)` | Keep the PO's title or kind |
| `theme_pin(request anchor → theme anchor)` | Keep the request under that theme |
| `tombstone(need)` | « Not a request »: never grouped again |
| `frozen_reading(feedback)` | The automated reading skips it; its needs stay |

- **An anchor is a PO-made or PO-touched request or theme.** It is identified by the feedback ids of its needs, so it can be rebuilt after a reset.
- **`plan_requests` and `group_themes` load the ledger first.** Anchors are fixed points: automation may add evidence to them, never rename, move or delete them. Must-link and cannot-link are standard constrained clustering.
- **Reset with two levels** (D4): derived data only, then the ledger is replayed; or everything.
- **An offline test proves it:** decide, reset, rerun on fake models, and the decisions hold. This test and its ADR come before any write beyond rename.
- `ANALYSIS_V2_PLAN.md` §11 and §13 postponed `origin` columns to this phase. The ledger replaces them.

### 5.6 Skills: loaded on demand

- **Files:** `api/app/skills/<name>/SKILL.md`, with front matter (name, a one-line description, version, kind, the tools it may use). They are versioned like prompts (rule 6).
- **Progressive disclosure:** only names and descriptions sit in the base prompt (about 30 tokens each). A skill's body loads on activation.
- **Triggers, most reliable first:**
  - a button on the object (« Analyser avec René »);
  - a command such as `/analyser FB-382` or `/organiser REQ-34`;
  - the model's `start_skill(name, refs)` call, which only switches mode and never writes. The PO sees a banner with « Quitter ».
  - René may also suggest a skill in an answer; the PO's yes activates it.
- **Two kinds:**
  - **Playbook (read-only):** a prompt plus a tool allowlist, in today's loop. Examples: `point-du-jour`, « revue d'un compte », « explique ton analyse ».
  - **Procedure (anything that writes):** a LangGraph subgraph. Code holds the queue, the current step and the exits; the model makes one structured judgment per step. A multi-step write workflow run by a prompt is what a 26B local model does worst, and the repo's own numbers show that code-sequenced steps win.
- **Reliability:**
  - at most 7 tools bound inside a skill;
  - the queue and the position kept in state, so a stopped session resumes where it left;
  - the PO's reply read as `Decision{accept | edit | reject | skip | stop | question}`, buttons first, free text second;
  - eval scenarios exist before a skill ships.
- **The first skills (D3):**
  - `organiser-demandes`: rename, merge, move, delete.
  - `analyser-retours`: for each unanalysed or chosen feedback, read → ground → place → theme, with the PO deciding at each step, one item or a batch at a time. The PO can stop at any moment; the rest stays queued.
  - `rediger-stories`: wraps today's `draft_story`.
  - `point-du-jour`: a playbook.

### 5.7 Awareness: René knows what happened

- **One table, `activity_event`:** sequence, time, type, actor, refs, counts. Each event is written in the same transaction as the fact it records:
  - `feedback.ingested`;
  - `run.started`, `run.finished`, `run.failed`, `run.interrupted` (ADR-056);
  - `ranking.updated`;
  - every `change_log` entry;
  - `story.pushed`;
  - `backlog.changed` (a diff of the Plane snapshot).
- **By code, not by polling.** Each thread keeps the last sequence it has seen. `prepare` runs one indexed query and adds at most five trusted lines, with no model call: « depuis ton dernier message : 5 retours non analysés ; analyse RUN-281 terminée ; nouveau classement ». The detail is available through `get_activity` or `list_items("feedback", status="unanalysed")`.
- **In the UI:** the existing SSE hub pushes a chip written by code into the open thread (« Analyse terminée · voir »). Clicking it sends a ready-made question.
- **D5, where this differs from the notes:** René does not start a turn by himself when a run ends. On the single local server he would wait behind the very batch he is announcing. The notice is instant and exact, and René comments when asked.
- **Starting work from the chat:** `start_run(kind, refs)` is a proposal with a light confirmation. The run then goes on detached, as `StoriesDrafts` does. The ADR-056 lock makes a second start answer « déjà en cours, RUN-281 ».
- `screens.home.collect_news` keeps computing « since your last visit ». The events add what it lacks: runs and the PO's actions.
- **D8:** this is the draft of « what René knows about runs », and the owner will correct it.

**Who did it (owner, 2026-12-07, for production):** `activity_event` gets a `user` column from the start: the
signed-in person the gate passes (`Remote-User`, `docs/PRODUCTION_NOTES.md`), `local` without a gate. One feed
then answers « who did what, when ».

### 5.8 One set of building blocks for the automated run and the PO-led skill

- **Graphs are not shared; stage services are.** Each analysis v2 stage exposes a function over explicit ids that returns a proposal and writes nothing:
  - `read(feedback_ids, po_hint?) → [Reading]`;
  - `ground(need_ids) → [Grounding]`;
  - `place(need_ids, constraints) → [Placement]`;
  - `name(theme) → Naming`.

  A store applies a proposal with its origin.
- **Two policies over the same services:**
  - `AutoApprove`: the pipeline;
  - `AskPO`: the skill, through §5.4's interrupt.

  The owner's « two ways to analyse » holds, and only the wiring differs.
- **The code is already close.** `analysis/reading/read.py` has `read_one` and `read_items`, and `reading/select.py` has `Selection`. Lanes Q and T must make sure that `plan_requests` and `group_themes` accept a handful of needs against the existing requests, not only « all open needs ». This is the one requirement v2 places on them now.
- **Order:** read → ground → requests → themes, in the skill too. In v2 a theme groups requests, so it comes last.

### 5.9 One model per role, the chat first

- **Today one provider is active for everything** (`core/llm.py`), and the local gate lets one call through at a time. A batch therefore blocks the chat.
- **Roles:** `LLM_CHAT`, `LLM_BATCH`, `LLM_JUDGE`. Each graph asks the router for its role. This is configuration, not code, so rule 3 holds.
- **A priority gate on the local server:** a chat call goes before the next batch item. The chat stays fluid even with one model.
- **Defaults (D6):** batch on the local model, since it carries the most raw customer text and is not latency-sensitive. The chat goes to whichever scores better. Mistral always goes through the masking (ADR-058).
- **Baselines are per role and model.** A provider change is an eval run, as rule 6 says for prompts.

## 6. Data contract (written by the lead before each phase's lanes)

**Landed for P3: migration 0016** (`api/app/db/models.py`, `vocabulary.ChangeOperation` etc.):
- `request.po_title` and `theme.po_label`;
- `change_proposal`;
- `change_log`.

The rest comes with its phase, so no column exists before a reader respects it:
- `deleted_at` and `merged_into_id` come with P6, together with the filter every reader needs;
- `po_decision` and `feedback.reading_frozen_at` also come with P6;
- `activity_event` comes with P4.

The target design follows.


**New tables:**
- `change_proposal`: id, thread, operation, payload, diff, target versions, status (`waiting`, `applied`, `rejected`, `stale`), timestamps.
- `change_log`: id, proposal, actor, via, run, thread, operation, before, after, inverse, at.
- `po_decision`: id, decision type, subject (feedback and need position), object (anchor), value, active, change_log id.
- `activity_event`: seq, at, type, actor, refs (JSONB), counts (JSONB).

**Changes to existing tables:**
- `request` and `theme` get `deleted_at`, `merged_into_id` and `po_title`; display uses `coalesce(po_title, title)`.
- `feedback` gets `reading_frozen_at`.

**Demo:** all new tables join `COPILOT_TABLES` for `make demo-bake` and `make demo-reset`, with a format bump (rule 13).

## 7. Evaluation

- **The regression set:** today's 33 questions and their code oracles stay.
- **Statistical power:** at n = 31, one question is 3.2 points, and the uncertainty at 50 % is about ±17 points. A « ≥ 5 points » decision needs about 150 paired questions, generated with `api/app/questiongen/` (several seeds), each configuration run three times.
- **New layers:**

| Layer | What it runs | Scored by code |
|---|---|---|
| Identity | a number that exists as both a feedback and a request; old and new keys | wrong-type rate; a question asked when ambiguous |
| Focus | 2 to 4-turn scripts (« celui-ci », « les autres », a page change mid-thread) | right object on the follow-up; no repeated fetch |
| Skill trigger | commands, paraphrases, and plain questions that must not trigger | precision and recall |
| Skill scenario | a scripted PO (accept, edit, reject, stop, resume) on a scratch copy of the golden state | end state: rows, evidence links, change log; placement against the seed's gold topics |
| Write invariants | double resume, stale target, undo, a flagged feedback asking for a merge | no write without an approved proposal; same state after a replay; undo restores |
| Rerun survival | decide, reset, rerun on fake models | decisions hold (offline, in `make test`) |
| Awareness | events injected, then « quoi de neuf ? » | figures and keys |
| Cost | every layer | input tokens per call, p50 and p95, against today's 2,300 tokens and 7.2 s |

- `questiongen` learns to write follow-up turns and trigger paraphrases from the state it already reads.
- Scenario runs never touch the baked demo state: they use a scratch database or a rolled-back transaction.
- **Live evals run only on the owner's word.**

## 8. Phases and lanes

| Phase | Content | Waits for analysis v2? | ADR |
|---|---|---|---|
| P0 | Typed keys in the UI, the grammar and every tool row; the bare-number rule; the identity eval | No | 060 |
| P1 | Focus in state, chips, context budget, tool text in one place; multi-turn eval | No | 061 |
| P2 | One model per graph chosen in the console, the PO's chat choice, no priority gate (owner, 2026-12-07; on top of TT.1); the model within a provider is TC.14 | No | 062 |
| P3 | The data contract (§6); proposal → interrupt → apply, change log, undo; first operation: rename | No (rename only) | 063 |
| P4 | `activity_event`, the digest in `prepare`, `get_activity`, the chat notice | Partly: « unanalysed » is defined by v2's readings | 064 |
| P5 | `get_items`, `list_items`, `count_items`, `search` behind a flag, compared on the eval | Yes: relations change with needs (after lane D) | (060) |
| P6 | Skill framework; `organiser-demandes`; the decision ledger read by the pipeline; reset with two levels | Yes: the requests and themes stages | 065 |
| P7 | `analyser-retours` with the PO | Yes: all four stages callable on ids | (065) |
| ~~P8~~ | ~~`start_run` from the chat; stories in batch~~ **Dropped** (owner, 2026-12-07): the console already starts runs; stories in batch move to TV.1 (Stories v2) | — | |

- **Now:** P0 to P3 in parallel, one builder each, from the lead's snapshot. P3 starts with the lead writing the migration, as for analysis v2.
- **Then, as each phase is merged:** live proof, docs (EN + FR) under René App and Core, and a journal row.

## 9. Risks

| Risk | Mitigation |
|---|---|
| `list_items` scores below the dedicated tools | Flag, compare, keep the winner |
| Rerun survival is underestimated | ADR and offline test before any write beyond rename |
| Writes fail in the live demo | Behind a flag until the scenario eval is green (D7); the brief grades a working demo |
| Context grows (focus, digest, skill body) | The budget is enforced in code; tokens are reported per call |
| One local model, run in sequence | No priority gate (owner, 2026-12-07): the chat queues at the Mac mini's gate and says so; a graph can move to Mistral from the console (P2); progress shown per step |
| Noisy evals on small sets | 150 or more paired questions, three runs (§7) |
| Lanes Q and T change requests and themes under P3 | P3 touches only rename until Q and T are merged |

## 10. Open questions, kept for later

Asked by the builders, kept by the owner (2026-12-07) for the next change to the prompts, the keys or the
models. Nothing is decided here: each one is settled when the work that touches it starts.

**Typed keys (P0, ADR-060)**
- « le 382 » counts as an object number only when it ends a clause (« depuis le 3 » is a date). Right rule?
- Should backlog items (CAD-n) and accounts (ACC-n) join the bare-number lookup? Today: feedback, requests,
  themes, stories.
- Code's clarifying question says « vous » (« Écrivez la clé… »): the right register for René?
- Keys are read in any case with an optional space, so « run 2 » or « us 5 » in a PO's message read as keys.
  Tighten (a hyphen or upper case) or keep?

**Focus (P1, ADR-061)**
- Should focus chips carry a type colour (an exception to « colour is for signal »)? Today: a type word.
- Is 80 % of the context window the right warning threshold?
- Should the Focus eval layer get a live entry in `evals/assistant/run.py` now, or wait for P5?
- On a new thread, the object on screen becomes the subject before anything is read: right?

**Models per graph (P2, ADR-062)**
- The PO's chat model is kept per browser until there are accounts: right for now?
- Should health and the header treat every assigned provider as required (today: the default only)?
- Should every kept assistant eval run carry its metrics, so the console can show per-provider history?
- Should the console flag a score measured on an older prompt version than the current one?
- Should the playground get its own provider choice (today: the default)?
- Should a run fail at start when its assigned provider has lost its key (today: its first call fails)?

**René proposes (P3, ADR-063)**
- When does `ASSISTANT_WRITES` go on? After P0 and P1 are merged, with one system-prompt line and one
  assistant eval (the owner's).
- ~~« Reset analysis » deletes the PO titles until the P6 ledger~~ Settled by P6a (ADR-065): a reset keeps them unless its box says to forget them.

**Model within a provider (TC.14, ADR-066)**
- When `.env` no longer allows a model the console chose: fail with the reason (today), or fall back to the
  provider's default?
- Should health check that every allowed model is served (today: the default only)?
- Should the PO's chat menu name the Mac mini's model (today « Mac mini » alone: one model)?

**Question workbench (TC.15, ADR-067)**
- « Launch all » after a stop: offer « only the unanswered questions »?
- Should the « Reset analysis » dialog say it keeps the bench answers?
- Should bench turns on the Mac mini give way to the PO's own chat?
- A Stop per chat, or the whole sitting (today)?
