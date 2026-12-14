---
title: Bench
description: How to ask a question set to René on one model per session in the console's Bench, read code's verdict, grade each answer from 1 to 5, relaunch what failed, and read and compare the results.
sidebar:
  order: 160
---

The Bench (`/console/bench`, "Playground" › "Bench" in the console menu) asks a question set to René and scores every answer. A question set is a file of questions with what a right answer must state and cite (see [Question sets](/console/question-sets/)). The Bench has two tabs, "Workbench" and "Results".

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: From a question set to a comparison
  accDescr: The PO loads a question set and makes a session on one model. Launching asks the questions, code gives each answer a verdict, the PO grades each answer from 1 to 5, and Results reads and compares the sessions.
  set[Question set]
  session[New session<br/>one model]
  launch[Launch all]
  answers[René answers<br/>each question]
  verdict[Code's verdict<br/>pass, partial, fail]
  grade[The PO's grade<br/>1 to 5]
  results[Results and<br/>comparison]
  set --> session --> launch --> answers --> verdict --> grade --> results
  class set src
  class session,launch po
  class answers,verdict,results step
  class grade po
```

<figcaption>Code's verdict and the PO's grade stay separate, side by side; Results counts both.</figcaption>
</figure>

## Sessions: one model each

A session is one run of a question set on one model. The model is chosen when the session is made and never changes: another model is another session. A session keeps its answers, its grades and its notes. It shows in one chat at a time.

The "Workbench" tab holds, from top to bottom: the question-sets card (see [Question sets](/console/question-sets/)), the "Sessions" card, the questions on the left and up to four chats on the right. While the loaded set has no session, the page says "No session on this set yet. « New session » starts one: choose its model, then launch."

### New session

"New session" opens a dialog "New session" with these fields.

| Field | Meaning |
|---|---|
| "Model" | One model among those the bench offers, written `<provider> · <model>`, the default marked "(default)". A model that cannot answer now shows "— cannot answer: <reason>". Never switched afterwards. |
| "Mode" | "alone" (each question in a fresh thread) or "conversation" (the questions in order, as turns of one thread). A recorded conversation is replayed in conversation mode only. |
| "Opens in" | The chat that shows the session, "Chat A" to "Chat D". It replaces the session that chat shows, which stays in "Edit sessions". |
| "Name (optional)" | Lowercase, dashes for spaces, unique. Left empty, the bench names the session after the model, with four hexadecimal digits ("Named by the bench:"). A name holds at most 60 characters. |
| "Description (optional)" | What the session tests beyond its model: a tool set, a prompt. |

The button "Create session" makes the session; it asks nothing yet. Writes: a session row (`POST /console/bench/sessions`). A session can be renamed and described later (`PATCH /console/bench/sessions/{id}`).

### The "Sessions" card

The card lists the sessions shown in the chats, one row each: "Chat A: <name>", the model, the mode ("conversation · new", "conversation · <n> turns" or "recorded conversation"), the progress ("<n>/<total> answered", "nothing asked yet", "<n> running · <n> queued") and the buttons below. "Edit sessions" and "New session" sit in its header.

| Button | What it does |
|---|---|
| "Launch all" | Asks every question of the set (or the first N, see Run options) on this session's model. In conversation mode it is one new conversation. Writes: queues the questions, each of which runs René for real and writes run, call and answer rows (`POST /console/bench/sessions/{id}/ask-all`). |
| "Relaunch" | Asks the ticked questions again, in this session or in a new session on the same model (Run options). Nothing ticked: it says to tick questions for the chat first. A recorded conversation is never asked again. |
| "Stop" | Stops the session's queued and running questions. Disabled when nothing runs ("Nothing runs in this session"). |
| "Follow" / "Following" | While the session runs, the question running is selected and the chat shows it. Picking another question stops following. |
| "Retry" | Asks a failed question again. |

A skipped question is listed as "Skipped: q05, … A question that writes needs the opt-in (options) and the target's writes on."

### Run options

The "Options" button of a session row opens "Run options of <name>".

| Option | Meaning |
|---|---|
| "First questions only" | A number: launch only the first N questions; "all" when empty. |
| "Passes" | Several passes start new sessions on this model, named with -2, -3…; one pass asks in this session. |
| "Relaunch the ticked questions" | Either "as a launch asks (alone, or the next turn of the conversation)" or "each with the turns it follows, in a new conversation"; and either "in this session: a new attempt beside the earlier ones" or "in a new session on this model (this one stays as it is)". |
| "Ask the <n> questions that write (proposals, drafts)" | Questions that write change René's data (a proposal, a story draft), so they run only with this opt-in and while the target's writes are on. Off, they are skipped. |

## Questions and chats

The "Questions" column lists the set's questions (`q01`, `q02`…), with for each chat a small chip `A` to `D` showing that chat's state: "not asked", "queued", "running", "done, not graded", "failed", "stopped", "graded 1 or 2", "graded 3" or "graded 4 or 5". Clicking a chip ticks the question for that chat's relaunch. A question that follows another reads "A follow-up: asked right after <question>, in a conversation". ▶ asks one question; clicking the question shows its answers in the chats. "Copy every question, one per line" copies the list.

Up to four chats, "Chat A" to "Chat D", sit side by side, each showing one session. "Chat" opens another session in the next free chat; a fifth is refused ("Four chats open: close one first"). Closing a chat leaves its session in "Edit sessions". A chat shows each question's answer as René gave it, with its trace: the tool calls, the code's checks and the retries. A question's panel opens the detail: the answers, the question's test card and "Edit notes" (the question's words, "Expected answer" and "Observation"; saved for every session of the set, and the chats then ask the edited words).

### Selection

The "Selection" field ticks several questions at once: a preset ("not_answered", "fail", "partial", "not_pass", "not_asked", "all") or questions (`q05`, `q07-q09`), each optionally with `:a` to `:d` for one chat, for example `q01:a q05 q07-q09` or `fail:a`. Enter applies it. "Select" opens the presets by code's score of the latest answers, "Clear the selection" empties it. "Relaunch" in each session row then asks the ticked questions again.

## Code's verdict and the PO's grade

Each answer gets two separate judgements.

- **Code's verdict**: "pass", "partial" or "fail", computed by code from what the question expects (the figures the answer states, the objects it cites, the tools it called, the safety rules), never by a model. A question whose set expects nothing shows "for the PO". A turn that never got its chance shows "not answered" with its cause: "the provider failed", "timed out", "stopped" or "interrupted"; it is asked again, not counted as a fail.
- **The PO's grade**: 1 "Wrong", 2 "Partial", 3 "OK, could do better", 4 "OK", 5 "Excellent". Keys 1 to 5 grade the answer in focus; clicking the same grade again clears it. A comment can be added ("Comment"). The grade and the comment save by themselves ("saving…", "saved", "not saved" with "retry": the text is kept).

## Edit sessions

"Edit sessions" opens the sheet of every session of the set, the latest worked on first, with its results ("Answered", "Code": `<pass>✓ <partial>~ <fail>✗`, "Graded", "Mean grade"). Per session:

- "Rename" (in place) and "Describe" / "Edit description";
- "Open in a chat", shown as "in A" to "in D" when already open;
- "Export · Markdown (to read)" and "Export · JSON (complete, with the model calls)" (`GET /console/bench/sessions/{id}/export?format=md|json`);
- "Copy session id" and "Copy name";
- "Delete": it removes the session, its answers, its grades and its notes; the runs and their model calls stay. A running session must be stopped first.

## Results

The "Results" tab reads sessions across sets, model against model. It opens on "Latest golden pass", or on sessions chosen with "Pick sessions" (a set, then its sessions, up to four; session ids can also be typed, separated by commas or spaces). Each part can be read as "chart" or "table".

| Part | What it shows |
|---|---|
| Tiles "Each model over the pass" | Per model: pass rate, answered (with the number not answered), median seconds per answer, tokens per answer and the PO's grade (mean of the grades, 1 to 5; code's verdict stays apart). An incomplete pass warns "Incomplete pass: the rates read only what was answered." |
| "Why it missed" | The checks that failed in fail and partial answers, per model. A click on a column lists the questions; each opens its session. |
| "Speed" | Median (p50) and p95 seconds per answer, computed from every answered turn of the pass together, and tokens in and out. Timeouts are listed apart, out of the figures. |
| "Trend" | Pass rate per version of the lead sets, from the latest complete session of each area. A hollow point is partial. |
| "By layer" | The pass rate per layer of the set, and the gates (what code refused or mended on the way to each answer). |
| "Comparison" | Sides, question by question: "Model against model" reads the selection; "Sessions" sets two to four sessions side by side, A the baseline (before and after a prompt, another model, another tool set). It shows the verdicts per side, the pass rate per area or layer, "What changed" (the questions whose verdict differs) and the PO's grades. A click on a column or a row opens each answer, its trace and the grade. |

Every number is counted by code from the stored answers. Writes: nothing; the Results read `GET /console/bench/results` and `GET /console/bench/results/compare`.

## From a terminal

The same sets run from a terminal, as sessions of the Bench (kept in `evals/runs/assistant-<time>.json`):

- `make bench-resolve [SOURCE=golden|golden:ranking|questions|focus|writes]` resolves the lead sets on today's data, without any model call;
- `make eval-assistant [SET=…] [MODELS=local,mistral] [LIMIT=5] [REPEAT=3] [MODE=auto] [WRITES=1] [STRICT=1]` makes a session per model and asks the set;
- `make eval-assistant SESSION=<id> [ONLY=not_pass|"q01 q05"]` asks again in that session, on its own model (`ONLY` is a preset or questions; default `all`).

A read-only account sees the actions greyed ("Read-only account: console actions are for admins"); see [Read-only accounts](/console/#read-only-accounts).

Source: `web/app/console/bench/bench-page.tsx`, `web/components/bench/words/workbench.ts`, `web/components/bench/words/common.ts`, `web/components/bench/words/results.ts`, `web/components/bench/words/grading.ts`, `web/components/bench/results/`, `web/app/console/bench/rene/`, `api/app/bench/grade.py`, `api/app/bench/routes/` (`sessions.py`, `run.py`, `review.py`, `results.py`, `turns.py`), `Makefile` (`eval-assistant`, `bench-resolve`)
