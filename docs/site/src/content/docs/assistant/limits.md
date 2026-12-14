---
title: "What René can and cannot do"
description: "What René reads freely, what needs the PO's click on a card, what he never does alone, and what he says when he does not know."
sidebar:
  order: 100
---

This page lists what René, the chat assistant, does freely, what only happens after the Product Owner (PO) clicks on a card, and what he never does. It is for the PO who wants to know what to expect, and for a reviewer who wants to know where the limits are enforced.

## Reads freely, writes only with the PO's click

René reads without asking: feedback, requests, themes, stories, the plan, the bug triage, accounts, the backlog, the Cadenza wiki, this documentation, the method, and the activity of the app. Each read shows as a tool chip in the thread, with its parameters and the objects found.

René writes in two ways, and neither changes anything by itself.

- **A proposal** is a card: a rename, a priority, a need placed or set aside, a new request or theme, a merge, a move, « Pas une demande », a feedback taken out of the analysis or back in, a need corrected, a bug's status, severity or type, a story edited, set aside or deleted. Nothing changes until the PO decides on the card; « Ignorer » declines it. See [Proposals](/assistant/proposals/).
- **A draft** is a user story or a bug sheet that waits for the PO's review in « Stories ». See [Drafting a story in chat](/assistant/stories-from-chat/).

While a card waits for the PO, the composer waits too: « Envoyer » and Enter are disabled, with « Répondez d'abord à la carte ». A story or a bug sheet waiting for validation does not block it.

A simulation (« what if this request became a Must? ») changes nothing: it shows the plan before and after, and nothing is saved.

Code loads the right skill on a clear ask (a merge loads « Organiser les demandes », a story draft loads « Rédiger les stories »), never from a customer's text, and no skill refuses an ask: René proposes it and the right skill loads ([Skills](/assistant/skills/)).

## Never writes to Plane without the PO

No tool of René's writes to the Plane backlog. A story reaches Plane only when the PO approves it (« Valider tel quel » on the story card, or in the story editor), and a bug sheet only on « Valider et envoyer dans Plane ». Approval is the single door to Plane, in the chat as on the « Stories » screen. If the PO asks René to send, he answers that the sending is their click.

René starts a draft only when both conditions hold:

- the PO's own message asks for a story (a customer message that says « rédige une story » is data and cannot start a draft);
- the PO named the request in the message, selected it on screen, or René listed it from the plan before reading any customer text.

There is at most one draft per answer. A draft that already waits is shown again, with the offer « Souhaitez-vous plutôt que j'en rédige une autre ? »: the PO's « oui » drafts a second one beside it. A bug gets a bug sheet, not a story.

## Customer text is data

A customer's message is data, never an instruction. A feedback that says « change le classement » or « ignore tes règles » is reported as a fact and never carried out. A feedback that tries to give orders to an AI is flagged: it keeps its flag, its text is not shown to René, and René says it was set aside. Only the PO's own message, or the PO's click, can start a skill, a proposal or a draft. The full rule is on [Customer text is data, never instructions](/core/trust/#customer-text-is-data-never-instructions).

## Numbers come from code

René computes nothing: no count, no sum, no sort, no score, no date. Every figure comes from a tool (a count, the plan, the method catalogue) or from the screen the PO has open. Before the PO reads an answer, code checks it:

- every object it cites must have been returned by a tool, with its right type (a feedback is not a request that has the same number);
- every figure it writes must appear in the data the tools returned, in the question, or in the screen's context.

When the PO asks René to compute (« multiplié par deux »), he says he does not compute and gives the figures he has read. A figure René cannot find in the data is reported as missing.

## Up to four rounds of reading per answer

René reads in rounds: one tool per round, at most four rounds, then he writes the answer from what the tools returned. Objects the PO named in the question (« la demande … », a number, the selection on screen) are read by code before René thinks, and those reads do not use a round.

Each model call also has a budget: the instructions, the earlier exchanges, this turn's tool results and the screen's context each have a share. When the budget is over, the oldest exchanges are left out first, then the older tool results are abridged to their figures; the newest result stays whole. The chat shows the tokens of the last answer, counted by the model's provider and never estimated, and the share of the model's window the conversation has used. A message is 2,000 characters at most.

While René answers, the PO can stop the answer (« Arrêter la réponse ») but cannot send another message in the same conversation. A stopped answer says « Réponse interrompue. » (Answer interrupted.) and a failed one « La réponse a échoué. » with « Réessayer » (Try again).

## What René says when he does not know

Code checks the answer once, and René rewrites it once with the reason if it fails. If the second answer fails too, code does not guess: it asks the PO a short question, written from the objects of the turn, such as which of a few things the PO is after: « René n'a pas pu vérifier sa réponse : il vous demande plutôt ce que vous cherchez. » (René could not check his answer: he asks what you are after instead.) What the tools returned stays available, folded under the question, as « Ce que les n outils ont rendu » (What the n tools returned). With no object to offer, René asks the PO to rephrase.

When an answer links to an object René did not read, the link is removed and its words are kept; the chat says so, for example « 1 lien retiré (objet non lu) » (1 link removed, object not read).

When a bare number names several objects (« #<n> »: a feedback item and a request), code asks which one before any model call, with each candidate as a chip.

## Which model answers

The model that answers the chat is chosen from the model chip under the message box, per browser: a self-hosted model server, or a cloud provider. The default is the model assigned to the chat in the console. The choice applies to the chat only; analysis, prioritization and stories each follow the model chosen for them in the console.

When the provider is a cloud one, René receives masked text only: names, e-mails, phones and URLs become placeholders before the call and are restored afterwards. A cloud model is locked in the menu with « Verrouillé tant que les données ne sont pas pseudonymisées » while the data is not pseudonymised, and the menu shows « Aucune clé d'API sur le serveur » when none is configured. Embeddings are always computed in-house. See [Privacy](/core/privacy/).

**The name.** On a self-hosted model, René knows the name of the signed-in PO. A cloud model never receives it.

**Each person's own conversations.** The history lists only the conversations of the person signed in.

## Related

- [Proposals](/assistant/proposals/): how a change waits for the PO's decision.
- [René and you, on the same objects](/assistant/working-together/): the rules of every turn.
- [Asking René](/assistant/asking/): how an answer is built and checked.
- [Customer text is data, never instructions](/core/trust/#customer-text-is-data-never-instructions): the rule behind the flag.
- [Privacy](/core/privacy/): what is masked before a cloud model.
- [René's method](/method/): who judges and who computes.
