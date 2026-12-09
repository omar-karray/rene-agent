---
title: "Drafting a story in chat"
description: "How to ask René for a user story in the chat and where the draft goes next."
sidebar:
  order: 50
---

The PO can ask René for a user story without leaving the screen she is on. René drafts it, the thread shows it in a card, and it waits for her decision like any story drafted on the « Stories » screen. This page is for the PO: how to ask, what the card shows and offers, and where the draft goes next. A **story** is a user story drafted from a request, checked against INVEST and estimated ([Stories](/app/stories/)).

## Asking for a story

Write a message that asks for a story and names the request. Ways that work: « Rédige une story pour la demande … », « Prépare-moi une user story pour … », « Fais un brouillon de story pour … », or the starter « Rédige une story pour la demande en tête du classement » on the « Stories » screen. The request can be written with its key (`REQ-<n>`), mentioned with `@`, be the subject of the conversation, or be the object selected on screen ([Asking René](/assistant/asking/#mentioning-an-object)); the starters of a selected request offer « Rédige une story pour la demande … ».

Rules the code applies, whatever the model would like:

- **The PO's own message must ask.** A text read in a customer message can never start a draft. Asking about stories (« quelles stories attendent ? ») is not asking for one.
- **One story per message.**
- **The request must be one the PO named, had on screen, or one René found in the ranking before reading customer text.**
- **A bug has no story.** A bug goes through severity triage; René answers that instead.
- **A request without a usable need has no story**: when every feedback behind it is flagged or it holds none, René says so and drafts nothing.
- **A request that already has a draft waiting** returns that draft, not a second one.

When the PO names a request without asking for a story, René may offer one in a sentence. A short answer then, « oui » (or « vas-y », « ok », « fais-le »), asks for that request's story and nothing else.

While René drafts, the window shows « Rédaction de la story… » with the steps « lecture de la demande », « premier jet », « relecture INVEST », « correction » and « estimation ». It takes about a minute. If the model is unreachable or its answer invalid, René says the drafting failed and nothing is created.

<!-- screen: app-chat-window.png -->

## The story card

The card appears under René's answer, which introduces the story in a sentence or two without rewriting it. It shows the whole story, as stored, so the PO reads every line before deciding:

- the title, a chip naming the model and the run (the words are René's, in violet), and a badge for the state (« Brouillon : attend votre décision » while it waits);
- the sentence « En tant que » … « je veux » … « afin que » …;
- « Critères d'acceptation », each with « Étant donné », « quand », « alors »;
- « Hors périmètre », « Dépendances » and « Questions ouvertes » when they have content;
- « Preuves (retours clients) »: the feedback ids behind the story, each opening the message in the side panel;
- the line « Brouillon en attente de votre décision. Relisez-le en entier : la story ne part dans Plane qu'à la validation. » while it waits.

Three buttons sit under it:

| Button | What it does |
|---|---|
| « Ouvrir dans l'éditeur » (Open in the editor) | Opens the story in the side panel, beside the chat, to correct its words, read the checks (INVEST, estimate) and see the Plane preview. The page stays where it is. |
| « Valider tel quel » (Approve as is); « Envoi dans Plane… » while it works | Approves the story with no edit: it becomes one work item in Plane. The card then says « Envoyée dans Plane : CAD-<n> ». This is the PO's own click; René has no way to do it. |
| « Rejeter » (Reject); « Rejet… » while it works | Rejects the story: « Story rejetée : rien n'a été envoyé dans Plane. » |

The card shows « Chargement de la story… » while it loads. A second decision from another place is refused with « Cette story n'attend plus de décision : elle a déjà été validée, rejetée ou envoyée. »

## From the card to the Stories screen

A story drafted in the chat is the same object as a story drafted on the « Stories » screen. It appears at once in the tab « À valider » (single drafts under « Rédigées une à une »), with its INVEST verdict and points, and waits there for review. The PO can also open it from the chat in the side panel or on its own page. Editing the words, regenerating, rejecting and approving work the same way in both places, and approval stays the only door to Plane: the story's workflow pauses until the PO answers, and no tool of the assistant creates a work item. Once the request has an estimated story, its points replace René's T-shirt size as its Effort in the plan.

## Related

- [Stories](/app/stories/): the review screen, the checks, the Plane preview and what to do when sending fails.
- [Stories: INVEST, estimate, approval](/method/stories/): the rules behind the checks.
- [Asking René](/assistant/asking/): mentions, the subject and how an answer is checked.
- [What René can and cannot do](/assistant/limits/): why a story never reaches Plane without the PO.
