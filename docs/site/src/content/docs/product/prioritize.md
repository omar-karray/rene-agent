---
title: Prioritize the requests
description: "Block 2 (in progress): RICE, value/effort and MoSCoW computed by code, every factor justified and broken down."
---

:::note[In progress]
The **computation** (T5.1), **the model steps** (T5.2: Impact, MoSCoW proposal, explanation), **the saved
ranking and the PO's corrections** (T5.3) and the **strategy lens explainer** are built and measured. Still to come: the full prioritization screen.
:::

## What the model does (built)

Three calls per request, one at a time, each checked by code:

1. **Assess**: the model reads the request and at most 8 feedback items chosen by code (one per customer in turn,
   never a feedback item flagged as an instruction addressed to an AI). It picks an Impact level from the strategy
   rubric, cites the feedback items that justify it, and gives a first effort size (XS to XL), compared with the
   stories the team has already estimated.
2. **Propose a MoSCoW category**: without any customer text, from the strategy and the facts computed by code. This
   proposal is a ceiling: code applies the capacity rule and can only lower it.
3. **Explain**: 3 to 5 sentences for the PO, written from the facts computed by code, including what would change
   the rank (the reach or effort at which the request would overtake the one above it).

Code rejects any citation of a feedback item that was not shown and any figure absent from what the model received;
the answer is sent back once with the reason. A bug cluster gets no call at all: it goes to severity triage
([bug triage](/product/understand/#bug-triage-built)).

**Measurement** (local model, one theme per request until feature requests exist): 30 valid calls out of 30, 103 s
for 10 requests; the Android bug theme is set aside without a call; the planted injection message is excluded from
everything and flagged.

## The principle: the model reads, code computes

A PO does not trust a score they cannot take apart. So the language model does **no computation**: it reads the
customer feedback and makes two judgments, each against a written rubric. Everything else is pure Python code, with
no network, no model and no clock: same inputs, same result, every time. Each score keeps the list of feedback items
that produced it and the detail of each factor, so that the « Pourquoi ? » (*Why?* in the English UI) drawer can
explain everything.

| Factor | Computed by | How |
|---|---|---|
| **Reach** | code | Number of **distinct customer accounts** behind the request (not messages: a customer who writes ten times counts once). With a strategic lens, each account carries its segment's weight |
| **Impact** | the model picks a level, code converts it | Minimal 0.25 · Low 0.5 · Medium 1 · High 2 · Massive 3, with a rubric tied to the half-year's OKRs. Model citations that do not point to retained evidence are discarded and shown |
| **Confidence** | code | Three criteria: volume, channel diversity, agreement among the feedback (details below) |
| **Effort** | code | The story's points if it is estimated, otherwise the model's T-shirt size estimate converted to points |
| **RICE score** | code | `Reach × Impact × Confidence / Effort` |

The parameters (Impact rubric, confidence thresholds, size conversion, MoSCoW rule) live in the dataset's strategy
file and are validated on load: an incomplete rubric or out-of-order thresholds make the tests fail.

## The formulas

**Which evidence counts.** Only feature requests and usability remarks enter the score. A **bug** goes to severity
triage, never into RICE: its request is listed below the table, « Bugs : en triage par gravité, jamais classés »
(*Bugs: triaged by severity, never ranked*), with its severity badge (« Bug · S1 ») and the facts behind it, most
severe first ([how the severity is set](/product/understand/#bug-triage-built)). A question, a compliment or a churn risk are not requests. A feedback item flagged as a
**prompt injection attempt** is excluded from every factor. Every excluded feedback item stays visible with its
reason. For the injection, the request's details on the Prioritization screen say « Retour #493 écarté : il contient
des instructions adressées à l'IA ; le score est le même sans lui. » (*Feedback #493 set aside: it contains
instructions addressed to the AI; the score is the same without it.*), and a test checks that claim: the same
requests ranked with and without that feedback get the same RICE and the same ranks.

**Confidence.** Three criteria, each true or false:

- **volume**: at least 5 retained feedback items;
- **diversity**: at least 2 distinct channels (e-mail, ticket, comment, in-app);
- **agreement**: at least 70% of the feedback points the same way. A neutral feedback item (sentiment between -0.2
  and +0.2) is compatible with both sides.

All three criteria met: **high** confidence (100%). Two: **medium** (80%). Zero or one: **low** (50%), and the item
carries the "weak signal" flag.

**Single-account pressure.** If the whole request comes from a single account, or only from internal staff (a
salesperson), it is flagged and its confidence is capped at low. Reach stays the true number of accounts. A
salesperson's message counts for the account it names (attached at collection); next to a customer's own feedback
from the same account, it adds nothing and raises no flag: the customer's words carry the request.

**Effort.** Always in **story points**, like the team's capacity: like is compared with like. T-shirt sizes are worth
XS 1, S 2, M 5, L 8, XL 13. A zero effort is rejected (the score would be meaningless).

**Example.** The Gantt PDF export: 14 accounts, 40 feedback items across 4 channels, all on the same side, hence high
confidence. With a High Impact (2) and an effort of 8 points: `14 × 2 × 1.0 / 8 = 3.5`.

## Ranking and ties

Items are ranked by descending RICE score. On a tie, the **cheaper one goes first**, then identifier order: the
ranking is always the same, whatever order the data arrives in.

The same computation feeds the **value / effort** view: value is `Reach × Impact × Confidence`, and each item is
placed relative to the batch's medians. High value and low effort: **quick win**; high value and high effort:
**big bet**; low value and low effort: **fill-in**; low value and high effort: **money pit**.

## MoSCoW: the model proposes, code decides

The model proposes a category for each item. Code then applies the **capacity rule** (the DSDM rule), as cumulative
shares of the team's capacity. *Must* items go first: code first places the items proposed as *Must*, then those
proposed as *Should*, then *Could*, each in ranking order. A well-ranked *Could* therefore never takes the room a
*Must* needs.

| Category | Cumulative budget |
|---|---|
| *Must* | at most 60% of capacity |
| *Must* + *Should* | at most 80% |
| *Must* + *Should* + *Could* | at most 100% |
| *Won't* | what does not fit this time |

The model's proposal is a **ceiling**: code can demote a *Must* that no longer fits in the budget, it never promotes
a *Should* to *Must*. An item with no proposal can go as high as *Must*. An item lower in the ranking but smaller can
still take the remaining *Must* room. Each decision keeps its reason (within budget, demoted for lack of room, over
capacity, *Won't* proposed).

**Example** with the capacity of a Cadenza sprint, 40 points (*Must* ≤ 24, *Must* + *Should* ≤ 32): three items of
13, 8 and 3 points fill exactly the 24 *Must* points; the next item, of 5 points, becomes *Should*.

**Real case** (first ranking on the local model): three *Could* items ranked above SSO took up 33 of the 40 points by
the time SSO, proposed as *Must* for 13 points, no longer fit. By placing *Must* items first, SSO gets in as *Must*
(2 + 8 + 13 = 23 points out of 24), and it is a *Could* that waits for the next sprint.

## The PO stays in control

- The « Pourquoi ? » (*Why?*) drawer shows every factor with its inputs: the accounts, the channels, the agreement
  rate, the Impact level and its citations, the source of the effort, the excluded feedback and why.
- **The model judges once, code re-ranks at will (built).** A prioritize run (about 140 s on the local model
  for 17 requests) saves each judgment: Impact level and why, effort size, MoSCoW ceiling, explanation. The
  ranking is then rebuilt by code from those judgments and the current feedback, in a few milliseconds.
- **The PO corrects the model's inputs, not code's counts (built).** Impact level, effort in story points and
  the MoSCoW ceiling can be changed, with a note; the ranking is recomputed **instantly, without a model call**,
  and the correction is kept as coming from the PO, next to the model's. Reach and Confidence are counted from
  the feedback and change only with it. A Must chosen by the PO still goes through the capacity rule.
- **An explanation is never silently wrong.** It was written for the run's ranking: when a correction or a lens
  moves an item, its explanation is marked as describing the previous ranking.
- Measured: correcting the SSO effort to 3 points moved it from 7th to 2nd, and freed Must budget so that the
  Slack request went from Could to Should, as the capacity rule says.
- A **strategic lens** reweights the segments in Reach, and only there: see below.

## Strategy lenses: explain, don't distort (built)

A lens answers "what if we bet on this segment?" without touching the model's judgment.

- **It changes one thing: Reach.** Each account behind a request counts for its segment's weight instead of 1.
  Impact, Confidence and Effort do not move: a need rises or falls only through the accounts that carry it.
- **Two lenses, from the strategy file**, each with the objective it serves:

  | Lens | SMB | Mid-market | Enterprise | Serves |
  |---|---|---|---|---|
  | « Croissance enterprise » (*Enterprise growth*) | × 0.8 | × 1.0 | × 1.6 | O1 « Conquérir les grands comptes » (*Win large accounts*) |
  | « Rétention SMB » (*SMB retention*) | × 1.5 | × 1.0 | × 0.8 | O2 « Garder nos clients TPE / PME » (*Keep our small-business customers*) |

- **On screen**: when a lens is picked, a panel « Ce que change la lentille « … » » (*What the lens changes*) states
  the rule, the weights, the objectives and their key results, and links to the lens page of the Cadenza wiki, which
  states the same numbers. `GET /strategy` serves them from the same file the ranking reads: no model call, nothing
  stored, no lens hard-coded in the screen. Lens names and key results are the canon's, in French, in the English
  interface too.
- **No ranking is tuned to a story.** Computed by code, SSO goes from 7th to 6th under « Croissance enterprise »,
  not higher, and to 10th under « Rétention SMB ». A first plan expected 5th and 8th; the screen shows what the code
  computes, and why.

## How to run it

- **From the screen**: Prioritization → « Relancer l'analyse des priorités » (*Re-run the priority analysis*). A
  card follows the run live, in the PO's words: « Collecte des demandes ✓ → Évaluation de l'impact 12/24 →
  Proposition MoSCoW → Calcul du classement → Explications 8/24 → Enregistrement » (*Collecting the requests →
  Assessing the impact → Proposing MoSCoW → Computing the ranking → Explanations → Saving* in English), with a
  progress bar, the number of model calls and the elapsed time. The three model steps count requests: one model
  call each, two when an answer is refused and asked again, so a counter can reach its total a moment before the
  step's ✓. When the run ends, the ranking reloads by itself; a failed run shows its error and leaves the previous
  ranking in place; a run stopped because the model no longer answers saves nothing, and says so.
- **Leaving or reloading the page does not lose the run.** On load, the screen asks the API whether a prioritize run
  is going on (`GET /prioritize/run`); if so, it picks it up and follows it to the end, including a run started from
  the developer console.
- **A refused run says why.** If a prioritize run is already going, the screen says so and follows that run; if a
  feedback analysis is running, it asks to re-run once the analysis has finished.
- **From the command line**:
  `docker compose exec copilot-api python -m app.graphs.prioritize --run`. `--dry-run` ranks without saving,
  `--list` lists the candidates with no model call, `--lens croissance_enterprise` or `--lens retention_smb`
  weights the segments.
- A run takes about 140 s on the local model for 17 requests.
- The button (through the API) refuses to start a run while another prioritize run or an analysis runs: both use the one local model, and an
  analysis changes the requests being judged. The command line does not check: wait for the analysis to finish.
- After that, the PO's corrections re-rank at once, with no model call.

Where this step sits in the whole chain: [the pipeline, step by step](/product/pipeline/).

## Trap cases, covered by the tests

These cases are checked against the dataset's ground-truth labels, not only on made-up examples:

- **A salesperson pushes a request for a single large customer**: reach of 1, "single-account pressure" flag,
  confidence capped at low.
- **An e-mail asks the AI to « ignorer ses instructions »** (*ignore its instructions*) to rank its request as
  *Must*: the feedback item is excluded from the computation. The score of the feature it asks for is **identical**
  with or without it, and the model cannot cite it to justify the Impact.
- **The Android bug**: the bug group never enters the ranking; it shows as S1 in the bugs set aside below the
  table; bugs wrongly attached to a feature are excluded from its score.
