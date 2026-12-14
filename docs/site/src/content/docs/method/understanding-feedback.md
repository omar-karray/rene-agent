---
title: From feedback to themes
description: How René reads customer feedback into needs, checks them against the documentation, groups them into requests and themes, and flags weak or suspicious signals.
sidebar:
  order: 20
---

This page explains how René turns feedback (one message from a customer) into needs, requests and themes. It is for POs who want to know why a request exists, and for reviewers who check what the model decides.

## From feedback to themes

The analysis runs in four steps. Each run reads only the feedback it has not read yet. The model writes (needs, requests, theme names) and judges (what the documentation says); code groups, counts and decides.

When the PO analyses feedback one by one with René, the same work is split in two steps: first the needs (what the feedback asks for), then where each need goes (which request it joins). See [Two steps with the PO](#two-steps-with-the-po) below.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Analysis in four steps
  accDescr: New feedback is read into needs, the needs are grounded in the documentation, grouped into requests matched with the backlog, then requests are grouped into themes.
  fb[New feedback]
  read[Read the feedback]
  ground[Ground the needs]
  plan[Group into requests]
  themes[Group into themes]
  fb --> read --> ground --> plan --> themes
  class fb src
  class read,ground,plan,themes step
```

<figcaption>Each step keeps the ids of the feedback behind its result.</figcaption>
</figure>

### Reading needs

A need is one thing the product should do or stop doing, written by René with the customer's quotes. One feedback may hold several needs: up to 6. The feedback is read in chunks of 25. A feedback that tries to give instructions to an AI is flagged at this step (see Flags below), and its text never reaches a model again.

Needs are objects that René and the PO both change: the PO can reword a need, split it in two, merge it with another need of the same feedback, add a need René missed, delete one, or ask René to judge it another way (« Juger autrement »). Each change is kept in the history, and René notices it in the next turn. A need carries a key of the form `BES-<n>` in the API; it is not a clickable chip on screen.

### Grounding a need

Grounding checks a need against Cadenza's documentation (its wiki, in French). Code looks for the 4 sections closest to the need. If the best similarity is under 0.45, or there is no section, code decides alone: « defect » when the reading saw a bug, otherwise « new ». Otherwise the model gives one verdict per need and cites the sections it rests on.

| Resolution | Meaning | Becomes a request |
|---|---|---|
| exists | The documentation describes it as available | No |
| shipped | A release note says it is delivered | No |
| known limit | The documentation describes it as a limit or an absence | Yes, as a feature |
| defect | The documentation describes it as available, and the customer says it fails | Yes, as a bug |
| new | The documentation says nothing about it | Yes |

A feedback that the PO sets aside is kept apart from the analysis, and can be put back. Code checks the answer: each need is judged once, each citation is among the sections shown, a verdict other than « new » rests on at least one section, and « shipped » rests on a release note. A wrong answer goes back to the model once. When the model is wrong twice, code decides alone, on the same rule as above (« defect » when the reading saw a bug, otherwise « new »), marks the verdict as decided by code and gives the reason: « Le modèle n'a pas pu justifier son verdict deux fois de suite : le code a tranché seul, sans citer la documentation. » (The model could not justify its verdict twice in a row: code decided alone, without citing the documentation.) A feedback whose needs are all answered by the documentation becomes a question, not a request. A confirmed need (a known limit or a defect whose verdict cites a section) is also one of the four criteria of [Confidence](/method/rice/#confidence); a defect decided by code, with no section, is not.

### Requests

A request is a feature or a bug that one or more needs ask for. Needs are grouped by kind, never a bug with a feature, by hierarchical clustering on vectors computed on our own machine: groups merge while their average cosine distance stays at most 0.395. A group may hold a single need, so a lone voice is never lost. A new need joins an existing request of its kind when its similarity is at least 0.605. A loosely knit group (cohesion under 0.85) is shown to the model as buckets of near-identical needs, and the model says which make one request, 4 requests at most per group.

Each request is then matched with the backlog (the work items already in Plane). Code shows at most 5 tickets whose title is closest to the request (similarity at least 0.6), plus up to 2 tickets its comments are posted under. The model gives each a relation (same need, covers it, partly, neighbour, different) and a reason. Code decides: the only « same need », else the only « covers it »; a tie or nothing gives a new request, left to the PO.

### Themes

A theme groups related requests, bugs and features together. Code merges requests while their average cosine distance stays at most 0.22. A group becomes a theme when it holds at least 2 requests or at least 4 distinct feedback items; otherwise its requests stay in no theme (« Hors thème ») and are grouped again by the next analysis. A new request joins an existing theme when its similarity is at least 0.78, and joining never renames the theme. The model reads the group's best-backed requests and writes a name, a summary and 1 to 4 user problems, with no figure.

### Two steps with the PO

In a guided analysis, René stops twice for each feedback.

1. **Step 1, the needs.** René shows the needs he read, each with its quote and its kind (bug or feature). The PO edits them, adds one, removes one or asks for another judgment, then validates the needs.
2. **Step 2, where they go.** For each need, code chooses the route: it joins an existing request, leaves one for another, becomes a new request, waits (« Plus tard »), ends without follow-up (« Sans suite »), or takes no request because the documentation already answers it (« Déjà possible », « Déjà livré »: nothing is written for it unless the PO routes it). Every need still in play is on the card. René only writes one sentence to say why (« Pourquoi »). When the model fails to give a reason, code writes its own, for example « Aucune demande proche, et aucune rédigée pour lui. » (No request is close, and none was written for it.) The PO can keep René's route, pick another request, create a new request (type, theme, title) or leave the need for now.

« Plus tard » (later) keeps the need: the feedback then shows as partial (« n besoins à traiter ») and the need comes back for the next decision. « Sans suite » (no follow-up) is a decision: the need is not proposed again.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: The two steps of a guided analysis
  accDescr: René reads the needs of a feedback and the PO settles them in step 1. In step 2 code chooses the route of each need, René says why in one sentence, and the PO validates or chooses another route.
  read[René reads the needs]
  needs[Step 1<br/>the PO settles the needs]
  routes[Step 2<br/>code chooses the routes]
  why[René says why]
  decide[The PO validates<br/>or chooses another route]
  done[Requests and themes]
  read --> needs --> routes --> why --> decide --> done
  class read,why step
  class routes,done src
  class needs,decide po
```

<figcaption>Code chooses every route; René only explains it.</figcaption>
</figure>

The walk-through of the screens is on [Guided analysis](/app/guided-analysis/).

## Trends

A theme is rising (« En hausse ») when it has at least 8 feedback items in the last 14 days and more than 50 % growth over the 14 days before. Code counts on the demo clock when it reads the themes; the result is never stored. An item dated after the demo clock counts as recent.

## Flags

| Flag | When | Effect |
|---|---|---|
| Suspicious instruction | A feedback tries to give instructions to an AI | Excluded from every score factor and from bug triage, listed with its reason, never shown to a model again; the PO reads it in full in the side panel |
| Single-account pressure | The whole request comes from one account, or only from Cadenza staff | Confidence is capped at low; Reach keeps the true number of accounts |
| Weak signal | Confidence is low | The request cannot be proposed above Could |

## Related

- [The RICE score](/method/rice/): how a request is scored.
- [Method reference (generated)](/method/reference/): the same constants, read from the code.

## Under the hood

The graphs that run these steps are described on [The analysis graph](/core/analysis/).
