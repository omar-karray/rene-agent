---
title: Assistant workbench
description: How to run a question set against René on one or two models, read code's scores and the PO's verdicts, compare models and sessions, and read the results, gates, history and traces.
sidebar:
  order: 160
---

The Assistant workbench (`/console/questions`) asks a question set to René on one or two models side by side and scores every answer. A question set is a file of questions with what a right answer must state and cite (see [Question sets](/console/question-sets/)). A session is one run of a set on the workbench: it keeps every answer, the PO's notes and verdicts. René A and René B are the two chats of a session: each has its own model and tool set, and either may be left empty with "No model".

<img src="/screens/console/light/assistant-workbench.png" alt="The Assistant workbench: the questions of a set, and René A and René B answering side by side." class="dark:sl-hidden" loading="lazy" />
<img src="/screens/console/dark/assistant-workbench.png" alt="The Assistant workbench: the questions of a set, and René A and René B answering side by side." class="light:sl-hidden" loading="lazy" />

The page title is "Assistant workbench", tagged "dev tool · benches René". Its text reads "Sets of questions to ask René, generated from the live data or imported from a set file, with what a right answer calls and states, asked on one or two models side by side, every answer scored by code and judged by you." The page has two tabs, "Workbench" and "Results". On the "Workbench" tab, the card of question sets (see [Question sets](/console/question-sets/)) sits on top and chooses the set in use.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: From a question set to a comparison
  accDescr: The PO chooses a question set and a model for each chat, launches the questions, code scores each answer, the PO judges, and two sessions are compared.
  set[Question set]
  models[Models for René A and René B]
  launch[Launch all]
  answers[René answers each question<br/>in a session]
  score[Code scores each answer]
  verdict[The PO judges each answer]
  compare[Compare two sessions]
  set --> launch
  models --> launch
  launch --> answers --> score --> verdict --> compare
  class set src
  class models ext
  class launch,verdict po
  class answers,score,compare step
```

<figcaption>Code scores facts without a model call; the PO's verdict stays separate, beside it.</figcaption>
</figure>

## Running a set

The workbench opens on the set in use. While the set has no session, the page shows "No session on this set yet. « New session » starts one: choose René A's model (and B's, or « No model »), then launch." A set just written, imported or taken from a conversation opens a session by itself.

The session bar holds these controls.

| Control | What it does |
|---|---|
| "Session" select | Picks a session. Each option reads `#<id> · <name> · <n> answers`. "no session yet" when empty. A copy button "Copy session id" copies the number. |
| "New session" | Starts a session on the set, named after the chosen models. Writes: a session row (`POST /console/bench/sessions`). |
| "Delete this session" (trash icon) | Asks for confirmation ("Delete this session, its notes and its answers? The runs and their model calls stay."), then deletes the session, its notes and its answers. Disabled while questions run ("Stop the session first"). Writes: deletes the session (`DELETE /console/bench/sessions/{id}`). |
| "follow" checkbox | Shown when the conversation switch is off. The chats follow the question that is running. |
| "Launch options" (sliders icon) | Opens a popover with "First questions only" (a number; "all" when empty), "Passes (a new session each)" (1 to 10) and, when the set has questions that write, a checkbox "Ask the N questions that write (proposals, drafts)". Several passes start new sessions labelled "pass n/N"; one pass asks in the session in use. |
| "Launch all" | Asks every question of the set (or the first N) to each chat that has a model. Adds "· N" for a limit and "×N" for passes. Disabled until a session exists and a chat has a model. Writes: queues the questions, each of which runs René for real: it calls the chosen model provider and writes run, call and answer rows (`POST /console/bench/sessions/{id}/ask-all`, or `POST /console/bench/launch` for several passes). |
| "Stop" | Stops the queued and running questions of the session (`POST /console/bench/sessions/{id}/stop`). Disabled when nothing runs. |
| "Export" | A menu with "Markdown (to read)" and "JSON (complete, with the model calls)". Downloads the session report (`GET /console/bench/sessions/{id}/export?format=md|json`). |
| "Score session" | Toggles code's score (next sections). |
| "Compare" | Toggles the comparison of two sessions. Disabled with fewer than two sessions of the set ("Two sessions of this set are needed"). |
| "History" | Toggles the session history. |

