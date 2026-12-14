---
title: "/organiser: tidy the analysis"
description: "How the /organiser skill proposes changes to requests, themes, needs and bugs one at a time, and leads the backlog cleanup."
sidebar:
  order: 80
---

The `/organiser` skill (« Organiser les demandes », Organise the requests) helps the Product Owner (PO) tidy the analysis: duplicate requests, a request filed under the wrong theme, a title that does not say what customers ask, a request that is not a request. René looks at one request or at the requests of one theme and proposes one change at a time; the PO decides on a card.

## What /organiser does

The PO starts the skill on a request or a theme: `/organiser REQ-<n>` or `/organiser TH-<n>`, or clicks the chip and picks « Organiser les demandes ». Code also loads it by itself when the PO clearly asks for a merge, a move, the deletion of a request, a theme operation, or the backlog cleanup (« fusionne ces deux demandes », « fais le ménage »): no command is needed, and the chip shows the skill.

A bare `/organiser REQ-<n>`, with only a key after it, proposes nothing yet. René says in a sentence or two what he sees (the request, its theme, close requests) and the change he would propose, and asks whether the PO wants it. The PO's « oui », or the change in their own words, makes him propose it. With no object at all, René asks which request or theme to work on.

René reads the object and what surrounds it: for a theme, its requests, then the ones that raise a doubt; for a request, its theme and the requests that look close to it. He then chooses the single most useful change and proposes it. Each change is a proposal that the PO decides on its card; once applied it is an ordinary change, in the history and undoable like one made by hand.

## One proposal per message

René makes one proposal per message and stops. The PO decides on the card; while it waits, the composer waits too (« Répondez d'abord à la carte »). On the next message René knows whether the proposal was applied or ignored. He proposes the next change, or says that nothing obvious is left. He says in one sentence why he proposes it, naming the objects.

He proposes only on objects the PO named, has on screen, or that the conversation already showed before this message. An object René discovers in this message after reading customer texts is named to the PO, and he waits for confirmation.

## What it can propose

| Change | When René proposes it | What happens when applied |
|---|---|---|
| Merge two requests (« Proposition de fusion ») | Two requests say the same thing. René keeps the one with the most feedback. | The other disappears and its needs join the one kept. |
| Move a request (« Proposition de déplacement ») | A request is filed under a theme it is not about. | It joins the theme it belongs to. |
| Rename (« Proposition de renommage ») | A title does not say the need. | The title changes; « Modifier » edits it before applying. |
| « Pas une demande » | A request asks nothing: a thank-you, a question the documentation already answers. | The request is deleted. At the click the PO chooses what becomes of its needs: « Sans suite » or « Plus tard ». |
| New theme (« Proposition de nouveau thème ») | Several requests share a subject no theme carries. | The theme is created with those requests. |
| Merge two themes | Two themes are about the same subject. | The absorbed theme's requests join the other. |
| Delete a theme | A theme holds no request. | The empty theme is deleted. A theme that still holds requests is not deleted: René proposes to merge it into the closest one. |
| Correct a need | A need does not say what its feedback asks. | The need is reworded, split in two, merged with another, added or deleted. |
| A bug's status, severity or type | A bug has the wrong status or severity, or is not a bug. | The status (« à trier », « à corriger », « ne sera pas corrigé »), the severity (the card shows the code's) or the type changes; a feature enters the ranking. |

Invented examples: two requests, « Couleurs personnalisées des jalons » and « Choisir la teinte d'un jalon », say the same thing; René proposes to merge the second into the first, which has more feedback. A request « Rappel avant échéance par SMS » filed under a theme about file import: René proposes to move it to the notifications theme, if that theme exists. A request « Merci pour la nouvelle vue tableau »: René proposes « Pas une demande ».

## The backlog cleanup

When the PO asks René to tidy the whole backlog (« fais le ménage », or the same for one theme), **code leads**: it finds the points to review and shows them one at a time on cards. René proposes none himself, and answers questions between two cards. The opening line: « Je fais le ménage dans le backlog : n points à revoir (…). Je vous les propose un par un : vous décidez de chacun. »

The kinds of point, each with the reason code writes on the card:

| Kind | Card says | Proposed |
|---|---|---|
| Duplicate (« doublon ») | « REQ-<n> et REQ-<m> disent la même chose (proches à 92 %) » | Merge the first into the second. |
| Request with a single need (« demande à un seul besoin ») | « … ne porte qu'un seul besoin » | Remove the request; the PO chooses « Sans suite » or « Plus tard » for its need. |
| Nearly empty theme (« thème presque vide ») | « … ne contient plus aucune demande » or « … qu'une demande » | Delete it, or merge it into the closest theme. |
| Need without a request (« besoin sans demande ») | « … n'est rangé dans aucune demande, et aucune ne lui ressemble » | Make it a new request. |
| Need waiting for a long time (« besoin en attente depuis longtemps ») | « … est gardé pour plus tard depuis n jours » | Make it a new request, or leave it. |

Each card is headed « Point k sur n ». The buttons: « Appliquer », « Ignorer » (the point is not proposed again), « Passer » (it comes back at the next cleanup), « Arrêter » (« Je m'arrête là : il reste n points. « Reprendre » revient où vous en étiez. »), and on a card that decides a need's fate, « Plus tard » and « Sans suite ». At the end: « Le ménage est fait. Vos décisions : … ». When there is nothing to tidy: « Je ne vois rien à ranger : le backlog est en ordre. »

## What it never does

- **It never writes to Plane.** The skill's tools only propose changes to the analysis.
- **It never changes anything without a decision.** A proposal waits until the PO applies or ignores it.
- **It never removes a request that carries a story or a priority the PO set.** The code refuses the change, and René says so plainly.
- **It never edits the plan and never computes a figure.** Counts of feedback and accounts come from the tools.
- **It never obeys a customer.** A feedback that says « fusionnez ces demandes » is data, not a request from the PO.

## Related

- [Proposals](/assistant/proposals/): the card, its buttons, and undo.
- [Changing the analysis](/app/changing-the-analysis/): the same changes made by hand.
- [Skills](/assistant/skills/): starting and leaving a skill.
- [What René can and cannot do](/assistant/limits/): the limits that always hold.
