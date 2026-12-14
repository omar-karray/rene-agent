---
title: Prompts
description: Which prompt files René sends to the model, which steps use them, and how to read a prompt, its versions, its rendered instructions and its usage in the console.
sidebar:
  order: 130
---

The Prompts page of the console (`/console/prompts`) is a read-only catalogue of every prompt file René sends to a model. A prompt file is a Markdown file in `api/app/prompts/`: a version header, notes per version, a system part (the instructions) and a user part (the data). The prompts are written in French, because what René writes for the PO is French.

<!-- screen: console-prompts.png -->

Read-only: the page has no button that writes. A prompt changes in git, then `make eval` measures the change. The page reads the API with `GET /console/prompts` (the list) and `GET /console/prompts/{name}` (one prompt).

## The prompt list

The page opens on a title "Prompts" and the text "Every prompt file, the graph and nodes that send it, the schema its answer fills, and its use from the call log. Click one for its text, its customer-text slots and its last calls." A line below reads "Read-only: a prompt changes in git (`api/app/prompts/`), then `make eval` (rule 6)."

The list is split into groups, one table per group. A group is a graph (a LangGraph pipeline). The groups come in the order below: the pipeline graphs first, then the two groups for prompts that belong to no graph, then the groups of the two graphs the PO drives step by step.

| Group | What it holds |
|---|---|
| `analyze` | The prompts of the analysis: reading feedback, judging needs, writing requests, matching to the backlog, naming themes. |
| `prioritize` | The prompts that assess impact, propose MoSCoW and explain ranks. |
| `story` | The prompts that draft, critique, revise and estimate a user story. |
| `assistant` | The prompts of René's chat: `read_intent` (the router that reads the PO's message when code's own rules do not), the system prompt, the nudge and the answer prompt. |
| `seedgen` | The two prompts of the dataset generator (companies, feedback drafts). |
| `questiongen` | The two prompts of the question-set generator (a question, a set title). |
| `shared` | "Sent by the LLM client itself, in any node: the one retry of a structured call." |
| `eval` | "Not used by the product: the free-agent baseline that make eval-baseline measures." |
| `guided_analysis` | `explain_routes`: René's one sentence per need on a routes card of the guided analysis, saying why code chose that route. Code checks that every need is covered once and that no figure is invented, and never lets the sentence change a route. |
| `bug_sheet` | `draft_bug_sheet`: a bug's sheet drafted from its needs (title, impact, steps each with a reporter's exact words, expected, actual, module). Code checks the quotes word for word and writes the severity, the accounts and the evidence. |

Each table has six columns.

| Column | Meaning |
|---|---|
| "prompt" | The file name without `.md`, with a one-line note on what the model answers. A click opens the prompt. |
| "version" | `v` plus the version number from the file header. "unversioned" (in amber) marks a file without a header: the retry prompt, which is sent as is. |
| "nodes" | The graph nodes that send the prompt. "any node" for the shared retry, "—" for the eval baseline. "as a message" is added when the prompt is sent as an extra message inside another call. |
| "output schema" | The name of the Pydantic class the answer is validated against, or "—" when the prompt has no schema. |
| "calls" | The number of logged model calls that used the prompt, across every version of the file. "—" means the prompt runs outside the graphs, so outside the call log. |
| "last used" | The run and time of the latest call, as `RUN-<n> · date`, linking to the Runs tab with that run and node open. "never" when no call is logged. |

While the list loads, a placeholder is shown. If the API fails, the page shows "Could not load: " followed by the error message.

A footnote under the tables says how calls are counted: "Calls count every version of a file since the call log exists: matched by the run's graph and node, or, for a prompt sent as an extra message, by that message's opening. The eval baseline runs outside it."

The prompt files in other console pages link here: a call in the Runs tab and a node in the Graphs tab show a chip with the prompt's name (title "Open the prompt `<name>`"), which opens `/console/prompts?name=<name>`.

## A prompt's versions

A prompt's versions are kept in the file itself. The first line is a header such as `<!-- version: 6 -->`. Comments after it hold the notes of each version: what changed and the evaluation delta measured by `make eval`. The notes are never sent to the model.

Clicking a row opens a side panel, and the address becomes `/console/prompts?name=<name>`, so the panel can be linked. The panel header shows the file name, a chip with the version (`v6`, or "unversioned"), and the text "`api/app/prompts/<name>.md` · read-only: it changes in git, then `make eval`."

