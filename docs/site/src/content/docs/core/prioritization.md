---
title: "The prioritize graph and the plan"
description: "How the prioritize graph and the rules modules produce the plan, the preview and explain endpoints, and how staleness is detected."
sidebar:
  order: 70
---

This page describes how René ranks requests: the `prioritize` graph, the pure rules modules that compute every number, the endpoints that rebuild and preview the plan, and how a stale judgment is detected. It is written for developers and technical reviewers. The model judges and writes; code computes: the model picks an Impact level and a MoSCoW ceiling and writes a short rationale, and everything else, including the RICE score, is a pure function in `api/app/prioritization/rules/`.

The **plan** is the ordered list of features for a **horizon** of 3 sprints of 40 points, with 20 % of that capacity kept as a bug reserve. Features are ranked by RICE and placed in MoSCoW categories by a capacity rule; bugs are not scored but triaged by severity.

## The graph

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: The prioritize graph
  accDescr: Requests are loaded with their stored judgments and the PO's overrides. Code selects the needs the model may read. The model assesses Impact. Code scores RICE. The model proposes a MoSCoW ceiling. Code ranks and places the plan. The model explains the ranks of the features in the horizon. The judgments are saved.
  load[load_requests]
  select[select_evidence]
  assess[assess_impact<br/>model]
  score[score_rice]
  propose[propose_moscow<br/>model]
  rank[rank_requests]
  explain[explain_ranks<br/>model]
  save[save_judgments]
  load --> select --> assess --> score --> propose --> rank --> explain --> save
  class load,select,score,rank,save step
  class assess,propose,explain ext
