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

## Tool set of the assistant (v1 and v2 setting values)

The **tool set** is the list of read tools René can call. It is a setting, not a control of this page: the environment variable `ASSISTANT_TOOLS` takes `v1` or `v2`, and `v2` is the default.

| Value | Tools |
|---|---|
| `v2` | Six general read tools: `get_items`, `list_items`, `count_items`, `search`, `get_method`, `get_activity`; plus `simulate_ranking` (a what-if over the plan, never saved) and `draft_story`. |
| `v1` | Thirteen named read tools: `search_feedback`, `count_feedback`, `get_themes`, `get_ranking`, `get_object`, `search_backlog`, `search_wiki`, `search_docs`, `get_product_modules`, `list_accounts`, `get_bug_triage`, `get_method`, `get_activity`; plus `draft_story`. |

The older names `classic` and `six` are read as `v1` and `v2`. A single message can carry its own `tools` value; only the [Assistant workbench](/console/assistant-workbench/) sends it, so a model can be compared on both sets. The Assistant page itself always uses the global setting. A run of the assistant records the set it used.

## Skills listed in the assistant

A **skill** is a guided mode the PO starts by typing its command as the first word of a message. The API lists them at `GET /assistant/skills` (name, title, description, command). Each skill declares the tools it may use.

| Command | Title | What it does | Tools it may use |
|---|---|---|---|
| `/analyser` | "Analyser les retours" | Code reads the unread feedback one by one and proposes where to put each need; the PO decides each proposal, René answers questions between decisions. | `get_items`, `list_items`, `search` |
| `/organiser` | "Organiser les demandes" | René looks at one request or the requests of a theme and proposes one change at a time (merge, move, rename, « Pas une demande »), which the PO decides on its card. | `get_items`, `list_items`, `search`, `propose_rename`, `propose_merge`, `propose_move`, `propose_delete` |
| `/point` | "Point du jour" | What changed since the PO's last visit and what waits for a decision, in three short paragraphs, each number coming from a tool. | `get_activity`, `list_items`, `count_items`, `get_items` |

A slash word that names no skill is plain text. Only the PO's own message can start a skill; a customer text cannot. A skill is started with `POST /assistant/threads/{id}/skill`, left with `DELETE /assistant/threads/{id}/skill`; both are refused (409) while a turn runs.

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

A thread records its **origin**: `product` for René's window in the app, `console` for this page. Both kinds show in the same list so that a conversation can be found from either place. The chat is stored by the API: an API restart in the middle of a turn ends the turn, and the next message repairs the thread.

Writes: renaming and deleting change the stored thread.

Endpoints: `POST /assistant/threads` with `{origin}` (201), `POST /assistant/threads/{id}/messages` (202), `GET /assistant/threads/{id}/events` (server-sent events), `DELETE /assistant/threads/{id}/turn` (stops the turn), `GET /assistant/threads/{id}`, `GET /assistant/threads?q=&limit=`, `PATCH /assistant/threads/{id}` with `{title}`, `DELETE /assistant/threads/{id}` (204), and `GET /console/runs/{id}/calls` for the model calls.

## Writes switch of the assistant

The **writes switch** decides whether René can propose changes in the chat. It is a setting, not a control of this page: the environment variable `ASSISTANT_WRITES` is `false` by default.

| Value | Behaviour |
|---|---|
| `false` | René binds no change tool. He reads and drafts stories, and proposes nothing. Renaming on the app's pages and undoing a change work either way. |
| `true` | René can propose a rename of a request or a theme and a priority change. A proposal changes nothing until the PO applies it with the button on its card. |

The **intent read** is a setting too: `ASSISTANT_INTENT` is `true` by default and makes René read what the PO wants first (a what-if, a question on René's own docs, a change, any other question) before the agent picks a tool. Set it to `false` to send every turn straight to the agent. The read applies to the six-tool set only, and not inside a skill the PO started.

The skill `/organiser` proposes changes through its own tools, always decided by the PO on the card. The question workbench has an opt-in under "Launch options" for the questions that write; it needs `ASSISTANT_WRITES` on, and skips them otherwise.

Source: `web/app/console/assistant/bench.tsx`, `web/app/console/assistant/page.tsx`, `web/app/(produit)/_components/chat/chat-history.tsx`, `api/app/assistant/routes.py`, `api/app/assistant/tools/sets/names.py`, `api/app/assistant/tools/sets/v1.py`, `api/app/assistant/tools/sets/v2.py`, `api/app/assistant/skills/`, `api/app/assistant/threads.py`, `.env.example`
