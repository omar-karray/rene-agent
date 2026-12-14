---
title: René's method
description: Who judges and who computes in René, and the chain that turns customer feedback into a story approved for Plane.
sidebar:
  order: 10
---

René's method is the set of rules that turn customer feedback into a ranked plan and into user stories. This page is for POs and reviewers: it says what the model decides, what code decides, and where each rule is explained.

## Who judges, who computes

The model reads and writes; code computes. The split is the same at every step. The PO's own changes follow the same rule: the PO decides, and code recomputes every number with no model call.

| The model (René) | Code |
|---|---|
| Reads each feedback and writes the needs it contains | Counts, sorts and groups needs into requests and themes |
| Judges a need against the documentation (exists, shipped, known limit, defect, new) | Retrieves the documentation sections, checks the verdict, decides alone when nothing is close |
| Names a theme and writes a request | Computes Reach, Confidence, RICE, the order, the capacity and the dates |
| Picks an Impact level from a rubric and a T-shirt size for the effort | Turns the level and the size into numbers |
| Proposes a MoSCoW category for each request | Applies the capacity rule: it may lower a proposal, never raise it |
| Drafts a user story and critiques it against INVEST | Decides whether the story passes, counts revisions, checks the estimate |
| Drafts a bug sheet (title, impact, steps to reproduce, expected, observed) | Writes the severity, the accounts, the evidence and the priority in Plane |
| Says, for each need, why it goes to a request (one sentence) | Chooses every route: which request a need joins, or a new one |

Because code computes the score, the same inputs always give the same rank. Because the model never counts, no figure on a screen comes from a model's arithmetic.

## The chain from feedback to story

A feedback is a message from a customer: an e-mail, an intake item, a comment or an in-app message. René reads it into needs. The PO settles the needs in a first step, then René proposes where each need goes in a second step, and the PO validates. A request groups the needs that ask for the same thing, and themes group related requests. Code scores each feature request and fills the plan. A feature becomes a story; a bug becomes a bug sheet. The PO approves the story or the sheet before anything is written to Plane.

The PO takes part in the first two steps: they can reword, split, merge, add or delete a need, judge it another way, set it aside (« Plus tard », later, or « Sans suite », no follow-up) and choose a different route than René's. See [Guided analysis](/app/guided-analysis/) and [Changing the analysis](/app/changing-the-analysis/).

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: From feedback to Plane, for a feature and for a bug
  accDescr: Feedback is read into needs; the PO settles the needs, René routes each need to a request and says why, and the PO validates. Requests are grouped into themes and scored; a feature request becomes a story and a bug becomes a bug sheet. The PO approves either one, then it is written to Plane.
  fb[Feedback]
  needs[René reads the needs]
  step1[The PO settles the needs]
  step2[René routes and says why<br/>the PO validates]
  plan[Requests, themes<br/>RICE, plan]
  story[Story draft]
  bug[Bug sheet draft<br/>code writes severity]
  approve[The PO approves]
  plane[Work item in Plane]
  fb --> needs --> step1 --> step2 --> plan
  plan -- feature --> story --> approve
  plan -- bug --> bug --> approve
  approve --> plane
  class fb src
  class needs,plan,story,bug step
  class step1,step2,approve po
  class plane ext
```

<figcaption>Nothing reaches Plane before the PO approves the story or the bug sheet.</figcaption>
</figure>

## Evidence everywhere

Every theme, request, score and story keeps the ids of the feedback that justifies it. Every factor of a score keeps its inputs: the accounts, the channels, the citations and the feedback set aside. The « Pourquoi ce rang ? » (Why this rank?) panel takes any number apart. A feedback flagged as instructions to an AI is excluded from every factor and is never shown to a model again.

## The pages of the method

| Page | What it answers |
|---|---|
| [From feedback to themes](/method/understanding-feedback/) | How needs, grounding, requests, themes, trends and flags work |
| [The RICE score](/method/rice/) | How Reach, Impact, Confidence and Effort combine |
| [The plan: horizon, MoSCoW, reserve](/method/plan/) | How the plan fills the horizon, the next-sprint line and pins |
| [Strategy lenses](/method/strategy-lenses/) | How a lens re-weights Reach |
| [Bug triage](/method/bug-triage/) | How a bug gets a severity, how the PO overrides it, and how a bug sheet reaches Plane |
| [Stories: INVEST, estimate, approval](/method/stories/) | How a story is checked, estimated, edited and approved |
| [Method reference (generated)](/method/reference/) | Every rule with its exact numbers, read from the code |

## Under the hood

The code that applies these rules is described on [The prioritize graph and the plan](/core/prioritization/).
