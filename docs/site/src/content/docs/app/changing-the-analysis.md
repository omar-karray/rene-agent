---
title: "Changing the analysis"
description: "How a PO renames, merges, moves or deletes what René found, previews each change and undoes it."
sidebar:
  order: 90
---

René groups the needs he reads into requests, and the requests into themes. The PO knows the product better: two requests may be the same ask, a request may sit in the wrong theme, a message may not be a request at all. This page is for the PO. It lists the changes the PO can make to the analysis, how each one is previewed, applied and undone, and what a new analysis keeps of them.

A **request** (« demande ») is a feature or a bug that one or more needs ask for. A **need** (« besoin ») is one thing a feedback asks for. A **theme** (« thème ») is a group of related requests. The changes are made on the request's or the theme's page, or in its [side panel](/app/side-panel/); René can also propose them in chat ([Changing through René](#changing-through-rené)).

## What you can change

| Action | Where | What it does |
|---|---|---|
| « Renommer » (Rename) | Beside the title of a request or a theme | The PO's own title replaces René's on every screen; René's stays visible as « titre généré » (request) or « libellé généré » (theme). |
| « Fusionner avec… » (Merge with…) | « Modifier » menu of a request | Pick the other request, then the one that is kept. The needs of the other join it, and the other request is deleted. |
| « Déplacer vers… » (Move to…) | « Modifier » menu of a request | Pick a theme: the request joins it and stays there. |
| « Pas une demande » (Not a request) | « Modifier » menu of a request | The request is deleted and its needs are set aside: no analysis groups them again. |
| « Placer dans… » (Place in…) | Beside a need, in the request's list of needs | Pick a request: the need joins it and stays there. |

The « Modifier » menu (« Modifier l'analyse de … ») sits beside the key of a request, on its page and in its side panel, and on each request of a theme's page and panel, so a request can be merged, moved or set aside without leaving the theme. The list of needs is titled « Son besoin » or « Ses n besoins »: it holds the needs René read in the feedback and put in the request (hint: « Les besoins que René a lus dans les retours et rangés dans cette demande. »), one per line, with the feedback each comes from. The button of a need is named « Placer le besoin de … dans une autre demande » for assistive technology.

**Renaming.** « Renommer » opens a field, « Nouveau titre » for a request or « Nouveau libellé » for a theme, with « Enregistrer » and « Annuler » (the key <kbd>Esc</kbd> cancels). A title of 300 characters at most for a request and 200 for a theme; the form says « Le titre est vide. » or « 300 caractères au plus. » and keeps the save button off; a title identical to the one shown gets « C'est déjà le titre affiché. ». The buttons are named « Renommer la demande » and « Renommer le thème » for assistive technology, and « Enregistrement… » shows while the title is saved. A rename applies at once and is logged; there is no separate preview.

A theme can be renamed, not merged: the PO moves its requests instead.

## Preview before applying

Merge, move, « Pas une demande » and place open a dialog first. Nothing changes before the PO confirms. The dialog titles read « Fusionner … avec une autre demande », « Déplacer … vers un autre thème », « … n'est pas une demande » and « Placer le besoin de … dans une demande ». Each has a hint:

- merge: « Les besoins de la demande retirée rejoignent celle que vous gardez ; la demande retirée est supprimée. Une nouvelle analyse garde ce regroupement. »
- move: « La demande rejoint ce thème et y reste après une nouvelle analyse. »
- « Pas une demande »: « La demande est supprimée et ses besoins mis de côté : aucune analyse ne les regroupera plus. « Annuler » dans l'historique la rétablit. »
- place: « Le besoin rejoint cette demande et y reste après une nouvelle analyse. »

The PO picks the other object with « Choisir… » in a menu named « Autre demande », « Thème » or « Demande ». For a merge, « Demande gardée » then offers « Garder … » to say which of the two stays. As soon as the choice is complete, the dialog says « Calcul de ce qui changerait… » and then shows « Ce qui changera »: one line computed by the API from the rows as they are now, for example a request merged into another with the number of needs moved, a request moved from one theme to another, a request that is not a request with the number of needs set aside, a need that passes from one request to another. The buttons are « Fusionner », « Déplacer », « Confirmer : pas une demande » and « Placer », and « Annuler » closes the dialog; while the change is written they read « Application… ».

Some changes are refused before anything is written, with the reason in the dialog:

| Refusal | Reason |
|---|---|
| « C'est la même demande. » | A request cannot be merged into itself |
| « La demande est déjà dans ce thème. » | Nothing to move |
| « C'est le seul besoin de sa demande : fusionnez plutôt les deux demandes. » | A need alone in its request cannot be placed elsewhere |
| « Une story a été rédigée à partir de cette demande : elle ne peut pas disparaître. » | The request that would disappear has a story |
| « Vous avez fixé la priorité de cette demande : elle ne peut pas disparaître. » | The PO set its Impact, Effort or MoSCoW in « Priorisation » |
| « C'est un bug : sa place vient de sa gravité, pas d'une priorité. » | A bug has a severity, not a priority |
| « C'est déjà la priorité de cette demande. » | The priority proposed is the current one |
| « Un de ses besoins a été rangé ou mis de côté entre-temps. » | The need was placed or set aside since |

If the analysis changed between the preview and the confirmation, nothing is applied: « L'analyse a changé entre l'aperçu et la confirmation : rien n'a été appliqué. » After a merge or a placement, the request's evidence and its theme follow its needs at once, computed by code.

## Undo

Every change lands in the « Historique » (History) of the object it touched, on its page and in its panel. The introduction says « Chaque modification faite à la main ou acceptée dans la conversation ; « Annuler » la défait, sans appel au modèle. » An empty history says « Aucune modification pour l'instant. » Each entry shows:

- who made it: « La PO », « René, accepté par la PO » or « Une analyse »;
- where: « à l'écran », « dans la conversation » or « par un traitement »;
- what: « Renommage », « Fusion », « Déplacement », « Pas une demande », « Rattachement », « Nouvelle lecture », « Priorité » or « Nouvelle demande », with the one line of detail (the title before and after, the request moved, the number of needs);
- the button « Annuler » (« Annulation… » while it works).

An undo is itself an entry: « annule la modification #n », and the entry it reverses reads « annulée (#n) ». Code reverts the change, with no model call, as long as nothing touched the same objects since. Otherwise the history says why the button does not apply: « ne s'annule pas », « déjà annulée », « l'objet n'existe plus » or « modifiée depuis : annulez d'abord les plus récentes » (undo the newer changes first). If the history was reloaded under the click, the message is « Cette modification ne peut plus être annulée : l'historique a été rechargé. »

A merged or deleted request comes back with its own key. Opening a request that was merged away says where it went, « … a été fusionnée dans » followed by the request that holds its needs now; a request set aside says « … n'est plus une demande : ses besoins sont mis de côté. » Both offer « Annuler » while it still applies, and otherwise « « Annuler » ne s'applique plus : … ».

<figure class="diagram">

```mermaid
sequenceDiagram
  accTitle: A change from preview to undo
  accDescr: The PO asks for a change, the screen shows what would change, computed by the API. The PO confirms, the change is written and logged in the history. Later the PO can undo it from the history, as long as nothing touched the same objects.
  actor PO
  participant Screen
  participant Log as Change log
  PO->>Screen: Choose merge, move, place or set aside
  Screen-->>PO: What will change, computed by code
  PO->>Screen: Confirm
  Screen->>Log: Write the change
  Log-->>PO: One line in the history
  PO->>Log: Undo from the history
  Log-->>PO: The change is reverted, with its own entry
```

<figcaption>Nothing is written before the confirmation, and every written change can be undone from the history.</figcaption>
</figure>

## AI-generated versus PO-written

Two kinds of text meet on these screens. What René wrote (a theme's name, a request's title and description) is violet and carries a provenance chip with the model and the run. When the PO renames an object, the new title is plain text with the mark « fixé par la PO », whose hover text says « Le titre choisi par la PO : une nouvelle analyse ne le remplace pas. » Beside it, the line « titre généré : … » (or « libellé généré : … ») keeps René's original. [Reading a screen](/app/reading-a-screen/) explains the colours.

## What a re-analysis keeps

A new analysis, and the reset of the analysis in the developer console ("Reset analysis"), leave what the PO shaped alone by default. A reset keeps:

- the themes and the requests the PO renamed, merged into, moved or placed needs into, with their titles and needs, and every request of a theme the PO kept;
- the needs set aside with « Pas une demande », which stay set aside;
- the readings of the feedback behind those needs;
- the priority the PO set on a request that is kept.

René's stories, his work items in Plane and his scores are always cleared. A request that is kept in a theme that is not kept stays, with no theme, before the next run groups it again. The reset dialog has one box, off by default, "Also forget the PO's decisions": ticked, the PO's changes are cleared too and the next analysis starts from the feedback alone. The history stays either way. The dialogs say the same in one line: « Gardé par « Réinitialiser l'analyse », sauf si la réinitialisation oublie vos décisions. » [Resetting the analysis](/console/reset-analysis/) describes the console side.

## Changing through René

The PO can ask René, in the chat, to rename, merge, move or set aside, and René answers with a **proposal** card. The change is applied only when the PO says « oui » (or presses « Appliquer »). It is then logged as « René, accepté par la PO », shown in the same history and undone the same way. [Proposals: « oui » / « non »](/assistant/proposals/) describes the cards, and [/organiser: tidy the analysis](/assistant/skill-organiser/) the skill that proposes them one by one.

## Related

- [Proposals: « oui » / « non »](/assistant/proposals/): changes René proposes in chat.
- [Resetting the analysis](/console/reset-analysis/): what a console reset clears and keeps.
- [Analysis: themes](/app/analysis/): the theme and request pages these actions live on.
- [Changes and undo](/core/changes/): how the change log works.
