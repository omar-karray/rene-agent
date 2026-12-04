---
title: LLM layer
description: A local model by default, a cloud model behind pseudonymization, a replay mode, and outputs that are always structured.
---

A single module of the API talks to the language models. The rest of the code does not know which model answers: it
asks for an object of a given type and receives that object, validated, along with the call's metrics.

## Three providers, hot switching

| Provider | What it is | Model |
|---|---|---|
| `local` (default) | **Any OpenAI-compatible server we host ourselves**: LM Studio on a Mac mini today; Ollama, vLLM or a rented GPU server tomorrow, by changing a URL | `google/gemma-4-26b-a4b-qat` (mixture of experts, 4 billion active parameters) |
| `mistral` | Mistral's cloud API, to compare local and cloud | `mistral-medium-2604`, a dated, pinned identifier |
| `replay` | No model: responses recorded during earlier calls are replayed | none |

- **Switching at runtime**, without a restart (the Settings screen will use it). A switch to a provider that cannot
  work is refused.
- **The cloud requires pseudonymization**, by construction: the cloud client cannot be created without a component
  that removes personal data. That component arrives with the [Trust](/product/trust/) block; until then, the
  cloud stays locked in the application.
- **Replay** is the first fallback if the Mac mini or the network fails during the demo. A recording's key is a hash
  of the schema and the messages: a call recorded on one provider replays everywhere.

## Every call is structured

<figure class="diagram">

```mermaid
flowchart TD
  accTitle: Every model call is structured
  accDescr: A Pydantic schema and the messages go to the model in json_schema mode. A valid object gives the result and its metrics. An invalid object gets a single retry, with the validation error sent back to the model; valid, it gives the result and its metrics; invalid again, an explicit error.
  schema[Pydantic schema<br/>+ messages]
  model[Model call<br/>in json_schema mode]
  retry[A single retry<br/>the validation error is sent back to the model]
  result[Result + metrics]
  error[Explicit error]
  schema --> model
  model -- valid object --> result
  model -- invalid object --> retry
  retry -- valid --> result
  retry -- invalid --> error
  class schema,result,error src
  class model,retry step
```

<figcaption>One schema, one call, at most one retry that shows the model its own error.</figcaption>
</figure>


- Never any parsing of free text: the model answers within a schema, the code validates.
- A **transport failure** (server unreachable) is not silently retried: it surfaces immediately, so that the
  application or the PO can switch providers.
- Every call returns the provider, the model, the number of attempts, the duration and the tokens consumed: the
  basis of the local / cloud comparison.
- Prompts are versioned files, in French for whatever the PO will read.

## What the spike taught us, and the code applies

- **Thinking disabled** for structured calls: with thinking on, the JSON grammar sent the local model into loops,
  and it leaked its reasoning into the fields.
- **A 2,000-token cap** on output, against degenerate loops.
- **A 3 s connection timeout**: an unreachable server fails fast instead of hanging.
- **One request at a time** to the Mac mini, which must never process two requests in parallel.

## Health

A health check queries each provider (the list of models served, never sending any customer text) and reports the
active provider and the number of replay recordings. `make llm-check` runs this check plus a real structured call
from the API container.

| Measurement (from the container) | Result |
|---|---|
| Real structured call on the local model | 1.0 s |
| Server on an address that never answers | clean failure, full check in 7.0 s |
| Closed port | clean failure in 1.7 s |
| Before these settings (during the spike) | three 120 s hangs |

## Embeddings: local, independent of the chat model

Embeddings are computed **inside the API process** (the `fastembed` library, on CPU) with
`google/embeddinggemma-300m` (768 dimensions), chosen by measurement ([spikes](/foundations/spikes/)). No customer
text is sent to an embeddings API, and changing the chat model does not require recomputing everything.

## No LlamaIndex

Retrieval is done in SQL on Postgres and pgvector, orchestration with LangGraph. For a few hundred documents, a
second framework would add concepts without adding capability.

## Tests

The tests run **offline**, on scripted fake models: retry, output error, transport failure not retried, concurrency
limit, record then replay without a model, health (ok, model missing, unreachable, key refused). A test also checks
that no other module imports a model class.
