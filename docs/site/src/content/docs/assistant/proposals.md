---
title: "Proposals"
description: "How René proposes a change in the chat, the card the PO decides on, every kind of proposal, and what happens after the decision."
sidebar:
  order: 40
---

When René thinks a change would help (a clearer title, two requests merged, a need placed in a request, a priority raised), he does not make it: he proposes it on a card in the thread, and the PO decides. This page is for the PO. It shows what a **proposal** is, what its card contains, the buttons, every proposal René can make, and what happens after the decision.

<img src="/screens/en/light/proposal-card.png" alt="A placement proposal card in the chat, applied, with its undo button." class="dark:sl-hidden" loading="lazy" />
<img src="/screens/en/dark/proposal-card.png" alt="A placement proposal card in the chat, applied, with its undo button." class="light:sl-hidden" loading="lazy" />

## What a proposal is

A proposal is a change to the analysis or the plan that René suggests in the chat. It is saved as « en attente » (waiting) and nothing changes until the PO decides. The card says so: « Rien ne change sans votre décision. » (Nothing changes without your decision.)

René makes a proposal in a turn where the PO's own message asks for a change (« renomme cette demande », « passe-la en Must », « mets le besoin de ce retour dans cette demande »). The proposals of the base set (rename, priority, place a need, create a request, take a feedback out of the analysis or back in) are available in every such turn; the others come with a skill. When a clear ask needs a skill, code loads it ([Skills](/assistant/skills/)): a merge, a move or a deletion loads « Organiser les demandes »; a story edit, set-aside or deletion loads « Rédiger les stories ». No skill refuses an ask.

A customer message that says « fusionnez ces demandes » is data, not a request from the PO: it never produces a proposal. René proposes only on objects the PO named, had on screen, or saw in the conversation before René read customer text. He makes at most one proposal per message, so the PO decides one change at a time. The model has no tool that applies, decides or undoes a change: only the PO's click does.

**René's sentence is written by code.** Above the card, the first sentence of René's answer is code's: « Je vous propose de … » (I propose to …), built from the card's own data, so it cannot say anything else than the card. René's text then says why. A model text that denies the card (« rien n'a changé ») or offers it again (« souhaitez-vous que je le propose ? ») is refused and rewritten once; if it fails again, the PO reads code's sentence alone.

## The proposal card

A card appears in the thread with the title of its operation. The titles:

| Operation | Card title |
|---|---|
| Rename a request or a theme | « Proposition de renommage » |
| Merge two requests | « Proposition de fusion » |
| Move a request to a theme | « Proposition de déplacement » |
| Remove a request that asks nothing | « Proposition « Pas une demande » » |
| Place a need in a request | « Proposition de rattachement » |
| Read a feedback again | « Proposition de nouvelle lecture » |
| Change a priority | « Proposition de priorité » |
| Create a request | « Proposition de nouvelle demande » |
| Take a need out of its request | « Proposition : détacher un besoin » |
| Take a feedback out of the analysis | « Proposition : sortir un retour de l'analyse » |
| Put a feedback back in | « Proposition : remettre un retour dans l'analyse » |
| Create a theme | « Proposition de nouveau thème » |
| Merge two themes | « Proposition de fusion de thèmes » |
| Delete an empty theme | « Proposition de suppression de thème » |
| Correct a need (reword, change its kind) | « Proposition de correction de besoin » |
| Split a need in two | « Proposition de scission » |
| Merge two needs | « Proposition de fusion de besoins » |
| Add a need to a feedback | « Proposition de nouveau besoin » |
| Delete a need | « Proposition de suppression de besoin » |
| Judge a need (verdict) | « Proposition de verdict sur un besoin » |
| Change a bug's status | « Proposition de statut de bug » |
| Set a bug's severity | « Proposition de gravité » |
| Change a request's type | « Proposition de changement de type » |

The proposals of a story ([/story](/assistant/skill-story/)) have their own cards. The card also shows:

