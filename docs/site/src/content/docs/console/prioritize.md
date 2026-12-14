---
title: Prioritize
description: How to run the Prioritize stage of the console, what it writes, and what its steps are called.
sidebar:
  order: 80
---

The Prioritize page (`/console/pipeline/prioritize`) runs the `prioritize` graph: it judges each request, scores it, proposes a MoSCoW category, ranks the plan and explains the rank. Its blurb on the page reads: "What René derives from the requests, disposable and re-runnable: Impact, RICE by code, MoSCoW, the rank." A **request** is a feature or a bug that one or more customer needs ask for; **RICE** is the score made of Reach, Impact, Confidence and Effort; **MoSCoW** is the Must, Should, Could, Won't category of a feature. This page is for the person driving the console who wants to refresh the plan.

## Running prioritize

The page has a title and blurb, then a Runner block, a comparison block and two tabs. A line under the blurb says "Violet marks what the model wrote; counts are computed by code."

| Element | What it shows or does |
|---|---|
| "Runner" block, cell "Prioritize" | One cell with the stage's action. The button reads "Run" ("Starting" while the request is sent, "Running" while the run goes). |
| Model chip with its dropdown | The provider and model the next run uses. The dropdown picks them for this graph; "environment default" in the block header shows the fallback. |
| Description in the cell | "Assess each request's Impact, score RICE in code, propose MoSCoW and explain the rank (about 3 calls each)." |
| Last run line | A state dot (done, failed, running), the run key, its age, its duration and a one-line result. "Never run." when there is none. |
| Followed run | While a run of this stage goes, its live view shows below the cells; see [Runs and graphs](/console/runs/#liveness-of-a-run). |
| "Compared with the previous run" | The latest Prioritize run against the one before, computed by code (see below). |
| Tab "Runs" | The history of the `prioritize` runs only. |
| Tab "Graph" | The diagram of the `prioritize` graph, its prompts by node and its model. |

Writes: runs the prioritization on the model chosen for the graph (the environment default, or the choice made on the cell, the card or "Assignments", see [Assignments](/console/assignments/)); writes one score row per request judged or explained, and one `ranking.updated` event.

### When the button waits or refuses

- The button is disabled while any other run goes (the pipeline runs one action at a time). A run of another stage shows "<action> RUN-<n> is running: one action at a time, so the buttons here wait for it." with a link to its page.
- The button is disabled when the model of the graph cannot answer. The cell then shows "Refused here: ..." with the reason, for example "No <provider> model is configured." or "The <provider> model is <status>: ...". A provider that is locked reads "<provider> is locked: a cloud model without its PII masker."
- The API refuses a start with HTTP 409 while a prioritize run, an analysis, a reset or a story batch runs. The page shows "Prioritize refused. HTTP 409: ..." with the reason, for example "an analysis is running: prioritize once it is done".

### Comparing with the previous run

The block "Compared with the previous run" reads `GET /console/runs/comparison`. It shows the numbers each run kept, never recomputed in the browser.

| State | Message |
|---|---|
| No finished run | "No finished run yet." |
| One run | "One run only: nothing to compare yet." |
| No summary | "No summary for RUN-<n> and RUN-<n> (older than this view, failed, or stopped before ranking): nothing to compare." |
| Two runs | A table "count / before / after / change", then the top ten of the plan with rank, title, RICE and movement ("entered", "left", an arrow with the rank gained or lost). |

The ranking is René's own, before any PO override. Requests are matched by title text, so a title René writes differently reads as one request leaving and another entering. When the two runs ranked under different lenses, the block says "The two runs ranked under different lenses."

## What prioritize writes

A run writes only in the database, never in Plane.

| What | Where | When |
|---|---|---|
| A score row per request judged in the run | The `score` table, source "agent": Reach, Impact, Confidence, Effort, the RICE value, the MoSCoW category, the rationale, the provider, the model, the run id, the judgment with its evidence, a fingerprint and the facts the rank rests on. | At the last step, for each request that was judged or whose rationale was written. |
| A `ranking.updated` event | The activity feed, actor "pipeline", with the run key and the number judged. | In the same transaction, when something was saved. |
| The run row | The run history, graph `prioritize`, with the counts (judged, reused, failed, stopped, features per MoSCoW category, bugs per severity, capacity, committed points, unscored), the saved plan positions and the steps. | At the end of the run. |

A run is incremental. Only the requests whose judgment is missing, changed or incomplete are judged; the others keep their stored judgment. The API accepts `POST /prioritize/run?rejudge_all=true` to judge every request again; the console button does not send it.

A run that loses its model provider stops asking the model, still scores and ranks with code, and saves what it judged before the loss. The run line then ends with "stopped: model unreachable".

The result line of a run in the history reads "`<n>` judged, `<n>` reused", then ", `<n>` failed" when some failed, ", `<n>` not ranked" when some requests could not be scored, and ", stopped: model unreachable" when the model was lost.

### Chained start after an analysis

When an analysis run ends having created or changed requests, code starts a prioritize run by itself, on the model chosen for the `prioritize` graph. It is a separate run row. The start is refused while another prioritize run or a reset runs.

Endpoints: `POST /prioritize/run` (202 and the run id), `GET /prioritize/run` (the last run of this API process and whether it runs), `GET /runs/{id}/trace` (the live trace), `GET /console/runs/comparison`, `GET /console/graphs`. There is no make target that runs prioritize alone; `make analysis` starts it after the analysis when requests changed.

## Steps of the prioritize graph and their names

The graph has eight steps, named verb plus object, the same in the live view, the run history, the Graph tab and the call log. Three of them call the model.

| Step | Kind | What it does |
|---|---|---|
| `load_requests` | code | Reads every request with its needs, the stored judgments and the PO's overrides; picks the requests to judge. |
| `select_evidence` | code | Chooses the needs shown to the model for each feature; a bug is shown nothing (it is triaged, not scored by RICE); a feature with nothing scorable is left unranked. |
| `assess_impact` | model | One call per request to judge: the Impact level, the objective it serves, the effort size. |
| `score_rice` | code | Scores every feature with Reach, Impact, Confidence and Effort. |
| `propose_moscow` | model | One call per request judged: the MoSCoW ceiling, capped by code when the signal is weak. |
| `rank_requests` | code | Fills the horizon by capacity, ranks the features and keeps the facts of each one. |
| `explain_ranks` | model | Writes the rationale of each feature in the plan whose rationale is missing or stale. |
| `save_judgments` | code | Saves what was judged and the rationales, with fingerprint and facts. |

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Steps of the prioritize graph
  accDescr: The prioritize graph loads requests, selects evidence, assesses impact with the model, scores RICE in code, proposes MoSCoW with the model, ranks requests in code, explains ranks with the model, then saves the judgments.
  load[load_requests] --> select[select_evidence] --> assess[assess_impact<br/>model]
  assess --> score[score_rice] --> propose[propose_moscow<br/>model]
  propose --> rank[rank_requests] --> explain[explain_ranks<br/>model]
  explain --> save[save_judgments]
  class load,select,assess,score,propose,rank,explain,save step
```

<figcaption>Code computes the score and the rank; the model judges Impact, proposes the ceiling and writes the rationale.</figcaption>
</figure>

In the Graph tab, model steps are drawn in violet and code steps in grey. The live view lights the running step and shows items done, such as "assessing 12 / 40", with a pace and the time left.

Source: `web/app/console/pipeline/prioritize/page.tsx`, `web/app/console/pipeline/_components/stage-page.tsx`, `web/app/console/runs/runner.tsx`, `web/app/console/runs/comparison.tsx`, `api/app/prioritization/graphs/prioritize.py`, `api/app/prioritization/graphs/runner.py`, `api/app/prioritization/routes.py`
