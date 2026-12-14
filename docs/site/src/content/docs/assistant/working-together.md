---
title: "René and you, on the same objects"
description: "The rules that hold in every turn: the subject follows the screen, one voice in the thread, cards close in place, you and René use the same operations."
sidebar:
  order: 25
---

The Product Owner (PO) and René work on the same objects: feedback, needs, requests, themes, stories and bug sheets. This page lists the rules the PO feels in every turn of the chat. Each rule is short and stands on its own. How to ask a question is on [Asking René](/assistant/asking/); the cards René writes are on [Proposals](/assistant/proposals/).

## The subject follows the screen

The chips above the composer say what the conversation is about.

- « Sujet » (Subject) is the solid chip: the one object the conversation is about. Its ✕ removes it.
- « À l'écran » (On screen) is the dashed chip: the object the open panel shows, when it is not the subject. Its ✕ stops René from receiving it with the next messages, until another object is opened.

When the PO opens an object in the side panel while a conversation is running, that object becomes the subject, once no turn is running. An object written as a key in a message, or picked with `@`, becomes the subject too. Closing the panel clears « À l'écran »; the subject stays until the PO removes it with its ✕. René never changes the subject himself, and no skill holds or locks it.

## One voice in the thread

What the PO does is answered by René in the thread, in his own voice, at the time of the action.

- **A click on a card draws no bubble.** The PO's click (« Appliquer », « Valider tel quel », « Retour suivant · FB-<n> », « Arrêter là ») is not shown as a message. The card closes in place and René's line appears under it.
- **A decided card closes in place.** It shrinks to its head: the title, the outcome and, while the change can still be undone, « Annuler ».
- **René's line is written by code.** After an applied change: « C'est fait : … ». After an ignored one: « Entendu, je laisse tout en l'état : rien n'a changé. » After a story is sent: « C'est envoyé : la story US-<n> est dans Plane … ». Each line names objects by their keys only.
- **Code writes the proposal's sentence.** When René makes a proposal, the first sentence of the answer is code's: « Je vous propose de … ». The model only adds why. A model text that denies the card (« rien n'a changé ») or offers it again is refused.
- **An acknowledgment gets a confirmation.** When the PO answers « ok » or « merci » after a decided card, code replies « C'est noté : … » from the change log, with no model call.

What the PO did elsewhere, outside the open conversation, appears once at the top of the thread under « Pendant ce temps » (Meanwhile), newest first. Each line has « Masquer cette ligne » (Hide this line). No line is written when a skill loads or ends: the skill chip shows it.

<figure class="diagram">

```mermaid
sequenceDiagram
  accTitle: A click on a card
  accDescr: The PO clicks a button on a card in the thread. Code applies the change and records it. René's line appears in the thread at the time of the click, and the panel shows the change at once.
  participant PO
  participant Card as Card in the thread
  participant Code
  participant Thread as René's line
  participant Panel as Side panel
  PO->>Card: click, no bubble
  Card->>Code: decision
  Code->>Code: applies and records the change
  Code->>Thread: C'est fait : …
  Code->>Panel: refreshes the object
  Card-->>PO: closes in place, Annuler
```

<figcaption>The click is the PO's; René's reaction and the refreshed panel follow from code, not from a model call.</figcaption>
</figure>

## The panel is the workbench, the chat the conversation

The side panel is where an object is read and edited; the chat is where René talks about it and proposes.

- « Modifier » on a story card opens the story in the side panel with the focus on the title's pencil. The words are edited there, part by part, never in the card ([Stories](/app/stories/)).
- A bug sheet is edited in its card: « Modifier » there edits the fields in place.
- A change card is decided on the card itself.

While a card of the thread waits for the PO (a proposal, a step card of the guided analysis, a cleanup card), « Envoyer » and Enter are disabled, with the reason « Répondez d'abord à la carte » beside the button. A story or a bug sheet waiting for validation does not block the composer: the PO can ask René to correct it in their words.

## Everything stays in sync

Chat, panel and pages show one state. A change made on a page, in the side panel, in the chat (a card the PO decided, a guided step) or by René shows everywhere at once, with no reload: the lists, the panel's state line and routes, the plan, the history and the chat's cards read the data again. The same holds for a change made by a run or by another person. When René is writing a story, its draft shows on the request's panel and in « Demandes » while he writes. A need's words changed by the PO are searched again at once, so René's next answer and the routes card already read them.

## You and René use the same operations

A change René proposes and a change the PO makes by hand on a page go through the same service. Both are written to the change log (« Historique »), both can be undone, and both survive a new analysis. When the PO changes an object by hand, René learns it in his next turn: the change is part of what he reads before he answers, so he does not propose what the PO has just done. A proposal that the PO's own change made pointless is marked « déjà fait par vous » (already done by you).

## Who wrote what

René's words are violet and carry a chip that names the model and the run. The PO's own edits show in the PO's colour, with the mark of an edit made by hand. Numbers computed by code stay neutral. See [Your edits and René's](/app/your-edits/).

## René live on the objects

While René works on a feedback, a run or a draft, the screens show it: a row, a strip on the panel, a mark in the navigation. See [René at work](/app/rene-at-work/).

## Related

- [Asking René](/assistant/asking/): the subject, `@` mentions, how an answer is checked.
- [Proposals](/assistant/proposals/): the card, its buttons, what happens after the decision.
- [The chat window](/assistant/window/): the composer, « Pendant ce temps », the skill chip.
- [What René can and cannot do](/assistant/limits/): what needs the PO's click.