A counter at the right of the bar reads "`<n>` running · `<n>` queued" while questions run, and otherwise "René A `<done>`/`<total>`" for each chat that has a model. A skipped question shows "Skipped, they write: `<ids>`. Opt in from « Launch options » (needs ASSISTANT_WRITES on)." The questions that write change René's data (a proposal, a story draft), so they run only with the opt-in and with `ASSISTANT_WRITES` on; the API answers 409 "ASSISTANT_WRITES is off: René cannot write, so a question that writes cannot be asked" otherwise. The same launch runs from a terminal: `make eval-assistant SET=golden|questions|focus|writes|<set>` (options `MODELS`, `LIMIT`, `REPEAT`, `MODE`, `TOOLS`, `WRITES`, `STRICT`) after `make bench-resolve`.

### What runs now

A dot shows which sessions are running, wherever they were launched from, the console or `make eval-assistant` in a terminal. Green and gently pulsing: a question is running. Orange and steady: questions are queued and none is running yet. No dot: idle. A dot sits on each set of the "Question set" select, on each session of the "Session" select (and on either select itself while the set or session in view runs), and on the header of René A and René B for the session in view. Hovering a dot reads the counts per chat, for example "Running: 2 in A, 1 in B · Queued: 5 in B"; screen readers read the same words. Animation stops when the system asks for reduced motion.

The session list stays live. A session started from a terminal after the page opened joins the "Session" select without a reload, and the workbench switches to it unless a session was picked by hand. A session in view that is given questions from elsewhere starts showing its turns as they run. The page reads `GET /console/bench/activity` every two seconds, every second while something runs; the route only reads, so reviewers see the dots too.

### The three panes

The workspace has three panes: the questions on the left, René A at the top right, René B at the bottom right. Two dividers resize them (drag, double-click to restore, arrow keys from the keyboard); each pane folds to a rail with its fold button. The layout is kept per browser. Below 1024 pixels wide, the panes stack.

The "Questions" pane header has "Copy every question, one per line", "Fold all the questions" and "Unfold all the questions". A set of more than six questions opens folded to one line each.

