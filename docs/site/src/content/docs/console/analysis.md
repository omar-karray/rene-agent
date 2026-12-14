---
title: Analysis
description: How to run René's analysis from the console, what the Data tab counts, and the names of the analysis steps.
sidebar:
  order: 60
---

"Analysis" (`/console/pipeline/analysis`) is the stage that derives structure from the feedback: what each feedback asks for (its needs), what documentation already covers each need (grounding), the requests those needs make, and the themes that group the requests. What René derives is disposable and re-runnable: the feedback is fixed input, and the analysis can be reset and run again. The page follows the layout of every stage page ([Pipeline stages](/console/pipeline/)) and has three tabs, "Runs", "Graph" and "Data", plus the block "Compared with the previous run".

The page title reads "Analysis" and its line reads "What René derives from the feedback, disposable and re-runnable: readings, requests and themes." The line ends with "Violet marks what the model wrote; counts are computed by code."

## Running the analysis

The runner holds two cells.

| Cell | Blurb in the cell | Button | Writes |
|---|---|---|---|
| 04 Reset analysis | "Clear what René derived (themes, requests, scores, stories, his Plane items), keep the feedback, like make reanalyze." | "Run", then a dialog | Deletes what René derived and his own work items in Plane; keeps the feedback. See [Reset analysis](/console/reset-analysis/). |
| 05 Analysis | "Read each new feedback (one call each), embed it, group what no theme holds and name the new groups." | "Run" | Runs the analysis on the model provider; writes needs and their vectors, groundings, requests and themes. |

The Analysis cell shows the model chip of the `analyze` graph with a dropdown: the provider and model of the next run, either the environment default or any model of the catalog's providers (self-hosted or cloud), with the latest evaluation scores under it. A model that failed a check the graph needs, or was never verified, is greyed with its reason. When the model cannot run, the button is disabled and the cell says "Refused here: `<reason>`".

Analysis details:

- Button: "Run". It starts at once, with no confirmation.
- Endpoint: `POST /analysis/run` answers HTTP 202 with the run id; `GET /analysis/run` says whether the last analysis still runs.
- Refusals (HTTP 409): "an analysis is already running", "a prioritize run is running: analyze once it is done", "a reset is running: analyze once it is done", "a story batch is drafting: analyze once it is done".
- The provider is the model of the `analyze` graph chosen on the cell or on "Assignments" ([Assignments](/console/assignments/)); the choice applies to the next run.
- A need that the PO set aside with "Sans suite" (no follow-up) or "Plus tard" (later) is not placed in a request by the run. A run only reads feedback it has not read yet. A re-run with nothing new groups nothing and calls no model.
- When a run created or changed requests, code starts a prioritization after it, as its own run, so the plan never reads stale requests. That run appears on the "Prioritize" page ([Prioritize](/console/prioritize/)).
- A run stops, with its work saved, when the model provider or the model server is unreachable; nothing is grouped on a partial set of requests.

The live view follows the run step by step (see [Pipeline stages](/console/pipeline/)). The "Compared with the previous run" block shows themes, requests per kind, bugs per severity, feedback read, feedback in no theme, and the cost of the run.

Make equivalents, run from the repository on the host:

| Target | What it does |
|---|---|
| `make analysis` | The whole `analyze` graph. Options `LIMIT=20` (a stratified sample), `IDS=806,844` (these feedback only), `AGAIN=1` (read the given ids again). Has no live trace in the console, but is recorded as a run. |
| `make analysis-read` | The reading stage only, with the same options. |
| `make analysis-ground` | The grounding stage only, with the same options. It needs the knowledge index, so run `make knowledge-index` first. |
| `make reanalyze` | The same reset as the Reset analysis cell: `SCOPE=grouping` or `SCOPE=reading`, and `FORCE=1` skips the typed confirmation. |

## The Data tab

The "Data" tab (`?tab=data`) shows what the pipeline has produced so far. It reads `GET /console/data` and refreshes every 10 seconds. Counts come from Postgres; only the theme labels and summaries come from the model. While the answer is awaited it shows a grey placeholder, and on failure the red line "Could not load: `<message>`".

| Tile | Meaning |
|---|---|
| "feedback" | All feedback collected by ingest. |
| "read by the model" | Feedback the reading stage has read (its processing date is set). |
| "embedded" | Feedback that has a vector. |
| "in a theme" | Distinct feedback linked to a theme, with the number of themes beneath. |
| "flagged" | Feedback whose text is addressed to an AI (the suspicious-instruction flag). |

