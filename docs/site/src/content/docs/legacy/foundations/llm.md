---
banner:
  content: 'Legacy page, kept while the documentation is rebuilt in three sections: <a href="/core/">Core</a>, <a href="/console/">Console</a> and <a href="/app/">René App</a>.'
pagefind: false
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
  that removes personal data. That component arrives with the [Trust](/legacy/product/trust/) block; until then, the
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

## Embeddings: on our model server, independent of the chat model

René turns each feedback item and each section of the [knowledge index](/legacy/product/knowledge/) into a vector of 768
numbers with **EmbeddingGemma** (`google/embeddinggemma-300m`, multilingual, chosen by measurement in the
[spikes](/legacy/foundations/spikes/)). Since [ADR-055](/core/decisions/) the model runs on **the self-hosted model server**, the
one that already serves the `local` chat model: the same address (`LMSTUDIO_URL`), its OpenAI-compatible
`/embeddings` endpoint, and the model's id there as a setting (`EMBEDDINGS_MODEL`).

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Where René's vectors are computed
  accDescr: Feedback items and knowledge sections go to René's embedding client, which adds the model's prompt and sends 32 texts per request to the self-hosted model server running EmbeddingGemma. Each vector is checked at 768 numbers and brought to unit length before Postgres stores it. The same model in process is a fallback chosen by a setting, never automatically.
  texts[Feedback items<br/>knowledge sections]
  client[Embedding client<br/>prompt added, 32 per request]
  server[Self-hosted model server<br/>EmbeddingGemma]
  fallback[Same model in process<br/>fallback, by setting]
  check[768 numbers<br/>unit length]
  db[Postgres + pgvector]
  texts --> client
  client --> server --> check
  client -. EMBEDDINGS_BACKEND=local .-> fallback --> check
  check --> db
  class texts,fallback,db src
  class client,check step
  class server ext
```

<figcaption>One model, one server by default, one checked format in the database.</figcaption>
</figure>

- **Never a cloud API.** Even when the chat runs on Mistral, the vectors are computed on our own server: no customer
  text goes to a cloud embedding service.
- **Independent of the chat model.** Switching provider in Settings changes nothing for the vectors: nothing to
  recompute.
- **The same strings, whatever runs the model.** EmbeddingGemma expects a short prompt before the text, one for the
  texts René stores, another for a search question. René adds it itself, so every runtime embeds exactly the same
  strings.
- **Checked before stored.** Up to 32 texts per request; every vector must have 768 numbers (the database column's
  size) and is brought to unit length. A server answering another size is refused: nothing is stored.
- **Fails fast and says why.** 3 s to connect, no hidden retry, and the error never names the server's address.

**When the server is off**, each part that needs a vector does the least surprising thing:

| What needs a vector | With the server off |
|---|---|
| Ingest | Nothing changes: ingest never computes vectors |
| Analysis | Each reading by the model is saved; the item waits for its vector and the run stops before grouping, saying why. The next analysis embeds the waiting items first, without reading them again |
| Matching to the backlog | Handled like Plane being unreachable: requests are saved unchecked and checked at the next analysis |
| René's searches (feedback, wiki, docs) | A short note instead of results, « la recherche par le sens est indisponible : le serveur de modèles ne répond pas »; the conversation goes on |
| Rebuilding the knowledge index | The run fails with the reason; the index stays as it was |
| A story's estimate | The step records its failure; the story still reaches the PO's review |

**Two runtimes, never mixed.** The same model also runs inside the API (`fastembed`, on the CPU) as a **deliberate
fallback**: `EMBEDDINGS_BACKEND=local`, never switched to by itself. Vectors from two runtimes are close but not
identical, so each feedback vector records which runtime made it. The analysis refuses to add vectors beside another
runtime's, and so does `make demo-bake`. Switching is one command, `make embeddings-reembed`: every feedback vector,
every theme centre and every knowledge section is recomputed, then written in a single transaction, so a server that
stops midway changes nothing. Before trusting a switch, `make embeddings-parity` measures how close the two runtimes
are on a fixed sample of the dataset: the cosine between their vectors of the same text, and whether the nearest
neighbours come out in the same order.

The tests use a fake HTTP server and a fake word-hashing model: no network, no model download.

## No LlamaIndex

Retrieval is done in SQL on Postgres and pgvector, orchestration with LangGraph. For a few hundred documents, a
second framework would add concepts without adding capability.

## Tests

The tests run **offline**, on scripted fake models: retry, output error, transport failure not retried, concurrency
limit, record then replay without a model, health (ok, model missing, unreachable, key refused). A test also checks
that no other module imports a model class.
