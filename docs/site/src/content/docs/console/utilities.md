---
title: Utilities
description: The console's Utilities page, with the storage backend switch, the six self-checks and their make twins, and the step evals.
sidebar:
  order: 110
---

The Utilities page (`/console/pipeline/utilities`) groups three tools for the person driving the console: a switch for the **storage backend** (where raw feedback and exports are archived), six **checks** (short pass or fail tests of the stack) and the **step evals** (measures of each model step on fixed cases). Its blurb reads: "The storage backend switch, then the stack's self-checks: model, connectors, storage, database, knowledge index and privacy, each the same Python as its `make *-check` target. Then the step evals: run, history and comparison of each model step's measure."

## Storage backend switch

The block "Storage backend" says: "Where raw feedback and exports are archived. Switch to the local folder if S3 stops answering; a restart or `make demo-reset` puts the default back." The **S3 backend** is the self-hosted S3-compatible bucket; the **local backend** is a folder on the API's server.

| Control or element | What it does |
|---|---|
| Button "S3" | Makes the S3 backend the active one. |
| Button "Local folder" | Makes the local folder the active one. |
| Active button | Drawn filled; both buttons are disabled while a switch is being sent. |
| Backend list | One line per backend: a dot (green when its status is "ok", red otherwise), its name, its location, its status, its latency in milliseconds, and the error when it has one. |
| Error line | The message the API returned when a switch failed. |

While the health is read, a grey placeholder shows. A failed read shows the error text.

Writes: changes the active storage backend of the running API process. The choice is not saved to disk: a restart or `make demo-reset` restores the default.

Endpoints: `GET /health/storage` (health of both backends and the active one, refreshed every 30 seconds), `PUT /storage/active` with `{backend}`.

## Checks

The block "Checks" says: "The same Python as the make targets, run inside copilot-api. Docker-level commands stay make-only (`up`, `demo-bake`, `demo-reset`, `docs-deploy`, `nuke`): the API runs in a container and never drives Docker." Six cells, three per row on a wide screen, each with the check name, its make twin, a button, a short description and its last report.

| Check | Make twin | What it verifies |
|---|---|---|
| "Model" | `make llm-check` | Every provider's health, then one real structured call on the active one, with fictional text. |
| "Connectors" | `make connectors-check` | A read-only round of the Plane and Mailpit clients: projects, work items, intake, support mail. |
| "Storage" | `make storage-check` | Both backends' health, then a put, get, list and delete round trip on the active one. |
| "Database" | `make db-check` | Schema at head, the embedding model, vectors and the HNSW index, a checkpoint paused and resumed. |
| "Knowledge index" | `make knowledge-check` | The wiki and docs site pages read now against the index: stale, missing and orphan sections, one full-text probe. |
| "Privacy" | `make pii-check` | Every call logged on Mistral (the cloud provider; calls on the self-hosted model are not scanned, they are not masked) scanned for our people's and customers' names, e-mails, phones and URLs: 0 expected. |

Each cell has a button "Run" ("Checking" while it runs). A check answers in a few seconds.

A reviewer can run the checks that only read ("Connectors", "Knowledge index", "Privacy"). "Model", "Storage" and "Database" call a model or write a probe: their "Run" button is greyed for a reviewer, and the API refuses them (HTTP 403).

| State of a cell | What it shows |
|---|---|
| Never run | "Not run since the API started." Reports are kept in the API's memory. |
| Report | A dot (green or red), "passed" or "failed", the age and the duration, then one line per test. |
| A test line | A dot ("ok", "fail" or "not required"), the test name, its duration and its detail. A test marked "not required" is shown for information (an inactive provider or backend) and never fails the check. |
| Refused | "Refused. HTTP 409: ..." when the same check already runs. |
| Model check blocked | The button is disabled with the title "A run is using the model: check it once the run is done." while an Analysis or Prioritize run goes. |

Writes: the "Model" check makes one model call. The "Storage" check writes, reads, lists and deletes a test object on the active backend. The "Database" check inserts vectors and rolls them back, and creates a checkpoint thread it deletes. The "Connectors", "Knowledge index" and "Privacy" checks only read. Each keeps its last report in the API's memory.

