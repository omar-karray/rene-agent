# Bench rework: one model per session (internal plan)

Owner's request, 2026-12-10:
- A session is bound to one model.
- Its name is generated from the model plus a short hash. The PO can rename it and add a description.
- No René A / René B and no tool-set picker. The PO writes what they test in the name or description
  (`gemma4-testing-toolv1`), and the comparison happens in the results.
- A chat view shows the model at work, and a click on a turn follows it.
- Separate pages, rewritten to v2 standards.
- Old results are deleted, or split if that is easy.
- No Fable review: this plan, then one builder.
- (Added the same day.) The bench becomes the **template** for the owner's other projects: good, reliable
  and simple. You get a question set, a generator, import or write your own questions, run a model on them,
  and grade each answer **1 to 5 with an emoji**, plus a comment.

## 1. What changes, in one table

| Today | After |
|---|---|
| A session holds two chats (slot A, slot B), each with its own model and tool set | A session holds one model: `provider` and `model` on the session row, fixed at creation |
| Label « Session of 2026-12-10 14:02 » | Name `gemma-4-26b-a4b-3f9a`: the model slug plus 4 hex, unique, renamable; a free description |
| Tool set chosen per chat (v1 / v2) | No choice: the session runs on the app's tool set. Each answer still records the set it ran with (`run.stats.toolset`, ADR-084), and the results show it |
| Mode (alone / conversation) chosen per ask | Mode chosen once, at session creation, and kept on the session |
| A thread set gives René A from the recording, and René B live | A thread set gives a **recorded session**: the thread's own model, its kept answers, no run. Live sessions on the same set are compared with it in the results |
| One workbench page (≈ 7.7k lines over 30 files) holding sets, chats, scoring, history and results | Four pages, all written fresh: **Sets**, **Sessions**, **Session** (the chat view), **Results** |
| Results: the pass across sets, model against model, two runs, the side panel with full answers, tools, code's refusals and checks | **Rewritten, based on what it shows today**: everything it shows is the spec of the new page, nothing is lost. Its selection, words and grade follow the new model (§4.4) |
| `/results/compare` with sides `138:a` | A side is a session, nothing else (`a=12&b=15`); no `:a` / `:b` decks |
| The PO's verdict: OK / partial / wrong | The PO's **grade, 1 to 5**, with an emoji, and a comment (§2b) |
| The bench imports René's code in about 50 places (graph state, oracles, refs, tool sets, changes) | A generic **bench core** that knows nothing of René, and a **René adapter** plugged into it (§2a) |
| `bench/routes.py`, 1,366 lines | A `bench/routes/` package split by resource |

## 2. Data

