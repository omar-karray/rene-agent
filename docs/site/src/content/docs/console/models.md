---
title: Models
description: How the console's Models page lists the catalog of models, how a model is verified before a graph may take it, how models are added, edited and removed, and how the model file carries the catalog between stacks.
sidebar:
  order: 170
---

The Models page of the console (`/console/settings/models`) is the catalog: every model René may be given, which provider serves it, what it can do, whether it passed its verification and which graph uses it. Which model each graph calls is chosen on [Assignments](/console/assignments/); where a provider runs and its key are on [Providers](/console/providers/). A graph can take a model only once the model's verification passed what the graph needs.

The page has two sections. "Inference" holds "The models a graph may be given". "Embeddings" holds "The model that turns text into vectors; not chosen per graph".

## The catalog table

Filters above the table: "Search models", "Provider" ("All providers" or one), "Verification state" ("All states", "Verified", "Not verified", "Failed") and "Clear filters". A line counts the models shown ("<n> of <m> models"). When the catalog is empty the page says "No model in the catalog yet. « Add models » lists what a provider serves, or takes the ids you type."

| Column | What it shows |
|---|---|
| "Model" | The model's label and its catalog id, `<provider>/<served id>`. |
| "Provider" | The provider that serves it, and whether it serves it now ("serves it now", "does not serve it", "not read"). |
| "Scope" | "product: René's graphs and the lab", or "lab: the generators and the bench only". A lab model is refused by the product graphs. |
| "Capabilities" | Chips "tools", "JSON", "vision", "reasoning", or "none declared"; its window ("ctx <tokens>") and maximum output ("out <tokens>"), or "provider defaults". |
| "Verification" | "verified <date>", "never verified", or "failed" with the steps missed ("missed a tool call"). |
| "Used by" | The graphs assigned to it, or "not assigned". |
| "Actions" | "Verify", "Edit", "Remove", and a link to the model's page. |

## Verifying a model

"Verify" runs a probe on the model through its provider's own client, so the provider's gate, the PII masking and the model's quirks apply: a tool call, the two-round tool loop and a JSON schema answer. The result is stored with its date. A model added is never verified, and a graph cannot take it until it passed what that graph needs (see [Assignments](/console/assignments/)). The API answers 409 with the reason when the provider or the model cannot run now.

## The model's page

A click on a model opens its page ("Models" goes back). It shows: "Provider", "Served id", "Capabilities", "Context", "Max output", "Price / M tokens", "Scope", "Enabled", "Quirks", "Parameters"; "Verification" with each step ("Tool call", "Tool loop", "JSON schema") marked "passed" or "failed"; "Used by", or "No graph is assigned to it."; and a link to "Assignments". A window is "from the provider" or "set by you"; a window set by the PO is never changed by a test.

## Editing and removing

"Edit" opens "Edit <id>": "Name", "Context", "Max output" (tokens), "Capabilities", "Quirks", "Price in" and "Price out" (per million tokens) with a "Currency" (three capital letters), "Scope", "Parameters" (a JSON object sent with each call) and "Enabled". Writes: `PATCH /console/llm/models/{id}`. Emptying the window makes it read again at the next "Test" of the provider.

"Remove" asks "Remove <id>?" and takes the model out of the catalog. The API answers 409 while a graph is assigned the model, and for a model that `.env` lists for an environment provider: disable it instead.

## Add models

"Add models" opens one dialog, from the page or from a provider's card. A model added is never verified.

- "From the provider": the models the provider serves now (read from its `/models`), searchable ("Search served models"), those already in the catalog marked, "Select all new (<n>)", and the window the provider reports for each. A provider that cannot list its models says "It cannot list its models now (<reason>): type their ids instead."
- "Type it": "Model ids", one per line, as the provider serves them.
- "Scope": product or lab. At most 50 are added at a time ("At most 50 at a time").

Each model comes with the known quirks of its family. Writes: `POST /console/llm/models`.

## The model file

"Model file" carries the whole catalog as YAML from one stack to another. It never holds a key.

- "Export model file" downloads `models.yaml`: providers and models.
- "Import a model file" takes a file or pasted YAML, at most 256 kB (the API refuses a larger one). "Import file" adds and updates, never deletes; providers declared in `.env` keep their `.env` definition. The result counts "Providers added", "Providers updated", "Providers kept as in .env", "Models added" and "Models updated"; "Nothing to change: the catalog already holds this file." when it matches.

Writes of the page (verify, edit, remove, add, import) are an admin's; a reviewer can read the catalog and export the model file, and sees the write buttons greyed ("Read-only: an admin changes this"). The reads are `GET /console/llm/models`, `GET /console/llm/models/{id}` and `GET /console/llm/model-file`.

Source: `web/app/console/settings/models/`, `web/components/kit/console/models.tsx`, `web/components/kit/console/model-detail.tsx`, `web/components/kit/console/model-editor.tsx`, `web/components/kit/console/add-models.tsx`, `web/components/kit/console/model-file.tsx`, `web/components/kit/console/words.ts` (`MODELS`, `ADD_MODELS`, `MODEL_EDITOR`, `MODEL_FILE`, `MODEL_DETAIL`), `api/app/kit/console/routes.py`
