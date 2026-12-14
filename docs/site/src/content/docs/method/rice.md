---
title: The RICE score
description: How code computes Reach, Impact, Confidence and Effort for a feature request, and how they combine into the RICE score and the value / effort view.
sidebar:
  order: 30
---

RICE is the score René gives to each feature request. This page explains each factor, where its number comes from, and how to read a worked example. It is for POs who want to challenge a rank and for reviewers.

## The RICE score

For each feature request, code computes:

- Value = Reach × Impact × Confidence
- RICE = Value / Effort

Reach counts accounts, Impact is a level turned into a number, Confidence is a number from 0.5 to 1, and Effort is in story points, the unit of the team's capacity. The model gives only the Impact level and, when needed, an effort size; code computes everything else.

Only feature requests are scored. A bug never enters RICE: it is something already sold that does not work, and it goes to [bug triage](/method/bug-triage/). Feedback of the kinds question, praise and churn risk are not requests. A feedback flagged as instructions to an AI is excluded from every factor. Each feedback set aside stays listed with its reason in the « Pourquoi ce rang ? » (Why this rank?) panel.

Requests are ranked by RICE, highest first. On a tie, the smaller effort comes first, then the lower id. The plan then orders features by MoSCoW category and uses the RICE rank inside each category (see [The plan](/method/plan/)).

## Reach

Reach is the number of distinct customer accounts behind the scored feedback, never the number of messages: an account that writes five times counts once. A message from a Cadenza sales rep counts for the account it names.

With a [strategy lens](/method/strategy-lenses/), Reach becomes the sum, over those accounts, of the weight of each account's segment (one weight per account). The theme's own account count is shown beside Reach; it never enters the ranking.

## Impact

The model picks an Impact level on a five-step rubric from the strategy and cites the feedback that justifies it. Code turns the level into a number.

| Level | Value | Rubric (short) |
|---|---|---|
| Minimal | 0.25 | Marginal or cosmetic effect |
| Faible (low) | 0.5 | Comfort; a simple workaround exists |
| Moyen (medium) | 1 | Clearly improves an existing use, without touching an OKR |
| Fort (high) | 2 | Removes a strong recurring pain, or serves an OKR without unblocking it alone |
| Massif (massive) | 3 | Directly unblocks an OKR of the semester, or removes a blocker |

A citation outside the scored feedback is ignored and listed. The PO can correct the level; the ranking is recomputed with no model call.

## Confidence

Confidence measures how solid the evidence is. Four criteria are each true or false:

| Criterion | True when |
|---|---|
| Volume | At least 3 distinct accounts (an account writing six times is one voice) |
| Diversity | At least 2 distinct channels |
| Agreement | At least 70 % of the messages are on the same side; a neutral message (sentiment between -0.2 and +0.2) sides with both; a message counts once even when it carries two needs of the request |
| Grounding | At least one scored need is confirmed by the documentation: a known limit or a defect whose verdict cites a wiki section; never a new need, nor a defect decided by code with no section |

Three criteria or more give high confidence (1), two give medium (0.8), fewer give low (0.5) and the « Signal faible » (weak signal) flag. Single-account pressure caps confidence at low: the whole request comes from one account, or only from Cadenza staff. Reach stays the true number of accounts.

## Effort

Effort is always in story points. It comes from the first of three sources that answers:

1. The PO's correction.
2. The sum of the points of the request's approved or pushed stories. When the PO chose their own points for a story (« Vos points pour cette story »), those are the points that count.
3. René's T-shirt size, mapped to points.

| Size | Points |
|---|---|
| XS | 1 |
| S | 2 |
| M | 5 |
| L | 8 |
| XL | 13 |

A zero effort is refused. When the PO corrects the effort, the ranking is recomputed with no model call.

## Value / effort

The value / effort quadrant is computed by the API for every ranked request. It has no screen of its own: the four names below belong to the method, not to a label in the application. It places each request against the medians of value and effort of the ranked set; a value or effort at least equal to the median counts as high.

| Value | Effort | Quadrant |
|---|---|---|
| High | Low | Gain rapide (quick win) |
| High | High | Gros pari (big bet) |
| Low | Low | Bouche-trou (fill-in) |
| Low | High | Gouffre (time sink) |

## A worked example

In the demo data, the request « Mettre en œuvre l'authentification unique via SAML » is scored like this:

| Factor | Value | Why |
|---|---|---|
| Reach | 6 | Six distinct accounts |
| Impact | 3 | Level « Massif » |
| Confidence | 1 | High: volume, diversity, agreement and grounding are all met (two channels, e-mail and intake) |
| Effort | 8 points | Taken from an approved story, not from René's size |
| Value | 18 | 6 × 3 × 1 |
| RICE | 2.25 | 18 / 8 |

Its RICE rank is 11 and its plan position is 2: the plan orders by MoSCoW category first, and the request is a Must.

## Related

- [The plan: horizon, MoSCoW, reserve](/method/plan/): what happens after the score.
- [Strategy lenses](/method/strategy-lenses/): how Reach is re-weighted.

## Under the hood

The scoring code is described on [The prioritize graph and the plan](/core/prioritization/).
