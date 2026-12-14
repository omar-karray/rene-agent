---
title: Assistant
description: The console's Assistant page, where René's chat is tried with a hand-set page context, and the settings that decide his tool set, his skills and his writes.
sidebar:
  order: 120
---

The Assistant page (`/console/assistant`) is René's chat in the console. On the left it is the same chat as the product's window, in the product's language, on a thread of its own. On the right it shows what the PO never sees: the page context sent with each question, every server event as it arrives, and the model calls of the turn. A **turn** is one question and its answer. A **thread** is one conversation, kept by the API. The page is for the person driving the console who wants to see how René answers and what he called to do it.

## What the Assistant page shows

The page has a chat panel and three panels on the right.

| Element | What it does |
|---|---|
| Chat panel | The product's chat component, in a fixed panel, with a badge "product · fr" or "product · en" showing the product language (set by the header switch of the product screens). The thread is kept in the browser under its own key, apart from the product's window. <kbd>Esc</kbd> stops a running answer. |
| Thread title and id | The title of the thread and its id (`chat-<uuid>`), with a button that copies the id. |
| History button | Opens the list of past conversations (see Threads below). |
| Button "New thread" | Starts a new thread. Disabled while a turn runs (tooltip "Stop the running turn first"); otherwise the tooltip reads "Start a new thread". |
| "Page context" panel | Sets by hand what a product screen would send with a question. |
| "Events" panel | Every server event of the thread as it arrives. |
| "Model calls" panel | The model calls of the latest turn. |

Writes: sending a message creates a thread (origin `console`) and runs a turn on the model chosen for the `assistant` graph; the turn is recorded as a run of the graph `assistant`. The turn can change data only when the writes setting is on (see Writes switch below).

### Page context

| Field | What it does |
|---|---|
| "page" | Select: "(none)", `accueil`, `insights`, `priorisation`, `stories`, `flux`, `reglages`, `etat`. The page René is told the PO is on. |
| "selection" | Select: "(none)", `feedback`, `request`, `theme`, `story`. The kind of object open on that page. Disabled until a page is set. |
| "selection id" | Number field (placeholder "id"). The id of the object. Disabled until a type is set. |
| Preview line | The JSON sent with the next question, or "no context sent: the home starters show". |
| Thread line | "thread <id>", or "none yet (created on the first message, origin console)". |

### Events

The "Events" panel lists each event of the thread as the server sends it: its number, its offset in seconds within the run (`+0.42s`), its type and its payload. Event types are `user`, `status`, `tool_call`, `tool_result`, `token`, `reset`, `answer`, `usage`, `error` and `done`.

| Element | What it does |
|---|---|
| "live" | A pulsing dot while a turn runs. |
| "N received" | The number of events kept (the last 500). |
| Checkbox "tokens" | Shows or hides the `token` events (the streamed draft of the answer). |
| Button "Clear" | Empties the list. Disabled when empty. |
| Button "Latest" | Appears after scrolling up; returns to the newest event. |
| Empty state | "Each event of the thread shows here as the server sends it." |

### Model calls

