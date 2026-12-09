---
title: "Prompts"
description: "Where to read every prompt, its versions, its rendered instructions and where it is used."
sidebar:
  order: 130
---

<!-- to write: opening paragraph: what this page answers and who it is for (console user, developer) -->

## The prompt list

<!-- to write: list -->

## A prompt's versions

<!-- to write: versions -->

## Rendered instructions

<!-- to write: system prompt by hash -->

## Prompt usage

<!-- to write: where used -->

## Related

<!-- to write: links to the neighbouring pages, one line each -->

## Existing text (to rework)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

Two screens about what René says to the model: **Prompts** reads the prompt files René actually sends, and
**Playground** talks to the active model with no prompt file at all.

#### Prompts

Every model call René makes is built from a prompt file in `api/app/prompts/`. A file is plain text: a version
header, notes on each version (what changed, and the evaluation delta), then a **system** part (the instructions,
with slots for trusted context the code fills, such as the product's modules or the semester's objectives) and a
**user** part (the data, with customer text delimited as untrusted data). The notes are never sent. The prompts are
in French, because what René writes for the PO is French.

The Prompts page (`/console/prompts`) lists every file, grouped by the graph that sends it in pipeline order, then
the shared retry prompt (sent by the LLM client itself after an invalid answer, in any step) and the evaluation
baseline (not used by the product). Each row gives the file's version, the steps that send it, the schema its answer
must fill, how many calls used it and when it was last used.

Clicking a file opens it in a side panel:

- **Instructions · system part** and **User template**, as written in the file, each slot marked by what it carries;
  customer text and its delimiters are highlighted in amber, as untrusted data.
- **Slots**: each placeholder, whether it carries trusted context or data, and its delimiter.
- **History**: the file's version notes.
- **Output schema**: the JSON schema the answer must fill (every call is a structured call, checked by code, with
  one retry that feeds the error back).
- **Last calls**: the latest calls that used it, each linking to its run and step on the [Runs](/console/runs/) page,
  where the call can be read as sent and as answered.

**Read-only, on purpose.** A prompt changes in git, then the evaluation runs again and the delta is noted in the
file's history. Editing a prompt from a web page would change René's behaviour without a trace. The page reads the
files and one declaration of where each is used (`api/app/console/prompt_usage.py`); calls are counted by Postgres from the
call log (`api/app/console/prompts.py`). The counts cover every version of a file, since the call log keeps the text
sent, not the version number.

#### Playground

The Playground (`/console/playground`) is a chat with the **active model**, directly: no tools, no product data, no
prompt file. It is a raw test of how a model reads and writes French before it is trusted with a step, or to try a
wording by hand before it goes into a prompt file.

- An optional **system prompt** on the left; paste a prompt's instructions there to see how the model takes them.
- The answer streams in; under it, the provider, the model, the time to the first token, the total time and the
  length.
- « New conversation » starts over; a Stop button cuts an answer short.

One request at a time, bounded (40 turns, 8,000 characters a turn), so a test never monopolises the self-hosted model
server. The active model is switched on the Architecture page (see [System](/console/architecture/)). Code:
`POST /llm/playground` in `api/app/platform/llm.py`.
