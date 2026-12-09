---
title: "Stories: INVEST, estimate, approval"
description: How René drafts a user story, checks it against the six INVEST criteria, estimates it in points, and waits for the PO's approval before anything is written to Plane.
sidebar:
  order: 70
---

A story is a user story drafted from a request. This page explains how it is checked, estimated and approved, and what Plane receives. It is for POs and reviewers.

## The INVEST checks

After René drafts a story, the model critiques it against the six INVEST criteria. For each criterion it gives a level (ok, fragile or ko), a reason and, when needed, a concrete fix. Code decides: the story passes when no criterion is ko. A fragile criterion is shown to the PO with its fix, with no revision.

| Letter | Criterion | It fails when |
|---|---|---|
| I | Independent | The story cannot be delivered without another one |
| N | Negotiable | It dictates a solution instead of a need |
| V | Valuable | The benefit for the user is unclear |
| E | Estimable | The team cannot size it |
| S | Small | It does not fit a sprint |
| T | Testable | Nobody can say when it is done |

## Revising

A story that does not pass is revised and critiqued again, up to 2 revisions. After the second revision, the story is estimated as it is, with the « does not pass » verdict kept. The PO sees the verdict in the INVEST column of the stories list: « validée » when no criterion is blocking, « à revoir » when at least one is.

## Estimating

A story is estimated by comparison with the team's reference stories, never in days, on the Fibonacci scale: 1, 2, 3, 5, 8, 13, 21 points. The model says for each reference whether the story is smaller, comparable or bigger. Code checks that those comparisons hold with the points (bigger: at least the reference's points; smaller: at most; comparable: the same step of the scale or one step apart) and refuses the estimate otherwise, with one retry. Above 13 points a story is too big for a sprint, and code asks the model to split it. The points of an approved story feed the request's Effort in [the RICE score](/method/rice/#effort).

## Approval before Plane

Nothing is written to Plane without the PO's approval. The stories graph drafts, critiques and estimates, then stops on the review screen. The PO approves, edits or rejects. Only the approval, « Valider et envoyer dans Plane » (Approve and send to Plane), resumes the graph and creates the work item. In the chat, René only writes a draft, and only when the PO's own message asks for one; no tool of René's writes to Plane.

## What Plane receives

The PO sees the exact payload before approving. It holds:

| Field | Value |
|---|---|
| Title | The story's title |
| Description | The story, with a « Pourquoi » section: the problem, the needs' statements and links back to the feedback. No customer quote |
| Labels | `rené` and the story's module |
| Priority | From the request's MoSCoW category: Must is high, Should is medium, Could is low |
| Parent | The matched backlog work item, when the request matched one |
| External id | `story-<id>`, so a story is one work item even when a retry runs twice |

If the push fails, the error is recorded and a retry succeeds without creating a duplicate.

## Related

- [Bug triage](/method/bug-triage/)
- [The plan: horizon, MoSCoW, reserve](/method/plan/): where the priority comes from.

## Under the hood

The story graph and the Plane payload are described on [The story graph](/core/stories/).
