# Beta rev 2 — the plan

Internal (not published on the docs site, rule 14). Version 4, 2026-12-10: the second Fable review's findings applied (stories stay in their graph, René
hears the activity feed, rereads go through a draft, one analysis session at a time, a contract PR first,
exit gates per layer). Version 3 re-cut the order into layers (owner: « no quick fixes, end-to-end design »); version 2 was rewritten after an independent review of
version 1 (a Fable reviewer, read-only, checked against the code). Nothing is built yet. Every lane
is built on the owner's go, and merged and deployed on the owner's go.

**Build order:** in layers, from the foundations up (§1). **Goal of rev 2:** make René's chat the best it can be on the two providers we have (`local`, the Mac mini,
and `mistral`). That means:
- the analysis loop without friction;
- stories done properly;
- skills that are easy to use;
- René always telling the truth;
- René hearing what the PO does in the app.

New providers come after rev 2 (§9).

**Sources:**
- the owner's four beta threads:
  - `70a702dd` (requests);
  - `99da089d` (analysis loop);
  - `3921ae00` (stories);
  - `0fad061d` (stories);
- the owner's input of 2026-12-09 and 2026-12-10;
- the review;
- the conversation spec [`BETA_REV2_CONVERSATIONS.md`](BETA_REV2_CONVERSATIONS.md): every path and every line René says. §10 below lists where this plan overrides it.

---

## 1. The plan on one page

**Four rules shape all of rev 2** (§2):
1. Code never decides from the PO's wording: it checks provenance and asks the intent reader.
2. When code already knows the action, code does it; the model is not asked to repeat it.
3. René's results are told by code, from what actually happened.
4. A skill adds tools and a method; it never takes away the basic ones.

**Built from the foundations up, in layers** (owner, 2026-12-10: « we build the thing steady with good
end-to-end design; no quick fixes for the beta »). Each layer stands on the one below and is tested on its own.
The lanes of §4 keep their content; this table says which layer builds which part of them. A beta bug found
meanwhile becomes a failing test in layer 0 and is fixed in its layer, never by a hotfix.

```mermaid
flowchart TD
    Z["0 · Clean ground<br>TQ pass, safety net, ADRs 112-119"] --> A["1 · Data and actions<br>every operation, states, per-user, migrations"]
    A --> E["2 · The history as events<br>server events, live channel"]
    A --> T["3 · René's tools<br>one proposal path, truth check, base tools everywhere"]
    E --> T
    T --> FA["4a · Flow: analysis<br>loop, states, scoped, corrections"]
    T --> FS["4b · Flows: stories, organise, prioritisation<br>skill, cleanup, lines"]
    FA --> U["5 · Skills experience<br>chip, pin, auto-load"]
    FS --> U
    U --> S["6 · Seal<br>evals, docs, bake, tag"]
```

