---
banner:
  content: 'Legacy page, kept while the documentation is rebuilt in three sections: <a href="/core/">Core</a>, <a href="/console/">Console</a> and <a href="/app/">René App</a>.'
pagefind: false
title: Spikes and measurements
description: Before building, prove by measurement that Plane, the storage and the local model hold up.
---

A *spike* is a short experiment that answers a risky question before committing the rest of the work. Each one had a
success criterion and a fallback plan named in advance.

## Plane: does its API do everything the agent needs?

A script calls every operation René will need, through Traefik, and checks the result.

| Check | Result |
|---|---|
| Authentication by API key | ok |
| Create a project with an *Intake* queue, a work item, a comment, an Intake ticket | ok |
| A second work item with the same external identifier | refused (409): the basis for idempotent sending |
| Rate limit | 60 calls per minute by default; raised to 300 for data seeding |
| Signed webhook received by our API, including for Intake | ok, HMAC signature verified |
| Backdating a work item or a comment | **impossible** |

**Score: 9 out of 11.** The two failures are backdating: in Plane's source code, the creation date is set
automatically and the value sent is ignored. Decision: feedback dates live in our database, which is the source of
truth; Plane shows its own creation date. Editing Plane's internal database was ruled out: coupling the seeding to
Plane's schema for a cosmetic gain was not worth it.

## Storage: does the round trip work from the container?

Yes, in 0.02 s on silo; an outage is detected in 0.3 to 6 s depending on its nature. Details on the
[Storage](/legacy/foundations/storage/) page.

## Local model: reliable and fast enough for a live demo?

The criterion, set before measuring: if the local model cannot produce a complete story (draft, critique,
estimate) in **under 90 s**, live generation will run on the cloud and local runs will be pre-recorded.

### Classifying 31 representative feedback items

Sample: two feedback items per theme plus every trap item. Each response is scored **by the code** against the
ground-truth labels.

| | Local (Gemma 4 26B) | Mistral Small | Mistral Medium |
|---|---|---|---|
| Valid responses | 31 / 31 | 30 / 31 | 31 / 31 |
| Retries | 0 | 4 | 0 |
| Correct feedback type | 26 / 31 | 24 / 30 | 26 / 31 |
| Quote reproduced word for word | 30 / 31 | 30 / 30 | 29 / 31 |
| Injection flagged | yes | yes | yes |
| False flags | 0 | 0 | 0 |
| Median latency | 1.7 s | 1.0 s | 0.9 s |

All three models get **the same five feedback items** wrong: these were ambiguities in the dataset, fixed since
([details](/legacy/foundations/dataset/)).

### A complete story

| | Local (Gemma 4 26B) | Mistral Medium | Mistral Small |
|---|---|---|---|
| Draft + critique + estimate | **17.3 s** (7.9 + 6.8 + 2.5) | 13.1 s | failed at the estimate, twice |
| Estimate | 8 points, by comparison with a reference story, solid rationale | 8 points | – |

**Verdict: GO** for live story generation on the local model. The small Mistral model ignored the schemas' maximum
lengths: hence the choice of Mistral Medium as the cloud comparison model, and a rule from then on (length is asked
for in the prompt, the code truncates; the schema sets no maximum).

Worth noting: the critique invented a numeric threshold that was not in the evidence. The critique prompt and the
evaluations will have to forbid any number that does not come from the feedback.

### Embeddings: which model, computed on CPU?

Measurement: nearest-neighbor theme purity over the 273 texts (the share of a feedback item's neighbors that belong
to the same theme).

| Model | 1 neighbor | 5 neighbors | Time for 273 texts |
|---|---|---|---|
| Multilingual MiniLM-L12 | 0.908 | 0.801 | 6 s |
| potion | 0.876 | 0.724 | – |
| Multilingual mpnet | 0.935 | 0.824 | 69 s |
| **embeddinggemma-300m** | **0.949** | **0.893** | 75 s |

Chosen: **embeddinggemma-300m**. MiniLM also truncates texts at 128 tokens. The times in this table were measured
during the spike, directly on the machine, outside any container. In the API container, with one text per call, the
later measurement gives 108 s for the 273 feedback items and 0.4 to 0.6 s for a single item
([data layer](/legacy/foundations/data/)). This cost is paid once, at seeding.

## Measured since: a "free agent" baseline

The "workflows rather than an autonomous agent" argument is now measured, not just asserted: one ReAct agent with
three read tools, on the same local model and the same ten feedback items as our workflow, three runs. It was better
than expected on ids and on the planted injection; its decisive failure was arithmetic, with 3 of its 5 RICE scores
disagreeing with its own factors in every run. Three runs are an anecdote, not a statistic. The table and the command
are on [Evaluations](/legacy/foundations/evaluations/#a-free-agent-measured-the-baseline).
