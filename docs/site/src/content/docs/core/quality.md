---
title: "Quality and evals"
description: "How René is tested and evaluated, and the latest measured results."
sidebar:
  order: 180
---

This page explains how René is checked and what the checks have measured. It is written for reviewers and developers. There are two kinds of proof, kept apart on purpose. Tests check the code and never call a model or the network. Evaluations run a real model on fixed data and score its answers by code against gold labels. Every number below comes from a kept run record with a date; a number without a date is not quoted.

## Tests

`make test` runs the unit and graph tests. It is offline by construction.

- **Fake models.** The graphs run on fake chat models and a fake embedder. Plane and Mailpit answer from responses recorded on the running instances. Paused graphs use an in-memory checkpointer. No model, no network and no running service is needed.
- **Pure domain logic, tested first.** Scoring, triage, clustering and the reading's checks are pure functions with no input or output, no model and no clock, so their tests are exact.
- **The safety paths are tests, not promises.** The cloud client cannot exist without a masker. A flagged message never changes a score. A quote must be verbatim. Embeddings never use the cloud provider. The knowledge index cannot read internal documents.
- **René's model contract is frozen.** Everything the chat model sees, the system prompt and every tool description, argument schema and result, is compared byte for byte with a stored file. A change to what the model reads fails the suite until the file is written again on purpose, and that change then calls for a new run of the golden question set.
- **Laid out like the code.** `api/tests/` mirrors `api/app/`: the tests of a module sit at the same path under `tests/`, so the tests of `app/prioritization/rules/scoring.py` are in `tests/prioritization/rules/test_scoring.py`. The fakes a package's tests share live in that package's `support/` folder, and no test file imports another. Repository paths come from one place, `tests/support/paths.py`.
- **The web app's pure modules have their own tests.** The chat's model choice, the `@` mentions, the tool chips and the workbench's chats and layout are tested by Node's built-in runner: `cd web && pnpm test`.
- **Every deploy waits for it.** CI runs `make lint` and `make test` before anything is deployed, on every push to `main`. `make test` spreads the suite over one worker per core (pytest-xdist): about 15 seconds on an 8-core laptop, under a minute in one process (`uv run pytest`).

## Lint

`make lint` runs, in one command:

- ruff (check and format) on the API, the scripts and the evaluations;
- mypy in strict mode on the API and the evaluation runners;
- eslint and TypeScript on the web app;
- the docs lint, which builds this site and the Cadenza wiki and fails on a secret, a private address or host, a real e-mail address, or a diagram that breaks the shared diagram style.

The repository's CI (CircleCI) calls the same `make` targets, so a local run and CI cannot disagree. Its jobs are: the API (`make lint-api`, then `make test`), the web app (`make lint-web`, the web's own tests with `pnpm test`, and the production build), the docs (`make docs-lint` for this site and `make cadenza-build` for the Cadenza wiki), the production configuration (`docker compose config` on the local stack and its production overlay, and `shellcheck` on the deploy scripts), and the deploy.

## Evals

The evaluations call a real model, so they run by hand on the running stack, never in `make test`. Each one is a kind with a fixed set of cases, a command, and headline metrics scored by code. The developer console launches them, records every run (provider, model, prompt versions, parameters, usage) and compares two runs.