Endpoints: `POST /console/checks/{name}` with `name` one of `model`, `connectors`, `storage`, `database`, `knowledge`, `privacy` (a few seconds; 409 while the same check runs, and for `model` while a run uses the model), `GET /console/checks` (the last report of each).

## Step evals

The **step evals** measure each model step on fixed cases (or on the live data), scored by code. The block "Step evals" says: "Each model step measured on fixed cases (or the live data), scored by code. Run launches the same runner as its make line, inside copilot-api; every run, from make or from here, lands in one history."

A status line under the title tells whether the self-hosted model server is free: "Self-hosted server free: one local job at a time, Mistral runs are not limited." or "Self-hosted server busy: <jobs>. Local runs wait; Mistral runs go." The self-hosted server is an OpenAI-compatible model server (LM Studio on a Mac mini in the demo). While it is read, the line shows "Reading the self-hosted server's jobs…".

The kinds are grouped under five headings (Analysis, Backlog matching, Prioritization, Stories, Assistant), one card per kind, in a grid:

| Kind id | Title | Model calls | Make twin |
|---|---|---|---|
| `analysis.read` | Reading | 1 per item; 40 items by default | `make eval PROVIDER=local\|mistral LIMIT=40` |
| `analysis.cases` | Multi-need cases | 1 reading call and 1 grounding call per case | `make eval PROVIDER=local\|mistral CASES=1` |
| `analysis.grounding` | Grounding retrieval | 0 (embeddings only) | `make eval-grounding` |
| `analysis.themes` | Themes | 0, on the live data | `make eval-analysis` |
| `analysis.sweep` | Theme distance sweep | 0, on the live data | `make sweep-themes` |
| `match.shortlist` | Shortlist | 0, on the live data | `make eval-match VARIANT=shortlist` |
| `match.v2` | Judge (production) | 1 per draft with something to show | `make eval-match VARIANT=v2` |
| `match.<variant>` (second row) | A frozen earlier judge, kept as the baseline of the production one; its id and make line are on its card | 1 per draft with something to show | `make eval-match VARIANT=<variant>` |
| `prioritization.assess` | Impact assessment | 1 per case per round | `make eval-prioritization PROVIDER=local\|mistral KIND=assess` |
| `prioritization.moscow` | MoSCoW ceiling | 1 per case per round | `make eval-prioritization PROVIDER=local\|mistral KIND=moscow` |
| `prioritization.explain` | « Pourquoi » rationale | 1 per case per round | `make eval-prioritization PROVIDER=local\|mistral KIND=explain` |
| `stories.draft` | Story draft | 2 per case (draft, then critique) | `make eval-stories PROVIDER=local\|mistral KIND=draft` |
| `stories.critic` | INVEST critic | 1 per case | `make eval-stories PROVIDER=local\|mistral KIND=critic` |
| `stories.estimate` | Relative estimate | 1 per story per round | `make eval-stories PROVIDER=local\|mistral KIND=estimate` |
| `assistant.intent` | Intent read (router) | At most 1 per case per round (code reads some with none; a retry is a second call) | `make eval-intent PROVIDER=local\|mistral REPEAT=n LIMIT=n` |
| `assistant.phrasing` | Intent read on the PO's typed style | At most 1 per case per round | `make eval-phrasing PROVIDER=local\|mistral REPEAT=n LIMIT=n` |

