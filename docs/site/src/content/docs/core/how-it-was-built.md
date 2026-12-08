---
title: How it was built
description: From the problem to the agent in measured steps; how AI agents built René under a human owner, and how their work was checked.
sidebar:
  order: 80
---

René was built by AI coding agents directed by a human, the project's owner. This page says how the work ran, how it
was checked, and where it changed course. Its facts come from the project journal, where every task ends with what
was done, the command that proved it, what the owner must verify, and the dead ends.

## From the problem to the agent

The starting point is four hypotheses about a PO's pain, set out on [Start here](/start/): the pain is volume and
scatter; a PO does not trust a score they cannot take apart; the PO stays the decision-maker; customer feedback is
sensitive data. They shaped the design: workflows that keep the evidence, numbers computed by code, an approval
before the backlog, a self-hosted model by default. **They are not yet checked with a real PO.**

| Phase | When | What came out |
|---|---|---|
| Design | Nov. 26 | The stack, the architecture, the first decisions |
| Plan and review | Dec. 3 | A phased plan, reviewed by an independent agent on another model, which judged the estimate about 40 % low; re-estimated with a buffer and cut lines |
| Risk spikes | Dec. 3 | Plane, storage, the local model and the docs pipeline measured first. The local model gave 31 of 31 valid structured answers and a full story in 17.3 s, so live local stories were a go |
| Dataset as code | Dec. 3–4 | A fictional company written as a canon; feedback generated from it with labels derived by code: 273 items, then 316, then 486 |
| Walking skeleton | Dec. 3 | The thin chain end to end: ingest, reading, themes, a ranking, a story pushed to Plane only after approval |
| Depth and trust | Dec. 4 | The demo state baked and restored, relayed messages attributed, new feedback joining themes, the injection made visible, bug triage |
| Interface pass, the assistant's tools | Dec. 5–7 | One question per screen; René's chat given tools to read every object, count, search the backlog, the wiki and these docs |
| Foundations reworked | Dec. 7 | Embeddings on the model server, run liveness by lock, analysis v2 started (needs as the unit) |

## Who does what

| Who | Role |
|---|---|
| The owner (human) | Direction and decisions; an explicit go before each task; checks by hand |
| The lead agent (Claude Opus) | Plans, briefs builder agents, reviews and merges their work, runs the live checks, writes the journal |
| Builder agents | One task each, in parallel, each in its own git worktree started from the current main snapshot |
| An independent reviewer on another model (Claude Fable) | Reads a plan before any code. On the analysis v2 plan it found where the plan would have given wrong numbers; its changes were adopted before building |
| Documentation agents | Write a task's pages in English and French; the lead reviews them |

## The task loop

1. **Plan:** what the task changes, what it will not do, how it will be proven.
2. **Review** of the larger plans by the independent reviewer.
3. **The owner's go.**
4. **Tests first** for domain logic, then the code; `make test` and `make lint` green.
5. **Live proof** on the running stack, by command.
6. **The lead's review** and merge.
7. **A journal entry**, with the command that proved each claim: nothing is said to work without one.

## Where it changed course

Each change below came from a measurement or a checked fact.

| What was tried | What showed it was wrong | What changed |
|---|---|---|
| The local model with "thinking" on for structured answers | The first story run hung three times: the model looped inside the JSON | Thinking off for structured calls: clean JSON in 8 s |
| Five feedback per model call, to save time | 0 % valid answers on the first try at first; fixed, batching saved only 8 %, and one bad quote voided five answers | One feedback per call |
| Backlog matching by a similarity threshold | A wrong pair scored 0.829, above a right pair at 0.691: no threshold works | A code shortlist and a model judge ([ADR-037](/core/decisions/#the-data)) |
| MoSCoW capacity filled in RICE order | On the first live ranking, SSO, proposed Must, ended Won't | Musts committed first ([ADR-035](/core/decisions/#the-agent)) |
| One need per feedback (analysis v1) | A message asking for two things fed only one request: the second ask was lost | The need as the unit, 0 to 6 per feedback (analysis v2, being built) |
| A run "alive" while younger than an hour | A container restart left a dead run that blocked a re-embed for an hour | Alive while its process holds a Postgres lock ([ADR-056](/core/decisions/#trust-and-the-demo)) |
| Embeddings in the API process | The first knowledge index build took 17 min 31 s on a laptop CPU | On the model server: everything re-embedded in 41.6 s ([ADR-055](/core/decisions/#the-language-models)) |
| Parallel agents in one shared tree | The lint went red on files another agent was still writing | One git worktree per builder agent |

## Where the AI was wrong, and how it was caught

| What the AI said or did | How it was caught |
|---|---|
| The lead said the console had a button to start ingestion; it did not | The owner ran the pipeline and read "0 / 0"; the button was added |
| A preview of the Musts-first result said a feature would fit the capacity | The live rerun after coding: it did not |
| The model's story critique invented a threshold absent from the evidence | Read in the spike output; prompts now forbid figures absent from the input, and code refuses them on the retry |

## Still unproven

- The four hypotheses have not been checked with a real PO.
- The labels are ours: the evaluations say the model follows our rubric, not that it reads real customers well.
- The cloud provider is parked until personal data can be redacted, so there is no measured comparison between the
  self-hosted and the cloud model on the product.
- Analysis v2's reading has run live but has no evaluation yet; its requests and themes stages are being built.