```

<figcaption>Code (indigo) loads, scores, ranks and saves; the model (green) judges Impact, proposes a ceiling and explains.</figcaption>
</figure>

| Step | Who | What it does |
|---|---|---|
| `load_requests` | code | Every request with its needs, its stored judgment and the PO's overrides. Only features whose judgment is missing, changed or incomplete are to be judged; `rejudge_all` (« Tout réévaluer ») judges all |
| `select_evidence` | code | The needs the model may read for each request: never a flagged feedback, never a need the documentation answers, one per account in turn, at most a fixed number |
| `assess_impact` | model | One call per request to judge: an Impact level against the strategy's rubric, the OKR it serves, a T-shirt effort size and citations of the shown needs |
| `score_rice` | code | Reach, Impact, Confidence, Effort and RICE for every feature, judged now or before, with the PO's overrides applied |
| `propose_moscow` | model | A MoSCoW ceiling from code's facts, with no customer text |
| `rank_requests` | code | The plan under the horizon: rank, quadrant, categories by the capacity rule, cut line, the facts of each feature |
| `explain_ranks` | model | A rationale of 2 or 3 sentences for the features in the horizon whose rationale is missing or stale |
| `save_judgments` | code | The judgments, with fingerprint and facts, one row per judged request |

A model step that loses its provider sets a stop flag: later model steps ask nothing, the code steps still score and rank, and `save_judgments` saves what was judged before the loss. A judgment saved without its ceiling is finished by the next run. A run is started by `POST /prioritize/run`, and by the end of an analysis that changed requests.

## Rules modules

Everything numeric lives in pure modules that take parameters from `seed/world/strategy.yaml`. No module reads the clock or calls a model.

| Module | Holds |
|---|---|
| `rules/scoring.py` | Reach, Impact, the value and RICE formulas, the value/effort quadrant on the medians, the rank order, the MoSCoW capacity rule |
| `rules/factors.py` | Confidence from four criteria and Effort from three sources, composed into the score of one request |
| `rules/capacity.py` | The horizon, the bug reserve, the weak-signal ceiling cap, the next-sprint cut line |
| `rules/plan.py` | The plan in two lanes, the sprint pins, the fingerprint, the facts, the moves between two plans, movement, theme roll-ups |
| `rules/triage.py` | Bug severity S1 to S3 from the reports, counted in accounts |

**How the RICE score is computed.**

- **Reach** is the number of distinct accounts in the evidence. Under a strategy lens it is the sum of each account's segment weight, one weight per account, never per message.
- **Impact** is the value of the model's level: minimal 0.25, low 0.5, medium 1, high 2, massive 3. A level the PO overrides replaces it.
- **Confidence** counts four criteria: at least 3 distinct accounts, at least 2 distinct channels, agreement of at least 70 % between messages on one side (neutral messages count on both), and at least one need the documentation confirms (a known limit or a defect). Three criteria give 1.0, two give 0.8, fewer give 0.5; evidence from one account only caps it at 0.5 and raises a `single_account_pressure` flag.
- **Effort** comes from the PO's override; else the sum of the points of the request's approved or pushed stories; else the model's T-shirt size (XS 1, S 2, M 5, L 8, XL 13 points).
- **RICE** is Reach × Impact × Confidence ÷ Effort. Ranks sort RICE descending; a tie goes to the lower Effort, then to the lower request id. RICE is compared rounded to 9 decimals so float noise never decides a tie.

**How MoSCoW is placed.** The model's category is a ceiling; no proposal means Must. A weak signal (one account, or low Confidence) caps the model's ceiling at Could, in code. Items are placed ceiling by ceiling, in rank order, each taking the highest category from its ceiling down to Could that keeps every cumulative budget: Must at most 60 % of the feature capacity, Must plus Should at most 80 %, all three at most 100 %. Nothing fits means Won't. The feature capacity is the horizon's 120 points less the 24-point bug reserve, 96 points. The PO's own ceiling is never capped.

**The plan order** is category (Must, Should, Could, Won't), then RICE inside a category. The **cut line** marks the next sprint: the features that fit one sprint's feature share of 32 points (40 less 20 %), as a prefix of the plan.

## Preview and explain endpoints

No read endpoint calls a model, and every number in a response is code's.

| Endpoint | Does |
|---|---|
| `GET /prioritize` | Rebuilds the plan from the stored judgments, the requests' current needs and the PO's overrides, under an optional lens and a trial horizon of 1 to 12 sprints that is never saved |
| `POST /prioritize/preview` | A what-if: the plan with hypothetical overrides (Impact level, Effort, ceiling, a pin), diffed against the current plan as moves; nothing is written |
| `POST /prioritize/run` | Starts a run in the background (202 with the run id); `rejudge_all` judges every feature |
| `GET /prioritize/run` | The last run this process started and whether it is running |
| `POST /prioritize/explain/{request_id}` | « Expliquer »: one model call writing the rationale of a feature outside the horizon, or a stale one |

The plan a run saves and the plan a read rebuilds come from the same two pure functions, `ranking.score_features` and `ranking.rank_features`, so they never disagree on what an override, a ceiling or the weak-signal cap does. A preview compares the plan as it is with the plan as it would be, under the same lens. The assistant's `simulate_ranking` tool reads the same preview.

The « Pourquoi ce rang ? » facts of a feature are written by code (`why_lines`): what sets its place, what carries it, what holds its score back and what would move it, with thresholds worded as hypotheses. The model writes only the two or three sentences of rationale, which are checked for an invented figure and for their sentence count.

## Fingerprint and staleness

A judgment stores the **fingerprint** of what the model read: a hash of the request's shown title, its description and the sorted ids of its open needs. When the fingerprint differs from today's, the request is judged again by the next run.

A judgment also stores the **facts** it was written against: needs, accounts, Reach, Confidence, RICE, rank, category, lens, the feature capacity and the prompt versions. A rationale is stale when one of those facts differs now, with numbers compared at 9 decimals; the screen then marks it as written before the latest feedback. Each run keeps its whole plan's positions, so the next plan can show movement against the previous run, for the plain plan only (no lens, default horizon).

## Pins

The PO can pin a request **in** or **out** of the next sprint. A pin is a field of the request's override, with the Impact level, the Effort and the ceiling, stored as the `details` of a PO `score` row and logged as a `reprioritize` change with its inverse, so it is undone like any change. A pin acts on the next-sprint line only: pinned-in features go above the line first, code fills the room left in plan order and skips pinned-out ones, and MoSCoW over the horizon is computed as without pins. Pinned-in points above the sprint's points are reported, never dropped. A reset keeps the overrides of requests the PO prioritised; see [Changes and undo](/core/changes/).

## Related

- [The analysis graph](/core/analysis/): what produces the requests ranked here.
- [The story graph](/core/stories/): what a Must becomes next.
- [Changes and undo](/core/changes/): overrides and pins as logged changes.
- [The RICE score](/method/rice/) and [MoSCoW](/method/plan/#moscow): the method behind these formulas.
