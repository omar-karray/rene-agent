---
title: Models
description: How to choose which provider and model each graph calls in the console, what the lab model is, and when a change applies.
sidebar:
  order: 170
---

The Models page of the console (`/console/settings/models`) chooses which chat model each graph calls. A graph is one of René's pipelines (a LangGraph run). The page opens from the Settings menu; `/console/settings` redirects to it. A provider is a place where models run: the self-hosted OpenAI-compatible model server or the Mistral API (see [Providers](/console/providers/)).

<!-- screen: console-models.png -->

The page title is "Models". Its text reads "Which model each graph calls. A change applies to the graph's next run; a run in progress keeps its model. Embeddings are not chosen here: they stay on the self-hosted server or in process." A link "Providers" leads to the Providers page, which shows where each provider runs, its keys and a connection test.

The page calls `GET /console/models` (refreshed every 30 seconds), `GET /health/llm` (every 30 seconds) and `GET /console/runs` for the last run of each graph. It writes only through the model picker.

## Model per graph

The page lists four graphs, in pipeline order. Each row has the graph's name and its technical id on the left, and its model chip on the right.

| Row | Graph id | What the graph does |
|---|---|---|
| "Analysis" | `analyze` | Reads each feedback, groups the themes and writes the feature requests. |
| "Prioritization" | `prioritize` | Assesses the impact of each request; code scores and ranks it. |
| "Stories" | `stories` | Drafts a user story with its acceptance criteria, then estimates it. |
| "Chat" | `assistant` | René's answers in the app: the default, which the PO's own choice overrides. |

Under the graph's chip, the row shows:

- "default (env: `<provider>` · `<model>`)" when no model is set here and the graph follows the environment default;
- the latest eval scores of the graph for each provider and model, such as `<metric> · <provider> 95.0 %` or "not measured". A score names its model when the provider lists several models. Hovering a score shows the model, the sample size, the date, the prompt version and the eval file. The scores are read from kept evaluation runs; the page computes none. A graph that no evaluation covers shows no score;
- "Last run RUN-<n>: `<provider>` · `<model>`" when a run of the graph is among the last 50 runs.

### The model chip and its menu

The chip reads `<provider label> · <short model name>` (or "not configured") and is violet, the colour of model marks. A small tag beside it reads "default" or "set here". Clicking the chip opens a menu titled "Model of `<graph>`":

| Menu entry | Meaning |
|---|---|
| "Environment default (`<provider>`)" with the note "LLM_PROVIDER in .env" | Removes the choice made here: the graph follows the environment default provider. |
| a provider heading, then one entry per allowed model | Chooses that provider and model. The entry marked "default model (.env)" is the provider's configured default; choosing it stores no explicit model. |

A provider that cannot run now (for example Mistral without its key) is shown with its reason under the heading, and its entries are disabled. The menu ends with the text "Applies to the next run; a run in progress keeps its model. Every Mistral model goes through the PII masking." For the chat graph it adds "The PO's own choice in the app overrides this default for them."

Writes: the choice is saved as the graph's model assignment (`PUT /console/models/{graph}`) and recorded as a "settings changed" event in the activity stream. The API answers 409 with the reason for a graph whose model is not chosen here, a provider that cannot run now, a model that is not one of the provider's allowed models, or a model given without its provider. The reason is shown under the chip.

On a deployment with a sign-in, only an administrator can change a graph's model; a reviewer sees the choices greyed out ("Admins only: this account is read-only"). See [Read-only accounts](/console/#read-only-accounts).

The provider block at the top of the page lists the environment default ("Environment default: `<provider>` · `<model>` (LLM_PROVIDER)") and, for each provider, a status dot, its label, its allowed models ("no model" when none), its health ("ok", "unreachable", "misconfigured" or "model missing", with the latency in milliseconds) and the reason when it cannot be chosen.

## The lab model

The lab is the set of development tools: the dataset generator, the question-set generator and the Assistant workbench. A lab job may use the Mistral models listed in `MISTRAL_LAB_MODELS` in addition to the product's models (`MISTRAL_MODELS`). The product graphs, René's chat and the analysis, prioritization and story graphs, refuse a lab model and say why: the message reads "`<model>` is a lab model (MISTRAL_LAB_MODELS): the generators and the question workbench may use it, not René's chat nor the analysis, prioritization and story graphs."

The lab's model choices are not made on this page:

- The dataset generator writes with the Mistral cloud model and shows its name in the "writes with" chip. Its model is chosen on this page, in the « Dataset generator » row (`seedgen`): Mistral only, with the lab's models beside the product's, so a cheaper model (small) can write the console's batches and Flux's « Recevoir un retour client ». Nothing chosen: the default Mistral model; a chosen model that leaves the lists falls back to it.
- The question-set generator writes with Mistral when its key is set, and with the active provider otherwise. Its Mistral model is chosen on this page too, in the « Question generator » row (`questiongen`), among the same models.
- The workbench chooses the model of each René chat in the chat's own header. Its menu lists the product models and the lab models of both providers.

The Providers page shows the "Product models" and the "Lab models" of each provider.

## How a change of model applies

A change applies to the graph's next run. A run in progress keeps the provider and model it started with: each run records its provider and model, which the "Last run" line and the Runs tab show. The router reads a graph's assignment when that graph's run starts, so no restart is needed.

The order of precedence is: the PO's own model choice in the app chat, then the model assigned here for the graph, then the environment default (`LLM_PROVIDER`). The PO's choice applies to René's chat only and overrides the "Chat" row for that PO.

Two things are fixed and never chosen on this page: embeddings (computed in process or on the self-hosted server, never by a cloud API) and the ingest graph, which makes no model call. Every Mistral call goes through PII masking, whichever Mistral model answers.

Source: `web/app/console/settings/page.tsx`, `web/app/console/settings/models/models-settings.tsx`, `web/app/console/_components/model-picker.tsx`, `api/app/console/models.py`, `api/app/console/assignments.py`
