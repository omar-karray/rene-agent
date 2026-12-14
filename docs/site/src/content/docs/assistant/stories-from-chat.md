---
title: "Drafting a story in chat"
description: "How to ask René for a user story in the chat and where the draft goes next."
sidebar:
  order: 50
---

The PO can ask René for a user story without leaving the screen they are on. René drafts it, the thread shows it in a card, and it waits for the PO's decision like any story drafted on the « Stories » screen. A bug gets a bug sheet instead. This page is for the PO: how to ask, what the cards show and offer, and where the draft goes next. A **story** is a user story drafted from a request, checked against INVEST and estimated ([Stories](/app/stories/)). The `/story` skill that does the work is on [/story](/assistant/skill-story/).

## Asking for a story

Write a message that asks for a story and names the request. Ways that work: « Rédige une story pour la demande … », « Prépare-moi une user story pour … », « Fais un brouillon de story pour … », `/story REQ-<n>`, the starter « Rédige une story pour la demande en tête du classement » on the « Stories » screen, or « Rédiger la story » in a request's panel (it puts the command in the composer; the PO sends it). The request can be written with its key (`REQ-<n>`), mentioned with `@`, be the subject of the conversation, or be the object selected on screen ([Asking René](/assistant/asking/#mentioning-an-object)).

Rules the code applies, whatever the model would like:

- **The PO's own message must ask.** A text read in a customer message can never start a draft. Asking about stories (« quelles stories attendent ? ») is not asking for one.
- **One story per message.**
- **The request must be one the PO named, had on screen, or one René found in the ranking before reading customer text.**
- **A bug gets a bug sheet, not a story** (next sections).
- **A request without a usable need has no story**: when every feedback behind it is flagged or it holds none, René says so and drafts nothing.

When the PO names a request without asking for a story, René may offer one in a sentence. A short answer then, « oui » (or « vas-y », « ok », « fais-le »), asks for that request's story and nothing else.

**A draft already waits.** René shows it again, with the line « Une story attend déjà votre validation pour REQ-<n> : la voici. Souhaitez-vous plutôt que j'en rédige une autre ? ». The PO's « oui », or « une autre story », drafts a second one beside it, with the line « Je rédige une autre story pour REQ-<n>… ».

While René drafts, the window shows « Rédaction de la story… » with the steps « lecture de la demande », « premier jet », « relecture INVEST », « correction » and « estimation ». It takes about a minute. If the model is unreachable or its answer invalid, René says the drafting failed and nothing is created.

<!-- screen: app-chat-window.png -->

## The story card

The card appears under René's answer, which introduces the story in a sentence or two without rewriting it. Code writes a line above the card: « La story US-<n> est prête : elle attend votre validation. » The card shows the whole story, as stored, so the PO reads every line before deciding:

