---
title: From feedback to themes
description: How René reads customer feedback into needs, checks them against the documentation, groups them into requests and themes, and flags weak or suspicious signals.
sidebar:
  order: 20
---

This page explains how René turns feedback (one message from a customer) into needs, requests and themes. It is for POs who want to know why a request exists, and for reviewers who check what the model decides.

## From feedback to themes

The analysis runs in four steps. Each run reads only the feedback it has not read yet. The model writes (needs, requests, theme names) and judges (what the documentation says); code groups, counts and decides.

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

### Grounding a need

Grounding checks a need against Cadenza's documentation (its wiki, in French). Code looks for the 4 sections closest to the need. If the best similarity is under 0.45, or there is no section, code decides alone: « defect » when the reading saw a bug, otherwise « new ». Otherwise the model gives one verdict per need and cites the sections it rests on.

| Resolution | Meaning | Becomes a request |
|---|---|---|
| exists | The documentation describes it as available | No |
| shipped | A release note says it is delivered | No |
| known limit | The documentation describes it as a limit or an absence | Yes, as a feature |
| defect | The documentation describes it as available, and the customer says it fails | Yes, as a bug |
| new | The documentation says nothing about it | Yes |

Code checks the answer: each need is judged once, each citation is among the sections shown, a verdict other than « new » rests on at least one section, and « shipped » rests on a release note. A wrong answer goes back to the model once. A feedback whose needs are all answered by the documentation becomes a question, not a request. A confirmed need (a known limit or a defect whose verdict cites a section) is also one of the four criteria of [Confidence](/method/rice/#confidence); a defect decided by code, with no section, is not.

### Requests

A request is a feature or a bug that one or more needs ask for. Needs are grouped by kind, never a bug with a feature, by hierarchical clustering on vectors computed on our own machine: groups merge while their average cosine distance stays at most 0.395. A group may hold a single need, so a lone voice is never lost. A new need joins an existing request of its kind when its similarity is at least 0.605. A loosely knit group (cohesion under 0.85) is shown to the model as buckets of near-identical needs, and the model says which make one request, 4 requests at most per group.

Each request is then matched with the backlog (the work items already in Plane). Code shows at most 5 tickets whose title is closest to the request (similarity at least 0.6), plus up to 2 tickets its comments are posted under. The model gives each a relation (same need, covers it, partly, neighbour, different) and a reason. Code decides: the only « same need », else the only « covers it »; a tie or nothing gives a new request, left to the PO.

### Themes

A theme groups related requests, bugs and features together. Code merges requests while their average cosine distance stays at most 0.22. A group becomes a theme when it holds at least 2 requests or at least 4 distinct feedback items; otherwise its requests stay in no theme (« Hors thème ») and are grouped again by the next analysis. A new request joins an existing theme when its similarity is at least 0.78, and joining never renames the theme. The model reads the group's best-backed requests and writes a name, a summary and 1 to 4 user problems, with no figure.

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