| Layer | What it builds (from the lanes of §4) | Model? | Deploy | DB migration |
|---|---|---|---|---|
| **0 · Clean ground** | the TQ pass (running); **L1** whole: the beta threads as failing tests, the phrasing set, the cancellation test, the golden set, the baseline (Mac mini on the owner's word); the ADRs 112–119 (§7) | baseline only | merge only | — |
| **1 · Data and actions** | **first, one short contract PR** (serial): the vocabularies (`domain/vocabulary.py`), the tables and facts (`db/models.py`), the `World` / `Write` types and `removable` (`domain/changes.py`), the ops registry, and **all three migrations in one revision chain**. **Then, in parallel:** the operations of §3c in `changes/ops/`, pure and tested: `release` with the PO's choice (L4.6), `exclude` / `include` (L4.3), the theme ops and the delete choice (LT.1, LT 5b), `create` from a need in another request (L2.3); the need facts and the keep cascade (`later_at`, L4.6), a PO theme kept by a run (LT.5); the feedback-state function (L4.2) and the scoped queue (L4.3, L4.4); the reread into a draft (L4.6); the guided session: crash seen and resumed, run row closed, a named feedback taken even when read (L3.1, L3.3 code part), FB-467's quote snap (L3.5); conversations and analysis sessions per person, the feedback claim (**LU** 1–4, 6–7); stories: soft delete, several per request (`stories/` and `assistant/tools/live.py`), the `edit` resume action (L5.2–5.4); the cleanup's candidate finders (LT 5c); the need key `BES-n` and the five need operations (LN.1, LN.2); the bug operations and the bug's life read from the mirror (LB.1, LB.4, LB.7) | **no** | **D1**: conversations and analysis sessions become personal; the rest is ground | ✅ one chain: `chat_thread.username` and the feedback claim (LU.6), `later_at` and the « hors analyse » fact (L4.7, LT.6), the operation vocabularies (LT.6), the story's `deleted_at` and foreign key (L5.7); the need's `po_statement` and origin (LN.5); the bug status, severity override and sheet store (LB.8); one backup, up / down / up on a copy of the beta |
| **2 · The activity feed as events** | the activity feed (ADR-064) extended: the missing kinds (`proposal.decided`, `story.edited`, `story.deleted`, `story.push_failed`); a live channel outside a turn; a waiting card closed « déjà fait par vous » (L7.1, L7.2, §3c rule 4) | no | with layer 3 | — (activity types widen in layer 1's chain if they are CHECKed) |
| **3 · René's tools** | one way to propose an operation, used by every proposal tool; `propose_need_change` (LN.3); the bug cards (LB.1); the new tools of §3c as thin wrappers; the wording gates removed; base proposals in every skill; the « never promise » check by code; writability; the prompt facts; the model sees events next turn (L2.1–2.6, L7.3) | yes (evals, phrasing set) | **D2**: René can do everything and tells the truth | — |
| **4a · Flow: analysis** | the buttons (Valider, Réanalyser, Plus tard, Sans suite, Passer), the bare « analyse » question and « je le réanalyse ? » (L3.3 conversation part), René's card replacing the code's, the corrections after the analysis, « Modifier le besoin » in the card (LN.4), the claimed-feedback lines, every line of spec §3.10 (L3.2, L3.4, L3.6, L4.1, L4.3, L4.5, L4.6 lines) | yes | **D3a** | — |
| **4b · Flows: stories, bugs, organise, prioritisation** | after 4a (the guided cleanup reuses 4a's loop): the story flow and `/story` (L5.1, L5.5, L5.6), the bug sheet and its send to Plane, the alarm and the loop with customers (LB.2, LB.3, LB.5, LB.6), the guided cleanup (LT 5c), the organise cards and lines (LT.2, LT.4, L2.7), every line of spec §2.2, §4.1, §5.1, the app's after-lines (§7, L7's done-when) and the story line of L4.6 | yes | **D3b** | — |
| **5 · Skills experience** | the skill chip, pin, Quitter, auto-load on a clear action, entry and exit lines (**L6**, spec §1.5) | yes (phrasing set) | **D4** | — |
| **6 · Seal** | evals on both providers, the docs still owed, demo state, tag `v2.0.0-beta.2` (docs are written after each visible deploy, owner rule, not all here) | yes | **D5** | — |


**Exit gate of every layer** (nothing goes up a layer before it):
- `make test` and `make lint` green; the layer's failing tests from layer 0 now pass (each marked expected-to-fail
  until its layer);
- layers 3 to 5: `make eval` on `local` and `mistral` against layer 0's baseline, the delta in the journal (Mac
  mini on the owner's word; project rule 3);
- a migration: up, down and up on a copy of the beta, a named backup, `make demo-bake` after (rule 13);
- the docs after each visible deploy (D1, D3a, D3b, D4), EN then FR (owner rule).

**What can run in parallel:**
- **Layer 1:** the contract PR first (one builder, serial), then **three builders by package:** the guided session and threads (`analysis/guided/`, `assistant/threads.py`: LU and L3's parts, one after the other inside the lane); the operations (`changes/ops/`, `changes/service.py`); stories (`stories/`). The three migrations are written by one of them, in one revision chain.
- **Layer 2** is one builder; it can start once layer 1's operations are merged.
- **Layer 3:** the graph and answer check (`assistant/graph/`, `assistant/answers/`) and the tools (`assistant/tools/`) can be two builders.
- **Layers 4a and 4b:** 4b's stories part can start beside 4a; its guided cleanup waits for 4a's loop.
- **Layer 5** is mostly web; it can start with layer 4.
- **Deploys stay one at a time**, each on the owner's go.

---

## 2. The four rules (what the beta taught us)

Version 1 said « every skill becomes a workflow ». The review showed that diagnosis was partly wrong. The
corrected reading of the four threads:

| Thread | What went wrong | The real cause (code) |
|---|---|---|
| 3921ae00 | `draft_story` refused 6 times | **a regex in code**, `STORY_INTENT` (`tools/writes/story.py:31-40`), not the model: « crée moi le draft », « rediger le draf », « une autre storie » miss it |
| 3921ae00 | the « oui » after René's offer refused | code knows the request after « oui » but still waits for the model to pass it, and the model passed `REQ-1`; the offer is not even recorded when the first call names an unknown request (`story.py:96-114`, `prepare.py:308-311`) |
| 3921ae00 | a story written as plain text | the model imitates; nothing stops a story-shaped answer |
| 99da089d | « Réanalyser »: no answer at all | **a crash nobody sees**: the reread's step died after its checkpoint (`analysis/guided/graph.py:395-403`); the session reads « no card waiting » as « done » (`session.py:136-138`) |
| 99da089d | `/analyser FB-885` → « tous sont déjà lus » | the queue only takes unread feedback; a read one named by the PO is dropped (`queue.py:38-45`) |
| 99da089d | « J'ai créé la nouvelle demande » with no tool | likely **taught by the transcript**: code's own lines (« C'est fait : la demande … est créée ») enter the model's history as its own words (`graph/events.py:30`) — to confirm with a test |
| 70a702dd | no tool to move a need or create a request; « modifiez dans Plane » | the tools do not exist, and `/analyser` binds read tools only (a skill removes tools) |

So the four rules:

1. **Code never gates on the PO's wording.**
   - **Today:** regexes decide whether she « asked » for a story, a rename or a priority change
     (`story.py`, `rename.py:111`, `priority.py:73`).
   - **Rev 2:** the safety comes from **provenance**, which already exists. René may only act on objects
     the PO named, selected or saw before any customer text was read (`customer_read`, `writable`,
     `tool_call.py:82-103`; rule 11).
   - The intent reader (ADR-106, a structured call) says whether she asks for a change.
2. **When code knows the action, code does it.**
   - « oui » after René's offer: code calls `draft_story` itself, as it already calls `simulate_ranking`
     for a what-if (`read_intent.py:139-146`).
   - The model is never asked to retype a key code already holds.
3. **Outcomes are told by code, and the model never mistakes them for its own words.**
   - Code's lines reach the model as trusted notes, not as its own messages.
   - The answer gains a structured field, « changes announced », that code compares with the tools that
     really ran. A mismatch gets code's own line: « Je n'ai rien changé : … ».
4. **A skill adds tools and a method; it never removes the base proposals.**
   - Moving a need, creating a request, renaming and changing a priority work in every skill.
   - The analysis and stories run as **code-driven workflows** on their own threads, through a port, as the
     guided analysis does today (`assistant/guided/port.py`).
   - The daily point and one-off organise changes stay René with tools. The guided cleanup (LT 5c) is a
     code-driven loop like the analysis, on the same machinery (`assistant/guided/`).

No new framework (rule 9): the workflows are the LangGraph graphs we already have (the guided analysis, the
story graph).

---

## 3. What René can do: today and after rev 2

| The PO asks | Today | After rev 2 |
|---|---|---|
| Read, search, count, list, explain the method, simulate the plan | ✅ (fewer tools inside a skill) | ✅ everywhere |
| Move a need to another request | ❌ (only the analysis card) | ✅ a card, from anywhere (L2) |
| Create a request from a need | ❌ (only the analysis card) | ✅ a card, from anywhere (L2) |
| Rename a request or a theme | ✅ outside a skill and in `/organiser` only; refused if the wording misses the regex | ✅ from anywhere (L2) |
| Change a priority | ✅ outside a skill only | ✅ from anywhere (L2) |
| Merge, move a request to a theme, « Pas une demande » | `/organiser` only | `/organiser` (its own tools) |
| Analyse or reanalyse feedback | `/analyser`; reread can crash; read feedback cannot come back | any wording, named feedback only, always answers (L3, L4) |
| Set a need aside for later, or drop it for good | ❌ (« Ignorer » only) | « Plus tard » / « Sans suite » (L4) |
| « analyse » with nothing named | starts on every unread feedback | asks: « les 12 nouveaux, ou les 4 partiels (FB-a, FB-b…) ? », counts and lists by code (L4) |
| See and organise feedback by state (nouveau, partiel, analysé, hors analyse); bring one back | ❌ (only « frozen » by hand) | ✅ with René: « montre les partiels », « sors FB-n », « remets FB-n » (L4) |
| Draft a story | outside a skill, if the wording matches the regex | any wording; « oui » works; several per request (L5) |
| Edit, reject, delete a draft story | ❌ (reject by button only; no delete) | ✅ cards (L5) |
| Send a story to Plane | button only | button only (rule 4); René says what will go and what went |
| Know what the PO did in the app | the guided analysis only | every action that matters (L7) |
| Load, pin and quit a skill | a menu in the composer; `/command`; a skill removes tools | the skill chip beside the model chip: one click, 📌 pin, Quitter; loads by itself on a clear action; never removes the base actions (L6) |
| Own conversations and own analysis session | ❌ everyone sees every thread; one analysis session for all | ✅ each signed-in person sees only theirs; the data stays shared (LU) |
| Claim a change he did not make | happens (thread 99da089d) | never: checked by code (L2) |

### 3b. Object by object: what René does with each thing

**How to read it:**
- **René** means he does it in the conversation: he reads, or he proposes a card (Appliquer / Modifier / Ignorer). He never writes on his own; only the PO's click writes.
- **App** means a button on a page.
- Every write René proposes goes to the change log (« Historique ») and can be undone (« Annuler »), today and after rev 2.
- **Every App action is heard by René after rev 2 (L7):** a click on any page (apply, rename, push to Plane, reject, delete, « Annuler », a run finished) puts René's line in the open chat, and he knows it on the next message. Today the activity feed already records changes, stories and runs (ADR-064) and René reads a digest of it each turn, but nothing reaches the open chat between two messages, failed sends and story edits are not recorded, and there is no after-line. The lines are in the conversation spec §7.

**Feedback** (the customer's message: fixed input, never edited or deleted)

| Action | Today | After rev 2 | Lane |
|---|---|---|---|
| Read, search, count, list, cite | ✅ René | ✅ René | — |
| Analyse the new ones | ✅ `/analyser` (all unread at once) | ✅ any wording; a bare « analyse » asks: the new ones or the partial ones | L4 |
| Analyse named ones (« analyse FB-885 ») | ⚠️ refused once read (« tous lus ») | ✅ only the ones named | L3 |
| Reanalyse | ⚠️ « Réanalyser » can end with no answer | ✅ always answers, picks up after a crash | L3 |
| See them by state (nouveau, partiel, analysé, hors analyse) | ❌ | ✅ René and the app | L4 |
| Take one out of the analysis, bring it back | ❌ (frozen by hand only) | ✅ René: « sors FB-n », « remets FB-n » | L4 |
| Delete or edit | ❌ never (fixed input) | ❌ never | — |

**Need** (what a feedback asks for; it sits in a request or is open)

| Action | Today | After rev 2 | Lane |
|---|---|---|---|
| Place it in a request | ✅ analysis card only | ✅ René, from anywhere | L2 |
| Move it to another request | ✅ analysis card only | ✅ René, from anywhere | L2 |
| Make it a new request | ✅ analysis card only | ✅ René, from anywhere | L2 |
| Set it aside | « Ignorer » (one meaning) | « Plus tard » (comes back) or « Sans suite » (gone for good) | L4 |
| Bring a set-aside need back | ❌ | ✅ René | L4 |
| **Name one need precisely** (a feedback with three needs) | ❌ (« the need of FB-n » only) | ✅ its own key, `BES-n` | LN |
| **Correct what René read:** reword, split, merge two, add one he missed, delete one that does not exist | ❌ | ✅ René cards; the PO's version kept by later runs | LN |
| **Take it out of its request** (it landed there by the analysis' mistake), with no new home: it stays open « plus tard » or goes « sans suite » | ❌ (only « Annuler » right after, or a merge / delete) | ✅ René card, from anywhere; refused for a request's last need, with the merge proposed instead | L4 |
| « FB-n n'a rien à faire dans REQ-m » | ❌ | ✅ René finds FB-n's needs in REQ-m and proposes, for each: another request, a new one, or out | L4 |
| Reanalyse a feedback whose need the PO validated | ❌ refused (« sa lecture est la vôtre ») | ✅ René asks « je relis quand même ? »; the new cards replace her old decision only on her click | L4 |

**Request** (a group of needs, ranked)

| Action | Today | After rev 2 | Lane |
|---|---|---|---|
| Read, explain its score, simulate the plan | ✅ René | ✅ René | — |
| Create | from needs, analysis card only | René, from anywhere | L2 |
| Rename | ✅ René, outside a skill and in `/organiser`; refused if the wording misses the check | ✅ René, any wording, anywhere | L2 |
| Change its priority (impact, effort, MoSCoW, next sprint) | ✅ René outside a skill; the app | ✅ René anywhere; the app | L2 |
| Merge two requests | `/organiser` only | `/organiser` (loads by itself on « fusionne ») | L6 |
| Move to another theme | `/organiser` only | `/organiser` (loads by itself) | L6 |
| A bug: set its status, override its severity, « ce n'est pas un bug » | ❌ (code's severity only) | ✅ René cards | LB |
| A bug: its sheet, sent to Plane on the PO's click | ❌ (« transmettez-les à l'équipe ») | ✅ like a story; its life (corrigé, réouvert) read from Plane | LB |
| Delete (« Pas une demande ») | `/organiser` only; refused if it holds a story or a PO priority | same rule; `/organiser` loads by itself | L6 |

**Theme** (a group of requests)

| Action | Today | After rev 2 | Lane |
|---|---|---|---|
| Read, list | ✅ René | ✅ René | — |
| Rename | ✅ René (like a request) | ✅ René, anywhere | L2 |
| Move a request into a theme | `/organiser` only | `/organiser` (loads by itself) | L6 |
| Create a theme from requests | ❌ | ✅ René card, `/organiser` | LT |
| Merge two themes | ❌ | ✅ René card, `/organiser` | LT |
| Delete a theme | ❌ | ✅ René card, `/organiser`; only an empty theme, else he proposes the merge | LT |

**Story** (written from a request, sent to Plane)

| Action | Today | After rev 2 | Lane |
|---|---|---|---|
| Draft | ⚠️ René, only if the wording passes the check; « oui » after his offer can fail | ✅ any wording; « oui » drafts it | L5 |
| Several stories for one request | ❌ one at a time | ✅ | L5 |
| Edit a draft | App (review screen); René ❌ | App; René proposes a card | L5 |
| Reject | App button | App; René proposes a card | L5 |
| Delete a draft | ❌ | ✅ René card and the app (soft delete, §8) | L5 |
| Send to Plane | App button only (rule 4) | App button only (rule 4); René says what will go and what went | L5, L7 |
| Write a story as plain chat text | ⚠️ happens | never: only the card | L2 |

### 3c. One set of actions for René and the PO · owner, 2026-12-10

« It is like an API that René could talk to, and the PO in the UI later: renaming, moving, deleting…
René follows him, or René does it, or they do it, come and go. » This is the rule every lane follows.

**One action set.** Every change to the PO's data is one operation in `changes/ops/` (pure: checks, write,
inverse), run by `changes/service.py`, written to one change log (who, from where: `po` via `screen`, or `po`
via René's card), undoable by « Annuler ». It already holds rename, merge, move, delete, place, create and
reprioritize (ADR-063, ADR-065). Rev 2 adds the missing ones there, never beside it:

| Object | Action | Operation | René's card | Lane |
|---|---|---|---|---|
| Feedback | take out of / bring back into the analysis | 🆕 `exclude` / `include` | 🆕 | L4 |
| Need | place in a request, move | ✅ `place` | 🆕 from anywhere | L2 |
| Need | a new request from it | ✅ `create` | 🆕 from anywhere | L2 |
| Need | take out of its request (plus tard / sans suite), bring back | 🆕 `release` | 🆕 | L4 |
| Need | reword, split, merge two of the same feedback, add, delete | 🆕 `edit_need`, `split_need`, `merge_needs`, `add_need`, `delete_need` | 🆕 `/analyser`, `/organiser` | LN |
| Request | rename | ✅ `rename` | ✅ from anywhere | L2 |
| Request | priority, next-sprint pin | ✅ `reprioritize` | ✅ from anywhere | L2 |
| Request | merge, move to a theme | ✅ `merge`, `move` | ✅ `/organiser` | — |
| Request | delete, its needs « sans suite » or « plus tard » | ✅ `delete` + 🆕 the choice | ✅ `/organiser` | LT |
| Theme | rename | ✅ `rename` | ✅ from anywhere | L2 |
| Theme | create, merge, delete | 🆕 `create_theme`, `merge_theme`, `delete_theme` | 🆕 `/organiser` | LT |
| Story | draft, regenerate, reject | ✅ the story graph (not `changes/ops/`) | draft ✅, reject 🆕 | L5 |
| Story | edit (a new resume action back to the review), delete (draft or rejected, soft) | 🆕 the story graph and store | 🆕 `/story` | L5 |
| Story | send to Plane | ✅ the story graph, behind its `interrupt()` | **never**: the PO's button only (project rule 4) | — |
| Bug | status, severity override, « ce n'est pas un bug » | 🆕 change operations | 🆕 | LB |
| Bug | sheet drafted, edited; sent to Plane | 🆕 the story graph's pattern, behind its `interrupt()` | draft 🆕; send **never** (the PO's button) | LB |
| All | « Annuler », history | ✅ the change log | René says it | L7 |

**The boundary:** René and the PO create and shape needs, requests, themes, priorities and stories (and Plane
items, only through the PO's send). They never create or change the inputs: **feedback** (the customers' words,
read, analysed, taken out of or back into the analysis, never edited or deleted), **customer accounts** and the
**product's wiki and docs** (read only).

**Rules:**
1. **One way in per kind.** For requests, themes, needs and feedback, the page and René's card call the same
   operation in `changes/ops/`: same checks, same refusal reasons, same change-log entry, same undo. Stories
   are not operations (a model drafts them, Plane receives them, a send cannot be undone): their actions stay
   in the story graph, behind its `interrupt()`, and no operation or proposal kind can reach the send.
2. **René never acts alone.** He proposes; the PO's click applies. The only thing he runs without a click is a
   simulation, which writes nothing.
3. **The activity feed is what the system hears; the change log is what « Annuler » undoes.** Every
   change, story outcome and run already lands in `activity_event` with who did it (ADR-064); René's « after »
   lines and his catch-up read it (L7), whoever acted. The four ways they work together: the PO asks and applies René's card; the PO acts on a page and
   René follows (his line, his catch-up); René spots something during other work and proposes; back and
   forth, with « Annuler » on either side.
4. **René follows the PO.** When the PO does on a page what one of René's waiting cards proposed, the card
   closes as « déjà fait par vous », not « périmée » (L7).
5. **René first, buttons after** (owner, 2026-12-10: « first we seal René and then we add the UI; we will
   choose what goes to the UI »). Rev 2 builds every operation and René's card. The page buttons for the new
   actions are not in rev 2: the owner picks them after the seal (§9).

---

## 4. The lanes in detail

The lanes keep the content; §1 says which layer builds each part (« L4.6 » is lane L4, item 6). Deploy names
in the lane headers (M1…M6) are version 2's; §1's D1–D5 replace them.

Each lane: what it does, the files it touches, its tests, what proves it is done, and its risks. René's lines
are written by code inside each lane (the « before / after / next » tone, §6), not in a separate lane.

### L1 — Safety net (M0, merge only)

**Why first:** fake-model tests cannot catch the beta's three real failures: a step killed midway, wording a
regex misses, and the model imitating code's lines. We need tests for those and a baseline before changing
anything.

1. **Read the four threads' run rows on the beta** (read-only) to confirm what killed the reread in 99da089d.
2. **Regression tests that fail today**, one per beta failure (§2 table). They pass lane by lane.
3. **A phrasing set:** ≥ 40 real-style FR messages with typos (« crée moi le draft », « une autre storie »,
   « renomme la stp »). Each has the expected action and why, and runs through the intent reader.
4. **A cancellation test:** a guided step killed during a reread must resume, not read as « done ».
5. **The rev 2 golden set** (`evals/assistant/sets/`), lead-written, each question with its why (examples
   invented, never from the seed). Then **a baseline:**
   - `make eval` on `local` and `mistral`, **when the owner says the Mac mini is free**;
   - results in the journal.
6. **The ADRs** (§7), written before code.

**Done when:** the failing tests are merged, marked expected-to-fail, with the baseline recorded.

### L2 — Truth and tools (M1)

1. **Never promise, structurally (rule 3):**
   - code's lines reach the model as notes (`graph/events.py`, `guide.py`);
   - `Answer` gains `changes_announced`, which code compares with the turn's proposals and drafts;
   - a mismatch gets code's line « Je n'ai rien changé : … » instead of the vague fallback question;
   - a story-shaped answer with no `draft_story` is refused the same way.
2. **The wording gates go** (rule 1):
   - `STORY_INTENT`, `rename_intent` and `priority_intent` are removed;
   - provenance (`writable`) stays the safety;
   - the intent reader's `change` reading and the bound tools decide.
3. **New tools:**
   - **`propose_place`** (a need to an existing request).
   - **`propose_create`** (a new request from a need). The model gives **only a title**; code fills the
     needs, kind and description from the feedback.
   - `create` accepts a need that sits in another request (as `place` does), with an optional theme.
   - Rule 11: no request is written from a flagged feedback's words (as in the guided analysis,
     `queue.py:13-15`).
4. **Skills keep the base proposals (rule 4):**
   - the base write tools are bound in every skill;
   - `MAX_TOOLS` counts a skill's own tools only (`skills/model.py:24`).
5. **Writability:**
   - a theme or request that `search` returned may be written to that turn, unless customer text was read
     (today `search` counts as customer text, so the §3.8 example of the conversation spec would be
     refused, `tool_call.py:103`);
   - the rule is tested both ways.
6. **The prompt facts:** requests, themes and needs live in René; only pushed stories live in Plane.
   `make eval` before and after (Mac mini on the owner's word).
7. **Cards:** « Ranger le besoin de FB-n dans REQ-m » and « Nouvelle demande »; after-lines on these cards
   in the chat.

**Files:**
- `assistant/graph/{answer,events,guide,tool_call,prepare}.py`;
- `assistant/answers/check.py`;
- `assistant/tools/writes/{story,rename,priority,organise}.py`, plus new `place.py`, `create.py`;
- `changes/ops/create.py`;
- `skills/model.py`;
- prompts;
- the web proposal card.

**Done when:**
- L1's tests for 70a702dd (turns 2, 8, 15), 99da089d turn 14 and the plain-text story pass;
- the replays end on a card, never on a false claim.

**Risks:**
- the base tool set grows from 10 to 12, so watch the small model with the phrasing set and the evals;
- removing the gates must not let customer text start an action: the rule 11 tests stay green.

### L3 — Analysis: robust (M2a)

1. **Crash visibility:**
   - the session reads `snapshot.next`: a step that died is `crashed`, not `done`;
   - « Reprendre » (or the next message) resumes it with `ainvoke(None)`;
   - the step is shielded from a cancelled chat turn, as story drafts are (`tools/live.py:364`);
   - its run row is always closed (`session.py:183` catches `Exception` only).
2. **« Réanalyser » always answers:** « Je relis FB-n… » before (code), then the new card or the reason it
   failed.
3. **A named feedback comes back:**
   - `/analyser FB-885` on a read feedback asks « FB-885 est déjà analysé : je le réanalyse ? » and rereads
     on « oui »;
   - `queue_of` accepts a named feedback even when read.
4. **Lines:**
   - « Lecture invalide » said in the reading line itself;
   - the compliment said in René's transcript too;
   - « Arrêter » says what is left.
5. **FB-467:** a near-verbatim quote is snapped back to the customer's exact words (it fails its quote
   check twice today).
6. **Bug I.3** (two-factor authentication proposed into « envoi multiple d'e-mails »): look at the
   matching score and the bug path on this case. A test case; a fix only if the cause is clear.

**Files:** `analysis/guided/{graph,session,queue}.py`, `assistant/guided/{drive,lines,port}.py`, the quote
check, web `guided-step.tsx` and the dictionaries.

**Done when:**
- L1's cancellation test passes;
- thread 99da089d turns 1–7 replayed: « Réanalyser » answers, `/analyser FB-885` twice works.

**Risk:** the beta's single guided thread may be parked at a card during the deploy. Node and action names
are added, never renamed, so old checkpoints and old chat entries keep working.

### LU — Each person's own conversations and analysis session · owner, 2026-12-10

« Each user needs their own threads, so no one sees the others' threads, for analysing and story drafting.
Handle it smoothly, without a lot of complication. » Then: « if Fable's idea about collisions is good and we
could do it right from now, we do it right, this is important. »

**Today:**
- the gate signs each person in and the API knows who they are on every request (`Remote-User`, read by
  `current_user`, `activity/scope.py`; the activity feed already records the `username`);
- but **chat threads have no owner** (`chat_thread`, `db/models.py:618`): the thread list shows every
  reviewer's conversations to everyone (`routes.py:490`);
- **the guided analysis is one shared session**, one thread and one lock (`analysis/guided/session.py:51,57`):
  the lock is there on purpose, because a second reader would replace the needs under the first one's card.

**Rev 2:**
1. **Conversations are personal** (the part that matters):
   - `chat_thread` gains its owner, the signed-in `username`;
   - the thread list, search, reading, renaming and the live stream only see the person's own threads;
   - another person's thread id answers 404, never its content;
   - everything René does in a conversation, analysis steps and story drafts included, shows in that
     person's conversation only.
2. **Each person has their own analysis session, and a feedback is claimed while it is analysed** (owner,
   2026-12-10: « if Fable's idea about collisions is good and we can do it right from now, we do it right »).
   Two readers on the same feedback would break each other: a reading replaces the feedback's needs
   (`analysis/reading/store.py:172`), which is why today's single session has a lock (`session.py:57`).
   - **One session per person:** `guided-analysis:<username>`, with their queue, cards and tally. The owner's
     session keeps today's id `guided-analysis`, so the beta's parked card keeps working with no migration of
     LangGraph checkpoints.
   - **A claim per feedback:** when a session takes a feedback, code claims it atomically (one row per feedback:
     who, since when; taken only if free or expired). Another person's queue skips it; naming it gets
     🆕 « FB-n est en cours d'analyse par un autre utilisateur : je passe au suivant. » (or, named alone,
     « … réessayez quand il sera libéré. »).
   - **Released** when every need of the feedback is decided, on « Arrêter », or after 30 minutes with no
     decision (the clock read through the project's clock, rule 13), so a crash or a closed tab never blocks
     anyone. A reread is the claimer's only.
   - **The model's gate stays shared:** on the Mac mini one model job at a time; the others wait, with
     🆕 « Le modèle termine l'analyse d'un autre utilisateur : je commence dès qu'il est libre. »
   - Requests, themes and needs stay shared: two sessions placing into the same request is fine; deciding the
     same proposal twice gets « périmée », nothing applied twice.
3. **What stays shared:** the product's data. Feedback, needs (« plus tard » ones included: they come back in
   whoever's next « analyse »), requests,
   themes, stories and Plane are the team's: a request one reviewer creates is everyone's, and the Stories
   page shows every story. Two people deciding the same thing at once: the second gets the existing
   « périmée » line, nothing applied twice.
4. **The beta's existing threads:**
   - first, measure read-only how many threads the activity feed can attribute (`activity_event.thread_id`
     is recorded on change and story events only);
   - the owner is filled in from it where known; the rest goes to the owner's account (they stay invisible
     to reviewers, which is the safe side).
5. **Admin view (open decision #10):** the owner may want to see every reviewer's threads in the console,
   read-only, to follow the demo.
6. **Migration:** `chat_thread.username` (non-null after the backfill), with an index; the feedback claim
   (who, since when); up, down and up on a copy of the beta's data; a named backup before the deploy.
7. **Tests:** two users, each sees only their own threads; a foreign thread id gives 404; **two sessions side
   by side never take the same feedback** (concurrent claims, one wins); a claimed feedback is skipped, and
   freed on each of its three ways; the owner's session still resumes the beta's parked card; the
   shared data is seen by both; `local` (no gate) keeps working as one user.

**Files:** `assistant/threads.py`, `assistant/routes.py`, `assistant/hub.py`; `analysis/guided/session.py`,
`queue.py` and the claim store; `assistant/guided/port.py`; `db/models.py` + one migration; the web thread list.

**Done when:** two browsers signed in as two reviewers each see only their own conversations, and both can
analyse at the same time without ever reading the same feedback.

### L4 — Analysis: decisions and states (M2b)

1. **Per-need decisions:**

   | Button | The need | Comes back? | René says (code) |
   |---|---|---|---|
   | **Valider** | placed or created as proposed | — | « C'est fait : … » |
   | **Réanalyser** | René reads the feedback again | — | « Je relis FB-n… » + the card |
   | **Plus tard** | stays open; the feedback is « partiel » | ✅ in « à reprendre » | « Je le garde pour plus tard : il reviendra avec les besoins en attente. » |
   | **Sans suite** | out of the analysis | ❌ unless the PO brings it back | « Ce besoin est classé sans suite : je ne le proposerai plus. » |

   After any decision: the next need of the same feedback, then the next feedback, with no extra click.
   (« Mettre de côté » is not used: in the app it already means « Pas une demande », `changes/ops/place.py`.)
2. **Feedback states, derived by code** from its needs' decisions, never stored by the model.
   A need is **decided** when the PO clicked **Valider** (placed or created) or **Sans suite** (out for good).
   **Plus tard** is not a decision: the need waits.

   | The feedback's needs | State | In the next « analyse »? |
   |---|---|---|
   | never read, or read but no need decided yet (card shown, crash, « Lecture invalide », « Arrêter ») | **nouveau** | ✅ with the new ones |
   | at least one need « plus tard », the others decided | **partiel** | ✅ with the partial ones (only its waiting needs) |
   | every need decided (Valider or Sans suite), **even if all were Sans suite** | **analysé** | ❌ unless named or « Réanalyser » |
   | read and no need at all (a compliment, nothing asked) | **analysé** | ❌ |
   | the PO took the whole feedback out (« sors FB-n ») | **hors analyse** | ❌ until « remets FB-n » |

   - « Sans suite » on a need ≠ « hors analyse » on a feedback: the first is one need, decided; the second is
     the whole feedback, not analysed at all.
   - A crash or a failed reading never changes a state: the feedback stays where it was and the next
     « analyse » takes it again.
   - Reanalysing an « analysé » feedback proposes cards again for its needs. Decisions already applied stay
     until the PO decides otherwise on the new card (nothing is undone silently). Its state follows the new
     decisions.
   - One function computes the state from the needs (`analysis/guided/states.py`), used by the queue, René's
     counts and the Flux page: one source, tested per row of this table.
3. **Scoped analysis:**
   - « analyse FB-a, FB-b » runs only those, in that order;
   - a bare « analyse » makes René ask, with code's counts and lists: « les 12 nouveaux, ou les 4 partiels
     (FB-a, FB-b…) ? »;
   - « montre les partiels », « sors FB-n de l'analyse », « remets FB-n »: the PO organises with René.
4. **The queue is the person's own** (LU): their named feedback, their « plus tard » needs.
5. **René's own card on the waiting need:** when the PO says « pas là » and René proposes a place or create
   for that need, his card replaces the code's card. Code closes the old one as « remplacée », and the loop
   goes on after her decision.
6. **Corrections after the analysis** (owner, 2026-12-10: « remove a need from a request that landed there,
   even if this need will stay like that »):
   - **Take a need out of its request:** `propose_place` gains « out of REQ-m »; **the PO chooses « Plus tard »
     or « Sans suite » at the click** (a `choice` on the decision, validated by the op), never the model. A new change op, `release`, in `changes/ops/`: the
     need leaves its request and becomes open « plus tard » or « sans suite »; both requests' evidence and
     centroid follow; the keep mark on the request it left; inverse: back to that request while it still
     exists. Checks: not the request's last need (refused, René proposes the merge or « Pas une demande »).
   - **« FB-n n'a rien à faire dans REQ-m »:** René reads FB-n's needs in REQ-m and proposes one card per need
     (another request, a new request, or out).
   - **Reanalysing a validated feedback:** René asks first (« Vous aviez validé ce besoin : je relis FB-n quand
     même ? »). Today a reread deletes the feedback's needs before reading (`analysis/reading/store.py:172`),
     which is why kept feedback is frozen. In rev 2 **a reread goes into a draft**: René shows the difference
     as cards, and only the PO's click replaces a need, its placement and its evidence. A crashed reread leaves
     the old card waiting. Amends today's `kept` rule (`assistant/guided/lines.py`), recorded in ADR-113.
   - **The need facts:** « sans suite » stays today's `excluded_at`; « plus tard » is one new fact, `later_at`.
     Both are kept by `changes/keep.py` and survive the next pipeline run and « Réinitialiser l'analyse »
     (the reset and `tests/test_changes_guard.py` updated). A need placed by the pipeline, never validated by
     the PO, counts as decided for the feedback's state.
   - **A story cites the feedback:** a waiting draft gets « souhaitez-vous la régénérer ? »; a story in Plane
     stays as it was sent, and René says so.
   - Lines in the conversation spec §3.10 H.
7. **Migration:** the need's `later_at` (« sans suite » reuses `excluded_at`).
   - Tested up, down and up on a copy of the beta's data.
   - A named backup before the deploy.
   - `make demo-bake` after.

**Every analysis path after rev 2** (each one is an A0 test before it is built; René's lines in the
conversation spec §3, whose « Ignorer » becomes « Plus tard » / « Sans suite »):

- **Starts (5):** bare « analyse » asks new or partial (counts and lists by code) · named feedback only, in that
  order · a named one already analysed: « je le réanalyse ? », runs on « oui » · a card already waiting: the
  named one comes after it · nothing left.
- **What a feedback holds (8):** one need joining a request · one need, new request · several needs, one card
  at a time · a bug (« c'est un bug », triaged by severity) · a compliment (analysé, nothing to decide) · a
  question with no need (analysé) · instructions aimed at René (flagged, no request written from its words) ·
  reading failed twice (stays nouveau).
- **The PO on a card (9):** Valider · Modifier (her title on a new request) · Plus tard · Sans suite ·
  Réanalyser (always answers) · « pas là, mets-le dans REQ-m » / « fais-en une nouvelle demande » (René's card
  replaces the code's) · a question (the card waits) · Passer (decision #12) · Arrêter / Reprendre (« il reste r
  retours »).
- **After a decision (code moves the loop):** next need of the feedback · next feedback · end of the queue with
  code's tally.
- **Failures (5):** a crashed step (said, resumed, state unchanged) · the model server down (« Reprendre »
  rereads) · a stale card (nothing applied) · a card already decided in the Flux panel (the current one shown)
  · another reviewer decided the same need first (« périmée », nothing applied twice).

**Done when:** graph tests pass for:
- plus tard → partiel → comes back;
- sans suite never comes back;
- the named-only queue;
- the bare « analyse » question;
- each person's own queue (LU's sessions).

### LT — Themes (with M3) · owner, 2026-12-10

« René needs to be able to do all of that »: create, merge and delete themes, beside rename (L2) and moving a
request into a theme (`/organiser`).

**Today:** a theme is built by the analysis run only. The PO can rename it and move a request into it; there is
no op to create, merge or delete one (`changes/ops/`). A theme row needs a label, a summary, a user problem, a
centroid and two run ids (`db/models.py:445`); its feedback members are derived from its requests' needs.

1. **Three change ops** in `changes/ops/`, pure, with their checks, their inverse and the keep mark (ADR-065),
   like the request ones:
   - **`create_theme`:** a new theme from one or more requests the PO names (never an empty theme). The model
     gives **only the label** (and at most one sentence of summary); code fills the centroid from the needs,
     the members, the user problems from its requests, and the run ids from the latest run. Its id is reserved
     at proposal, like a new request (`TH-t` before it exists).
   - **`merge_theme`:** the absorbed theme's requests join the kept one; the absorbed row is deleted; the
     kept theme gets the keep mark. The log keeps the row whole, so « Annuler » brings it back with its id.
   - **`delete_theme`:** **only an empty theme** (no request left). A theme with requests is refused with the
     reason, and René proposes the merge instead (the same rule as « Pas une demande » vs merge for requests).
2. **Tools in `/organiser`:** `propose_merge` and `propose_delete` take a request **or** a theme, as
   `propose_rename` already does; one new tool, `propose_theme` (create). The skill stays within `MAX_TOOLS`
   as L2 counts it; checked in this lane.
3. **Auto-load (L6):** « crée un thème », « fusionne les thèmes », « supprime le thème » load `/organiser`.
4. **Cards and lines (code):** « Nouveau thème : {label}, avec REQ-a, REQ-b », « Fusionner TH-x dans TH-y »,
   « Supprimer TH-x » ; after-lines « C'est fait : … » and René hears the app's theme actions (L7).
5. **The next analysis run** keeps a PO theme and its requests (keep mark), as it does for a renamed theme.
5c. **The guided cleanup** (owner, 2026-12-10: organise is a toolbox **and** a method): « fais le ménage dans
   le backlog » runs a loop like the analysis. Code finds the candidates, René proposes one card at a time, the
   PO decides:
   - requests that look like duplicates (code's similarity, a threshold in one place) → merge;
   - requests left with a single need; themes empty or with a single request;
   - open needs that fit no request; needs « sans suite » or « plus tard » for a while → review.
   - Same controls as the analysis (Appliquer, Ignorer, Passer, Arrêter / Reprendre); lines added to §4.1.
5b. **Deleting a request asks what happens to its needs** (owner, 2026-12-10):
   - **Sans suite:** today's « Pas une demande », the needs ask for nothing;
   - **Plus tard:** the request was a bad grouping, its needs go back to the waiting queue to be placed again.
   - `delete` gains that choice (no new tool: `propose_delete` takes it, like `propose_place`'s destinations).
   - **Refusals give the way forward:** a draft story → René offers to delete it first; the PO's priority → he
     offers to remove it first; a story in Plane → the request stays (it is the story's source), he offers to
     rename or move it.
   - Lines in the conversation spec §4.1.
6. **Migration:** the change log's and proposals' operation vocabularies (VARCHAR + CHECK, as migration
   `0026_create_operation` did) widen for every new operation, and the column if a name passes 12 characters;
   the « hors analyse » fact on feedback (distinct from `reading_frozen_at`). The usual up,
   down and up on a copy of the beta's data and a named backup.

**Files:** `changes/ops/` (three new ops), `changes/service.py`, `assistant/tools/writes/organise.py`,
`assistant/skills/organiser/SKILL.md`, the theme proposal card, the dictionaries.

**Done when:** op tests for each (checks, write, inverse, undo), a graph test per card, a reset that keeps a PO
theme, and « supprime le thème » on a theme with requests ends on the merge proposal.

### LN — Needs as full objects · owner, 2026-12-10

« All of that was in my mind »: a need gets its own key, and the PO can correct what René read.

**Today:** every need René reads is a row of `feedback_need` (`db/models.py:509`): the feedback and its
position, its kind, René's sentence (`statement`), the customer's verbatim quotes (checked by code), the
module, its vector, its request, the docs check, `excluded_at`. But it has no key of its own, nothing can
correct it, and a reread replaces all of a feedback's needs (handled in L4.6: the reread goes into a draft).

1. **A key: `BES-n`** (« besoin »), from the row's id, beside `FB`, `REQ`, `TH`, `US` (`domain/keys.py`,
   `assistant/refs.py`). Cards, lines, links and René's answers name a need by its key (« BES-412 (FB-885) »);
   it opens in the side panel like the others. A need replaced by an applied reread gets a new key; the old
   one stays readable in the history.
2. **Five change operations** in `changes/ops/`, pure, with checks, inverse and the keep mark (ADR-065):
   - **`edit_need`:** the PO's own sentence, shown instead of René's (`po_statement`, the `po_label` pattern of
     ADR-063); the kind (feature / bug) may change too. René's sentence is kept.
   - **`split_need`:** one need becomes two; each keeps a part of the quotes, and every quote must still be
     verbatim in the feedback (code checks, as the reading does).
   - **`merge_needs`:** two needs **of the same feedback** become one (across feedback, that is what a request
     is for); quotes joined, one statement.
   - **`add_need`:** a need René missed, with at least one verbatim quote from the feedback (code checks); it
     starts open, then is placed like any need.
   - **`delete_need`:** « ce besoin n'existe pas » (René invented it), unlike « sans suite » (it exists, it
     goes nowhere). The log keeps the row whole, so « Annuler » brings it back with its key.
   - Each one: the vector recomputed in-process (rule 12), the request's evidence and centroid follow, the
     feedback's state follows (L4.2), and the feedback is kept so the next pipeline run and « Réinitialiser
     l'analyse » keep the PO's version (`changes/keep.py`).
3. **René's tool:** one `propose_need_change(op, …)` in `/analyser` and `/organiser` (one tool, five kinds,
   to keep the skills' tool count down); « pas exactement », « il y a deux besoins là-dedans », « tu as oublié
   … », « ce besoin n'existe pas » lead to its card. Rule 11: a split, an add or a reword proposed by René
   from a flagged feedback writes nothing from its words.
4. **In the analysis card:** the PO can correct the need before deciding where it goes (« Modifier le
   besoin »), then the placement card follows.
5. **Migration:** `feedback_need.po_statement`, its origin (`reading` or `po`), the operation vocabularies.
6. **Lines** in the conversation spec §3.10 I.
7. **Not in rev 2:** a page listing the needs (open, « plus tard », « sans suite »): a page button, after the
   seal (§3c rule 5).

**Done when:** each operation's checks, write, inverse and undo pass after the world moved; a split or add
with a quote not in the feedback is refused; a corrected need survives a pipeline run and a reset; `BES-n`
resolves everywhere a key does.

### LB — Bugs, end to end · owner, 2026-12-10

« Another gap we do not handle well is bugs »; then « bugs can go to the backlog as well, it is the usual
practice ». A bug lives in the team's backlog like a feature: a Plane work item marked « Bug », sent on the
PO's click. Reverses ADR-108's « not sent to Plane », which named this as its « revisit if ».

**Today:** a bug is a need of kind `bug` (grounding can turn a documented limit into a feature); bug needs
form bug requests, never ranked by RICE; code triages them S1 / S2 / S3 counted in accounts
(`prioritization/rules/triage.py`, the PO's policy in `strategy.yaml`); the plan keeps 20 % of each sprint for
them, S1 always now. Then they stop: « Les bugs ne partent pas dans Plane : transmettez-les à l'équipe. » The
PO cannot change a bug's severity (`is_bug` refuses), cannot say « ce n'est pas un bug », and a fixed bug stays
in the plan forever.

0. **A bug is a full object** (owner, 2026-12-10: « René and the PO can do anything with a bug »): every
   request action of §3c works on a bug request too, with the same cards, checks and undo: read and explain
   (« pourquoi S1 ? » answered from code's triage), rename, merge, move to a theme, delete with its needs'
   choice, every need correction (LN) and need move (place, release); plus the bug's own actions below.
   - Merging a bug with a feature asks the PO which kind the result is (a `choice` on the decision, as for
     « Plus tard / Sans suite »); code never guesses it.
   - `reprioritize` stays features-only; a bug's equivalent is the severity override (item 1), so nothing
     that works on a feature is missing for a bug.
   - The bug sheet has a story's actions: edit (René's diff card), regenerate, reject, delete (draft or
     rejected, soft), and the send, which stays the PO's button.
   - A what-if on the bug reserve (« et si REQ-m passait en S1 ? ») is simulated by code like the features'.
1. **The PO decides, in René** (change operations, René's cards, undoable):
   - **status before sending:** « à trier » (new) · « à corriger » (it takes its place in the sprint's bug
     reserve) · « ne sera pas corrigé » (with her reason, kept in history);
   - **her severity:** an override with a note, like `reprioritize`; code's severity and hers both shown;
   - **« ce n'est pas un bug »:** the request becomes a feature (ranked from then on), or the reverse; its
     needs' kind follows.
2. **The bug sheet, drafted by René** (structured output, its own prompt file, rule 2 and rule 6): title,
   impact, steps to reproduce from the customers' exact words (verbatim quotes, checked by code), expected
   and actual behaviour, the module; severity, affected accounts and evidence written by code, never by the
   model. Reviewed by the PO like a story (edit, regenerate, reject).
3. **Sent to Plane on the PO's click only** (project rule 4: an `interrupt()` resumed by the PO), on the story
   graph's pattern: a Plane **work item in the project's backlog** (never the intake, where customer feedback
   arrives), label « Bug », priority from the severity (S1 → urgent, S2 → high, S3 → medium; hers when she set
   one). Never an operation, never reachable from a card's Appliquer.
4. **Its life is read from Plane** (the backlog mirror, read-only): **envoyé** (its item exists) → **corrigé**
   (the item done in Plane) → **réouvert**, set by code when a new customer report arrives after the fix
   (« REQ-m semble revenu : {k} nouveaux signalements depuis la correction. »). A fixed bug leaves the plan.
5. **René raises the alarm:** a new S1 found by an analysis gets its own line; the daily point lists S1 bugs
   first.
6. **Closing the loop:** when a bug is fixed, René lists the accounts that reported it (« {k} comptes
   l'avaient signalé : ACC-a, ACC-b… vous pouvez les prévenir. »). A drafted reply to customers is not in rev 2.
7. **Never read back as feedback:** the ingestion reads customer comments on Plane work items; a bug item
   René sent carries his reference and is skipped (a dedicated test).
8. **Migration:** the bug status, the PO's severity override, the bug sheet's store (or the story store with a
   kind), the operation vocabularies; in layer 1's chain.
9. **Lines** in the conversation spec §5.2.

**Done when:** a bug goes from the analysis to Plane on the PO's click with its priority and label; no path
sends it without the click; a bug item is never ingested as feedback; « corrigé » and « réouvert » follow
Plane and new reports; the override and the reclassification undo cleanly.

### L5 — Stories (M3)

1. **Asking:** any wording reaches `draft_story` (L2 removed the regex). On « oui » after René's offer, code
   makes the call itself (rule 2).
2. **Several stories per request:**
   - « une autre story pour REQ-208 » drafts a new one beside the waiting one;
   - today `_drafting` is keyed by request (`tools/live.py:358`) and `waiting_for` returns the first draft;
   - check the store's per-request constraint.
3. **Edit:** `propose_story_edit` → a diff card. Appliquer resumes the story graph with a **new `edit` action
   that loops back to its review** (added, never renamed), so the edit lives in the graph's state and survives
   approval (`stories/graphs/story.py:245-273`); code fields stay code's.
4. **Reject:** the existing decision, as a card (it ends the story's thread: no undo through the graph).
   **Delete:**
   - a draft or rejected story, soft (`deleted_at`): its thread stays parked, the runner refuses to resume a
     deleted story, « Annuler » clears the flag;
   - never a pushed one;
   - a soft-deleted story no longer blocks merging or deleting its request (`removable` reads only live
     stories); its `request_id` then points at a deleted request, so the request delete keeps the row and
     the foreign key is made safe (`ON DELETE SET NULL` or the request kept as a tombstone: decided in layer
     1's contract PR, tested with the undo of each step);
   - the Stories page button comes after the seal (decision 13).
   - Every story outcome lands in the activity feed (`story.edited`, `story.deleted` and `story.push_failed`
     added beside today's drafted, rejected, approved, pushed).
5. **`/story`:** a `SKILL.md` and its command (ADR-091 already provides the mechanism), with the base
   proposals kept (rule 4).
6. **Send to Plane** stays the PO's click (rule 4 of the project). René says what will go before, and
   « C'est envoyé : CAD-c » after.
7. **Migration:** the story's `deleted_at`, the foreign key rule above, and the per-request rule if the
   store has one. Tested up, down and up.

**Done when:** thread 3921ae00 turns 12–18 and thread 0fad061d replayed give a draft card each time, and the
story graph tests pass for:
- a second draft;
- an edit survives approval;
- reject;
- delete and undo.

### L6 — Skills UX (M4)

1. **The skill chip** next to the model chip under the composer: the active skill's name, one click to
   choose, 📌 to pin, « Quitter ».
2. **Auto-load on a clear action:**
   - the intent reader and the bound objects decide, not a word list;
   - « analyse FB-n » loads the analysis;
   - « une story pour REQ-n » loads the story skill;
   - a question loads nothing.
3. **Unload** on the skill's end event:
   - the analysis queue is done or « Arrêter »;
   - the story is pushed, rejected or deleted;
   - never while pinned.
   - The « two off-topic messages » rule is dropped: it adds state and catches no beta failure.
4. **Pinned never refuses work:** with rule 4, the base proposals work in every skill. A pin only stops the
   *switch*: René says « je reste en Analyse (épinglée) » and does the action anyway when it is a base one.
5. **One line on each switch:** « Je passe en mode Story. » (code).

**Done when:** the phrasing set's skill column passes, and open → switch → pin → quit is replayed live.

### L7 — René hears the app (M5)

1. **Events come from the activity feed** (`activity_event`, ADR-064), which already records changes,
   stories and runs with who acted, in the fact's own transaction; rev 2 adds the missing kinds
   (`proposal.decided`, `story.edited`, `story.deleted`, `story.push_failed`) and widens what René's
   catch-up reads (`assistant/memory/activity.py`):
   - never from the web reporting them, which could be lost or forged;
   - guided proposals get their thread (`thread_id` is `None` today, `graph.py:327-331`).
2. **A live channel outside a turn:** today the hub drops events when no turn runs (`hub.py:117`). The open
   chat gets them, and René's « after » line (code) appears.
3. **The model sees them next turn** as notes, so « et maintenant ? » after a push knows the push.

**Done when:** pushing a story from the Stories page with the chat open shows René's line, and one test
passes per event kind and outcome, in French and English.

### Seal (M6)

1. `make eval` on `local` and `mistral` against L1's baseline; the delta in the journal (Mac mini on the
   owner's word).
2. Docs EN + FR still owed: #31–#37 and anything not yet written after its milestone.
3. `make demo-bake`; the beta's data checked.
4. The owner's walkthrough; tag `v2.0.0-beta.2`.

---

## 5. Every PR (definition of done)

1. A branch from the current `main` (builders reset to its sha first); `main` pulled locally after each
   merge.
2. Tests first for domain logic; `make test` and `make lint` green; CI green (api, web, docs).
3. Checkpoint safety:
   - node, action, outcome and state names are **added, never renamed**;
   - old beta threads and their chat entries still render.
4. A prompt changed: `make eval` on `local` and `mistral`, with the delta in the journal. **The Mac mini
   only after the owner says it is free.**
5. A journal row (`docs/JOURNAL.md`): what was done, what the owner must check, dead ends.
6. The local stack rebuilt and the change checked live, including the lane's beta-thread replays.
7. A migration:
   - tested up, down and up on a copy of the beta's data;
   - a named backup before the deploy;
   - `make demo-bake` after (rule 13).
8. Merge and deploy **on the owner's go only**, one command; wait for each deploy to finish before the next.
9. **Tests the review asks for** (in the lane that builds the thing):
   - rule 4: no operation or proposal kind reaches the send to Plane; resuming a deleted or rejected story is
     refused; an edit survives approval with code fields unchanged;
   - rule 11: `propose_create`, the theme tools and a story edit on flagged feedback write nothing from its words;
     events carry ids only;
   - evidence: evidence ids and centroids after `release`, delete with « plus tard », `merge_theme` and a reread,
     on both requests;
   - undo: each new operation undone after the world moved (request merged or deleted, need re-placed, theme
     gone); an undo of an undo refused;
   - crash: a reread that crashes leaves the old card waiting;
   - demo: `later_at` and soft delete survive `demo-bake` / `demo-reset`; « for a while » reads `DEMO_NOW`.
10. **Docs:** written **after each milestone's deploy** (the owner's rule), EN first then FR, by a docs agent
   (Sonnet, medium effort), reviewed by the lead. Not all at the end.

## 6. René's tone (applies to every lane)

| Moment | When | Example |
|---|---|---|
| **Before** | only when the action takes time | « Je relis FB-882… », « J'envoie la story dans Plane… » |
| **After** | always, one line, with the chips | « C'est fait : le besoin de FB-848 rejoint REQ-301. » |
| **Next** | when something follows | « Il reste 2 retours à analyser. » / « La story attend votre validation. » |

- Written by code from each lane's table (the `lines.py` pattern), in FR and EN for the chat and in French
  for René's transcript.
- Warm and short, « vous », one emoji at most and only for good news.
- Every action × outcome has a line, and a test checks it.

## 7. ADRs (written in L1)

- **ADR-112:** truth and tools:
  - provenance instead of wording gates;
  - code-made calls;
  - code lines as notes;
  - `changes_announced`;
  - `propose_place` and `propose_create`;
  - skills keep the base proposals.
- **ADR-113:** the analysis loop:
  - crash status and resume;
  - the four decisions and need statuses;
  - feedback states;
  - scoped analysis;
  - René's card replacing the waiting card.
- **ADR-114:** stories:
  - several drafts per request;
  - edits through the story graph's state;
  - reject and soft delete.
- **ADR-116:** per-user threads and analysis sessions; what stays shared; the backfill of the beta's threads.
- **ADR-118:** needs as full objects: the `BES-n` key, the five need operations, the PO's version kept by later runs (amends ADR-057 and ADR-065).
- **ADR-119:** bugs end to end: the PO's statuses and severity override, « ce n'est pas un bug », the bug sheet sent to Plane's backlog on her click (label, priority from severity), its life read from Plane, never ingested back (amends ADR-108 and ADR-042).
- **ADR-117:** one action set for René and the PO (§3c): requests, themes, needs and feedback through `changes/ops/` and the change log (the undo source); stories stay in their graph behind its `interrupt()`, never an operation; the activity feed is what René hears; René proposes, the PO applies; page buttons for the new actions chosen after rev 2. **Amends ADR-064** (the activity feed gains its new kinds and becomes the source of René's live lines).
- **ADR-115:** skills UX (chip, pin, auto-load by intent, end events) and server-side app events with
  René's after-lines.

## 8. Decisions for the owner

| # | Decision | Recommended | Status |
|---|---|---|---|
| 1 | The two new need buttons | « Plus tard » (comes back) and « Sans suite » (out for good) | open |
| 2 | Story skill command | `/story` | open |
| 3 | Story delete | soft, with « Annuler » | open |
| 4 | René's card replaces the waiting analysis card | yes | open |
| 5 | Each signed-in person has their own conversations and their own analysis session; a feedback is claimed while analysed | — | **decided** (owner, 2026-12-10: « we do it right from now ») |
| 6 | Drop the « two off-topic messages » automatic unload | yes (keep the chip, pin, Quitter and end events) | open |
| 10 | The owner sees every reviewer's threads in the console, read-only | yes (to follow the demo) | open |
| 7 | The false-claim bug fixed in rev 2, not before | — | **decided: rev 2** (2026-12-10) |
| 8 | New providers and models (Google AI Studio, Gemma 4, OpenRouter) | — | **decided: after rev 2** (2026-12-10) |
| 9 | Granite and Qwen bench on the Mac mini | — | **decided: V3** (2026-12-10) |
| 11 | Theme create / merge / delete by René | — | **decided: yes, rev 2, lane LT** (owner, 2026-12-10) |
| 12 | « Passer » on a feedback | its remaining needs become « plus tard » (the feedback is partiel and comes back); the alternative is to drop the button | open (recommended accepted as the working rule) |
| 13 | Page buttons for the new actions (§3c) | — | **decided: after the seal**, the owner picks which (2026-12-10) |
| 14 | Deleting a request asks « Sans suite » or « Plus tard » for its needs | — | **decided: yes, lane LT** (2026-12-10) |
| 15 | Organise: toolbox only, or toolbox plus a guided cleanup | — | **decided: toolbox + guided cleanup, lane LT** (2026-12-10) |
| 16 | Needs as full objects: a key `BES-n`, and reword / split / merge / add / delete | — | **decided: yes, lane LN** (owner, 2026-12-10) |
| 17 | Bugs to the backlog in Plane (work item, label « Bug », priority from severity), on the PO's click; statuses, override, reclassify, life read from Plane | — | **decided: yes, lane LB** (owner, 2026-12-10: « the usual practice ») |

## 9. Not in rev 2

- René pushing to Plane by himself (project rule 4);
- **the bench, right after the seal** (owner, 2026-12-10):
  - session names generated (from the model, the set and the date: code, not the model) and renamable;
  - sets renamable;
  - **a session runs one model only**; several sessions side by side;
  - the workbench keeps **two chats**, and each chat **loads a session**: model A's session against model B's,
    on the same set, to compare. Today a session holds both chats' models (`bench_answer` per chat): a data
    change, designed after the seal with the relaunch and comparison work (TC.34).
- **a page listing the needs** (open, « plus tard », « sans suite »), after the seal;
- **page buttons for the new actions** (§3c rule 5): taking a need out, the theme actions, feedback out and back, story delete on a page, the request-delete choice; the owner picks which after the seal;
- editing a story already in Plane from René;
- new services, queues or agent frameworks (project rule 9);
- **in rev 2, parallel to René's core (owner, 2026-12-10):** the providers and models in the console
  (`docs/PROVIDERS_PLAN.md`, replacing lane H): providers and their keys added from the console (encrypted,
  write-only, ADR-121 amends ADR-078), a model catalog and its model file, discovery, « Vérifier ce modèle »,
  assignments guarded by each graph's needs, costs by code; Google AI Studio first. It starts after the bench
  merges, on the owner's go. The parked `llm.py` commit is on `feat/google-ai-studio`. Rotate the Google key;
- **after rev 2, the template seal (owner, 2026-12-10):** the baseline stack, minus Plane, becomes a Copier
  template in the private repo `ai-agents-template`, for the owner's other agentic projects (`sysexier` first):
  1. the kit extraction in this repo: the assistant runtime, per-user threads, the activity feed, auth and user
     management, the console shell and the Next.js pattern move into `kit/`, behind small adapters (as the
     bench, ADR-120, and the providers do), with an import test on each side;
  2. a template agent builds `ai-agents-template`: the stack, `kit/`, and a tiny example agent (one graph, one
     tool, one prompt, a golden set, a bench adapter); done when `make up`, `make test` and `make eval` pass on
     the example alone, with no René code;
  3. **an MCP server, a module of the template:** external agents (Claude Code and others) read the system and
     act on it through the same command API (`/changes`, `/proposals`, `/activity`). Reads as tools or
     resources; actions as proposals the PO decides on a card (an agent may apply directly only if the owner
     allows it), logged as `actor: agent:<name>`. Rules: everything returned is masked as for a cloud provider
     (rule 12), customer text stays marked untrusted (rule 11), nothing reaches Plane without the PO's decision
     (rule 4), one token per person with scopes (read, propose, apply). Built after rev 2 reshapes the action
     set, so the tool list is stable;
- **V3:**
  - `llama-swap` + an MLX engine as the owner's general model server;
  - the Mac mini bench (Qwen 3.8 27B, Granite 4.2 8B and 30B);
- **backlog:**
  - the tests prune (TQ pass) and TC.35;
  - the web quality pass;
  - docs step 2 (film and screenshots);
  - the reviewer accounts' Friday 18:00 expiry (the owner's call).

## 10. Where this plan overrides the conversation spec

[`BETA_REV2_CONVERSATIONS.md`](BETA_REV2_CONVERSATIONS.md) was written with version 1. Where they differ, this
plan wins. The spec is updated as each lane lands:

- « Mettre de côté » / « Ignorer » on a need → **« Plus tard » / « Sans suite »** (L4).
- A pinned skill **never refuses** a base action; it only stops the switch (L6). The spec's pinned refusal
  line goes.
- The « two off-topic messages » unload is dropped (L6).
- Organiser and point stay René with tools (rule 4 in §2), not code workflows.
- App events come from the server, not from the web (L7).
- A story edit goes through the story graph's state (L5).
- The « never promise » check is structural (`changes_announced`), not a search for words (L2).