Under the tiles come two breakdowns, each a row of badges `name count` sorted by count, or "nothing yet" when empty:

| Breakdown | What it counts |
|---|---|
| "By channel" | Feedback per channel: email, intake, comment, inapp. |
| "By kind, as the model read them" | Read feedback per kind; a feedback that carries several kinds counts under each. |

The "Themes" card carries a violet chip "named by the model" and the line "Grouped by code, named and summarised by the model (in French, like the feedback). Size: feedback linked to the theme, counted by Postgres." Its table has the columns size, label and summary (the summary column hides on narrow screens), sorted by size, largest first. Labels and summaries are French, as the product's generated content is. When there is none the card says "No theme yet: run Analyze above." The tab shows no write control.

## Steps and their names

The `analyze` graph is one run whose four stages are compiled graphs of their own. Their steps are named in product words, verb then object, and the same name appears in the Graph tab, the live view, the steps table of a run, the call log and the prompt pages. The stage node is `read_new_feedback`, which differs from the model step `read_feedback` inside it, so a call log always names the step.

| Stage | Step | Kind | What it does |
|---|---|---|---|
| `read_new_feedback` | `load_unread_feedback` | code | Loads the feedback never read, each comment with the title of its parent work item. |
| `read_new_feedback` | `read_feedback` | chat model | Reads the next chunk, one call per feedback, with one retry carrying the check's problems. |
| `read_new_feedback` | `check_readings` | code | Checks that quotes are grounded and merges duplicate needs. |
| `read_new_feedback` | `embed_needs` | embedder | Computes a vector per need and per feedback. |
| `read_new_feedback` | `save_readings` | code | Saves needs, feedback columns and vectors in one transaction, then loops to the next chunk. |
| `ground_needs` | `load_ungrounded_needs` | code | Loads read feedback whose needs are not grounded. |
| `ground_needs` | `retrieve_sections` | code | Finds, for each need, the nearest sections of the Cadenza wiki. |
| `ground_needs` | `judge_needs` | chat model | One call per feedback: each need against its sections; needs below the floor are decided by code. |
| `ground_needs` | `save_groundings` | code | Saves each need's resolution and grounding. |
| `plan_requests` | `load_open_needs` | code | Loads the grounded needs that ask for something and the saved requests. |
| `plan_requests` | `attach_to_requests` | code | Joins a need to the saved request it belongs with. |
| `plan_requests` | `group_new_needs` | code | Groups the remaining needs per kind. |
| `plan_requests` | `write_requests` | chat model | One call per group: writes its request, or partitions a loose group into one to four. |
| `plan_requests` | `match_to_backlog` | code and chat model | Shortlists, then judges, which work item of the backlog each new request matches. |
| `plan_requests` | `save_requests` | code | Saves requests, links, backlog checks and centroids in one transaction. |
| `group_themes` | `load_unthemed_requests` | code | Loads the requests that have no theme. |
| `group_themes` | `assign_to_themes` | code | Joins a request to the saved theme it belongs with. |
| `group_themes` | `group_new_themes` | code | Groups the remaining requests into new themes. |
| `group_themes` | `name_themes` | chat model | One call per new group: a label, a summary and user problems, checked by code. |
| `group_themes` | `save_themes` | code | Saves themes, links and centroids in one transaction. |

The stages run in this order: `read_new_feedback`, `ground_needs`, `plan_requests`, `group_themes`. When a stage stops (the provider, the model server or the wiki index is unavailable), the run ends there and nothing is grouped on a partial set. The graph's Graph tab draws the twenty steps; dashed arrows are decided at run time.

Source: `web/app/console/pipeline/analysis/page.tsx`, `web/app/console/pipeline/_components/stage-page.tsx`, `web/app/console/runs/data-tab.tsx`, `web/app/console/runs/runner.tsx`, `web/app/console/runs/reset-dialog.tsx`, `api/app/console/graphs.py`, `api/app/analysis/routes.py`, `api/app/analysis/graphs/pipeline.py`, `api/app/analysis/graphs/read_feedback.py`, `api/app/analysis/graphs/ground_needs.py`, `api/app/analysis/graphs/plan_requests.py`, `api/app/analysis/graphs/group_themes.py`, `Makefile`
