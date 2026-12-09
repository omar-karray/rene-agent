---
title: René's method
description: Who judges and who computes in René, and the chain that turns customer feedback into a story approved for Plane.
sidebar:
  order: 10
---

René's method is the set of rules that turn customer feedback into a ranked plan and into user stories. This page is for POs and reviewers: it says what the model decides, what code decides, and where each rule is explained.

## Who judges, who computes

The model reads and writes; code computes. The split is the same at every step.

| The model (René) | Code |
|---|---|
| Reads each feedback and writes the needs it contains | Counts, sorts and groups needs into requests and themes |
| Judges a need against the documentation (exists, shipped, known limit, defect, new) | Retrieves the documentation sections, checks the verdict, decides alone when nothing is close |
| Names a theme and writes a request | Computes Reach, Confidence, RICE, the order, the capacity and the dates |
| Picks an Impact level from a rubric and a T-shirt size for the effort | Turns the level and the size into numbers |
| Proposes a MoSCoW category for each request | Applies the capacity rule: it may lower a proposal, never raise it |
| Drafts a user story and critiques it against INVEST | Decides whether the story passes, counts revisions, checks the estimate |

Because code computes the score, the same inputs always give the same rank. Because the model never counts, no figure on a screen comes from a model's arithmetic.

## The chain from feedback to story

A feedback is a message from a customer: an e-mail, an intake item, a comment or an in-app message. René reads it into needs, a request groups the needs that ask for the same thing, and themes group related requests. Code scores each feature request and fills the plan. The PO approves a story before anything is written to Plane.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: From feedback to a story in Plane
  accDescr: Feedback is read into needs, grouped into requests and themes, scored with RICE, placed in the plan, drafted as a story, approved by the PO, then written to Plane.
  fb[Feedback]
  needs[Needs]
  req[Requests]
  themes[Themes]
  rice[RICE score]
  plan[Plan]
  story[Story draft]
  po[The PO approves]
  plane[Work item in Plane]
  fb --> needs --> req --> themes
  req --> rice --> plan --> story --> po --> plane
  class fb src
  class needs,req,themes,rice,plan,story step
  class po po
  class plane ext
```

<figcaption>Nothing reaches Plane before the PO approves the story.</figcaption>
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
| [Bug triage](/method/bug-triage/) | How a bug gets a severity |
| [Stories: INVEST, estimate, approval](/method/stories/) | How a story is checked, estimated and approved |
| [Method reference (generated)](/method/reference/) | Every rule with its exact numbers, read from the code |

## Under the hood

The code that applies these rules is described on [The prioritize graph and the plan](/core/prioritization/).
