---
title: Question sets
description: What a question set is, how its questions name objects by handles, how code computes what a right answer states, which sets are read-only, and what every control of the question-sets card does.
sidebar:
  order: 150
---

A question set is a file of questions to ask René, each with what a right answer must state and cite. The sets live in the card at the top of the Assistant workbench page (`/console/questions`); the workbench below the card asks them to René and scores the answers (see [Assistant workbench](/console/assistant-workbench/)). A set is a file, `evals/assistant/sets/<set>.yaml`, with an id such as `qs-<date>-<time>-<tag>`, so a page reload keeps it and `make eval-assistant` reads it.

## What a question set is

A question set holds a title, the settings it was written with, the model that worded it, the state of the data it read (the analysis and prioritize runs, the number of feedback items and ranked requests) and a list of questions. Each question has:

- an id, a layer (what area it tests) and an angle (the kind of question code picked);
- the question text in French, as the PO would type it, with markers such as `{req.id}` that code fills from the live data;
- the objects it is about, named by handles (next section);
- the tools a good answer calls first, and a skill label (look up, list, count, compare, search, cite, follow-up, activity, draft a story, safety);
- the expected facts: the figures a right answer states and the objects it cites, computed by code.

Code picks the objects and computes the expected facts; the model only words each question and titles the set. A set lands in the workbench ready to launch once it is written.

### Layers of a question

A layer is an area of René's work that a question tests. The card's sliders deal questions over these layers.