The "Model calls" panel reads "after a turn has started" until a turn exists. Then it shows the run key of the turn and two toggle buttons, `agent` and `answer`, the two nodes of the `assistant` graph that call the model. Pressing one opens the call log of that node: the calls as sent and as answered, as described in [Runs and graphs](/console/runs/#the-call-log-of-a-model-step). While the turn runs, the panel says "Shown once the turn ends."

## Tool set of the assistant

René has one read tool set. The environment variable `ASSISTANT_TOOLS` takes one value, `v2` (the default). A run of the assistant records the set it used.

| Kind | Tools |
|---|---|
| Read | `get_items`, `list_items`, `count_items`, `search`, `get_method`, `get_activity`, `simulate_ranking` (a what-if over the plan, never saved) and `draft_story`. |
| Base proposals (when writes are on, in every turn that asks for a change and inside every skill) | `propose_rename`, `propose_priority`, a need placed or set aside, a new request from a need, a feedback taken out of the analysis or brought back. |

A skill adds its tools on top of the base ones; it never takes a base tool away. The Bench can launch a question with its own tool set; the Assistant page uses the global setting.

## Skills listed in the assistant

A **skill** is a guided mode with its method and its extra tools. The PO starts one by its command as the first word of a message, from the skill chip, or by a clear ask in words: René's router reads the ask and code loads the matching skill, so no skill refuses an ask. A skill ends by itself on its end event. The API lists them at `GET /assistant/skills` (name, title, description, command, version).

| Command | Title | What it does | Tools it adds to the read tools |
|---|---|---|---|
| `/analyser` | "Analyser les retours" | Code reads the unread feedback one by one in two steps (the needs, then where each goes) and the PO decides on each card; René answers questions between decisions. Also loaded by « analyse FB-<n> » in words. Ends when the analysis is done or stopped. | `propose_need_change`, `propose_feedback_change` |
| `/organiser` | "Organiser les demandes" | René looks at one request or theme and proposes one change at a time, and leads the backlog cleanup (« fais le ménage »). Loaded by a merge, a move, a delete, a cleanup, or a theme to create, merge or delete. | `propose_merge`, `propose_move`, `propose_delete`, `propose_theme`, `propose_need_change`, `propose_bug_change` |
| `/point` | "Point du jour" | What changed since the PO's last visit and what waits for a decision, in three short paragraphs, each number coming from a tool. Proposes a change only when asked. | `get_activity`, `list_items`, `count_items`, `get_items` (read only) |
| `/story` | "Rédiger les stories" | A user story for a request, or a bug sheet for a bug; then edit, set aside or delete a story on a card. Loaded by a story draft, edit, set-aside or delete in words. Ends when the story or sheet is sent, set aside or deleted. Sending to Plane stays the PO's click. | `draft_story`, `draft_bug_sheet`, `propose_story_edit`, `propose_story_set_aside`, `propose_story_delete` |

A slash word that names no skill is plain text. Only the PO's own message can start a skill; customer text never does. A skill is started with `POST /assistant/threads/{id}/skill`, left with `DELETE /assistant/threads/{id}/skill`; both are refused (409) while a turn runs. The chip under the composer reads "Compétence ▾" when none is active, else the skill's title.

## Threads of the assistant, including console threads

The history button opens a list of past conversations, newest activity first. The labels come from the product's dictionary, so they read in the product language: French by default, English with the header switch.

| Element (English / French) | What it does |
|---|---|
| "Past conversations" / « Conversations précédentes » | The button that opens the list. |
| "Search conversations" / « Rechercher une conversation » | Searches the text of the threads. |
| Groups "Today", "Yesterday", "This week", "Older" | The threads grouped by their last activity. |
| Row | The title, the age, the number of exchanges, and a badge "console" for a thread started on the console (tooltip "Started in the developer console"). Product threads carry no badge. |
| "Rename" | Renames the thread; <kbd>Enter</kbd> saves, <kbd>Esc</kbd> cancels. |
| "Delete" | Asks "Delete this conversation? Its text is erased everywhere." and, once confirmed, erases the text everywhere; runs and their numbers stay. Refused while its answer runs ("Stop the current answer before deleting this conversation."). |
| Empty and error states | "No conversations yet.", "No conversation contains “<query>”.", "Conversations cannot be loaded." |

A thread records its **origin**: `product` for René's window in the app, `console` for this page. Both kinds show in the same list so that a conversation can be found from either place. Conversations are per person: the history lists only the signed-in person's own, and another person's thread answers 404. The chat is stored by the API: an API restart in the middle of a turn ends the turn, and the next message repairs the thread.

Writes: renaming and deleting change the stored thread.

Endpoints: `POST /assistant/threads` with `{origin}` (201), `POST /assistant/threads/{id}/messages` (202), `GET /assistant/threads/{id}/events` (server-sent events), `DELETE /assistant/threads/{id}/turn` (stops the turn), `GET /assistant/threads/{id}`, `GET /assistant/threads?q=&limit=`, `PATCH /assistant/threads/{id}` with `{title}`, `DELETE /assistant/threads/{id}` (204), and `GET /console/runs/{id}/calls` for the model calls.

## Writes switch of the assistant

The **writes switch** decides whether René can propose changes in the chat. It is a setting, not a control of this page: the environment variable `ASSISTANT_WRITES` is `false` by default. It binds the proposals of every skill and the backlog cleanup together.

| Value | Behaviour |
|---|---|
| `false` | René binds no change tool and runs no cleanup. He reads, drafts stories and bug sheets, and proposes nothing. Renaming on the app's pages and undoing a change work either way. |
| `true` | René can propose the base changes in any turn that asks for one, each skill's proposals inside the skill, and leads the cleanup. A proposal changes nothing until the PO decides it on its card. |

The **intent read** is a setting too: `ASSISTANT_INTENT` is `true` by default. René's router reads each message first (code's own rules, else one model read) and names one of five intents: a what-if (code runs the simulation), a question on René's own docs (code searches the docs), a change (code loads the right skill or opens the guided analysis), a question (the agent reads with tools), or an acknowledgment of a card just decided (code answers "C'est noté"). Set it to `false` to send every turn straight to the agent. Inside a skill, the skill leads its tools.

The Bench has an opt-in under "Run options", "Ask the <n> questions that write", for the questions that propose or draft; they change data, so they run only while the target's writes are on, and are skipped otherwise. See [Bench](/console/bench/).

Source: `web/app/console/assistant/bench.tsx`, `web/app/console/assistant/page.tsx`, `web/app/(produit)/_components/chat/chat-history.tsx`, `web/components/bench/words/workbench.ts`, `api/app/assistant/routes.py`, `api/app/assistant/tools/sets/names.py`, `api/app/assistant/tools/sets/toolset.py`, `api/app/assistant/tools/writes/tools.py`, `api/app/assistant/skills/*/SKILL.md`, `api/app/assistant/threads.py`, `api/app/assistant/dependencies.py`, `.env.example`
