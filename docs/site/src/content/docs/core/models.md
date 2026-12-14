---
title: "Models and providers"
description: "The two providers, the model per graph, embeddings computed in-house and structured output."
sidebar:
  order: 130
---

This page describes how René talks to language models: providers and the model catalog, how a graph gets its model, where embeddings are computed, and how every call returns a validated object. It is written for developers and technical reviewers. One package of the API, `api/app/core/llm/`, talks to chat models, and only its `adapters/` import a chat-model class; the rest of the code never knows which model answers. A step asks for an object of a given type and gets that object back, validated, with the measures of the call.

## Providers

A **provider** is data, not code: a row of the catalog with a protocol, a base URL, a concurrency, a privacy class and, for a cloud API, a sealed key. The code that talks to models is a package, `api/app/core/llm/`:

| Module | Job |
|---|---|
| `config` | A provider's configuration and the `.env` readers |
| `adapters/` | One chat-model builder per **protocol** (`openai_compatible`, `mistral`): the only modules that import a chat-model class |
| `calls` | What a call takes and returns: structured answers, tool turns, stream events, tokens |
| `client` | One provider's calls behind its concurrency gate; a third-party provider is masked here |
| `quirks/` | What a model does that its protocol does not expect, undone in code |
| `health`, `check`, `errors` | The provider's liveness probe (no customer text sent), `make llm-check`, the failures |
| `router` | The process's providers, and the provider and model each graph runs on |

A provider names its protocol, never its product: a server that speaks a known protocol is configuration, not code.

**The two providers of the environment**, `local` and `mistral`, are imported into the catalog once and are read-only in the console (they are edited in `.env`).

| Provider | What it is | Default model |
|---|---|---|
| `local` | Any OpenAI-compatible server we host. Another server is a change of `LOCAL_LLM_URL` and `LOCAL_LLM_MODEL` (the model id is left empty in `.env.example`: it names whichever model the server loads) | the server's own |
| `mistral` | Mistral's cloud API, behind the masking described in [Privacy](/core/privacy/) | a pinned, dated id |

**Providers added in the console.** An administrator adds a provider with its protocol, base URL and, if it needs one, its key. A new provider is **third-party** unless an administrator confirms that it is self-hosted, and every call to a third-party provider is masked (hard rule 12, by class and never by name). The cloud client cannot be built without a redactor. The privacy class is what decides: the self-hosted server can move to any machine, and a cloud API is where customer text would leave our control. A key is sealed with AES-GCM under the master key `SECRETS_KEY`, bound to its provider, write-only (no route returns it); `make secrets-rotate` re-seals every key under a new master key. See the console pages ([Providers](/console/providers/), [Models](/console/models/), [Assignments](/console/assignments/)).

**The catalog and its verification.** Each model of a provider is a catalog row: its served id, context window, output cap, capabilities and quirks. A model is **verified** by a probe of what a graph needs from it: tool calls and structured JSON for the assistant, structured JSON for the others (`GET /console/llm/needs` lists the needs, `POST /console/llm/models/{id}/verify` runs the probe). A model whose last verification did not pass a graph's needs cannot be assigned to that graph: the request answers 409 with the reason, and the picker greys it.