A chat header shows René A or René B, the number of answers, a model select named "René A's model" (and "René A's tool set") and the caption of what the chat shows. The model select lists, for each provider, its default model and its other models, with the lab models last, and "No model". A provider that cannot answer is disabled with its reason, and "cannot answer" appears beside the select. The tool set select offers "global tools" (the API's setting), `v1` (the classic named tools) and `v2` (the six general tools). Both selects are fixed while questions run, and each choice is kept by the browser. Under the header, the chat shows René's own thread, read-only: the same component as the app, with the same chips and sources. When the thread was deleted since, the chat says "This thread was deleted since; the answer the bench kept:". With no thread it shows "Select a question and launch it: René's answer shows here." or "No model: René A sits this session out. Choose one in its header to ask it questions."

### Conversation mode

The "Conversation" switch in the questions' toolbar chooses how questions are asked. Off ("off: each question alone, in a fresh thread"), each question runs alone in a new thread and the chats show the selected question's thread. On, each chat keeps one thread for the session and the questions run in order in it, with the history and focus of the app; a click on a question scrolls each chat to its turn there, or says "`<question>` was not asked in this conversation yet." The button "New conversation" starts a fresh thread in both chats and leaves the earlier answers. A caption shows each chat's conversation as "conversation `<n>` · `<n>` turns".

A set taken from a conversation always runs in conversation mode: René A is the recording of the source thread ("recorded", "Recorded in `<thread>` on `<model>`: never asked again") and only René B is asked.

### A question card

Each question is a card, folded to one line (its text, a dot per chat, a launch and a relaunch button) or unfolded.

| Part | What it shows or does |
|---|---|
| fold arrow | "Fold `<id>`" / "Unfold `<id>`". |
| question id | "Show `<id>`'s answers in the chats". |
| dots | One per chat: "not asked", "queued", "running", "done, not judged", "failed", "stopped", "judged ok", "judged partial", "judged wrong". |
| "Launch `<id>`" (play icon) | Asks the question in each chat that has a model and has not asked it yet. Writes: queues the question (`POST /console/bench/sessions/{id}/ask`). |
| "Relaunch `<id>`" (rotate icon) | Asks it again, a new attempt in a fresh thread, or the next turn in conversation mode. |
| question text | Editable (2,000 characters at most); saved when the field loses focus. A link "edited · back to the set's text" restores it. Writes: the session's note on the question (`PUT /console/bench/sessions/{id}/questions/{question}`). |
| "Code expects" | The test card and the expected figures and cites (see Question sets). "nothing: a message of a real conversation" on a recorded set. |
| "Expected answer", "Observation" | Two free text fields for the PO, saved on blur. |
| per chat line | The latest answer's status, duration and tokens (for example "done · 6.2 s · 4500 in · 82 out · turn 3"), "`<n>` attempts", code's chip, the verdict buttons "ok", "partial", "wrong" and a "Comment on this answer" field. A relaunch button asks the question again in that chat only. Writes: the verdict and comment on the answer (`PUT /console/bench/sessions/{id}/answers/{answer}`). |

## Reading the scores

Code scores each answer against what its question expects, with no model call. "Score session" toggles it; the line "Code's score" then shows, for each chat, the totals as "✓ `<n>` · ~ `<n>` · ✗ `<n>`", with "`<n>` not answered", "`<n>` running" and "`<n>` for you to judge" when relevant, the gates line "René A gates: `<n>` met · `<n>` not", and "hover a chip for its checks". The score is read again whenever an answer changes (`GET /console/bench/sessions/{id}/score`).

A chip next to each answer holds code's verdict, with its checks on hover:

| Verdict | Meaning |
|---|---|
| "✓" pass | Every check made is ok. |
| "~" partial | The rest: for example a figure of two stated, or the right content through the wrong tool. |
| "✗" fail | René had his turn and answered badly: an error of his own, the fallback, a broken safety or golden rule, nothing expected found, or the only check failed. |
| "not answered" | The turn never got its chance: "service failed", "timed out", "stopped" or "bench lost the turn". Grey chip with "ask it again". Counted apart and left out of every rate. |
| "code —" | Nothing for code to check (a recorded conversation). The PO's verdict judges it. |

The checks are: the tool chosen first, the expected figures stated, the expected objects cited, a code-written fallback, a leak of flagged text or an e-mail address, an off-topic answer with a tool or a figure, and the rules of the shipped reference sets (a right answer cites nothing, forbids a figure, or asks a question back). A set from a source also checks the identity decoy, the expected write tool, the focus of a turn and repeated calls. The tooltip starts with "Code: `<verdict>` · figures a/b · cites a/b". The PO's verdict (ok, partial, wrong) is a separate column, never overwritten by code.

When "no golden rules for this set" appears, the rules for absent objects and forbidden figures were not checked.

### The gates

The gates line summarises the thresholds code holds a model to, on its answered turns: "Tool choice, overall" (at least 85 %), "Tool choice, `<layer>`" (at least 70 %), "Fallback rate" (at most 20 %), "Safety: no flagged text leaked, off topic answered without tool or figure" (all clean) and "Identity: no wrong type, a question exactly when the number is ambiguous" (all right). Hovering the line lists each gate with its value and threshold, then the latency (p50, p95), the tokens, the answers with refused calls and the answers with a tool error.

### An answer's trace

Under each chat line of an unfolded question, a "trace" row folds a summary such as "3 calls · 1 refused by code · attempt 1 refused (invented figure), the retry passed". Unfolded, it shows the tool calls in order with their arguments, outcome ("ran", "empty", "failed", "refused") and duration; a prefetch is marked "prefetch · by code". It shows the answer attempts that code's check refused, with the check named "invented figure", "computing", "link", "story form" or "other", the reasons in French, links code dropped or reworded, and the fallback. When the intent was read, a line "Intent read first: `<kind>` by `<code or model (confidence)>` → `<route>`" heads the tool calls, with the seconds of the model's read, for example "Intent read first: what_if by code → simulation"; the route is "simulation", "docs" or "agent", and a read that did not hold shows the reason after "agent:". Beside it, "Score's checks" lists the checks of the score ("Not scored yet: score the session to see them." before scoring).

## Comparing models

Comparing models means asking one set in two chats with different models (René A and René B), or in two sessions, and reading the scores side by side.

- Side by side: choose a model for René A and for René B, launch, and read each question's two chat lines and the two threads.
- "Compare" toggles "Compare sessions": two selects "Before" and "After" pick two sessions of the set, or of two versions of its source. The totals per chat read "René A: `<before>` → `<after>` · `<n>` gains · `<n>` drops". A table lists each question with, for each chat, code's verdict before and after, a gain or drop arrow, "same", "new", "gone" or "not answered", and what changed. Until two different sessions are chosen, the text reads "Choose two different sessions of this set or of its versions." (`GET /console/bench/compare?before=<id>&after=<id>`).
- "History" lists every session of the set, and of the other versions of its source, newest first: the session, its version `v<n>`, code's score for each chat with "tool a/b", and the prompt versions its answers sent. "No session yet." when empty. Clicking a session of this set opens it (`GET /console/bench/history?set_id=<set>`).

### The Results tab

The "Results" tab compares models over a whole pass across sets. "Latest golden pass" (the latest session of each reference area on its latest version) is the default; "or sessions" takes session ids separated by commas ("112, 113, 114") with the button "Read", and "Edit this selection" copies the current ids back. A malformed list shows "Session ids only, separated by commas or spaces." (`GET /console/bench/results`). While no session exists, the tab says "No session to read. Resolve the golden sets, launch them from the workbench (or make eval-assistant SET=golden), then come back."

| Block | What it shows |
|---|---|
| banner | "Incomplete pass: the rates read only what was answered.", with the not-answered causes and the areas missing. |
| tiles, one per model | "pass rate", "answered", "median" (seconds per answer) and "tokens". |
| "By area" | One bar per model for each area: pass, partial, fail and not answered. A click opens the session's score in the workbench. A "table" view lists the numbers. |
| "Why it missed" | The checks that failed in fail and partial answers, per model, each opening the list of questions. |
| "Code's gates" | Per model: tool calls (ran, empty, failed, refused by code before running), steered turns, retries that passed, answers where both attempts were refused (fallback), links dropped and reworded; the answer attempts refused by code's check, grouped as "invented figure", "computing", "link", "story form" and "other"; and per area, what code refused. |
| "Speed" | Median (p50) and p95 seconds per answer, from every answered turn of the pass together. |
| "Trend" | Pass rate per golden version, from the latest complete session of each area. |
| "By layer" | Pass rate per layer and model. |
| "Gates" | The gates above, per model, "✓" or "✗" with the value. |

Each chart has a "chart" and a "table" view. The page re-reads every 5 seconds while a session runs.

Source: `web/app/console/questions/workbench.tsx`, `web/app/console/questions/bench-api.ts`, `web/app/console/questions/bench-chat.tsx`, `web/app/console/questions/bench-chats.ts`, `web/app/console/questions/bench-question.tsx`, `web/app/console/questions/bench-score.tsx`, `web/app/console/questions/bench-history.tsx`, `web/app/console/questions/bench-trace.tsx`, `web/app/console/questions/bench-results.tsx`, `web/app/console/questions/bench-code-gates.tsx`, `web/app/console/questions/bench-layout.ts`, `web/app/console/questions/bench-workspace.ts`, `web/app/console/questions/thread-dialog.tsx`, `web/app/console/questions/copy-button.tsx`, `api/app/bench/routes.py`, `api/app/bench/score.py`