- the title, a chip naming the model and the run (the words are René's, in violet), and a badge for the state;
- the sentence « En tant que » … « je veux » … « afin que » …;
- « Critères d'acceptation », each with « Étant donné », « quand », « alors »;
- « Hors périmètre », « Dépendances » and « Questions ouvertes » when they have content;
- « Preuves (retours clients) »: the feedback ids behind the story, each opening the message in the side panel;
- the line « Brouillon en attente de votre décision. Relisez-le en entier : la story ne part dans Plane qu'à la validation. » while it waits, and a note of what the send carries (the story goes with its criteria and its estimate).

The footer holds one row:

| Button | What it does |
|---|---|
| « Valider tel quel » (Approve as is); « Envoi dans Plane… » while it works | Approves the story with no edit: it becomes one work item in Plane. This is the PO's own click; René has no way to do it. |
| « Modifier » (Edit) | Opens the story in the side panel, beside the chat, in edit mode, to correct its words, read the checks (INVEST, estimate) and see the Plane preview. The chat never edits the words in the card. |
| « Régénérer » (Regenerate) | René writes the story again from the same evidence; the card shows « René la réécrit » and the line « Je réécris US-<n>… », and nothing is sent meanwhile. |
| « ··· » | Opens two more choices: « Laisser de côté » (hint: « Elle reste dans Stories, « De côté » : reprenez-la quand vous voulez. ») and « Supprimer » (hint: « Annulable depuis le fil ou Stories. »). |

A card the PO decided closes in place and shows its state on its head:

| State | Head | Button |
|---|---|---|
| In edit | « En modification », with the line « Je vous laisse la main sur US-<n>, dans le panneau. Je suis là si une phrase vous résiste. » | « Ouvrir le panneau » |
| Set aside | « De côté » | « Reprendre » (take it back: it waits for validation again) |
| Deleted | « Supprimée » | « Annuler » (brings it back) |
| Sent | its status in Plane | – |

René's reaction is a line in the thread at the time of the click: « US-<n> est mise de côté : elle reste dans Stories, « De côté », et se reprend quand vous voulez. », « C'est fait : la story US-<n> est supprimée. Vous pouvez la remettre avec « Annuler ». », « C'est envoyé : la story US-<n> est dans Plane, CAD-<n>. », and so on. The card click draws no bubble.

A second decision from another place is refused with « Cette story n'attend plus cette décision : elle a déjà été validée, laissée de côté ou envoyée. » The card shows « Chargement de la story… » while it loads.

**Edit, set aside and delete in words.** The PO can also ask René: « change le titre », « garde-la de côté », « supprime le brouillon ». René answers with a proposal card (« En attente de votre décision : modifier la story US-<n> (le titre). », « … laisser la story US-<n> de côté. », « … supprimer la story US-<n>. ») that the PO decides. See [/story](/assistant/skill-story/).

## A bug gets a bug sheet

A bug request has no user story: it goes through severity triage ([Bugs](/app/bugs/)). When the PO asks for its story (« rédige la fiche du bug … », or « Rédiger la fiche » in the request's panel), René writes a **bug sheet** and its card appears under his answer: « La fiche du bug REQ-<n> est prête : elle attend votre validation. »

The sheet card shows the fields « Titre », « Impact », « Étapes pour reproduire » (« Étape 1 », … each with a customers' quote that stays as written: « Les mots des clients restent tels quels. »), « Attendu », « Constaté », « Module », « Comptes » and « Preuves ». It also shows the severity twice when the PO set their own: « Gravité du code : S2 » and « La vôtre : S1 », and the priority the work item will get in Plane (« Priorité haute »).

| Button | What it does |
|---|---|
| « Valider et envoyer dans Plane » | Sends the sheet to Plane as a work item. The PO's click only. After a failed send, « Réessayer l'envoi ». |
| « Modifier » | Edits the sheet's fields in the card itself (« Enregistrer », « Annuler »). The customers' words cannot be edited. |
| « ··· » | « Régénérer » (a new draft from the same feedback), « Laisser de côté » (then « Reprendre »), « Supprimer » (then « Annuler »). A sheet already sent to Plane is not deleted. |

René's lines mirror the story's: « C'est envoyé : le bug REQ-<n> est dans Plane, CAD-<n> (priorité haute). », « La fiche du bug REQ-<n> est mise de côté : elle reste dans Stories, « De côté », et se reprend quand vous voulez. ». If the PO asks René to send it, he answers that the sending is their click on « Valider et envoyer dans Plane ».

## From the card to the Stories screen

A story or a bug sheet drafted in the chat is the same object as one drafted on the « Stories » screen. It appears at once in the view « Pour vous » of « Stories », with its INVEST verdict and points, and waits there for review. The other views are « Envoyées » (sent to Plane), « De côté » (set aside) and « Toutes » (all). The PO can also open the story from the chat in the side panel or on its own page. Editing the words, regenerating, setting aside, deleting and approving work the same way in both places, and approval stays the only door to Plane: the story's workflow pauses until the PO answers, and no tool of the assistant creates a work item. Once the request has an estimated story, its points replace René's T-shirt size as its Effort in the plan.

## Related

- [/story](/assistant/skill-story/): the skill behind the drafts.
- [Stories](/app/stories/): the review screen, the checks, the Plane preview and what to do when sending fails.
- [Bugs](/app/bugs/): triage and the bug sheet.
- [Stories: INVEST, estimate, approval](/method/stories/): the rules behind the checks.
- [Asking René](/assistant/asking/): mentions, the subject and how an answer is checked.
- [What René can and cannot do](/assistant/limits/): why a story never reaches Plane without the PO.
