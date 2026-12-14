---
title: Providers
description: What a model provider is in the console, how to add, edit, test and delete one, how its key is sealed and never shown again, and how privacy decides whether its calls are masked.
sidebar:
  order: 165
---

The Providers page of the console (`/console/settings/providers`) shows where each model runs, its key and whether it answers now. A provider is a place where models run: a self-hosted OpenAI-compatible server (LM Studio, llama.cpp's `llama-server --jinja`, Ollama, vLLM) or a cloud API such as Mistral. Providers are data: the environment's providers are declared in `.env`, the others are added and kept in the console. The catalog of models is on [Models](/console/models/); the model each graph calls is chosen on [Assignments](/console/assignments/).

The page has two sections: "Inference" ("The servers and APIs that answer the graphs' calls") and "Embeddings" ("Text turned into vectors for search: in process or self-hosted, never a cloud API"). The button "Add a provider" is at the top right. The page reads `GET /console/llm/providers` and each enabled provider's `GET /console/llm/providers/{id}/connection` when the page opens.

## The provider cards

Each provider is one card, folded to one line: its name and id, its state, its default model ("default model <model>" or "no default model") and its actions. A click on the card unfolds its facts.

The state reads "connected", "checking…", "not tested", "failing" or "disabled", with the latency ("120 ms") and the mark "key set" or "no key".

| Action | What it does |
|---|---|
| "Test" ("Testing…" while it runs) | Reads the models the provider serves (`GET {base}/models`) and sends no text. It also brings the windows of the catalog's models up to date with what the provider reports (never one the PO set). Open to every signed-in person, reviewers included. Disabled for a disabled provider. |
| "Add models…" | Opens the dialog of [Models](/console/models/#add-models) on this provider. Disabled while the provider is disabled ("Enable the provider to add its models"). |
| "⋯" | A console provider only: "Edit", "Set key" (or "Replace key" when one is set), "Enable" or "Disable", and "Delete". |

A provider declared in `.env` shows "Set in .env" instead of "⋯" and is read-only in the console ("From .env: edited there, then restart the API"). The page also tells how to apply such a change: edit `.env`, recreate `copilot-api` (a plain restart does not reload it), then "Test".

### The facts of a card

Unfolded, a card lists:

| Fact | Meaning |
|---|---|
| "Protocol" | "Mistral API" or "OpenAI-compatible". |
| "Privacy" | "Cloud: every call masked (rule 12)" or "Self-hosted: its calls are not masked". |
| "Base URL" | The address the provider is called on, with no credentials, query or fragment; "not set" when empty. |
| "Key" | Never the value: "set" with where it is kept ("sealed in the console", or "in .env (<NAME>)"), or "no key". An admin also sees who set it and when. |
| "Reads from .env" | For an `.env` provider: each configuration name with "set" or "not set", never a value. |
| "Concurrency" | How many calls run at the same time, "<n> at a time". |
| "Last read" | The last "Test": its status ("ok", "not OpenAI-compatible", "refused", "unreachable"), latency, and counts "<n> served · <n> in the catalog · <n> new". |
| "Catalog" | "<n> models in the catalog", a link to the Models page filtered on this provider. |

When the provider cannot run now, the card says "Cannot run now: <reason>", for example a cloud provider whose key is missing. The "Test" line reads "Answers", "Answers slowly", "Refused" (check the key), "Unreachable" (check the base URL) or "Not OpenAI-compatible" (check the base URL).

## Privacy: which calls are masked

A provider's privacy class decides whether the text it receives is pseudonymised first. The masking follows the class, never the provider's name.

- "Cloud" (third party): every call is masked on the way out. Names of people and customer organisations known to René, e-mail addresses, phone numbers and URLs become placeholders such as `[PERSONNE_1]` or `[EMAIL_1]`, and the answer is restored on the way back. This is code in `app/core/redaction.py`, not a setting.
- "Self-hosted": the text stays on a server you run, so its calls are not masked.

A provider added in the console is "Cloud", masked, unless an admin confirms it is self-hosted by ticking "This server is ours." (the API refuses `self-hosted` without that confirmation). A name that does not appear in René's own data is not detected, since the masking matches known names rather than guessing. `make pii-check` scans the calls logged on Mistral for names, e-mail addresses, phone numbers and URLs and expects zero findings; the Utilities page runs the same check.

## Add a provider

"Add a provider" opens one dialog, "Pick a starting point, then check that it answers."

| Field | Meaning |
|---|---|
| "Start from" | "Your own server" ("Any OpenAI-compatible server") or a preset (a protocol and a privacy class). |
| "Id" | 1 to 16 lowercase letters, digits or inner dashes; it prefixes its models (`<id>/…`) and cannot change later. |
| "Name" | The label shown on the cards. |
| "Protocol" | "Mistral API" or "OpenAI-compatible". |
| "Base URL" | Without a key in it: the key has its own field. |
| "Privacy" | "Cloud" ("every call is pseudonymised on the way out") or "Self-hosted" ("the text stays on your server, so calls are not masked"); self-hosted asks the tick "This server is ours." |
| "Key" | "Paste": sealed at once with `SECRETS_KEY` and never shown again, not even to an admin. ".env": the name of an environment variable the API reads (set it there, then restart). "None": a server that asks for no key. |
| "Concurrency" | Calls at a time, 1 to 32. |

"Add provider" saves it; the fields to fill are listed under the button ("To fill: …"). Once added, "Test" on its card reads `/models`. "Edit" changes the name, base URL, concurrency and privacy; only what changed is sent. A key is replaced from its card ("Set key" / "Replace key", "New key", "Save key"): "Sealed with SECRETS_KEY at once; never shown again, not even to an admin." Writes: `POST /console/llm/providers`, `PATCH /console/llm/providers/{id}`, `PUT /console/llm/providers/{id}/key`.

## Delete a provider

"Delete" asks "Delete <id>?": the provider's key and its models go with it. The deletion is refused (409, naming the graphs) while a graph is assigned one of its models: reassign it first on Assignments. `.env` providers cannot be deleted.

## The Embeddings card

The "Embeddings" card is read-only ("Set in .env"). Its facts: "Backend" ("in process (fastembed), no server" or "a model server"), "Runs on" ("its own server (EMBEDDINGS_URL)" or "the self-hosted LLM's server (EMBEDDINGS_URL not set)"), "Base URL" when a server answers, "Reads from .env" (`EMBEDDINGS_BACKEND`, `EMBEDDINGS_MODEL`, `EMBEDDINGS_URL`, `EMBEDDINGS_API_KEY`: set or not set) and, for a server, "Last read" ("served" or "not served", with the latency). Its "Test" reads the same server's `/models`.

## Keys

A key never appears in a response, an error, a log line or the activity feed: it is sealed with `SECRETS_KEY` the moment it is submitted. `make secrets-rotate` makes a new `SECRETS_KEY`, re-seals every console provider's key, writes `.env` and restarts the API. Every write on this page is an admin's; a reviewer can use "Test" and sees the other actions greyed ("Read-only: an admin changes this"). See [Read-only accounts](/console/#read-only-accounts).

Source: `web/app/console/settings/providers/providers-settings.tsx`, `web/components/kit/console/providers.tsx`, `web/components/kit/console/provider-form.tsx`, `web/components/kit/console/words.ts` (`PROVIDERS`, `PROVIDER_FORM`, `KEY_MODAL`, `TEST_LINE`), `api/app/kit/console/routes.py`, `api/app/kit/llm/catalog.py`, `api/app/core/redaction.py`, `Makefile` (`secrets-rotate`, `pii-check`)
