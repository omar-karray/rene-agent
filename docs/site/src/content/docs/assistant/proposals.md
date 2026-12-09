---
title: "Proposals: « oui » / « non »"
description: "How René proposes a change in the chat and how the PO accepts or declines it with « oui » or « non »."
sidebar:
  order: 40
---

When René thinks a change would help (a clearer title, two requests merged, a request moved to another theme, a priority raised), he does not make it: he proposes it on a card in the thread, and the PO decides. This page is for the PO. It shows what a **proposal** is, what its card contains, the two ways to answer (the buttons and a typed « oui » or « non »), the proposals René can make, and what happens after the decision.

<img src="/screens/en/light/proposal-card.png" alt="A placement proposal card in the chat, applied, with its undo button." class="dark:sl-hidden" loading="lazy" />
<img src="/screens/en/dark/proposal-card.png" alt="A placement proposal card in the chat, applied, with its undo button." class="light:sl-hidden" loading="lazy" />

## What a proposal is

A proposal is a change to the analysis or the plan that René suggests in the chat. It is saved as « en attente » (waiting) and nothing changes until the PO decides. The card says so: « Rien ne change sans votre décision. » (Nothing changes without your decision.)

René can only make a proposal when the PO's own message asks for it (« renomme cette demande », « passe-la en Must ») or when the PO started the skill `/organiser` ([Skill /organiser](/assistant/skill-organiser/)). A customer message that says « fusionnez ces demandes » is data, not a request from the PO: it never produces a proposal. René proposes only on objects the PO named, had on screen, or saw in the conversation before René read customer text. He makes at most one proposal per message, so the PO decides one change at a time. The model has no tool that applies, decides or undoes a change: only the PO's card or typed answer does.

## The proposal card

A card appears in the thread with the title of its operation: « Proposition de renommage », « Proposition de fusion », « Proposition de déplacement », « Proposition « Pas une demande » », « Proposition de priorité », or, in the guided analysis, « Proposition de rattachement » and « Proposition de nouvelle demande » ([Guided analysis](/app/guided-analysis/)). The card also shows:

- the target, as a link that opens it in the side panel (« Demande » or « Thème » and its key; « Ouvrir REQ-<n> »), and a badge for the state: « en attente », « appliquée », « ignorée » or « périmée » (stale);
- what changes. A rename shows « Avant » (before, struck through) and « Après » (after, René's proposed title in violet). A merge, a move or « Pas une demande » shows one line in the words of the history (which request joins which, which theme receives it). A priority shows « Priorité » with the value before and after, and below it **the effect on the ranking**, computed by code (next section);
- the buttons, while the proposal waits.

| Button | What it does |
|---|---|
| « Appliquer » (Apply); « Application… » while it works | Applies the change as proposed. |
| « Modifier » (Edit) | Only for a rename and for a new request: opens the field « Titre à appliquer » (Title to apply) with René's title. « Valider » applies the PO's own title, « Annuler » closes the field. The title must not be empty, not longer than the limit, and not the one already shown. The other operations have nothing to edit. |
| « Ignorer » (Ignore) | Declines the proposal: « Ignorée : rien n'a changé. » |

Two refusals can appear. A card becomes « périmée » when the analysis changed since the proposal: « Périmée : l'analyse a changé depuis la proposition, rien n'a été appliqué. Demandez à René de proposer à nouveau. » (for a rename, « … le titre a changé depuis la proposition… »). A decision on a proposal that can no longer be decided from there says « Cette proposition ne peut plus être décidée d'ici. »; a missing one « Cette proposition est introuvable. »; while loading, « Chargement de la proposition… ».

**A new request** proposed in the guided analysis shows « Titre » and « Description » (René's words in violet with the chip of the model and the run) and « Les 3 besoins qu'elle rangera » (the needs it would hold, each with its feedback id and René's statement). When the model failed twice and code completed the card, it says « Complétée par le code : le modèle n'a pas répondu deux fois. »

<!-- screen: app-proposal-card.png -->

## Typing « oui » or « non »

The PO can answer without the buttons. When the whole message is a short answer and **exactly one proposal waits** in the thread, code applies it, the way the button does; the model decides nothing.

| Typed (case, accents and punctuation do not matter) | Effect |
|---|---|
| « oui », « ok », « okay », « d'accord », « vas-y », « go », « yes », « applique », « appliquer », « oui applique », « oui vas-y », « oui ok », « c'est bon », « valide » | Applies the proposal. |
| « non », « no », « ignore », « ignorer », « non merci », « laisse tomber » | Ignores it. |

A longer message is a question for René, not an answer. When several proposals wait, a typed « oui » decides none of them: René says that several are waiting and the PO answers with the buttons of each card. In the chat the decision shows as a chip « Décision sur la proposition » (the answer was read by code, not by the model), and the next turn tells René how the proposal ended.

A short « oui » also has one other meaning: when René offered to draft a story on the turn before, « oui » asks for that story, and nothing else ([Drafting a story in chat](/assistant/stories-from-chat/)). A « oui » that decides a waiting proposal answers the proposal.

## The proposals René can make

| Proposal | What it does | Where he can make it |
|---|---|---|
| Rename (« Proposition de renommage », chip « Proposition de renommage ») | Gives a request or a theme the title René proposes or the PO's own. | In any message where the PO asks for a rename. |
| Priority (« Proposer une priorité ») | Changes a request's Impact level, Effort in points or MoSCoW category, or pins it in or out of the next sprint. A bug is refused: its lane is severity. | In any message where the PO asks to change a priority. |
| Merge (« Proposer une fusion ») | Merges a request into another: its needs join the kept one, it disappears. | Only inside `/organiser`. |
| Move (« Proposer un déplacement ») | Moves a request to another theme. | Only inside `/organiser`. |
| « Pas une demande » (« Proposer « Pas une demande » ») | Removes a request that asks nothing (a thank-you, a question the documentation already answers); its needs are set aside. | Only inside `/organiser`. |

Rules the code enforces whatever the model says: a request that holds a story or a priority set by the PO never disappears (merge and « Pas une demande » are refused); a request is never merged into itself or moved to the theme it is in; the last need of a request is not moved out (René proposes a merge instead). A proposal whose every field is already the request's current value is refused before it is written. A refusal comes back to René as a sentence, never as an error for the PO.

A **priority** proposal shows the effect on the ranking under the card, titled « Effet sur le classement »: « Si vous appliquez la proposition : » then each request that changes place with its position before and after (« n° 4 → n° 2 », or « hors classement »), the cut line of the next sprint (« Ligne de coupe : 6 → 5 »), and the notes « entre dans le prochain sprint » or « sort du prochain sprint ». When nothing moves: « Aucune demande ne change de place. » The MoSCoW categories read « Must », « Should », « Could » and « Pas cet horizon ». « Voir sur le plan » opens the same what-if in « Priorisation » (« Ouvre cette simulation dans Priorisation : rien n'est enregistré. »). The same block follows a question of the PO such as « et si cette demande passait en Must ? »: then René used the tool « Simuler le classement » and the block says « Simulation : rien n'a changé dans le classement. »

<figure class="diagram">

```mermaid
sequenceDiagram
  accTitle: A proposal from René to the change log
  accDescr: The PO asks for a change in the chat. René writes a proposal and a card appears; the proposal waits. The PO answers with a button or a typed oui or non. Code applies the change, as the card's button does, and writes it to the change log, where it can be undone.
  participant PO
  participant Rene as René
  participant Card as Proposal card
  participant Code
  participant Log as Change log
  PO->>Rene: asks for a change
  Rene->>Card: proposal, waiting
  Card-->>PO: shows before and after
  PO->>Code: Appliquer, or a typed oui
  Code->>Log: applies and records the change
  Log-->>PO: Appliquée, with Annuler
```

<figcaption>René writes the proposal; only the PO's answer applies it, through the same path as a change made by hand.</figcaption>
</figure>

## After the decision

An applied proposal says « Appliquée. » (a rename says « Appliqué : « <title> ». »). The change goes through the same service as a change made by hand and is recorded in the history of the object (« Historique »), where its author reads « René, accepté par la PO » and its origin « dans la conversation ». Every screen that shows the object refreshes, so the page behind the chat shows the change at once.

While the change can still be undone, the card shows a button: « Annuler le renommage » for a rename, « Annuler la modification » for the others; after the undo the card says « Renommage annulé. » or « Modification annulée. » An undo is refused when the change cannot be undone, was already undone, when its object has been deleted, or when it was modified since: undo the more recent changes first. If the history was reloaded in between: « Cette modification ne peut plus être annulée : l'historique a été rechargé. » An ignored proposal changes nothing and can be asked again.

The PO's changes survive a new analysis ([Changing the analysis](/app/changing-the-analysis/)).

## Related

- [Skill /organiser](/assistant/skill-organiser/): one proposal per message, to tidy requests and themes.
- [Changing the analysis](/app/changing-the-analysis/): the same changes made by hand, the history and the undo.
- [Adjusting the plan](/app/adjusting-the-plan/): the priority and pin controls that a priority proposal uses.
- [What René can and cannot do](/assistant/limits/): why René never applies a change himself.
- [Changes and undo](/core/changes/): how a proposal is stored, applied and undone.
