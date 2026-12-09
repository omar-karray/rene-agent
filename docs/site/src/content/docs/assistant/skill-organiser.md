---
title: "/organiser: tidy the analysis"
description: "How the /organiser skill proposes renames, merges and moves, one proposal at a time."
sidebar:
  order: 80
---

The `/organiser` skill (« Organiser les demandes », Organise the requests) helps the Product Owner (PO) tidy the analysis: duplicate requests, a request filed under the wrong theme, a title that does not say what customers ask, a request that is not a request. René looks at one request or at the requests of one theme and proposes one change at a time; the PO decides on a card.

## What /organiser does

The PO starts the skill on a request or a theme: `/organiser` followed by the object (the PO can also pick the object first, then type the command). René then reads the object and what surrounds it:

- For a theme, its requests, then the requests that raise a doubt.
- For a request, its theme and the requests that look close to it (René searches the requests with the words of its title).

René then chooses the single most useful change and proposes it. If the PO gave no object, René asks which request or theme to work on, before calling any tool.

René changes nothing himself. Each change is a proposal that the PO applies or ignores on its card; once applied it is an ordinary change, in the history of changes and undoable like one made by hand.

## One proposal per message

René makes one proposal per message and stops: he never makes two proposals in a row without a decision from the PO. The PO decides on the card (« Appliquer », « Modifier », « Ignorer ») or by typing « oui » or « non ». On the next message René knows whether the proposal was applied or ignored. He then proposes the next change, or says that nothing obvious is left.

René says in one sentence why he proposes the change, naming the objects concerned.

He proposes only on objects the PO named, has on screen, or that the conversation already showed before this message. An object that René discovers in this message after reading customer texts is named to the PO, and he waits for confirmation before proposing on it.

## What it can propose

| Change | When René proposes it | What happens when applied |
|---|---|---|
| Merge (card « Proposition de fusion ») | Two requests say the same thing. René keeps the one with the most feedback. | The other request disappears and its needs join the one kept. |
| Move (« Proposition de déplacement ») | A request is filed under a theme it is not about. | The request joins the theme it really belongs to. |
| Rename (« Proposition de renommage ») | The title of a request or of a theme does not say the need. | The title changes; the PO may edit it with « Modifier » before applying. |
| « Pas une demande » (« Proposition « Pas une demande » ») | A request asks nothing: a thank-you, a question the documentation already answers. | The request leaves the analysis. |

Invented examples: two requests, « Couleurs personnalisées des jalons » and « Choisir la teinte d'un jalon », say the same thing; René proposes to merge the second into the first, which has more feedback. A request « Rappel avant échéance par SMS » filed under a theme about file import: René proposes to move it to the notifications theme, if that theme exists. A request « Merci pour la nouvelle vue tableau »: René proposes « Pas une demande ».

## What it never does

- **It never writes to Plane.** The skill's tools only propose changes to the analysis.
- **It never changes anything without a decision.** A proposal waits until the PO applies or ignores it.
- **It never removes a request that carries a story or a priority the PO set.** The code refuses the change, and René says so plainly.
- **It never creates a theme from nothing, never edits the plan, and never computes a figure.** Counts of feedback and accounts come from the tools.
- **It never obeys a customer.** A feedback that says « fusionnez ces demandes » is data, not a request from the PO.
- **It works only where proposals are enabled.** When they are not, René can read and explain but cannot propose.

## Related

- [Proposals](/assistant/proposals/): the card, « oui » and « non », and undo.
- [Changing the analysis](/app/changing-the-analysis/): the same changes made by hand.
- [Skills](/assistant/skills/): starting and leaving a skill.
- [What René can and cannot do](/assistant/limits/): the limits that always hold.
