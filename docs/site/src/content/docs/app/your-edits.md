---
title: "Your edits and René's"
description: "How René tells the PO's words from his own: the two colours and marks, the marked edit, where to edit, « C'est fait » and « Annuler », and how René hears a change."
sidebar:
  order: 35
---

Two writers share every screen of René App: René, who writes titles, readings, explanations and drafts, and the PO, who corrects them. The screens never blur the two. This page explains how to tell who wrote what, how to edit, and what happens to an edit afterwards. The labels are French, as in the product; each is glossed once in English.

## Two colours, two marks

| Writer | Colour | Mark | Chip |
|---|---|---|---|
| René | violet | René's mark, the figure eight | « René » |
| The PO | a pale yellow-green | a person glyph | « Vous » (You) |

René's words are violet and carry René's mark. The PO's words carry the PO's colour and the person mark, and the chip says « Vous ». A tooltip on the mark says what was done: « Renommé par vous » (Renamed by you) on a title the PO renamed, « Modifié par vous » (Changed by you), « Reformulé par vous » (Reworded by you) on a need the PO reworded.

The mark goes to whoever wrote the **final words**. René's own text stays René's. A proposal René made in the chat that the PO accepted as written is still René's. The mark switches to the PO's only when the PO typed the words themselves, or edited René's proposal before applying it. A change the PO made never looks like René wrote it.

The same rule marks a value the PO fixed, such as the Impact of a request in the plan: « fixé par la PO » (set by the PO) shows beside it, and beside a title René generated, « titre généré : … » shows the words René had written ([Adjusting the plan](/app/adjusting-the-plan/)).

## The marked edit

When the PO edits a text René wrote, the two writers' words stay readable inside one text. René's words keep their violet. The PO's added words sit on the PO's colour. Words the PO removed stay visible as removed. Assistive technology hears the same thing: « ajouté par vous » (added by you), « retiré » (removed), « fin » (end), and a summary such as « Écrit par vous. » (Written by you.) when no word of René's is left, or « n mots de vous » (n words of yours) on a text the two share.

You see this on a need's sentence once reworded, and on each part of a story the PO edited, where the PO's changes show inside René's text.

## Where you edit

**Edits live in the side panel**, never in a table row or a card. A row or a card opens the object in [the side panel](/app/side-panel/); the edit controls are there.

- **A title**. A request's title or a theme's name has a pencil beside it in the panel's title (« Renommer la demande », « Renommer le thème »). Click it and the title becomes a field. The hint under it says « Entrée enregistre · Échap annule »: Enter saves, Esc leaves the title as it was. A title cannot be empty and has a length limit; the field says so.
- **A need.** A pencil « Reformuler » rewords it; the « ⋯ » menu splits, merges, sets it aside or deletes it, and « Ajouter un besoin » adds one René did not read.
- **A request, a theme, a feedback, a bug.** Change a request's type, merge or delete a theme, create a theme, take a feedback out of the analysis, set a bug's severity and status. [Changing the analysis](/app/changing-the-analysis/) lists each operation and its refusals, and [Bugs and bug sheets](/app/bugs/) covers a bug.
- **A story.** Each part of a story (title, the sentence, each criterion, each list item, the points) has a pencil; the field takes the text's place, with the marked edit. <kbd>Enter</kbd> saves that part, <kbd>Esc</kbd> cancels ([Stories](/app/stories/)). « Modifier » on René's card in the chat opens the story in the panel on the title's pencil.

## « C'est fait » and « Annuler »

After an edit made in the panel, a quiet line appears at the top of the panel: « C'est fait : … », saying in words what changed, for example that a theme was merged and how many requests moved. Next to it, « Annuler » (Undo) puts everything back as it was: the line then reads « C'est annulé : tout est revenu comme avant. » « Masquer » hides the line. The line stays above the object because the edit may have removed what it was made on, such as a need deleted or a theme merged away.

Every edit is also in the object's history, under « Détails », in « Historique », where « Annuler » stays available. The history says who did each change (the PO, René with the PO's acceptance, or an analysis) and where (on the screen, in the conversation, by a run). The count reads « aucune modification » or « n modifications ».

## The PO and René use the same operations

An edit made by hand and a proposal René makes in the chat are the same operation: they go through the same checks, the same history and the same undo. René's proposal applies only when the PO accepts the card. The PO can undo either one.

## René hears your change

When the PO changes something outside René's conversation, René notices it. In his next turn he reads the change as a note, and, if the conversation is open, a short line from him appears in the thread, written by code from keys and numbers only, never from a customer's words. He can then answer about the new state without being told. See [Working with René](/assistant/working-together/).

## Related

- [Reading a screen](/app/reading-a-screen/): the marks, the chips and the evidence ids.
- [René at work](/app/rene-at-work/): what you see while René writes.
- [Changing the analysis](/app/changing-the-analysis/): every operation on needs, requests, themes and feedback.
