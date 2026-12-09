---
title: Strategy lenses
description: What a strategy lens is, the two lenses René offers, what each one weights and how it re-orders the plan without changing any data.
sidebar:
  order: 50
---

A strategy lens lets the PO read the plan through one strategic priority. This page explains what a lens changes, what it never changes and what each of the two lenses weights. It is for POs and for René, who answers questions about lenses from this page.

## What a lens is

A lens re-weights the customer segments in Reach, and only there. Without a lens, each account that expresses a need counts for 1. Under a lens, Reach becomes the sum, over the distinct accounts, of the weight of each account's segment. The segments are smb (small businesses), mid (mid-sized) and enterprise.

## Choosing a lens

The PO picks a lens with the « Lentille stratégique » (Strategic lens) control on the prioritization screen. « Aucune (un compte = 1) » (None, one account = 1) is the plain reading. Choosing a lens recomputes the plan at once, with no model call. A panel titled « Ce que change la lentille » (What the lens changes) shows the weights and the objectives the lens serves. The lens is a way of reading: it is never saved as a decision, and movement since the last run is not shown under a lens.

### Croissance enterprise

Serves the objective « Conquérir les grands comptes » (win large accounts). Weights: smb 0.8, mid 1, enterprise 1.6. Use it to see which requests matter most to the Enterprise deals and renewals.

### Rétention SMB

Serves the objective « Garder nos clients TPE / PME » (keep small and mid-sized customers). Weights: smb 1.5, mid 1, enterprise 0.8. Use it to see which requests matter most for churn among small customers.

## A lens never changes the data

A lens changes nothing but the weights inside Reach. Impact, Confidence and Effort stay the same, and no feedback, request or score is rewritten. A request moves up or down only through the accounts that carry it: a request backed by many enterprise accounts rises under « Croissance enterprise », and the same request is worth less under « Rétention SMB ». Switching the lens off gives the plain plan back.

## A worked example

Take seven feedback items from four accounts: two smb, one mid and one enterprise. Reach is 4 without a lens. Under « Croissance enterprise » it is 0.8 + 0.8 + 1 + 1.6 = 4.2. Under « Rétention SMB » it is 1.5 + 1.5 + 1 + 0.8 = 4.8.

## Related

- [The RICE score](/method/rice/): where Reach sits in the score.
- [The plan: horizon, MoSCoW, reserve](/method/plan/): how the plan is ordered.

## Under the hood

The weights live in the strategy file; see [The prioritize graph and the plan](/core/prioritization/).
