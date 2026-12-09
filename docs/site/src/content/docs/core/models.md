---
title: "Models and providers"
description: "The two model providers, the model per graph, embeddings computed in-house and structured output."
sidebar:
  order: 130
---

<!-- to write: opening paragraph: what this page answers and who it is for (developer, reviewer) -->

## Two providers

<!-- to write: self-hosted and cloud API -->

## The model per graph

<!-- to write: setting -->

## The chat model per browser

<!-- to write: setting -->

## Embeddings

<!-- to write: in-house, never a cloud API -->

## Structured output

<!-- to write: validation and retry -->

## Related

<!-- to write: links to the neighbouring pages, one line each -->

## Existing text (to rework)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

One module of the API talks to language models: `app/core/llm.py`. The rest of the code never knows which model
answers. A step asks for an object of a given type and gets that object back, validated, with the measures of the
call ([ADR-024](/core/#the-language-models)).

#### One provider at a time, swappable

| Provider | What it is | Today |
|---|---|---|
| `local` (default) | **Any OpenAI-compatible server we host.** Today LM Studio on a dedicated Mac mini; tomorrow Ollama, vLLM or a rented GPU server, by changing one URL and one model id | `google/gemma-4-26b-a4b-qat`, the model the evaluations record |
| `mistral` | Mistral's cloud API | `mistral-medium-2604`, a pinned dated id; **locked for René** (below) |
| `replay` | No model: answers recorded from earlier calls, keyed by schema and messages | Parked with the cloud provider for now ([ADR-043](/core/#trust-and-the-demo)) |

The provider switches at runtime, without a restart. A switch to a provider that cannot work is refused (HTTP 409).
The line that matters is not "local or remote" but **a server we run versus a cloud API**: the self-hosted server can
move to any machine; the cloud API is where customer text would leave our control, so that is where the lock sits
([ADR-004](/core/#the-language-models), [ADR-019](/core/#the-language-models)).

Settings learnt from the model spike are encoded in the layer: "thinking" off for structured calls (with it on, the
model looped inside the JSON), a cap of 2,000 output tokens, 3 s to connect so an unreachable server fails fast, and
one request at a time to the self-hosted server. A transport failure raises at once, with no hidden retry: the
caller, or the PO, decides what happens next.

#### Every call is structured

<figure class="diagram">

```mermaid
flowchart TD
  accTitle: Every model call is structured
  accDescr: A Pydantic schema and the messages go to the model in json_schema mode. A valid object that also passes the caller's code check is the result, with its tokens and time. An invalid object, or one the code check refuses, gets exactly one retry with the error fed back to the model; valid then, it is the result; invalid again, the call fails with an explicit error and the caller decides.
  request[Schema + messages]
  first[Model call<br/>json_schema mode]
  check{Valid and passes<br/>the code check?}
  retry[One retry<br/>the error fed back]
  again{Valid now?}
  result[Result<br/>+ tokens and time]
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

- **The schema is the contract.** Field descriptions are in French, since the model reads them; field order is the
  order the model should think in (for a reading: the quotes first, then the statement).
- **The caller's code check shares the retry.** What a schema cannot say is checked by code against the input: a
  quote must be a verbatim copy of the customer's text, a figure in a rationale must be one the code computed. A
  refusal is fed back like a schema error.
- **One exception, on purpose:** the developer console's playground streams free text, read by a person and parsed
  by no code ([ADR-026](/core/#the-language-models)).
- **The assistant adds two call shapes** behind the same gate: a tool turn, where the model picks one tool with
  native tool calling, and a streamed structured answer, checked by code before it is final
  ([ADR-045](/core/#the-agent)).
- **Every call is logged**: the messages as the provider received them, the answer, tokens and time, per run and per
  step (`llm_call`). The console reads that log; it never leaves the machine.

#### Prompts are files

Each prompt is a Markdown file in `api/app/prompts/`, in French, with a version header and a changelog in HTML
comments that are stripped before sending. A prompt has a **system part** (instructions and trusted context filled
by code, such as Cadenza's module catalogue) and a **user part** (customer text, always delimited). Values are filled
in one pass, so a customer's text is never scanned for placeholders.

The version travels with every evaluation run, so a change in the numbers can be traced to a prompt change. The
repository holds 19 prompt files today; for example `read_feedback` (version 4: one feedback into its needs),
`assess_impact`, `propose_moscow`, `explain_ranks`, `draft_story`, `invest_critic`, `estimate_story`, and the
assistant's `assistant_system` and `assistant_answer`.

#### Embeddings

Vectors drive grouping, backlog matching and every search by meaning. One model,
**EmbeddingGemma** (`google/embeddinggemma-300m`, 768 dimensions, multilingual), chosen in the model spike for the best
nearest-neighbour theme purity on the French dataset ([ADR-020](/core/#the-language-models)).

- **Where it runs** ([ADR-055](/core/#the-language-models)): by default on the same self-hosted model
  server as the chat model, through its `/embeddings` endpoint, 32 texts per request. The fallback, chosen on purpose
  with a setting, is the same model in the API process (`fastembed`, ONNX on CPU). Never a cloud embedding API,
  whatever the chat provider.
- **Never mixed.** Vectors from the two runtimes are not interchangeable: measured on 2026-12-07, the cosine between
  the two runtimes' vectors of the same text is about 0. Each row records the model id that made its vector, a run
  refuses to add vectors beside another runtime's, and switching is one deliberate re-embed of everything
  (`make embeddings-reembed`). On the model server that re-embed took 41.6 s for 539 feedback, 36 theme centroids and
  918 documentation sections; the first in-process build of the 827 sections then indexed had taken 17 min 31 s.
- **When the server is off**, nothing breaks silently: the analysis saves what it read without vectors and stops
  before grouping (the next run embeds them), and René's search tools tell the PO that search by meaning is
  unavailable.

#### Personal data and the cloud

Hard rule 12: no raw personal data goes to a cloud model. It is enforced in code, not left to a guideline.

- **A cloud client cannot exist without a redactor.** `LLMClient` refuses to be built for a cloud provider without
  one, and passes every message it sends through it, tool-call arguments included. Tests prove both
  (`test_cloud_client_cannot_exist_without_a_redactor`, `test_cloud_client_sends_only_redacted_text`).
- **René has no redactor yet**, so René's graphs and its assistant refuse the Mistral provider. The redactor is
  planned right after analysis v2: e-mails, phone numbers, URLs and the names of known accounts and contacts replaced
  by stable placeholders before the call and restored in the answer, with a check over the call log that nothing the
  cloud received holds a real name or e-mail.
- **One exception, outside René.** The developer's feedback generator, which writes more fictional feedback for
  tests, runs on Mistral. Its redactor is a canon-only guard: it refuses any text not built from the fictional
  company's canon or the run's own answers, then still scrubs e-mail addresses and phone numbers. That guard unlocks
  the generator's client only; a test proves René's router still refuses the cloud model
  ([ADR-050](/core/#the-simulated-environment)).
