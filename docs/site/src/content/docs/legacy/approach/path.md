---
banner:
  content: 'Legacy page, kept while the documentation is rebuilt in three sections: <a href="/core/">Core</a>, <a href="/console/">Console</a> and <a href="/app/">René App</a>.'
pagefind: false
title: From problem to agent
description: The path from four hypotheses to a working agent, the measured iterations, the dead ends and what is still unproven.
---

How René got from a problem statement to a working chain, told from the project journal. Every figure on this
page comes from a journal entry, a recorded decision or the evaluation report.

*Checked against the journal up to 2026-12-04 · last entry: the screen-design decision.*

## In five lines

1. We started from four hypotheses about a PO's pain; none is checked with a real PO yet.
2. A written plan in phases was reviewed by a second model, which judged the estimate about 40 % low; it was re-estimated.
3. Risks came first in the plan: four spikes measured Plane, storage, the local model and the docs pipeline.
4. Then a thin chain from feedback to an approved story in Plane, then depth and trust, on a fictional dataset of 316 items, then 486.
5. Every change of course below came from a measurement or a checked fact; the last section lists what is still unproven.

## Starting point

The [four hypotheses](/start/#the-problem) on the « Start here » page are where the project starts. They are **not validated
yet**: the plan calls for a conversation with a real PO, and it has not happened.

Our reading of how they shaped the design (a reading, not a record):

| Hypothesis | The decisions it seems to have led to |
|---|---|
| The pain is volume and scatter | Fixed workflows that aggregate every channel and keep the evidence ([ADR-002](/core/decisions/#the-agent)) |
| A PO does not trust a score they cannot take apart | Code computes every number; the model only judges, with a rubric and citations ([ADR-003](/core/decisions/#the-agent)) |
| The PO stays the decision-maker | Nothing is written to the backlog before the PO approves ([ADR-008](/core/decisions/#the-agent)) |
| Customer feedback is sensitive data | A local model by default, the cloud as an option behind pseudonymization ([ADR-004](/core/decisions/#the-language-models)) |

## The path in phases

| Phase | When | What came out | How it was shown | Source |
|---|---|---|---|---|
| Design | Nov. 26 | Stack, architecture, first decisions | Re-read against the three functional blocks and the grading criteria | Design |
| Plan, then review | Dec. 3 | Plan v1, reviewed by an independent agent on another model: "approve with changes"; v2 with a 20 % buffer, cut lines at 3, 5 and 8 weeks, one demo script per horizon | The review's verdict and the re-estimate | Planning; PLAN.md header |
| Risk spikes | Dec. 3 | Plane: 9 of 11 checks pass, the 2 failures are backdating. Local model: 31 of 31 valid structured answers, a full story in 17.3 s, under the 90 s threshold, so live local stories are a go. Storage: a round trip in 0.02 s. Docs site: the build fails on a planted private address | One script per spike, rerun by command | S1, S2, S3, S4 |
| Dataset as code | Dec. 3–4 | A fictional company written as a canon; 273 feedback slots generated from it, written up by agents, labels derived by code; the owner signed off the canon; a second wave brought the total to 316, a third (Dec. 4) to 486 | Reproducible byte for byte; integrity checks in the tests | T2.0, T2.1, wave 2 |
| Walking skeleton | Dec. 3 | Ingestion of 273 items from four sources in 2.28 s; extraction prompt v1 → v3; 11 themes; a first ranking; a story pushed to Plane only after the PO's approval, a second approval refused | Live runs on the stack, each with its command | T3.2, T4.1, T4.2, T5.2, T6.4 |
| Depth and trust | Dec. 4 | The demo state restored in 31–37 s; messages relayed by the sales team attributed and capped; new feedback joining existing themes and a rising-theme signal; the injection made visible to the PO; bugs triaged into three severity levels | Tests, then a live check per task | T9.4, TT.3, T4.3, TT.2, TT.4 |
| Next | In progress | The first end-to-end gate, on the local model only (below); then an interface pass; then the storyboard, a dry run and a backup video | No results yet | Decisions of Dec. 4 |

### The first gate: local only, for now

The plan's rule is that every phase ends with the evaluations run on **both** model providers. The owner has parked
the cloud provider and the offline replay provider for now. The first gate therefore becomes a **local-only logic
check**: the whole chain, from a seeded state never analysed to a story approved into Plane, checked against the
dataset's labels. It is **in progress, with no results yet**. The rule on both providers is not met while the cloud
provider is parked; it is to be revisited when that provider comes back. The storyboard, the dry run and the backup
video move after an interface pass, because the screens will change before any demo material is worth recording.

## Measured iterations

The extraction prompt went through three versions. Each row compares two versions on the same items; the two rows
use different samples, so their figures do not chain.

| Change | Same items | Feedback type correct | Urgency, exact | What changed in the prompt |
|---|---|---|---|---|
| v1 → v2 | 40 | 97.5 % → 97.5 % | 70 % → 80 % | Exasperation is not a churn threat; urgency 3 only for an immediate or dated stake |
| v2 → v3 | 273 | 96.3 % → 97.8 % | 72.2 % → 76.1 % | The catalog of Cadenza's modules, rendered by code, in the prompt |

What v3 cost: 97.8 % is 266 of 272 items processed, with 1 item left unprocessed; valid answers after the retry went
from 100 % to 99.6 %; the median latency per call went from 2.0 s to 2.4 s. Details and the remaining errors are on the
[Evaluations](/legacy/foundations/evaluations/#first-measurements-extraction-local-model) page.

## Dead ends and changes of plan

Each entry gives what was tried, what showed it was wrong, and what changed, with the lesson we keep. The source
column names the journal entry.

### Plan and infrastructure

| What we tried | What showed it was wrong | What changed · the lesson | Source |
|---|---|---|---|
| A first plan estimated at 28 days | The independent reviewer judged the estimate about 40 % low, and found that the first tier did not cover the demo script it promised | Re-estimated with a 20 % buffer and cut lines; one demo script per horizon. *A second model reviews the plan before any code.* | Planning |
| Object storage on a cloud service (Cloudflare R2), chosen in the morning | Plane's uploads need presigned POST, which R2 does not offer, and a cloud store added a network dependency to the demo | Dropped the same day for self-hosted S3 storage shared with Plane ([ADR-023](/core/decisions/#storage)). *Check an integration's hard needs before choosing.* | Decision: storage |
| Plane set up by hand, with backdated dates sent through its API | Its API ignores creation dates (read in its source); the token page had moved; a first from-zero setup looked done but Plane cached its state for 2 hours | Dates live in our database, Plane shows its own (patching Plane's database rejected); a no-click, idempotent bootstrap that clears that cache. *Prove the from-zero path, not the warm one.* | S1, Decision: backdating, TB.0 |

### The model

| What we tried | What showed it was wrong | What changed · the lesson | Source |
|---|---|---|---|
| The local model with its "thinking" mode on, for structured answers | The first story run hung three times for 120 s: the model looped inside the JSON and leaked its reasoning into fields | Small probes isolated the cause: thinking off for structured calls, clean JSON in 8 s. *Find the cause with small probes, not big reruns.* | S3 |
| The small Mistral model as the cloud comparison | It ignored the schemas' maximum lengths and failed the story estimate twice | `mistral-medium-2604`: 31 of 31 valid. Rule from then on: no hard length cap in a schema, the length is asked for in the prompt. | S3, cloud half |

### Data and algorithms

| What we tried | What showed it was wrong | What changed · the lesson | Source |
|---|---|---|---|
| Invented company names | A web search found real businesses with the same or close names, in the same field | Every invented name is checked by web search; seven were changed (the company's own name and six accounts). | Decision: name, T2.0, wave 2 |
| Five feedback items per model call, to save time | At first 0 % valid answers on the first try (the schema did not fix the count); fixed and re-measured, batching saved only 8 %, and one bad quote voided all five answers | One item per call. *Re-measure the fixed version before deciding.* | T4.1 |
| A stricter rubric to fix the remaining type errors | Most errors were how-to questions about features Cadenza already has: the model lacked product knowledge, not rules | The module catalog went into the prompt (96.3 % → 97.8 %). Two remaining items and urgency were left alone ([ADR-029](/core/decisions/#the-language-models), [ADR-030](/core/decisions/#the-language-models)). *Do not fit the prompt to a handful of items.* | Decisions 3–5 |
| The embedding cost written in the decision: 75 s for the dataset | Inside the API container it took 201 s: batching padded every text to the longest one | One text per call: 108 s, and the decision was corrected. *Measure where the code actually runs.* | T1.2–T1.4 |
| Themes from the vector of the text alone | Text alone split themes in two or three; the need alone merged them | Text plus need found 11 of 11 themes; a 3-item fragment set the minimum group size to 4 ([ADR-032](/core/decisions/#the-data)). | T4.2 |
| Matching requests to the backlog with a plain similarity threshold | No threshold works: a wrong pair scored 0.829, above a right pair at 0.691 | Code shortlists, a model judges: precision 6 of 6, recall 6 of 10 ([ADR-037](/core/decisions/#the-data)). | T4.4 |
| A rising-theme rule at 5 recent items, over calendar weeks | Measured for each demo date: 5 made small themes rise by chance; calendar weeks missed the planted spike | At least 8 recent items over two 14-day windows: only the planted Gantt spike rises ([ADR-041](/core/decisions/#the-data)). *Measure a threshold over a range of dates.* | T4.3 |

### Product rules

| What we tried | What showed it was wrong | What changed · the lesson | Source |
|---|---|---|---|
| The MoSCoW capacity rule applied in RICE order | On the first live ranking, SSO, proposed Must, ended Won't: three Coulds ranked above it had taken the capacity | Musts are committed first ([ADR-035](/core/decisions/#the-agent)). *State the order in which capacity is committed.* | T5.2, T5.1 follow-up |
| Run rows stamped with the frozen demo clock | Found in review: every run read 0 s at the same instant, and the demo reset could take a running job for a crashed one | Run times come from the database's clock; the demo clock stays for the product's time logic ([ADR-022](/core/decisions/#the-data)). | Run clock fix |
| A strict check that a model's quote is the customer's exact text | One item failed on every analysis run, costing two calls each time: the model quoted two bullet lines without their dashes | A list marker at the start of a line now counts as layout, like a space; the stored quote keeps the customer's characters. | Quote check |
| A feedback item allowed to back more than one request | Once a sales message got its account, it also backed a second request and added a false +1 to Reach | One feedback item backs one request at most, enforced by the database ([ADR-037](/core/decisions/#the-data)). *A new link can reveal an old double count.* | TT.3 |

### Process

| What we tried | What showed it was wrong | What changed · the lesson | Source |
|---|---|---|---|
| Parallel agents in one shared working tree (only the second-wave dataset agent had its own) | The lint went red on files another agent was still writing, and one agent's evaluation timings may include another agent's use of the model server | Agents stay off shared documents and the lead merges their notes. *Parallel agents need their own tree, or their results mix.* | T5.1, T1.2–T1.4, T4.2 review |

## Still unproven

| Gap | What it means for your trust |
|---|---|
| The four hypotheses are not checked with a real PO | The problem framing is ours. Read the product as an answer to an assumed pain. |
| The owner has not yet read every generated text, including the 43 of the second wave | The labels are true by construction, but some texts may read oddly to a real PO. |
| The free-agent baseline rests on 3 runs of 10 items | "Workflows rather than one autonomous agent" is now measured once: the free agent got ids and the injection right but failed the arithmetic (3 of 5 RICE scores off its own factors, every run). n = 3 is an anecdote, not a statistic ([the baseline](/legacy/foundations/evaluations/#a-free-agent-measured-the-baseline)). |
| The cloud provider is parked | There is no local-versus-cloud comparison on the product, and pseudonymization is not built; the only cloud figures come from the spike. |
| The evaluations were not rerun after the second wave, nor after the quote-check change | The extraction figures describe the first 273 items and the earlier quote rule. |
| Theme recall and backlog matching are measured in the journal but still "pending" in the evaluation report | They come from single live runs scored by script: read them as one observation, not a repeatable measurement. |
| The extraction evaluation measures adherence to the dataset's own rubric | 97.8 % says the model follows our grid; it says nothing about real customers' feedback. |
| The prioritization prompts are outside `make eval` | Impact and MoSCoW judgments are held by code checks and tests on fake models, not measured against labels; the local model still judged one weak request's impact "massive", and only the code kept its score low. |
| The hosted CI is switched off by the owner | The gate is `make lint` and `make test` on one machine, recorded in the journal; no independent runner confirms it. |
| Many "human must verify" items have no confirming entry | We claim a human check only where an entry records it ([the list](/legacy/approach/ai/#verified-or-decided-by-hand)). |
