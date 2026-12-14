---
title: Assignments
description: How to choose the model each graph calls in the console's Assignments page, what a graph needs from a model, which models are refused and why, and when a change applies.
sidebar:
  order: 180
---

The Assignments page of the console (`/console/settings/assignments`) chooses which model each graph calls. A graph is one of René's pipelines (a LangGraph run). The page opens from the Settings menu: "Settings" in the account menu and `/console/settings` both lead to it. The catalog of models is on [Models](/console/models/); where each provider runs, its key and a connection test are on [Providers](/console/providers/).

Its text reads "Which model each graph calls. A change applies to the graph's next run; a run in progress keeps its model. A model is offered once its verification passed what the graph needs (Models). Embeddings are not chosen here: they stay on the self-hosted server or in process." The page reads `GET /console/models` (the graphs, refreshed when a choice is saved), `GET /health/llm` (every 30 seconds) and `GET /console/runs` for the last run of each graph.

## The top block

The block above the table reads "Environment default: <provider label> · <model> (LLM_PROVIDER)": the provider every graph follows when no model is chosen here, and its default model. Below it, one line per provider: a status dot, its label, the models it offers (or "no model"), its health ("ok", "unreachable", "misconfigured" or "model missing", with the latency in milliseconds) and, in a second line, why it cannot run now when it cannot (for example a cloud provider without its key).

## The table

The table has one row per graph, with the columns "Graph", "Needs", "Model", "Last run" and "Actions".

| Row | Graph id | What the graph does |
|---|---|---|
| "Analysis" | `analyze` | Reads each feedback, groups the themes and writes the feature requests. |
| "Prioritization" | `prioritize` | Assesses the impact of each request; code scores and ranks it. |
| "Stories" | `stories` | Drafts a user story with its acceptance criteria, then estimates it. |
| "Chat" | `assistant` | René's answers in the app: the default, which the PO's own choice overrides. |
| "Dataset generator" | `seedgen` | Writes the fictional feedback: the console's batches and Flux's « Recevoir un retour client ». Mistral only. |
| "Question generator" | `questiongen` | Words the question sets that bench René's chat (code picks the facts). Mistral only. |

Two graphs have no row of their own. Bug sheets (the `bug_sheet` graph) run on the model chosen for "Stories". The guided analysis (the `guided_analysis` graph) runs on the model chosen for "Analysis". The ingest graph makes no model call.

- **"Needs"** shows what a model's verification must have passed for the graph: "tools" (a tool call and the two-round tool loop) and "JSON" (a JSON schema answer). Every graph needs "JSON"; "Chat" needs "tools" and "JSON" and also fits each call in its model's window. A line "<n> models greyed for it" counts the models the graph cannot take.
- **"Model"** shows the model the graph runs on now, as `<provider label> · <model>`, and a small note "environment default" (no model chosen here) or "set here". Under it, the latest eval scores of the graph per provider and model (for example "not measured" when none). The scores are read from kept evaluation runs; the page computes none. A "Chat" row whose model has an unknown window shows a warning "Window unknown: René assumes 8,192 and may refuse every turn. Set it or test the provider." and a link "Open the model".
- **"Last run"** shows the key of the graph's last run (`RUN-<n>`), its provider and model when that run is among the last 50 runs; "—" otherwise.

## Changing a model

"Change" in a row opens "Model of <graph name>". The dialog holds a search ("Search models") and a list of models:

- "Environment default" first: the graph follows the environment default provider and its default model. Not offered to the two generators, which run on Mistral only.
- One row per model of the catalog the graph may take: its provider, whether the provider serves it now, and "current" on the one in use.
- The models the graph cannot take, greyed with the reason: a model that was never verified, that did not pass a step the graph needs, that is disabled, or that is not in the catalog. The reason names the missing step, for example "did not pass the two-round tool loop at its last verification (needs tools and JSON)". A model of a provider declared in `.env` that was never verified is accepted until it is first verified; a failed verification refuses it like any other.

One click selects a row; "Use this model" saves the choice. "It runs on this model now" shows while the current one is selected.

The two generators, "Dataset generator" and "Question generator", take a Mistral model only, among the product models and the lab models of the Mistral provider (a lab model may be cheaper). Chosen nothing, they use the default Mistral model; a chosen model that leaves the catalog falls back to it. Every Mistral call goes through the PII masking.

The product graphs ("Analysis", "Prioritization", "Stories", "Chat") refuse a lab model, and the message says why: "<model> is a lab model: the generators and the bench may use it, not René's chat nor the analysis, prioritization and story graphs."

## What a change does

- The choice is saved as the graph's model assignment (`PUT /console/models/{graph}`) and recorded as the event `model.assigned` in the activity stream.
- The API answers 409 with the reason when the model is refused: a model whose last verification did not pass what the graph needs, a provider that cannot run now, a model that is not among the provider's allowed models, a model given without its provider, or a provider other than Mistral for a generator. It answers 503 when the catalog cannot be read: the change is refused rather than guessed.
- A change applies to the graph's next run. A run in progress keeps its model. Each run records its provider and model, which "Last run" and the Runs page show. No restart is needed.
- The order of precedence is: the PO's own model choice in the app chat (for René's chat only), then the model assigned here for the graph, then the environment default (`LLM_PROVIDER`).
- Only an admin changes a graph's model; a reviewer sees "Change" greyed ("Admins only: this account is read-only"). See [Read-only accounts](/console/#read-only-accounts).

Embeddings are never chosen here: they are computed in process or on the self-hosted server, never by a cloud API.

Source: `web/app/console/settings/assignments/assignments-settings.tsx`, `web/components/kit/console/assignments.tsx`, `web/components/kit/console/words.ts` (`ASSIGNMENTS`), `web/app/console/settings/rene.ts`, `api/app/console/models.py`, `api/app/console/catalog.py`, `api/app/kit/llm/needs.py`
