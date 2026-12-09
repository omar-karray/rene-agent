---
title: Providers
description: What the two model providers are, how the console shows their configuration and PII masking status, and how the connection check works.
sidebar:
  order: 180
---

The Providers page of the console (`/console/settings/providers`) shows where each model runs and what configures it. It is read-only: keys and addresses live in the `.env` file and are never typed, shown or edited in a web page. A provider is a place where models run. René has two: a self-hosted OpenAI-compatible model server (LM Studio on a Mac mini in the demo) and the Mistral API. Which model each graph calls is chosen on [Models](/console/models/).

The page title is "Providers". Its text reads "Where each model runs and what configures it, read-only. Which model each graph calls is chosen on Models." The page calls `GET /console/providers` once on load; it makes no network call to the providers. The connection check is the only action: `POST /console/providers/{id}/check`.

## The two providers

The page shows one card per provider and one card for embeddings. A provider card has a heading with its label, its id (`local` for the self-hosted server, `mistral` for the Mistral API) and its kind ("self-hosted" or "cloud"). The tag "not configured" appears in amber when the provider lacks its configuration.

| Row of a provider card | Meaning |
|---|---|
| "Base URL" | The address the provider is called on, without credentials, query or fragment. "not set" when empty. |
| "Default model" | The model the provider uses when a graph names none. "not set" when empty. |
| "Product models" | The models a graph or the PO may choose for René's chat, analysis, prioritization and stories. "none" when empty. |
| "Lab models" | Extra models only the development tools may use (the generators and the Assistant workbench). The row appears when the provider has some. |
| "Concurrency" | How many requests run at the same time, written "`<n>` at a time". Each provider has one gate. |
| "PII masking" | "every call (rule 12)" for the cloud provider; "not needed: the text stays on our server" for the self-hosted one. |

Below the rows, the list ".env keys" names each configuration key of the provider and says "set" or "not set". The value is never shown, not even a part of it. A key that holds a secret is tagged "· secret". The self-hosted provider's keys are `LOCAL_LLM_URL`, `LOCAL_LLM_API_KEY`, `LOCAL_LLM_MODEL`, `LOCAL_LLM_LABEL` and `LLM_LOCAL_CONCURRENCY`; the Mistral provider's are `MISTRAL_API_KEY`, `MISTRAL_MODEL`, `MISTRAL_MODELS`, `MISTRAL_LAB_MODELS`, `MISTRAL_BASE_URL` and `LLM_CLOUD_CONCURRENCY`. When a provider cannot be chosen now, the card says "Cannot be chosen now:" followed by the reason, for example a missing Mistral key.

The self-hosted provider is any OpenAI-compatible server. It must offer `/chat/completions` with tool calls and `json_schema` output, `/models` and `/embeddings`. A server that holds one model per process serves the embeddings from a second instance, set with `EMBEDDINGS_URL`. Swapping the server changes `.env` only.

### How a change of provider is made

A change of configuration is an edit of `.env`, then the command `docker compose up -d copilot-api` (a plain restart does not reload it), then "Test connection". The page states this in a dashed card at the bottom, under the text "Keys and URLs live in .env, never in this page: a secret typed into a browser would end up in places it should not."

### The embeddings card

The "Embeddings" card is headed "always self-hosted or in process, never a cloud API". Its rows:

| Row | Meaning |
|---|---|
| "Backend" | "model server" or "in process". |
| "Model" | The embedding model name. |
| "Runs on" | "in process (fastembed), no server", "its own server (EMBEDDINGS_URL)", or "the self-hosted LLM's server (EMBEDDINGS_URL not set)". |
| "Base URL" | Shown only when a server answers the embeddings. |

The card lists its `.env` keys the same way (`EMBEDDINGS_BACKEND`, `EMBEDDINGS_MODEL`, `EMBEDDINGS_URL`, `EMBEDDINGS_API_KEY`). When a server answers, it adds "Its connection test runs with the self-hosted provider's « Test connection »."

## PII masking status

The "PII masking" row states whether a provider's calls are pseudonymised before they leave the stack. Every call to the Mistral provider is masked, whichever Mistral model answers: names of people and customer organisations known to René, e-mail addresses, phone numbers and URLs become placeholders such as `[PERSONNE_1]` or `[EMAIL_1]`, and the answer is restored on the way back. The self-hosted provider needs no masking, because the text stays on the self-hosted server. The masking is code in `app/core/redaction.py`; it is not a setting and cannot be turned off from the console.

A name that does not appear in René's own data is not detected, since the masking matches known names rather than guessing. To verify the result, `make pii-check` scans every Mistral call of the call log for names, e-mail addresses, phone numbers and URLs and expects zero findings; the Utilities page of the console runs the same check.

## Connection check

Each provider card has a button "Test connection" (it reads "Testing…" while running). Writes: nothing. It asks the provider for its list of models (`GET {base}/models`, with no customer text and a 3-second connect timeout) and records nothing in René's state.

"Test connection" is open to every signed-in person, reviewers included: it asks the server which models it serves and writes nothing.

The result appears under the button with a status dot:

| Status | Meaning |
|---|---|
| "ok" | The provider answered and serves its models. |
| "model missing" | The provider answered but does not serve one of the models René needs. |
| "misconfigured" | The provider lacks configuration, such as a key or an address. |
| "unreachable" | The provider did not answer. |

The result also shows the latency in milliseconds and a detail line. A list shows each allowed model, the lab models after the product models, with the marks "default", "lab only", and "served" or "not served". For the self-hosted provider, a line "Embeddings" shows the embedding model, whether it is "served", and whether it is "on its own server" or "on the same server". A fold "`<n>` models served" lists every model id the provider reports. A failed request shows its error message under the button. The API answers 404 for an unknown provider id.

Source: `web/app/console/settings/providers/page.tsx`, `web/app/console/settings/providers/providers-settings.tsx`, `api/app/console/providers.py`, `api/app/console/privacy.py`, `api/app/core/redaction.py`