**Migration (one file):**
- `bench_session` gains `name` (String(60), unique), `description` (Text, nullable), `provider`,
  `model` (String(100)), `mode`, and `recorded` (bool: a thread's recording, no run).
- `label` is dropped; `name` replaces it.
- `bench_answer` loses `slot` (and its index becomes `session_id, question_id, asked_at`) and loses `mode`,
  which now lives on the session.
- `BenchSlot` and `RECORDED_SLOT` are deleted from the code.

**Old results:** deleted by the migration (every `bench_session` row; the cascade takes questions and
answers).
- Why not split them: old sessions mix models in one slot after relaunches. Their labels say nothing about
  what was tested, and the trend over golden versions would mix the old and the new semantics. Splitting
  is about 40 lines of migration SQL, but it would carry that noise into the new pages.
- Safety: before deleting, the migration step on any server is preceded by a `pg_dump` of the three
  bench tables, kept outside the repo. Run on prod only on the owner's word at deploy time.
- Question sets (`evals/assistant/sets/*.yaml`, golden and generated) are files and stay untouched.

**Name rule** (pure function, `bench/naming.py`, tested):
- Slug of the model: the last path segment (`google/gemma-4-26b-a4b` → `gemma-4-26b-a4b`), in lowercase.
  Every run of other characters becomes one `-`, and the slug is cut to 50 characters.
- Then `-` and 4 random hex digits, drawn again on a collision.
- A rename is normalised the same way (spaces become `-`, lowercase, `a-z 0-9 - .`). It is refused (422)
  when empty, too long, or already taken.
- A name is a label, not an address: URLs use the session id, so a rename breaks no link.

## 2a. The template boundary: a core and one adapter

The core is what another project copies:
- question sets (files), the generator's frame, import and hand-written questions;
- sessions (one model), answers, grades and comments;
- the runner queue, the chat view's data, compare and results.

It imports nothing from `app.assistant`, `app.analysis`, `app.stories`, `app.prioritization` or
`app.changes`. Everything specific to the system under test goes through one port:

```python
class BenchTarget(Protocol):          # bench/target.py, the only seam
    name: str                         # « rene »
    def models(self) -> list[ModelOption]: ...                     # what a session may pick
    async def ask(self, q: AskInput) -> TurnResult: ...           # one turn: answer, refs, seconds, tokens, run id
    async def trace(self, answer: AnswerRef) -> Trace | None: ...  # the followed turn: steps, tool calls, model calls
    def checks(self, q: SetQuestion, turn: TurnResult) -> CodeCheck | None: ...  # code's facts, optional
    def subjects(self) -> SubjectSource | None: ...                # what the generator writes about, optional
```

- **René's adapter** lives in `bench/targets/rene/`. It holds today's oracles, refs, tool-set reading,
  recorded-thread import and `questiongen/subjects.py`: the generator's René-specific half moves there,
  and the generic half stays in the core.
- **A test enforces the boundary:** it walks the imports of `bench/` (minus `targets/`) and fails on any
  René module.
- **The web side follows the same rule.** Generic components live in `web/components/bench/` (set list,
  session table, chat view, grade picker, compare grid). René's piece is only the trace renderer and the
  check badges, in `web/app/console/bench/rene/`.
- **Code's checks stay beside the PO's grade, never merged into it**, as today (score.py: « code judges
  facts, the PO meaning »). A target with no checks simply shows none.
- **Not in scope:** pulling the core out into its own repo or package now. The boundary makes that a copy
  later; doing it now is not proportionate.

## 2b. The grade

| Grade | Emoji | Meaning |
|---|---|---|
| 1 | 😞 | Wrong |
| 2 | 😕 | Partial |
| 3 | 😐 | OK, could do better |
| 4 | 🙂 | OK |
| 5 | 🤩 | Excellent |

- `bench_answer.verdict` becomes `grade` (SmallInteger, check 1–5, nullable = not graded); `comment` stays.
- One mapping in code (`bench/grade.py`) gives each grade its label and emoji. The web reads them from the
  API, never redeclares them, so the scale has one source.
- Statistics, computed by code: the mean grade, the count per grade, and the share at 4 or more. Turns not
  answered (ADR-096) stay out of the counts, as today.
- The picker: five emoji buttons with their label on hover, keys 1–5 when a turn is focused, and the
  comment field right under it.

## 3. API (`bench/routes/` package; the routes keep the `/bench` prefix)

| File | Routes |
|---|---|
| `sessions.py` | `GET /sessions` (filters: set, provider, model, text; each row with its scores), `POST /sessions` (set, provider, model, mode, questions or `limit`, writes opt-in, `repeat`, optional name and description: `repeat` > 1 gives `name-2`, `name-3`…), `GET /sessions/{id}`, `PATCH /sessions/{id}` (name, description), `DELETE /sessions/{id}` |
| `run.py` | `POST /sessions/{id}/ask` (one question), `/ask-all`, `/relaunch` (TC.34 selection, without `chat`), `/stop`, `GET /sessions/{id}/selection` |
| `review.py` | `PUT /sessions/{id}/questions/{qid}` (text, expected, observation), `PUT /sessions/{id}/answers/{aid}` (verdict, comment), `GET /sessions/{id}/score`, `GET /sessions/{id}/export` |
| `turns.py` | `GET /sessions/{id}/turns` (the chat view: each answer in turn order, with status, refs, seconds, tokens and tool count), `GET /answers/{aid}/trace` (the followed turn: tool calls with args and summaries, model calls, checks, retry, error kind), `GET /activity` (what runs now) |
| `results.py` | `GET /results` and `GET /results/compare`, with `bench/results.py` and `versus.py` moved into the core, with sides as plain session ids, and the grade beside code's verdict; `POST /thread-sets` (makes the set, then its recorded session) |

`/launch` and `/conversations` merge into `POST /sessions` (a session is created and launched in one call;
creating an empty session made no sense once the model is part of it). `/history` folds into
`GET /sessions`.

Rules kept as they are:
- Every check runs before anything is written: a refused creation leaves nothing behind.
- ADR-096: not-answered turns stay out of code's verdict counts.
- ADR-107: the console is read-only for reviewers, so every write route keeps the write guard.
- The runner keeps one queue. The Mac mini still answers one job at a time.

## 4. Pages (`web/app/console/bench/`, English only, ADR-025, strings through the console dictionary)

1. **Sets** (`/console/bench/sets`): the sets' list, the generator, import, thread-to-set, rename and
   edit. It is rewritten, with today's sets card as its spec; the rename already exists
   (`PUT /sets/{id}/title`; golden sets stay read-only).
2. **Sessions** (`/console/bench`): a table of sessions with name, description, set, model, mode, date,
   state (running / done / stopped) and code's scores. It has filters by set, model and text, and a
   « New session » dialog: pick the set, the provider and model, the mode, the questions, and the repeat.
   The dialog shows the generated name, editable before launch, and the description. A checkbox per row
   leads to Results with those sessions selected.
3. **Session** (`/console/bench/[id]`): the chat view.
   - Left: the set's questions, each with its state and verdict.
   - Centre: the conversation, as the app's chat shows it. In conversation mode it is one thread; in
     alone mode, each question is its own short exchange. While turns run, they appear live (query
     polling while the session runs, stopped when it ends).
   - A click on a turn opens the trace beside it: tools in order with args and results, model calls,
     checks, retry and error kind. This is today's `bench-trace`, rewritten.
   - Per turn: verdict, comment, expected answer. Per session: relaunch a selection, stop, export, and
     rename and describe inline.
4. **Results** (`/console/bench/results`): **rewritten**, with today's Results view (`bench-results.tsx`,
   `bench-versus.tsx`) as its spec. Everything it shows now is kept:
   - the pass across sets and the golden trend;
   - model against model, and two runs;
   - the questions whose verdicts differ;
   - the side panel with full answers, tool calls, code's refusals and checks, and what code did and did not
     do.

   What follows the new model:
   - **Selection.** You pick sessions by name, model and description, from the Sessions table's checkboxes
     or the Results picker. A side is a session (no `138:a` decks). « Model against model » reads the
     models of the sessions selected.
   - **Words.** Session names and descriptions replace « René A / B », « deck » and « Session of… ». The
     tool sets each side ran with are still shown, as a fact.
   - **Grade.** The PO's grade (emoji + number) and comment sit beside code's verdict, never merged into
     it. The grade counts (mean, per grade, share at 4+) join the summary.
   - **Navigation.** A click on a question opens the side panel in place. Nothing in Results sends you to
     another page.
   - **Boundary.** The generic parts (summary, charts, grid, panel frame) go in `web/components/bench/`.
     The René parts (tool calls, refusals, oracle checks) come from René's renderer.

   On the API side, `results.py` and `versus.py` hold code's arithmetic and tests. They are moved into the
   core and adapted from decks to sessions, not rewritten: their tests prove the numbers stay the same.