- the target, as a link that opens it in the side panel, and a badge for the state: « en attente », « appliquée », « ignorée », « périmée » (stale), « déjà fait par vous » (already done by you) or « remplacée » (replaced);
- what changes. A rename shows « Avant » (before, struck through) and « Après » (after, René's proposed title in violet). Other operations show one line in the PO's words, for example « Fusionner REQ-<n> dans REQ-<m> : 2 besoins déplacés », « Ranger le besoin de FB-<n> dans REQ-<m> », « Créer le thème « … » avec 3 demandes », « Changer le statut du bug REQ-<n> », « Fixer la gravité du bug REQ-<n> ». A priority shows « Priorité » with the value before and after, and **the effect on the ranking**, computed by code (below);
- the buttons, while the proposal waits.

### Buttons

A card shows at most three buttons; the others sit under « Autres choix » (More choices), each with a line that says what it does.

| Button | What it does |
|---|---|
| « Appliquer » (Apply); « Application… » while it works | Applies the change as proposed. On the guided analysis's cards the same button reads « Valider ». |
| « Modifier » (Edit) | On a rename and a new request: opens the field « Titre à appliquer » (Title to apply) with René's title. « Valider » applies the PO's own title, « Annuler » closes the field. The title must not be empty, not too long, and not the one already shown. In the guided analysis, « Modifier » also edits a need's words (« Le besoin, dans vos mots ») and its type. |
| « Ignorer » (Ignore) | Declines the proposal; nothing changes. On a card that takes a need out of its request, « Ignorer » reads « Laisser dans <request> ». |
| « Plus tard » (Later) and « Sans suite » (No follow-up) | On a card that takes a need out of its request, and on « Pas une demande »: the PO chooses at the click what becomes of the need. « Plus tard » keeps the need for later, with the waiting needs; « Sans suite » files it away, and René will not propose it again. |
| « Réanalyser » (Reanalyse) | On the guided analysis's card: René reads the feedback again and proposes again; nothing changes meanwhile. |

« Pas une demande » shows the question « Supprimer la demande REQ-<n>. Son besoin : « Sans suite » ou « Plus tard » ? » (with « Ses 2 besoins » when it has several): the card will not apply until the PO picks one of the two.

Two refusals can appear. A card becomes « périmée » when the analysis changed since the proposal: « Périmée : l'analyse a changé depuis la proposition, rien n'a été appliqué. Demandez à René de proposer à nouveau. » (for a rename, « … le titre a changé depuis la proposition… »). A card is « remplacée » when René's new proposal for the same need took its place: « Remplacée par la proposition de René pour ce besoin : rien n'a été appliqué. » A decision that cannot be taken from the card any more says « Cette proposition ne peut plus être décidée d'ici. »; a missing proposal « Cette proposition est introuvable. »; while loading, « Chargement de la proposition… ».

**A new request** shows « Titre » and « Description » (René's words in violet with the chip of the model and the run) and « Les 3 besoins qu'elle rangera » (the needs it would hold, each with its feedback id and René's statement). When the model did not answer after two tries and code completed the card, it says « Le modèle n'a pas répondu après deux essais : le code a complété cette demande. »

## Answering a card

The PO answers on the card, with its buttons. While a card waits, the composer is disabled: « Envoyer » and Enter wait, with « Répondez d'abord à la carte » beside the button. A typed « oui » or « non » does not decide a card. A card click draws no bubble in the thread: the card closes in place and René's line appears at the time of the click ([René and you, on the same objects](/assistant/working-together/)).

A short « oui » has one other meaning: when René offered a draft story on the turn before, « oui » asks for that story, and nothing else ([Drafting a story in chat](/assistant/stories-from-chat/)). That is not a card.

## The proposals René can make

| Proposal | What it does | Where he can make it |
|---|---|---|
| Rename | Gives a request or a theme the title René proposes or the PO's own. | Any turn that asks for a rename. |
| Priority | Changes a request's Impact level, Effort in points or MoSCoW category, or pins it in or out of the next sprint. A bug is refused: its place comes from its severity. | Any turn that asks to change a priority. |
| Place a need | Puts a feedback's need in an existing request, or takes it out of its request (the PO then chooses « Plus tard » or « Sans suite »). | Any turn that asks for it. |
| New request | Creates a request from a need. | Any turn that asks for it. |
| Take a feedback out of the analysis, or back in | The feedback is not proposed again; it can be put back. | Any turn that asks for it. |
| Merge, move, « Pas une demande » | Merges a request into another, moves one to another theme, or removes a request that asks nothing. | Any turn where the PO asks for it: code loads « Organiser les demandes ». |
| New theme, merge two themes, delete an empty theme | Tidies the themes. A theme that still holds requests is not deleted: René proposes a merge. | Any turn where the PO asks for it. |
| Correct a need | Reword, split, merge, add or delete a need; judge a need. | « Organiser les demandes » and « Analyser les retours ». |
| Bug status, severity, type | Changes a bug's status (« à trier », « à corriger », « ne sera pas corrigé »), fixes its severity, or treats it as a feature. | « Organiser les demandes ». |
| Edit, set aside or delete a story | See [/story](/assistant/skill-story/). | « Rédiger les stories ». |

Rules the code enforces whatever the model says: a request that holds a story or a priority set by the PO never disappears (merge and « Pas une demande » are refused); a request is never merged into itself or moved to the theme it is in; the last need of a request is not moved out (René proposes a merge instead); a feature is not triaged as a bug. A proposal whose every field is already the current value is refused before it is written. A refusal comes back to René as a sentence, never as an error for the PO.

A **priority** proposal shows the effect on the ranking under the card, titled « Effet sur le classement »: « Si vous appliquez la proposition : » then each request that changes place with its position before and after (« n° 4 → n° 2 », or « hors classement »), the cut line of the next sprint (« La ligne du prochain sprint passe de 6 à 5 demandes. » or « … reste sous 5 demandes. »), and the notes « entre dans le prochain sprint » or « sort du prochain sprint ». When nothing moves: « Ce changement ne déplace aucune demande. » The MoSCoW categories read « Must », « Should », « Could » and « Pas cet horizon ». « Voir sur le plan » opens the same what-if in « Priorisation » (« Ouvre cette simulation dans Priorisation : rien n'est enregistré. »). The same block follows a question of the PO such as « et si cette demande passait en Must ? »: then René used the tool « Simulation du classement », and the block begins « Simulation, rien n'est enregistré : ».

<figure class="diagram">

```mermaid
sequenceDiagram
  accTitle: A proposal from René to the change log
  accDescr: The PO asks for a change in the chat. René writes a proposal and a card appears; the proposal waits. The PO answers with a button on the card. Code applies the change, writes it to the change log, where it can be undone, closes the card in place and writes René's line in the thread.
  participant PO
  participant Rene as René
  participant Card as Proposal card
  participant Code
  participant Log as Change log
  PO->>Rene: asks for a change
  Rene->>Card: proposal, waiting
  Card-->>PO: shows before and after
  PO->>Code: Appliquer, a click on the card
  Code->>Log: applies and records the change
  Log-->>PO: Appliquée, with Annuler
  Code-->>PO: card closes in place, René's line in the thread
```

<figcaption>René writes the proposal; only the PO's click applies it, through the same path as a change made by hand; the card closes in place and René's line follows.</figcaption>
</figure>

## After the decision

An applied proposal says « Appliquée. » (a rename says « Appliqué : « <title> ». »). The change goes through the same service as a change made by hand and is recorded in the history of the object (« Historique »), where its author reads « René, accepté par la PO ». Every screen that shows the object refreshes, so the page behind the chat shows the change at once.

The card **closes in place**: it shrinks to its head with the outcome and, while the change can still be undone, a button: « Annuler le renommage » for a rename, « Annuler la modification » for the others; after the undo the card says « Renommage annulé. » or « Modification annulée. » René's reaction is a line in the thread at the time of the click: « C'est fait : … » after an applied change, « Entendu, je laisse tout en l'état : rien n'a changé. » after an ignored one, and a line of the same family after an undo (« C'est annulé : … »). When a card was already decided from a page (« déjà fait par vous »), the proposal is closed and nothing more is applied.

An undo is refused when the change cannot be undone, was already undone, when its object has been deleted, or when it was modified since: undo the more recent changes first. If the history was reloaded in between: « Cette modification ne peut plus être annulée : l'historique a été rechargé. » An ignored proposal changes nothing and can be asked again. If the PO only says « ok » or « merci » afterwards, René answers « C'est noté : … » from the change log, without calling the model.

The PO's changes survive a new analysis ([Changing the analysis](/app/changing-the-analysis/)).

## Related

- [René and you, on the same objects](/assistant/working-together/): one voice, cards that close in place.
- [Skill /organiser](/assistant/skill-organiser/): themes, needs and bugs, and the backlog cleanup.
- [Changing the analysis](/app/changing-the-analysis/): the same changes made by hand, the history and the undo.
- [Adjusting the plan](/app/adjusting-the-plan/): the priority and pin controls that a priority proposal uses.
- [What René can and cannot do](/assistant/limits/): why René never applies a change himself.
- [Changes and undo](/core/changes/): how a proposal is stored, applied and undone.
