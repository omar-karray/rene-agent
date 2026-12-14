---
title: Bug triage
description: How code gives a bug request a severity from S1 to S3, how the PO overrides it and sets a status, how a bug sheet reaches Plane, and what S1 means.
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

## The PO's severity and status

The PO can set their own severity. It is stored and shown beside the code's, never instead of it: a badge reads « Gravité du code : S2 · La vôtre : S1 » (Code's severity: S2 · Yours: S1), with the PO's mark. The severity that counts is the PO's when they set one, otherwise the code's. « Celle du calcul (Sx) » (The calculated one) removes the PO's severity. An S1 alarm (below) follows the severity that counts, so a bug the PO sets to S2 raises none.

The PO also decides a status:

| Status | Meaning |
|---|---|
| « à trier » (to triage) | The default: no decision yet |
| « à corriger » (to fix) | The bug takes its place in the bug reserve of the sprint |
| « ne sera pas corrigé » (will not be fixed) | A reason is required; the bug leaves the bug list, and the reason stays in the history |

« Changer le type » (Change the type) turns a bug into a feature. It is then ranked by RICE like any feature, since a bug never enters RICE but a feature always does. In the screens, the severity and the status are edited in the bug sheet (see [Bugs and bug sheets](/app/bugs/)); René can also propose them in the chat, and the PO applies or refuses the proposal.

## The reserve

Bugs have their own list in the plan, with a reserve of 20 % of the horizon: 24 points of 120. The list is ordered by the severity that counts (the PO's when set; S1, then S2, then S3), then by the most accounts, then by the oldest request. A bug fixed in Plane, or marked « ne sera pas corrigé », leaves the list. The reserve sizes the feature capacity; it does not shorten the bug list. See [The plan](/method/plan/).

A theme may produce two requests, a feature and a bug. Its bug reports form a bug request of their own once they come from at least 2 distinct accounts. A single account can be due to its environment; two accounts make a defect of the product. A request is never in both lists.

## S1 means now

An S1 bug is « à traiter maintenant » (to handle now), outside any budget, whatever the reserve holds. The dashboard counts S1 bugs under « Bugs à traiter » (Bugs to handle). After an analysis, when a bug becomes S1, René raises an alarm in the chat: « Attention : FB-<n> signale un bug bloquant ; REQ-<m> passe en S1. » The point-in-time summary (`/point`) lists the S1 bugs first.

## From a bug to a bug sheet in Plane

A bug is not written as a user story but as a bug sheet. René drafts the words (title, impact, steps to reproduce, expected result, observed result, module); code writes what is a fact: the severity, the reporting accounts and the evidence. The customers' words stay as they are. The PO reviews the sheet, edits it if needed and approves it with « Valider et envoyer dans Plane ». Nothing is written to Plane before that click.

In Plane the sheet becomes a work item in the backlog, never in the intake. It carries the labels « Bug », `rené` and the module, and no customer quote. Its priority comes from the severity that counts when the PO clicks: S1 is urgent, S2 high, S3 medium; the PO's severity wins over the code's.

The bug then lives in Plane. Code reads it back: once the work item is completed, the bug is fixed and leaves the bug list, and the accounts that reported it are listed for the PO to tell. If a new customer report arrives after the fix, the bug is reopened and comes back in the list.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: From a bug to Plane and back
  accDescr: Code computes the severity and the PO may override it. René drafts the bug sheet, the PO approves it, and it becomes a work item in Plane. Code reads Plane back: fixed bugs leave the list, a new report reopens the bug.
  sev[Severity by code<br/>the PO may override]
  draft[René drafts the sheet<br/>code writes the facts]
  approve[The PO approves]
  item[Work item in Plane]
  life[Fixed or reopened<br/>read back from Plane]
  sev --> draft --> approve --> item --> life
  class sev,draft,life step
  class approve po
  class item ext
```

<figcaption>The sheet reaches Plane only on the PO's click; Plane is then read back to follow the bug.</figcaption>
</figure>

## A worked example

In the demo data, the bug request « Rétablir la fiabilité des réponses de l'assistant Spart AI » is reported by 18 accounts. It is blocking and wide, so it is S1 and sits at the top of the bug list. A request reported by one account at urgency 1 is S3.

## Related

- [The plan: horizon, MoSCoW, reserve](/method/plan/)
- [The RICE score](/method/rice/): why a bug never enters it.
- [Bugs and bug sheets](/app/bugs/): how to use them on screen.

## Under the hood

The triage code is described on [The prioritize graph and the plan](/core/prioritization/), and the bug sheet graph on [Bugs](/core/bugs/).