The "History" section of the panel lists each note of the file, one per line: the version label in monospace, then the note. The aside next to the title reads "v6, from the file's notes". When the file has no header and no notes, the section shows "No version header and no notes: this file is sent as is."

## The prompt detail panel

The panel opens with a four-line summary, then the sections. Each prompt shows all of them.

| Part | Content |
|---|---|
| used by | The graph (a link to its page in Runs) and the nodes that send the prompt. "any node with a structured call" for the retry; "the eval baseline, outside the product" for the baseline. |
| sent as | "instructions (system part), then the user message", or "an extra human message inside another prompt's call". |
| answer | The output schema name and the note on what the model answers. |
| calls | The call count and how calls are matched: "matched by the run's graph and node, every version", or "matched by the opening of the message it is sent as, every version". "outside the call log" when not logged. |
| "Instructions · system part" | The system text as written, with each slot `{name}` marked. "None: the whole file is one message, sent as is." when the file has no instructions part. When the prompt is sent as a message the part is dimmed with "not sent: only the user part goes out". |
| "User template" | The user part as written. Aside: "amber: customer text, untrusted data (rule 11)". |
| "Slots" | A table with the columns "slot", "part", "carries" and "delimited by". "No slot: the text is sent as written." when empty. |
| "History" | The version notes, as described above. |
| "Output schema" | A fold named `<schema> · JSON schema` that opens the JSON schema. Without a schema, the note on the answer is shown instead. |
| "Last calls" | Up to ten newest logged calls, each a row with the run, graph, node, `call <n>` and time; a click opens the run and node in Runs. "None in the call log." or "Not logged: it runs outside the graphs." when empty. |

### Slots and customer text

A slot is a `{name}` placeholder that code fills when it builds the prompt. In the system part a slot carries trusted context filled by code (the "carries" column reads "trusted context, filled by code"). In the user part a slot carries data, never instructions. Customer text, and text written from customer text, is untrusted: it is shown in amber, with an "untrusted" marker, and the "delimited by" column names the tag that wraps it (for example `<retour_client>`), or "its own message" when the slot is a whole message. Where the file does not write the tag itself, the template shows "each in `<tag>`, written by code". Hovering over a slot shows the same explanation.

The page returns 404 with the message "unknown prompt" for a name that is not in the list.

## Rendered instructions

The text a model receives is not the file: code fills the slots, adds modules and persona text and the page notes. The rendered system prompt of every logged call is stored once per distinct text, under its SHA-256 digest.

In the Runs tab, opening a call shows a button "Show instructions (system prompt) · `<first 10 characters of the sha>`" (it reads "Hide" once open). The first click fetches the text with `GET /console/system-prompts/{sha}` and shows it in a block titled "instructions · `<n>` chars". An unknown digest answers 404 "unknown prompt". The same call also shows the messages sent ("sent · human") and the answer ("answer · written by the model"). A call that needed a second attempt carries a "retry" badge; its second message comes from the shared retry prompt.

The prompt page shows the template; the Runs call log shows what was actually sent. The call log matches a call to a prompt by graph and node rather than by this text, so a prompt edit does not detach earlier calls.

## Prompt usage

The usage of each prompt is declared once, in code, and read by this page and by the call log. A call is matched to its prompt by one of two rules:

- Instructions (system part, then the user template): by the run's graph and node. Every model call is tagged with its node, and a node sends the instructions of one prompt.
- Message (the nudge and the retry prompt): by a human message that starts with the prompt's fixed opening, the file's text before its first slot.

The counts are computed by the database, not by the model. The eval baseline runs outside the graphs: its count is "—".

Related console pages: [Runs](/console/runs/) for the call log, [Utilities](/console/utilities/) for step evaluations.

Source: `web/app/console/prompts/page.tsx`, `web/app/console/prompts/prompts-page.tsx`, `web/app/console/prompts/prompt-detail.tsx`, `web/app/console/_components/prompt-link.tsx`, `web/app/console/runs/calls-panel.tsx`, `api/app/console/prompts.py`, `api/app/console/prompt_usage.py`, `api/app/prompts/*.md` (among them `read_intent.md`, `explain_routes.md`, `draft_bug_sheet.md`)