| Kind | Command | What it measures |
|---|---|---|
| Reading | `make eval PROVIDER=local` | The reading step on a fixed, seeded order of the labelled dataset: kind, valid output, sentiment, urgency, the injection flag |
| Multi-need cases | `make eval PROVIDER=local CASES=1` | Messages holding two or three needs: every need found, then grounded against the wiki |
| Grounding retrieval | `make eval-grounding` | Recall and MRR of the grounding's search on gold pairs, and the similarity floor; no model call |
| Themes | `make eval-analysis` | The themes against the gold: purity by family and topic; no model call |
| Backlog matching | `make eval-match` | The shortlist built by code (no model call) and the model judge, against the labelled links |
| Impact, MoSCoW, rationale | `make eval-prioritization` | The prioritization's model steps: Impact right, the MoSCoW ceiling held, the rationale faithful |
| Story draft, critic, estimate | `make eval-stories` | The story's model steps: persona, cited needs, criteria; the INVEST critic on broken variants; the estimate against reference stories |
| René's chat | `make eval-assistant` | A real turn on a question set, by layer: tool choice, figures, cites, retries, fallbacks, safety |
| Intent read | `make eval-intent` | The router on 78 labelled French messages: the intent right per kind, a what-if's arguments, a change's action, the path code takes, the share of reads that fall back to the agent, the seconds per model read |
| Intent read, typed style | `make eval-phrasing` | The same read on 74 messages typed as the PO types (no accents, abbreviations, typos), each labelled with the action René must take |
| Free-agent baseline | `make eval-baseline` | One free agent given the same job, to test the choice of a workflow |
| Full chain | `make e2e` | From a seeded state never analysed to a story approved into Plane, checked against the labels |

Evaluations that call a model run on both providers where the step allows it; a change to a prompt reruns the matching kind and the change in the score is noted. No eval covers bug sheets: they are held by code checks and tests on fake models, like the story graph's.

## Latest measured results

The latest recorded run of each step evaluation, as the console's history holds it. The model server's model is the self-hosted one; the cloud model is Mistral's.

| Evaluation | Result | Model | Date |
|---|---|---|---|
| Reading, 40 items | Kind read right 95.0 %; valid first try 97.5 %; urgency agreed 67.5 %; sentiment error 0.143; injection flagged 100 % | Self-hosted | 5 Dec 2026 |
| Grounding retrieval, 20 pairs | Recall@4 100 %; recall@1 76.5 %; MRR 0.853; suggested floor 0.52 | In-house embeddings | 7 Dec 2026 |
| Themes | Family purity 83 %; topic purity 63 %; 10 families recovered; 25 themes; 21 requests with no theme | No model | 8 Dec 2026 |
| Backlog shortlist | The right item in the top 3 in every case | No model | 7 Dec 2026 |
| Backlog judge | Precision 87.5 % and recall 70.0 % per draft | Self-hosted | 5 Dec 2026 |
| Impact assessment, 7 cases | Impact, OKR and size right in every case | Mistral | 8 Dec 2026 |
| MoSCoW ceiling, 7 cases | Ceiling right and cap held in every case | Mistral | 8 Dec 2026 |
| Rationale, 7 cases | Faithful, cause named, 2 or 3 sentences and stable over rounds, every case | Self-hosted | 8 Dec 2026 |
| Story draft, 8 cases | Persona right 87.5 %; key needs cited 83.3 %; problem right 100 %; 2 to 5 criteria 100 % | Mistral | 8 Dec 2026 |
| INVEST critic, 11 cases | No false ko on the reference stories | Mistral | 8 Dec 2026 |
| Relative estimate, 5 stories | Exact points 60 %; within one Fibonacci step 80 %; same points every round 100 % | Self-hosted | 8 Dec 2026 |

### What these numbers do not say

- **The labels are ours.** The dataset and its gold labels were written for this project. A high score says the model follows this rubric, not that it reads real customers well.
- **Small samples.** Most kinds have between 5 and 20 cases. Read the figures as observations, not statistics.
- **A kind with no recent run is not quoted.** The multi-need cases have no recorded run in the history, so no figure is given for them.
- **Prioritization's judgments** (impact, MoSCoW, rationale) are also held by code checks and tests on fake models, in addition to the scores above.

## Related

- [Trust](/core/trust/): the rules these tests and evals prove.
- [Models](/core/models/): the providers and prompts the evaluations run on.
- [Commands](/core/commands/): every `make` target.
- [Demo world](/core/demo-world/): the dataset and labels the evaluations score against.
