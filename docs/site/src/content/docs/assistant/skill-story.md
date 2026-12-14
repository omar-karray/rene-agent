---
title: "/story: stories and bug sheets"
description: "How the /story skill drafts a user story for a feature or a bug sheet for a bug, and proposes edits, set-asides and deletions on cards."
sidebar:
  order: 95
---

The `/story` skill (« Rédiger les stories », Write the stories) helps the Product Owner (PO) write the user story of a request, or the sheet of a bug, from the chat. René drafts; the PO decides on the card. This page says how the skill starts, what René does, which proposals it adds and how it ends. The card and its buttons are on [Drafting a story in chat](/assistant/stories-from-chat/).

## What /story is for

A **feature** request gets a user story: a title, the sentence « En tant que » … « je veux » … « afin que » …, acceptance criteria, the feedback behind it, checked against INVEST and estimated ([Stories](/app/stories/)). A **bug** gets a bug sheet: a title, the impact, the steps to reproduce taken from the customers' own words, the severity and the priority it will have in Plane ([Bugs](/app/bugs/)). René picks the right one from the request's kind: a feature has its story, a bug its sheet.

## How it starts

- **The command**: `/story REQ-<n>` at the start of a message, or the chip under the composer: « Compétence ▾ », then « Rédiger les stories ». A bare command with only a key after it makes René say what he sees and offer a draft; the PO's « oui » then asks for it.
- **A request in words**: « Rédige une story pour la demande … », « Fais un brouillon de story pour … », « Rédige la fiche du bug … ». Code reads the ask and loads the skill by itself; the chip shows it.
- **A story edit, set-aside or deletion in words** (« supprime le brouillon », « garde-la de côté ») loads the skill too.
- **From a request panel**: the button « Rédiger la story » puts the command in the composer. The draft starts when the PO sends it. On a bug the button reads « Rédiger la fiche ».

Only the PO starts a draft. A customer's text, even one that says « rédigez la story », never does ([Customer text is data](/core/trust/#customer-text-is-data-never-instructions)).

## What René does

1. **He drafts.** For a feature he calls the story drafting, which runs the stories graph: it reads the request, writes a first draft, runs the INVEST critic, corrects and estimates. The window shows « Rédaction de la story… » with its steps. The card appears under René's answer.
2. **A draft already waits.** René shows it again with code's line « Une story attend déjà votre validation pour REQ-<n> : la voici. Souhaitez-vous plutôt que j'en rédige une autre ? ». The PO's « oui » (or « une autre story ») drafts a second story beside the first.
3. **A bug.** René writes the bug sheet: the line « Je rédige la fiche du bug REQ-<n>… » then « La fiche du bug REQ-<n> est prête : elle attend votre validation. » A bug has no user story.
4. **A request without a usable need** has no story: René says so and drafts nothing.

## What it adds

On top of the base proposals ([Proposals](/assistant/proposals/)) the skill adds three, each a card with the line « En attente de votre décision : … »:

| Proposal | Card line | Effect when applied |
|---|---|---|
| Edit a story | « En attente de votre décision : modifier la story US-<n> (le titre, les critères). » | Only the named parts change; the evidence, the persona and the problem stay. The story keeps waiting for validation. |
| Set a story aside | « … laisser la story US-<n> de côté. » | The story stays in Stories, « De côté », editable; the PO takes it back when they want. |
| Delete a story | « … supprimer la story US-<n>. » | A draft or a story set aside is deleted; « Annuler » brings it back. |

One proposal per message, and only on a story the PO named, has on screen or saw in the conversation. A story already in Plane is not edited here: code refuses and René says so.

A bug sheet is set aside, taken back or deleted with the buttons of its card, not with a proposal.

## How it ends

The skill ends by itself when the story or the sheet is sent to Plane, set aside or deleted. The chip returns to « Compétence ▾ » and no line is written. A message that names another request or story keeps the skill. The PO can also leave it at any time with « Quitter » in the chip menu.

## Sending to Plane

René never sends. A story reaches Plane only when the PO clicks « Valider tel quel » on its card or approves it in the panel; a bug sheet only on « Valider et envoyer dans Plane ». If the PO asks René to send, he answers that the sending is the PO's click. See [What René can and cannot do](/assistant/limits/).

## Related

- [Drafting a story in chat](/assistant/stories-from-chat/): the story card, the bug sheet card, René's lines.
- [Skills](/assistant/skills/): starting, leaving, and the four skills.
- [Stories](/app/stories/) and [Bugs](/app/bugs/): the screens where the drafts and the sheets are reviewed.
- [Stories: INVEST, estimate, approval](/method/stories/): the rules behind the checks.