The old `/console/questions` route redirects to `/console/bench/sets`. The old workbench files are
deleted in the same PR, once the new pages are in. No old file is polished: the new pages are written
fresh, reusing only small pieces that are clean (copy button, expected editor) by moving them.

## 5. Order of work (one builder, one branch `feat/bench-one-model`, a journal row per step)

1. **Contract**: the migration, models, `naming.py`, `grade.py`, the `BenchTarget` port with René's
   adapter (the oracles, refs, recording and subjects moved behind it), the routes package with the new
   bodies, and the tests. The old routes go as their replacements land. Exit: `make test` and `make lint` green, and
   `test_migrations` covers the upgrade.
2. **Pages**: Sets, Sessions, Session on the new API, and Results rewritten. Exit: `tsc` and `eslint` green, and every
   page renders against the dev stack with a session made from a fake-provider run (no model calls).
3. **Delete**: the old workbench, including the old results and versus views, `BenchSlot`, dead routes, dead tests. Exit: no `slot`, `deck` or
   `René A/B` left in `bench/`, `questions/` or the tests (`grep` proof).
4. **Docs**: the console bench page on the site, EN then FR. This is a docs agent after the code, per
   the usual rule.

The builder never calls LM Studio, Mistral or Google, never runs docker, eval, seed, demo or deploy, and
never commits or pushes. I review, commit step by step, and open the PR on the owner's go.

## 6. Tests the builder writes first

- Naming: the slug from several model ids (with a path, uppercase, dots and colons, a 120-character
  id); a collision redraws; rename normalisation; a taken name is refused.
- Creation: the model is fixed. An ask carrying another model is refused (422). `repeat` gives `-2`,
  `-3`. A refused creation writes nothing.
- Thread set: makes a recorded session with the thread's model and its kept answers, and no runner job.
- Results: today's results and versus tests adapted from decks to sessions, with the same numbers on the
  same answers. A side `138:a` is now refused (422).
- Score and results: the existing score tests adapted from slots to sessions, with the same verdict
  counts.
- Migration: upgrade on a database holding old A/B sessions leaves no bench row; the sets are untouched.
- Grade: 0 and 6 refused, and null clears it. Mean, counts and the share at 4+ come out right on a fixed
  set of answers that includes not-answered turns.
- Boundary: the import walk finds no René module in the core. The core's tests run on a fake target
  (scripted answers, no graph), so they prove the core works without René.

## 7. Timing

- This lane touches `bench/` and its tests, which the TQ pass is reorganising now. The builder starts from
  `main` **after the TQ PR is merged**, to avoid a painful rebase.
- The bench migration must merge before rev 2's layer-1 migration chain. Both run in order: bench first,
  then rev 2 layer 0 can start in parallel, since it does not touch `bench/`.
- An ADR in `docs/DECISIONS.md`: « A bench session is one model », amending TC.15's two chats and
  TC.31's René A recording.
