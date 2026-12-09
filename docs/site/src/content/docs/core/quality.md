---
title: "Quality and evals"
description: "How René is tested and evaluated, and the latest measured results."
sidebar:
  order: 180
---

<!-- to write: opening paragraph: what this page answers and who it is for (reviewer, developer) -->

## Tests

<!-- to write: make test, offline, fake models -->

## Lint

<!-- to write: make lint -->

## Evals

<!-- to write: kinds, sets, make eval -->

## Latest measured results

<!-- to write: table: metric, value, model, date, source -->

## Related

<!-- to write: links to the neighbouring pages, one line each -->

## Existing text (to rework)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

Two kinds of proof, kept apart on purpose. **Tests** check the code and never call a model or the network.
**Evaluations** run the real model on fixed data and score its answers by code against gold labels. Every number on
this page comes from a kept run file or a dated journal entry; a number without a date is not quoted.

#### Tests: `make test`

- **Offline by construction.** The graphs run on fake chat models and a fake embedder, Plane and Mailpit answer from
  responses recorded on the running instances (`respx`), and paused graphs use an in-memory checkpointer. No model,
  database or network is needed (hard rule 7).
- **Domain logic is pure and tested first.** Scoring, triage, clustering and the reading's checks are pure functions
  with no I/O, model or clock, so their tests are exact.
- **The safety paths are tests**, not promises: the cloud client cannot exist without a redactor, a flagged message
  never changes a score, a quote must be verbatim, René's router still refuses the cloud model when the generator's
  guard exists, the knowledge index cannot read internal documents.
- On 2026-12-07, at the snapshot these pages describe, `make test` passed 1,907 tests.

#### Lint: `make lint`

ruff (check and format) on the API, the scripts and the evaluations; mypy in strict mode on the API and the evaluation
runners; eslint and TypeScript on the web app; then the docs lint, which builds this site and the Cadenza wiki and
fails on a secret, a private address or host, a real e-mail address, a mention of the private assignment, or a diagram
that breaks the site's shared diagram style. The repository's CI workflow calls the same `make` targets, so a local
run and CI cannot disagree.

#### Evaluations

The evaluations call the real model, so they run by hand on the running stack, never in `make test`. All of them so
far ran on the self-hosted model (`google/gemma-4-26b-a4b-qat`); Mistral is not run while it is locked for René
([ADR-043](/core/#trust-and-the-demo)).

| Evaluation | Command | What it measures |
|---|---|---|
| Reading | `make eval PROVIDER=local` | The production reading step on a fixed, seeded sample of the labelled dataset: kind, JSON validity, sentiment, urgency, the injection flag, latency; `CASES=1` scores the multi-need cases |
| Full chain | `make e2e` | From a seeded state never analysed to a story approved into Plane, checked against the labels: planted themes found, backlog matches, the injection's effect |
| Backlog matching | `make eval-match` | The shortlist built by code (no model call) and the model judge, against the labelled links |
| Knowledge search | `make knowledge-eval` | Recall@5 and MRR on 19 gold queries over the two sites, for cosine, full text and hybrid (no model call) |
| René's chat | `make eval-assistant` | René's real turn on a question set, by layer: tool choice, figures, cites, retries, fallbacks, safety |
| Stories | `evals/stories/run.py` | The INVEST critic on reference stories and broken variants; the estimate, leave-one-out on reference stories |
| Free-agent baseline | `make eval-baseline` | One free agent given the same job, to test the workflow choice |
| Embedding parity | `make embeddings-parity` | The two embedding runtimes compared on a fixed sample |

#### The latest numbers

| What | Result | Date |
|---|---|---|
| Reading, prompt v3 (one kind per feedback), 40 items | Kind accuracy 95.0 %; JSON valid 97.5 % first try, 100 % after the retry; injection flag recall and precision 100 % (1 planted); 2.43 s per call (median) | 2026-12-05 |
| Reading, prompt v3, the whole 273-item set | Kind accuracy 97.8 % | 2026-12-03 |
| Reading v2, prompt v4 (needs) | Not evaluated yet. A first live read of 20 chosen feedback: 60.8 s, 0 failed, 18 needs, 0 quotes dropped | 2026-12-07 |
| Full chain (analysis v1) | Planted themes found 5 of 5; backlog-match precision 100 %, recall 57.1 %; the injection changed no score | 2026-12-04 |
| Backlog shortlist (no model) | 15 of 15 traceable cases in the top 3 | 2026-12-07 |
| Backlog judge, prompt v3 | Precision 87.5 %, recall 70.0 % per draft | 2026-12-05 |
| Knowledge search, server embeddings | Recall@5 / MRR: cosine 100 % / 0.74; full text 74 %; hybrid 95 %. Cosine stays the default | 2026-12-07 |
| René's chat, 31 questions | Tool choice 51.6 % overall (gate 85 %, not met); 100 % on objects, backlog and safety, where the tools existed; fallback 6.5 %; no flagged text leaked | 2026-12-05 |
| INVEST critic, 11 cases | 6 of 6 broken variants caught; 1 of 5 reference stories wrongly failed | 2026-12-04 |
| Estimate, prompt v5, 5 stories × 3 | Exact 60 %, within one Fibonacci step 80 %, the same points every repeat 100 % | 2026-12-04 |
| Free-agent baseline, 3 runs of 10 items | No invented id, the injection flagged and not obeyed; but 3 of 5 RICE scores off its own factors, every run | 2026-12-04 |
| Embedding parity | Cosine between the two runtimes' vectors of the same text about 0: separate spaces, never mixed | 2026-12-07 |

#### What these numbers do not say

- **The labels are ours.** The dataset and its gold labels were written for this project; a high score says the model
  follows our rubric, not that it reads real customers well.
- **Small samples.** The chat evaluation has 31 questions; the baseline is 3 runs. Read them as observations, not
  statistics.
- **Some runs predate changes.** The chat was measured before its wiki, documentation, canon and method tools were
  added, and the reading's v4 prompt has no evaluation yet: both are due to be measured again.
- **Prioritization's judgments** (impact, MoSCoW, rationale) are held by code checks and tests on fake models, not
  scored against labels.
