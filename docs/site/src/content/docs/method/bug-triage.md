---
title: Bug triage
description: How code gives a bug request a severity from S1 to S3, why bugs are never scored with RICE, and what S1 means.
sidebar:
  order: 60
---

A bug is something already sold that does not work. René does not rank it by RICE, which weighs the value of something new. Code gives each bug request a severity instead. This page is for POs and for René.

## How a bug is triaged

Code reads the bug reports of a request and asks two questions, each counted in accounts, never in messages (one loud account is one account):

- Blocking: at least 2 accounts sent a report at urgency 3, the top of the extraction's urgency scale (something is broken or someone is waiting on it).
- Wide: at least 5 accounts report it, or one of them is an enterprise account.

| Severity | Rule | Label shown |
|---|---|---|
| S1 | Blocking and wide | Bloquant et large |
| S2 | Blocking or wide | Bloquant ou large |
| S3 | Neither | Ni bloquant ni large |

The thresholds (2 and 5) are the PO's policy in the strategy. No model is involved. A report flagged as instructions to an AI is set aside and listed; an author of no account is a report, not an account. Recency (first and last report, trend) is shown beside the severity and never changes it. Severity is computed when read, never stored.

## The reserve

Bugs have their own list in the plan, with a reserve of 20 % of the horizon: 24 points of 120. The list is ordered by severity (S1, then S2, then S3), then by the most accounts, then by the oldest request. The reserve sizes the feature capacity; it does not shorten the bug list. See [The plan](/method/plan/).

A theme may produce two requests, a feature and a bug. Its bug reports form a bug request of their own once they come from at least 2 distinct accounts. A single account can be due to its environment; two accounts make a defect of the product. A request is never in both lists.

## S1 means now

An S1 bug is « à traiter maintenant » (to handle now), outside any budget, whatever the reserve holds. The dashboard counts S1 bugs under « Bugs à traiter » (Bugs to handle).

## A worked example

In the demo data, the bug request « Rétablir la fiabilité des réponses de l'assistant Spart AI » is reported by 18 accounts. It is blocking and wide, so it is S1 and sits at the top of the bug list. A request reported by one account at urgency 1 is S3.

## Related

- [The plan: horizon, MoSCoW, reserve](/method/plan/)
- [The RICE score](/method/rice/): why a bug never enters it.

## Under the hood

The triage code is described on [The prioritize graph and the plan](/core/prioritization/).