**Quirks** are what a model does that its protocol does not expect, each undone by one module and switched on per model: `strip_thought` (remove a model's visible reasoning from the stream) and `recover_tool_calls` (rebuild a tool call a model wrote as text). A model gets its family's known quirks when it enters the catalog, and the console edits them.

Two scopes share the providers. The **product** (René's chat, the analysis, prioritization and story graphs) runs on the models of the catalog marked for it. The **lab** (the feedback generator, the question workbench) may also use models kept out of the product; a product job refuses a lab model and says why. The two generators, the feedback generator and the question-set writer, are chosen in the console and run on a cloud provider only, behind masking and, for the dataset generator, the canon guard.

Settings the layer encodes: thinking is off for structured calls (with it on, the model looped inside the JSON), the output is capped at 2,000 tokens, an unreachable server fails after 3 seconds of connecting instead of hanging, and a provider gets as many requests at a time as its concurrency (the self-hosted server's default is 1). A transport failure raises at once, with no hidden retry: the caller, or the PO, decides what happens next. The models' ids and context windows shown in the console are examples of what a server serves; none is a requirement.

## The model per graph

A graph's run asks the router for its model once, when it starts, and keeps it. The choice, in order of precedence:

1. The PO's own choice for the chat, when they made one.
2. The console's assignment for that graph: a row of `model_assignment` naming a catalog provider and model.
3. The environment default, `LLM_PROVIDER`.

The console assigns the model of the graphs that call a chat model: `analyze`, `prioritize`, `stories` and `assistant`, with `PUT /console/models/{graph}`, plus the two generators. It applies to the next run; a run in progress keeps the provider and model it started with, recorded in `run.provider` and `run.model`. The request is refused (409, with the reason) for a graph whose model is not chosen there, a provider that cannot run now, a model that is not in the catalog or whose verification failed the graph's needs. `GET /console/models` also shows the latest kept evaluation score of each graph per provider and model, to choose on numbers.

Some graphs have no assignment of their own. **Bug sheets** run on the model chosen for `stories`, and the **guided analysis** on the one chosen for `analyze`. Not chosen there: `ingest` (no model call) and embeddings.

A model's **context window**, from the catalog, feeds the assistant's budget: the room of each call is the window less the output cap and a margin ([The assistant graph](/core/assistant/#budget)).

## The chat model per browser

The PO's browser remembers their own provider and model for the chat and sends them with each message (`provider`, `model`). A model comes with its provider. The API refuses a choice the provider cannot serve (409) or a model with no provider (422). The choice overrides the `assistant` default for their conversations only.

## Embeddings

Vectors drive grouping, backlog matching and every search by meaning. One model, **EmbeddingGemma** (`google/embeddinggemma-300m`, 768 dimensions, multilingual), runs in one of two places, chosen by `EMBEDDINGS_BACKEND`:

| Backend | Where | Notes |
|---|---|---|
| `server` (default) | The self-hosted model server, through its `/embeddings` endpoint, 32 texts per request | By default the same server as the chat model; `EMBEDDINGS_URL` points at another one |
| `local` | The API process, with `fastembed` (ONNX on CPU) | A fallback chosen on purpose; its files come once from `make embeddings-pull` into a volume and load from there only |

Embeddings are **never** computed by a cloud API, whatever the chat provider is. The model is asymmetric: it expects a prompt before the text, so stored texts are embedded as documents and a search phrase as a query, with the same strings in both runtimes. Every vector has unit length, so cosine is used everywhere.

Vectors from the two runtimes are close but not interchangeable. Each row records the model id that made its vector, a run refuses to add vectors beside another runtime's, and switching is one deliberate recomputation of everything (`make embeddings-reembed`). There is no silent fallback from one runtime to the other.

When the model server is off, nothing breaks silently: an analysis saves what it read without vectors and stops before grouping, the next run embeds them, and René's search tools tell the PO that search by meaning is unavailable.

## Structured output

Every call the product makes asks for an object of a Pydantic type in `json_schema` mode.

<figure class="diagram">

```mermaid
flowchart TD
  accTitle: Every model call is structured
  accDescr: A schema and the messages go to the model. A valid object that also passes the caller's code check is the result, with its tokens and time. An invalid object, or one the code check refuses, gets exactly one retry with the error fed back to the model; valid then, it is the result; invalid again, the call fails with an explicit error and the caller decides.
  request[Schema + messages]
  first[Model call<br/>json_schema mode]
  check{Valid and passes<br/>the code check?}
  retry[One retry<br/>the error fed back]
  again{Valid now?}
  result[Result<br/>tokens and time]
  fail[Explicit error<br/>the caller decides]
  request --> first --> check
  check -- yes --> result
  check -- no --> retry --> again
  again -- yes --> result
  again -- no --> fail
  class request,result,fail src
  class first,retry ext
  class check,again step
```

<figcaption>One schema, one retry with the error, then a clear failure: never free text parsed with a regex.</figcaption>
</figure>

- **The schema is the contract.** Field descriptions are in French, since the model reads them; field order is the order the model should think in (for a reading, the quotes first, then the statement).
- **The caller's code check shares the retry.** What a schema cannot say is checked by code against the input: a quote must be a verbatim copy of the customer's text, a figure in a rationale must be one the code computed. A refusal is fed back like a schema error.
- **One exception, on purpose:** the console's playground streams free text, read by a person and parsed by no code.
- **The assistant adds two call shapes** behind the same gate: a tool turn, where the model picks one tool with native tool calling, and a streamed structured answer, checked by code before it is final.
- **Every call is logged**: the messages as the provider received them, the answer, tokens and time, per run and per step (`llm_call`). Tokens are what the provider reported, never estimated.

## Prompts

Each prompt is a Markdown file in `api/app/prompts/`, in French, with a version header and a changelog in HTML comments that are stripped before sending. A prompt has a **system part** (instructions and trusted context filled in by code, such as Cadenza's module catalogue) and a **user part** (customer text, always delimited). Values are filled in one pass, so a customer's text is never scanned for placeholders. The version travels with every evaluation run, so a change in a score can be traced to a prompt change.

## Related

- [Privacy](/core/privacy/): the masking in front of the cloud provider.
- [Graphs and runs](/core/graphs/): how a run records its provider and model.
- [Knowledge index](/core/knowledge/): what the embeddings index.
- [Quality and evals](/core/quality/): the scores that guide the choice of a model.
