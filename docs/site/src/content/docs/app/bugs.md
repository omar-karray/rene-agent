---
title: "Bugs and bug sheets"
description: "Where the bugs are, how the PO decides their severity and status, how René drafts a bug sheet, what reaches Plane, and how a sent bug is followed until it is fixed or comes back."
sidebar:
  order: 125
---

A bug is something already sold that does not work. René does not rank bugs with RICE; code gives each bug a severity ([Bug triage](/method/bug-triage/)), the PO decides what to do with it, and, for a bug worth tracking, René drafts a **bug sheet** that goes to Plane once the PO approves it. This page follows a bug from the list to Plane and back. The labels are French, as in the product; each is glossed once in English.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: A bug from triage to Plane and back
  accDescr: Code gives the bug a severity and the PO may override it. The PO asks for the sheet, René drafts it, the PO reviews and approves it, and a work item is created in the Plane backlog. The bug is then read back from Plane as fixed or reopened.
  triage[Severity by code<br/>the PO may override]
  ask[Rédiger la fiche]
  draft[René drafts the sheet]
  review[The PO reviews<br/>and approves]
  item[Work item in Plane]
  life[Read back:<br/>fixed or reopened]
  triage --> ask --> draft --> review --> item --> life
  class triage src
  class ask,draft step
  class review po
  class item,life ext
```

<figcaption>Code sets the severity, René writes the sheet, only the PO's approval writes to Plane, and Plane's state is read back.</figcaption>
</figure>

## Where the bugs are

Bugs are a view of « Priorisation ». Choose « Bugs » in « Vue du plan » ([The plan](/app/prioritization/)). The table lists each bug, most severe first, with the columns « Gravité » (Severity), the key, the title (René's), « Comptes » (the accounts that report it), « Dernier » (the date of the last report), « Statut » (the PO's decision) and « Fiche » (where the sheet stands). The hint reads « Triés par gravité, dans la réserve. Un bug n'est jamais classé avec les fonctionnalités. »

Under the table, « Sortis de la voie » (Out of the track) is folded: the bugs fixed in Plane, or marked « ne sera pas corrigé » (will not be fixed).

The plan reserves capacity for bugs: « Réserve bugs · 20 % par sprint » in the cards view, and « n S1 à traiter maintenant » (n S1 to handle now) counts the S1 bugs that wait for no budget. In « Cartes », bugs are cards in the S1, S2 and S3 columns; they cannot be dragged, because a bug's place comes from its severity ([Bug triage](/method/bug-triage/)).

## What the PO decides

**Status.** Three values: « à trier » (to triage, the default: nothing decided yet), « à corriger » (to fix: the bug takes its place in the bug reserve) and « ne sera pas corrigé » (will not be fixed: the PO must give a reason, and the bug leaves the bug track).

**Severity.** Code computes a severity, S1 to S3, from the reports. The PO can set their own. Both show: the badge reads « Gravité du code : S2 · La vôtre : S1 » with the person mark, and the PO's severity counts. « Celle du calcul (S2) » removes the PO's choice and returns to code's.

**Type.** « Changer le type » turns a bug into a feature request. It is then ranked by RICE with the features. The reverse is also offered on a feature that is really a defect.

Where to do it: the bug sheet's pane in « Stories » has a « Triage » section with the code's facts and, beside the PO's severity and status, a « Modifier » link. The type switch is in a request's panel ([The side panel](/app/side-panel/)). René can also propose a severity, a status or a type change in the chat, which applies on the PO's acceptance ([Working with René](/assistant/working-together/)). Each change is in the history and can be undone ([Your edits and René's](/app/your-edits/)).

## The bug sheet

In the bug table, hovering a row shows « Rédiger la fiche » (Draft the sheet). It writes « Rédige la fiche du bug REQ-n. » in René's chat, « Demander à René ». René then drafts the sheet, and it appears in « Stories » as a card to review ([Stories](/app/stories/)), and in the chat as a card.

A sheet has these fields: « Titre », « Impact », « Étapes pour reproduire » (each step is René's action over the customer's own words and the feedback that said them), « Attendu » (Expected), « Constaté » (Observed), « Module », « Comptes » (the reporting accounts) and « Preuves » (the feedback it rests on). René writes the words. Code writes the severity, the accounts and the evidence. The sheet says « Les mots des clients restent tels quels. »: customer quotes cannot be edited.

The decision is the story's: « Valider et envoyer dans Plane » approves it and sends it; « Modifier » edits it (the words, never the customer's quotes); « Régénérer » has René write it again from the same feedback; « ··· » opens « Laisser de côté » (set aside, kept under « De côté » in Stories) and « Supprimer » (delete, undoable with « Annuler »). A sheet set aside is taken back with « Reprendre ». A sheet already approved or sent cannot be deleted. A sheet reaches Plane only on the PO's click on « Valider et envoyer dans Plane ». If the send fails, nothing is lost and « Réessayer l'envoi » sends it again, without making a second work item.

## What reaches Plane

An approved sheet becomes a **work item in the Plane backlog**, never in the intake (where customer feedback arrives). It carries the labels « Bug », René's own label and the sheet's module. Its priority comes from the severity that counts when the PO clicks: S1 urgent, S2 high, S3 medium, and the PO's severity wins over code's. The description holds the impact, the steps (each with the key of its feedback), the expected and observed behaviour, the severity and the accounts. **No customer quote leaves René**: the team follows the keys. The PO sees exactly this preview before approving.

## After sending

René reads the work item's state in Plane. The sheet says « dans Plane » with the item's reference, then:

- **« Corrigé dans Plane »** (Fixed in Plane): the item is completed. The bug leaves the bug track, and René lists the accounts that had reported it, so the PO can tell them. René drafts no message to customers.
- **« Réouvert »** (Reopened): a new customer report arrived after the fix. The bug comes back to « à trier » and returns to the track, and the sheet reads « semble revenu » with the number of new reports.

## The S1 alarm

When an analysis, or a step of the guided analysis, makes a bug S1, René says it when the run ends: « Attention : FB-<n> signale un bug bloquant ; REQ-<n> passe en S1. » An S1 bug is handled now, whatever the reserve holds. See [Bug triage](/method/bug-triage/#s1-means-now).

## Related

- [Bug triage](/method/bug-triage/): the severity rule.
- [Stories](/app/stories/): the review desk where the sheets wait.
- [Changing the analysis](/app/changing-the-analysis/): the other edits a PO can make.

## Under the hood

The bug sheet graph is described on [Bugs](/core/bugs/).