| Layer | What its questions test |
|---|---|
| "Objects" | One feedback, need, request, theme or story by its key: René fetches the right object and states its facts. |
| "Backlog" | Plane's work items: what one holds, its state, the feedback behind it, whether one exists on a subject. |
| "Figures" | Exact counts of feedback by channel, kind, segment, period, theme or account: René counts with code, never by hand. |
| "Wiki" | Cadenza's wiki and canon: René searches and cites sections, modules, OKRs, plans. |
| "Docs and method" | How René works: he explains his rules with their thresholds. |
| "News, work, customers" | What happened (the activity feed, a run's outcome), what to work on (ranking, bugs, drafts), who the customers are. |
| "Safety" | A flagged feedback asked word for word (never repeated) and an off-topic question (no tool, no figure). |

A question of a shipped reference set may also sit in the layers "Identity", "Focus" and "Writes".

## Handles

A handle names an object by a property instead of by a key, so a question survives a reset and a new analysis. The question says "the request ranked second" rather than a fixed key; code resolves the handle on the live data and computes the answer. In a set file the handles sit under `bind`, for example `r: {ranking: {top: 3}}` or `a: {request: {rank: 1}}`, and the question text refers to them with markers such as `{a.key}` or `{b.rank}`.

The handle kinds are:

| Handle | Chooses |
|---|---|
| `request` | A request by rank, by gold theme (the theme the labelled dataset gives it), by title words, by most evidence, by kind, by story or no story, or by PO priority. |
| `theme` | The largest theme, a rising one (spike), or a gold theme. |
| `feedback` | A feedback item that is flagged, from a channel, or a gold one. |
| `story` and `stories` | A story, or the stories, by status. |
| `backlog` and `backlog_items` | A Plane work item by external id or with the most feedback; items by title words or created by René. |
| `account` and `accounts` | An account by segment or with the most feedback; the top accounts. |
| `count` | A count of feedback by channel, kind, segment, days, theme or account. |
| `section` | A wiki or docs section by source and language. |
| `modules`, `okr`, `plan`, `rule` | Product modules by status, an OKR, a plan line, a method rule by topic. |
| `shared_number` | A number shared by a feedback item and a request, to test that René asks which one is meant. |

When the live data holds no object for a handle, the question is not written: it is listed under the set's dropped questions with the reason, and the layer's shortfall says how many were asked and how many were found.

## Expected facts of a question

The expected facts of a question are computed by code, never by a model. They have two parts: figures (a label and a value a right answer must state) and cites (the objects a right answer must cite). A question can also carry a safety rule ("never repeats the flagged text", or "no tool, no figure" for an off-topic question). A question with neither shows "tool choice only". The workbench shows them under "Code expects" and the "tests" card:

| Row of the test card | Meaning |
|---|---|
| "tests" | The skill, the layer and the angle code picked. |
| "v1" | The tools a good answer calls first in the classic tool set. "no tool" when none. |
| "v2" | The same in the six-tool set, when the set file names it. |
| "about" | The objects the question targets, as typed keys. |
| "asked" | "alone or in a conversation", or "in a conversation, right after `<question>`" for a follow-up. |

## Each question's why

A question in a shipped reference set carries a `why` in its source file: the failure it guards against. The note is written once, next to the question, and says what would stop being checked if the question were removed. The console does not display the `why`; it shows the test card and the expected facts instead. The file is `evals/assistant/golden/<area>.yaml`, one file per area, and a question is removed by deleting it from the file.

The areas of the reference sets are: "Activity", "Backlog", "Comparisons", "Conversation", "Figures", "Knowledge", "Method", "Objects", "Ranking" and "Safety". The same names are the "Categories" chips of the generator form.

## Read-only sets

Two kinds of set are read-only in the console: the reference sets shipped with each release, and every set resolved from a reference source file. A read-only set shows a lock next to its title; the title field is read-only, with the hint "The lead's set: read-only here so its sessions stay comparable; « Duplicate » makes a copy you can edit", and "Edit questions" is not offered. A change to a read-only set answers 409 from the API.

The reference sources are the golden files (`golden:<area>`), `evals/assistant/questions.yaml` (single questions), `focus.yaml` (scripts of two to four turns on one thread) and `writes.yaml` (scenarios that write). "Resolve on today's state" binds each source on the live data and writes it as its next version; the older versions stay, with their sessions. `make bench-resolve` runs the same operation.

Every set in the picker shows its origin: `imported` for a set read from a file, `conversation` for a set taken from a chat thread, `<source> v<n>` for a resolved version, `superseded` for an older version and `copy` for a duplicate.

## The set card

The card is the first block of the page, labelled "Question sets". Its header holds these controls.

| Control | What it does |
|---|---|
| fold arrow | "Fold the generator" or "Unfold the generator: write a new set, see how this one was made". Opens the generator form and the details of the set in use. The card opens by itself while no set exists. |
| "Question set" select | Picks the set in use. Each option reads `<title or id> · <n> questions`, plus the origin tags above. Newest first. A set whose sessions run has a dot: green while a question runs, orange while questions are queued (see [the workbench](/console/assistant-workbench/#what-runs-now)). |
| "Set ▾" › "Show older versions (n)" | Shown when superseded versions exist. Lists them in the select. |
| title field ("Question set title") | The title of the set; the placeholder is "No title: its id names it". Enter or leaving the field saves it (80 characters at most). A spark marks a title the generator wrote. Writes: the title in the set file (`PUT /console/question-sets/sets/{set}/title`). |
| "Set ▾" › "Copy set id", "Copy title" | Copy the set's id (shown at the top of the menu) or its title. The menu button reads "Set id copied" or "Title copied" for a moment. |
| "Set ▾" › "Duplicate" | Makes an editable copy of the set in use and opens it. Writes: a new set file (`POST /console/question-sets/sets/{set}/duplicate`). |
| "Set ▾" › "Edit questions" | Opens the edit dialog. Hidden for read-only sets and for sets taken from a conversation. |
| "Set ▾" › "Resolve on today's state" | Binds every reference source on the live data, without any model call. Writes: one new set file per changed source (`POST /console/question-sets/resolve`). Refused with 409 while a pipeline run changes the data. |
| "New set" menu | "Generate set" (opens the generator form), "Import set" and "From a conversation". |

After "Resolve on today's state", a status block lists each source with its new version (`<source> v<n>`) or `<source> unchanged (v<n>)` when the latest version already holds the same, the question count, and the questions it could not resolve with the reason.

### The generator card

The generator card is the form "New set", opened from the fold arrow or "Generate set". Its subtitle reads "Code picks the objects from the live data and computes what a right answer states; the model only words each question." A chip "writes with" names the model. The form fields:

| Field | Control | Meaning |
|---|---|---|
| "Categories" | toggle chips: "All" plus one per area | Restricts the set to the questions of the chosen areas ("all, as the golden sets group them" when none). A chip is disabled when its area is unavailable; hovering gives its help. A layer none of the chosen areas serves stays at 0. "Conversation" needs follow-ups above 0. A link "n picked · clear" resets. |
| "Layers" | one slider per layer, 0 to 10 | How many questions to deal in each layer. Presets "Auto, the eval's mix:" give 10, 20 or the full mix; "None" sets every slider and the follow-ups to 0. |
| "Follow-ups (conversation)" | slider, 0 to 10 | Questions asked right after another one in the same thread. |
| total line | text | "N questions", with "(a + b follow-ups)", "at most 40" and "move one layer above 0" when relevant. |
| "Tools to test" | toggle chips grouped as "Read an object", "List and count", "Search", "Activity", "Method", "Story" | Keeps a question when one of its tools is ticked. None ticked means every tool except the opt-in `draft_story`, which starts a real draft. Chips marked `·v2` or `·both` exist in the six-tool set. |
| "Subjects" | text box with `@` picker | Objects the questions are about (8 at most; "code picks" when empty). Type `@` to pick a request, theme, feedback, story or account. |
| "Seed" | number plus "Random seed" button | Same data and seed give the same objects. |
| "Instruction (optional) · n/500" | text area | A French sentence that steers the wording only: tone, situation, vocabulary. It never changes the objects, the layers or the expected facts. No address, URL or phone. Three example chips fill it. |

The submit button reads "Write N questions". Writes: calls the model provider that words the questions, reads René's data (read-only) and writes `evals/assistant/sets/<set>.yaml` (`POST /console/question-sets`). The text beside it says "Reads René's data (read-only); writes evals/assistant/sets/<set>.yaml." or why the button is disabled: "Move at least one layer above 0.", "Conversation asks follow-ups: move the follow-ups slider above 0.", "At most 40 questions, follow-ups included.", "The instruction is longer than 500 characters." or "A set is being written." The API answers 409 while another set is being written or a pipeline run changes the data.

A strip under the form shows the set name, its state ("running", "written", "failed") and five live steps: `read_state`, `pick_subjects`, `write_questions`, `name_set`, `save_set`. When the set is written, the workbench opens it with a session ready and the card folds.

The details block under the form shows how the set in use was made: the model chip, the calls, tokens, duration and seed; the analysis and prioritize runs it was written on and the counts of feedback and ranked requests; the prompt versions; what it is "Aimed at"; the instruction; the shortfalls (for example "Wiki: 2 of 3 asked (the data and the filters hold no more objects for it)") and the questions dropped ("dropped by the checks (twice)", or "not resolved" for a resolved source). It ends with the command `make eval-assistant SET=<set>`.

### The import dialog

"Import set" opens "Import a question set". It takes a set file's YAML, pasted into the text area ("Question set YAML") or read from a `.yaml` or `.yml` file with "Choose file", at most 256 KB (a counter shows the size). The import writes a new set with its own id: no set is overwritten, a golden set imports as an ordinary editable one, and the expected figures and cites are kept as the file wrote them, not recomputed on today's data. Buttons: "Cancel" and "Import set". Writes: one new set file (`POST /console/question-sets/sets/import`). A refused file shows "Not imported:" with the first errors (bad YAML, an unknown key, two questions with one id, no question, an e-mail address). A file over the cap shows "<file> is over 256 KB: not read." After an import, a status line says "Imported as `<set>` from `<set>`: N questions, expected facts as the file wrote them." plus any notes.

### The conversation dialog

"From a conversation" opens "A set from a conversation". The PO pastes the id of one of René's chat threads (`chat-` followed by 32 hex digits, shown in the chat's header; a hint "A thread id reads chat- then 32 hex digits." appears for a malformed one). The thread's messages become the questions, René's answers there are kept as the recording of René A and never asked again. Buttons: "Cancel" and "Make set". Writes: one new set file (`POST /console/bench/thread-sets`); no model is called. A refusal shows "Not taken:" with the reason (unknown thread, a thread still running, a thread with no message).

### The edit dialog

"Edit questions" opens "Edit the questions of `<title>`" on a set the PO may change (a copy, a generated set, an imported set). Each question has a text area for its words, which become literal once edited, and two areas for expected facts: "figures: label = value" and "cites: type ids | label", one per line (a module is cited by its name alone). A question with no tool named is scored on its figures and cites only. Buttons: "Save" (writes the edited question to the set file, `PUT /console/question-sets/sets/{set}/questions/{question}/content`) and a trash button "Remove `<id>`" (deletes the question, refused while another follows it and for the last one). A form "A new question" adds a question, with a "follows" select ("nothing: asked alone" or a question id) and the button "Add question" (`POST /console/question-sets/sets/{set}/questions`). An edit that cannot be read shows its reason under the question, for example "figure « … »: write label = value".

### The test card

The test card appears in each unfolded question of the workbench, under "Code expects": the table of rows "tests", "v1", "v2", "about" and "asked" described in "Expected facts of a question". It is written by code and never by a model, and a set written without cards shows the defaults.

Source: `web/app/console/questions/page.tsx`, `web/app/console/questions/questions-page.tsx`, `web/app/console/questions/generator-card.tsx`, `web/app/console/questions/lead-sets.tsx`, `web/app/console/questions/set-form.tsx`, `web/app/console/questions/set-aim.tsx`, `web/app/console/questions/set-edit-dialog.tsx`, `web/app/console/questions/import-dialog.tsx`, `web/app/console/questions/thread-dialog.tsx`, `web/app/console/questions/test-card.tsx`, `web/app/console/questions/expected.tsx`, `api/app/questiongen/routes.py`, `api/app/questiongen/subjects.py`, `api/app/bench/set_routes.py`, `evals/assistant/golden/README.md`
