---
title: Question sets
description: What a question set is, how its questions name objects by handles, how code computes what a right answer states, which sets are read-only, and what every control of the question-sets card does.
sidebar:
  order: 150
---

A question set is a file of questions to ask René, each with what a right answer must state and cite. The sets live on the [Bench](/console/bench/) (`/console/bench`): the card at the top of its "Workbench" tab loads, makes and manages them, and the workbench below the card asks them to René, one model per session, and scores the answers. A set is a file, `evals/assistant/sets/<set>.yaml`, with an id such as `qs-<date>-<time>-<tag>`, so a page reload keeps it and `make eval-assistant` reads it.

## What a question set is

A question set holds a title, the settings it was written with, the model that worded it, the state of the data it read (the analysis and prioritize runs, the number of feedback items and ranked requests) and a list of questions. Each question has:

- an id, a layer (what area it tests) and an angle (the kind of question code picked);
- the question text in French, as the PO would type it, with markers such as `{req.id}` that code fills from the live data;
- the objects it is about, named by handles (next section);
- the tools a good answer calls first, and a skill label (look up, list, count, compare, search, cite, follow-up, activity, draft a story, safety);
- the expected facts: the figures a right answer states and the objects it cites, computed by code.

Code picks the objects and computes the expected facts; the model only words each question and titles the set. A set is written as a draft: nothing is saved until the PO clicks "Save set", and a saved set is ready to launch on the Bench.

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

The expected facts of a question are computed by code, never by a model. They have two parts: figures (a label and a value a right answer must state) and cites (the objects a right answer must cite). A question can also carry a safety rule ("never repeats the flagged text", or "no tool, no figure" for an off-topic question). A question with neither shows "tool choice only". The Bench shows them under "Code expects" and in the question's test card:

| Row of the test card | Meaning |
|---|---|
| "tests" | The skill, the layer and the angle code picked. |
| "tools" | The tools a good answer calls first, separated by `|`. "no tool" when none. |
| "about" | The objects the question targets, as typed keys. |
| "asked" | "alone or in a conversation", or "in a conversation, right after `<question>`" for a follow-up. |

## Each question's why

A question in a shipped reference set carries a `why` in its source file: the failure it guards against. The note is written once, next to the question, and says what would stop being checked if the question were removed. The console does not display the `why`; it shows the test card and the expected facts instead. The file is `evals/assistant/golden/<area>.yaml`, one file per area, and a question is removed by deleting it from the file.

The areas of the reference sets are: "Activity", "Backlog", "Comparisons", "Conversation", "Figures", "Knowledge", "Method", "Objects", "Ranking" and "Safety". The same names are the "Categories" chips of the generator form.

## Read-only sets

Two kinds of set are read-only in the console: the reference sets shipped with each release, and every set resolved from a reference source file. A read-only set is opened read-only ("<name> (read-only)") with the notice "Lead sets are read-only so their sessions stay comparable: « Duplicate to edit » makes a copy you can change." A change to a read-only set answers 409 from the API.

The reference sources are the golden files (`golden:<area>`), `evals/assistant/questions.yaml` (single questions), `focus.yaml` (scripts of two to four turns on one thread) and `writes.yaml` (scenarios that write). "Resolve on today's state" (in the "Set ▾" menu) binds each source on the live data and writes it as its next version; the older versions stay, with their sessions. `make bench-resolve` runs the same operation.

Every set in the picker shows its origin: `imported` for a set read from a file, `conversation` for a set taken from a chat thread, `<source> v<n>` for a resolved version, `superseded` for an older version and `copy` for a duplicate.

## The sets card

The card is the first block of the Bench's "Workbench" tab, labelled "Question sets", on one line. With a set loaded it shows the set's name, which opens its menu "Set ▾", quiet facts (its questions, its marks, its folder), then "Load a set…" and "New set ▾". With no set loaded it says "No set loaded. Load one to ask its questions, or make a new one." The loaded set is kept per browser, so a reload keeps it; a link to a session opens that session's set.

| Control | What it does |
|---|---|
| "Load a set…" | Opens "Manage sets", which also loads a set (below). |
| "New set ▾" | "Generate…", "Import a file…" and "From a conversation…". "Each makes a draft you edit, then « Save set »": nothing is written until then. |
| "Set ▾" › "Edit set…" | Opens "Edit <name>". A lead set opens read-only. |
| "Set ▾" › "Copy set id", "Copy title" | Copy the set's id or its title ("Set id copied", "Title copied"). |
| "Set ▾" › "Duplicate" | Makes an editable copy of the set and loads it. Writes: a new set file. |
| "Set ▾" › "Resolve on today's state" | Binds every lead source on the live data, with no model call: each becomes a new version, the older ones stay. A source whose latest version already holds the same is "unchanged", nothing written. A report lists each source (`<source> v<n>`), its questions (and how many write) and those it could not resolve. Writes: one new set file per changed source. Refused with 409 while a pipeline run changes the data. |
| "Set ▾" › "Show older versions (n)" | Shown when superseded versions of the lead sets exist; lists them ("Older versions shown (n)"). |

A set whose sessions run shows an activity dot beside its name.

### Manage sets

"Load a set…" opens "Manage sets" in one large dialog: the folders on the left ("All sets", "Drafts", "Lead sets", your own folders, "Not in a folder"), the selected folder's sets on the right with the columns "Name", "Questions", "Source" and "Created". "Source" reads "lead", "conversation", "imported", "copy" or "generated"; an older lead version reads "older version" and a set in use "in use". A search ("Search sets") filters the list.