A retry adds one call. Kinds that call a model take a provider ("local" or "mistral"); the two `match` judges run on "local" only; the kinds with 0 model calls take no provider. `REPEAT=n` (rounds) is available on the three `prioritization` kinds and on `stories.estimate`; `LIMIT=n` on `analysis.read`, the three `prioritization` kinds, `stories.draft` and `stories.critic`. The two `assistant` kinds take both `REPEAT` and `LIMIT`. They measure the router that reads each message of the PO: the intent right (what-if, René's docs, change, question), a what-if's arguments, the action a change names, the share of reads that fall back to the agent loop, and the seconds per model read; the second set is typed as the PO types (no accents, abbreviations, slips).

### A kind's card

| Element | What it shows or does |
|---|---|
| Title and id | The kind's title and its id in code font. |
| Button "History" | Opens or closes the history of the kind below its group. |
| Button "Run" | Opens the launch form of the kind. |
| Measure and cost | One paragraph on what the kind measures, one line on its cost. |
| "N cases, each with its why" | Opens the case list: the case file, marked "read-only", and each case with its why, and "(sample answer, not measured)" where it applies. "measured on the live data" replaces it for kinds without a case file. |
| Latest run | A status dot, the run number, its age, its source (make, console or imported), the model and up to three headline numbers. "No run recorded." when there is none. |
| Make line | The make command of the kind. |

### Launching a step eval

The launch form of "Run" holds the parameters the kind takes.

| Field | What it does |
|---|---|
| "Provider" | Select among the providers the kind takes. |
| "Repeat" | Rounds over the same cases, to measure stability (tooltip "Rounds over the same cases: the stability"). From 1 to 10. |
| "Limit" | The first n cases, always the same, or "all" (tooltip "The first n cases (always the same), or « all »"). The placeholder shows the default. |
| "No parameter." | Shown for kinds that take none. |
| Cost line | "N model calls (a retry adds one)" or "0 calls: scored by code". |
| Warning line | The reason a launch cannot start (an invalid value, or the self-hosted server busy for a local run). |
| Button "Start" | Launches the run. Disabled while sending, invalid or waiting. |
| Button "Cancel" | Closes the form. |

A refused launch shows "Refused. HTTP <code>: ..." under the form. The API answers 409 with the reason when the self-hosted server is busy (local kinds only) and 422 for a parameter the kind does not take.

Writes: "Start" opens a row in the eval history, starts the kind's runner inside `copilot-api` and makes the model calls of the kind on the chosen provider.

### History, one run and comparison

The button "History" opens "History · <title>", a table of every run of the kind (from make, the console or an import), newest first, polled every 3 seconds while one runs.

| Column | What it holds |
|---|---|
| (tick box) | "Compare run <id>": tick two runs to compare them. |
| "Run" | The run number, its age, its source and its parameters. |
| "Status" | One of `running`, `done`, `failed`, `stopped`, `interrupted`, with the error if any. |
| "Model · prompts" | The provider, the model and the prompt versions used. |
| "Headlines" | The kind's headline numbers (rates, counts, ratios). |
| "Cost" | The model calls, tokens and time of the run. |
| (button "Stop") | Ends a running run launched from the console. |

Clicking a run opens "Run #<n>": its model, prompts, parameters, cost, the headlines, then a table "Case / Right / Rounds" with each case's result ("ok/of", or "unscored"), or "No case recorded." Ticking two runs shows "#<before> → #<after>": whether prompts or model changed ("Same prompts." and "Same model." when not), a table "Headline / Before / After / Delta" coloured by better or worse, and the number of unchanged cases followed by the cases that moved (gained, lost, new, gone, unscored). Messages: "No run of this kind yet.", "Stop refused. ...".

Writes: "Stop" writes the status `stopped` and ends the runner. It is refused (409) for a run this API process does not run, such as a run started by make, which is stopped in its terminal. Every read first marks as `interrupted` the runs whose owner is gone.

Endpoints: `GET /console/evals/kinds`, `GET /console/evals/kinds/{kind}/cases`, `GET /console/evals/local`, `POST /console/evals/runs` with `{kind, provider?, repeat?, limit?}` (202), `POST /console/evals/runs/{id}/stop`, `GET /console/evals/runs?kind=`, `GET /console/evals/runs/{id}`, `GET /console/evals/compare?before=&after=` (422 for two kinds).

Source: `web/app/console/pipeline/utilities/page.tsx`, `web/app/console/pipeline/utilities/step-evals.tsx`, `web/app/console/pipeline/utilities/evals-api.ts`, `web/app/console/_components/storage-switch.tsx`, `web/app/console/runs/checks.tsx`, `web/app/console/runs/actions.ts`, `api/app/console/checks.py`, `api/app/evalruns/kinds.py`, `api/app/evalruns/routes.py`, `api/app/console/privacy.py`
