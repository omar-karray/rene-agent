---
title: "The plan: horizon, MoSCoW, reserve"
description: How the plan fills a horizon of sprints with features by MoSCoW category, keeps a reserve for bugs, draws the next-sprint line and applies the PO's pins.
sidebar:
  order: 40
---

The plan is the ordered list of features René proposes for the horizon, next to the list of bugs. This page explains how capacity is split, how a feature gets its MoSCoW category, where the next-sprint line falls and what a pin does. It is for POs and reviewers.

## The horizon

The horizon is the span of sprints the plan covers: 3 sprints of 40 points, so 120 points. The number of sprints and the points per sprint come from the strategy. The PO may try another span, from 1 to 12 sprints, on the screen or by asking René; a trial is never saved and the real plan does not change.

## The bug reserve

A share of the horizon, 20 %, is kept for bugs: 24 points of 120. The feature capacity that MoSCoW fills is the rest: 96 points. Bugs never go through RICE. They form their own list ordered by severity, the PO's when they set one (see [Bug triage](/method/bug-triage/)). A bug fixed in Plane, or marked « ne sera pas corrigé » (will not be fixed), leaves the list. The reserve sizes the features; it does not shorten the bug list, and an S1 bug is handled at once whatever the reserve holds.

<figure class="diagram">

```mermaid
flowchart TB
  accTitle: How the horizon is split
  accDescr: The horizon of 120 points is split into a bug reserve of 24 points and a feature capacity of 96 points, which MoSCoW fills with Must, Should and Could; what does not fit is Pas cet horizon.
  horizon[Horizon<br/>120 points]
  reserve[Bug reserve<br/>24 points]
  features[Feature capacity<br/>96 points]
  must[Must]
  should[Should]
  could[Could]
  wont[Pas cet horizon]
  horizon --> reserve
  horizon --> features
  features --> must --> should --> could --> wont
  class horizon src
  class reserve,features,must,should,could step
  class wont src
```

<figcaption>MoSCoW fills the 96 feature points in the order Must, Should, Could.</figcaption>
</figure>

## MoSCoW

MoSCoW sorts every feature request into Must, Should, Could or Won't (« Pas cet horizon », Not this horizon). The model proposes a category for each request; code applies the capacity rule, in cumulative shares of the feature capacity of 96 points:

| Category | Cumulative share | Points |
|---|---|---|
| Must | At most 60 % | 57.6 |
| Must + Should | At most 80 % | 76.8 |
| Must + Should + Could | At most 100 % | 96 |

What does not fit is Won't. Musts go first: code places the requests proposed Must, then Should, then Could, each in RICE order, and gives each the highest category, from its proposal down, that keeps every cumulative budget. The proposal is a ceiling: code may lower it, never raise it. With no proposal, a request may reach Must.

The plan then orders features by category (Must, Should, Could, Won't) and, inside a category, by RICE rank. The RICE rank stays visible in its own column. Every decision keeps its reason.

The screen offers the plan as a table (« Tableau ») or as cards (« Cartes »: « Prochain sprint », « Ensuite », « Pas cet horizon »). Both show the same plan, computed by code; moving a card to another column only opens a what-if, and a card dropped in its own column springs back, because the rank is computed by code. See [Prioritization](/app/prioritization/).

## The ceiling on weak requests

A request that carries the flag single-account pressure or the flag weak signal cannot be proposed above Could. Code applies this to the model's proposal. The ceiling the PO sets herself is never lowered, so a PO who corrects a category does it with open eyes.

## The next-sprint line

The next-sprint line marks the part of the plan that fits one sprint. One sprint holds 40 × 0.8 = 32 points of features (the sprint capacity less the bug share). Code walks the plan in order and takes each feature while the total stays within 32 points. The line is a prefix: the first feature that does not fit ends it, even when a smaller one further down would still fit. The first Won't ends it too, so a Won't is never above the line.

## Pins

A pin is the PO's decision to force a feature in or out of the next sprint: « Mettre dans le prochain sprint » (Put in the next sprint) or « Pas ce sprint » (Not this sprint). A pin acts on the next-sprint line only. The plan around it stays René's: MoSCoW over the horizon is computed as if there were no pin, and a feature's category does not change.

Features pinned in go above the line first, in plan order, whatever their category and their points. Code then fills the room they leave with the unpinned features, in plan order, skipping the ones pinned out. When the pins alone exceed the sprint's 32 points, they all stay above the line and the plan says so: « 41 points épinglés pour 32 de capacité : toutes les demandes épinglées restent dans le prochain sprint. » (41 pinned points for 32 of capacity: all pinned requests stay in the next sprint; the numbers are the example's). Nothing is dropped silently. « Retirer l'épingle » (Remove the pin) takes a pin away.

## Movement since the last run

Next to each feature, the plan shows how its position moved since the previous run: ↑n for n places up, ↓n for n places down, « nouvelle » for a feature new in the plan, = for the same place. Movement compares the plain plan with the previous run's positions. It is not shown under a lens or a trial horizon, since a lens's reordering is not a move.

## Stale judgments

René writes a short explanation of each rank. The judgment is tied to a fingerprint of what the model read: the request's title, its description and its open needs. When the request changes, the explanation is marked as written for an earlier ranking (« évaluation antérieure aux derniers retours ») and the next prioritization judges the request again. An explanation is also marked stale when a fact it relied on moved: Reach, Confidence, RICE, the rank, the position, the category, the lens or the feature capacity.

## Related

- [The RICE score](/method/rice/): how the rank inside a category is computed.
- [Strategy lenses](/method/strategy-lenses/): how a lens re-orders the plan.

## Under the hood

The plan code is described on [The prioritize graph and the plan](/core/prioritization/).