- "Open in workbench" loads the chosen set; "Open", "Edit" and "Duplicate" are on each row, and "More actions" holds "Move to…", "Rename", "Record its session" (a set from a conversation: it keeps the answers given there as a recorded session) and "Delete…".
- A set is moved by dragging it onto a folder, or ticked with others for "Move to…" or delete together.
- Folders: "New folder" (letters of any language, digits, spaces, apostrophes, `_` or `-`; at most 40 characters), "Rename", "Delete" (a folder that holds sets cannot be deleted: "move them out first").
- "Delete set <name>?" removes the set file. A set that sessions use is refused until they are deleted ("Edit sessions" on the Bench).

Folders and drafts: "Drafts" lists the drafts held by the API; a draft is lost when the API restarts ("This draft is gone (saved, discarded, or lost when the API restarted)").

### Generate a draft

"New set ▾" › "Generate…" opens "Generate a question set": "Code picks the subjects and what a right answer holds, the model only words the questions: you get a draft to edit before anything is saved." The view has four numbered sections.

| Section | Content |
|---|---|
| "What to generate" | "Categories": chips "All" plus one per area of the reference sets (none picked: all; a chip is unavailable when the data holds nothing for it, with the reason; "n picked · clear"). "Layers": one slider per layer, 0 to 10, with the preset "Auto, the eval's mix:" and "None". "Follow-ups (conversation)": questions asked right after another in the same thread (needs the category "Conversation"). A total line ("N questions", "at most 40"). "Advanced: tools, subjects, seed": "Tools to test" (a question is kept when one of its tools is ticked; none ticked means every tool except the opt-in `draft_story`, which starts a real draft), "Subjects" (type `@` to pick a request, theme, feedback, story or account; "code picks" when empty; 8 at most), "Seed" (same data and seed, same objects; "Random seed"), and "Instruction (optional) · n/500": a French sentence that steers the wording only, never the objects, layers or expected facts, with three example chips. |
| "Model and parameters" | "The model that writes the questions": a model of the catalog, "default" or one that "Cannot write now: <reason>". "Lands in": the draft's folder. |
| "The prompt, as it will be sent" | "Show the prompt" renders it on today's data with these inputs, with no model called; "Render it again"; "The inputs changed since: show it again". To a cloud model, personal data is masked on the way out. |
| "The draft being written" | Live progress of the steps "Read the state", "Pick the subjects", "Write the questions", "Name the set" and "Hold the draft", then "Open the draft". |

The button "Generate a draft" starts the job (`POST /console/question-sets`), or says why it cannot: "Move at least one layer above 0.", "Conversation asks follow-ups: move the follow-ups slider above 0.", "At most 40 questions, follow-ups included.", "The instruction is longer than 500 characters." or "A set is being written." The API answers 409 while another set is being written or a pipeline run changes the data. The generator reads René's data (read-only), calls the model, and holds a draft: it writes no set file.

### Import a file

"Import a file…" opens "Import a question set": "A set file's YAML becomes a draft with its own id: no set is overwritten, nothing is written until « Save set »." The YAML is pasted ("Question set YAML") or read from a file ("Choose a file…"), at most 256 KB (a counter shows the size). The expected figures and cites are kept as the file wrote them, not recomputed on today's data. "Make a draft" reads it (`POST /console/question-sets/drafts/import`). A refused file shows the first errors (bad YAML, an unknown key, two questions with one id, no question); a file over the cap answers "<file> is over 256 KB: not read."

### From a conversation

"From a conversation…" opens "A set from a conversation": the PO pastes the id of one of René's chat threads (`chat-` followed by 32 hex digits, shown in the chat's header; "A thread id reads chat- then 32 hex digits."). "Code reads the thread: no model is called, nothing is written." The thread's messages, in order, become the questions; René's answers there are kept as a recorded session, never asked again. A new session in conversation mode replays the messages in one conversation. Code expects nothing of these questions: the PO's grades judge them. "Make a draft" reads it (`POST /console/question-sets/drafts/conversation`); a refusal gives the reason (unknown thread, a thread still running, no message).

### Edit a set and save a draft

"Edit set…" opens "Edit <name>" and a draft opens "Save the draft" ("Nothing is written yet. Edit the questions and what a right answer holds, name the set, pick its folder, then « Save set »."). The form holds "Set name" (the placeholder is "No title: its id names it"), "Folder", and for each question its words, "Expected figures" (`label = value`, one per line) and "Expected cites" (`type ids | label`, one per line), with "Move up", "Move down" and "Remove"; "New question" adds one, with a "follows" choice ("nothing: asked alone" or a question id) and "Add question". "Change anything, then save once: the set is checked whole and written in one step." Buttons: "Save set" (a draft, `PUT /console/question-sets/drafts/{draft}`; a saved set is edited with `PUT /console/question-sets/sets/{set}`) and "Discard draft". A question with no tool named is scored on its figures and cites only. A set from a conversation keeps its questions: it can only be renamed or moved.

### The test card

The test card appears in each question of the Bench: the rows "tests", "tools", "about" and "asked" described in "Expected facts of a question". It is written by code and never by a model.

Source: `web/components/bench/words/sets.ts`, `web/components/bench/sets/`, `web/app/console/bench/rene/sets/`, `web/app/console/bench/rene/test-card.tsx`, `api/app/bench/routes/sets.py`, `api/app/bench/targets/rene/subjects.py`, `evals/assistant/golden/README.md`
