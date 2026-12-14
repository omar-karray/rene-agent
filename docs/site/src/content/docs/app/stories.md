---
title: "Stories"
description: "How René drafts user stories, how the PO reviews, edits, approves, sets aside or deletes them, sends them to Plane, and what to do when sending fails."
sidebar:
  order: 120
---

The « Stories » screen is the PO's review desk: it lists what René drafted, user stories and bug sheets together, lets the PO reread a draft, correct its words and decide, one item at a time, what goes to Plane. It is the only screen that approves a story. This page is for the PO: it lists the list and its views, the ways to have a story drafted, every field of a draft, the checks René runs on it, the decisions, what Plane receives, and what to do when sending fails. Its subtitle states the contract: « Rédigées par René à partir d'une demande, vérifiées INVEST et estimées. Relisez, corrigez les mots, validez : rien ne part dans Plane sans votre validation. » (Drafted by René from a request, checked against INVEST and estimated. Review, fix the words, approve: nothing goes to Plane without your approval.)

A **story** is a user story drafted from a request (a feature that customers ask for, see [Requests](/app/requests/)): René writes it, checks it and estimates it, then it waits for the PO. The words of a draft are René's, set in violet with René's mark and a chip that names the model and the run; when the PO edits them, their words carry the PO's colour and mark inside René's text ([Your edits and René's](/app/your-edits/)). The points, the verdict and the counts are code's. A bug does not become a user story: it gets a **bug sheet**, listed beside the stories ([Bugs and bug sheets](/app/bugs/)).

<img src="/screens/en/light/stories.png" alt="A story draft: the title, the As a / I want / so that fields, the acceptance criteria and the INVEST checks." class="dark:sl-hidden" loading="lazy" />
<img src="/screens/en/dark/stories.png" alt="A story draft: the title, the As a / I want / so that fields, the acceptance criteria and the INVEST checks." class="light:sl-hidden" loading="lazy" />

## The list

The screen has two panes: the list on the left and the reading pane on the right (the PO's chosen story, or the first row of the view). Under 1100 px they become two tabs, « Stories » and « Lecture », one at a time. The keys <kbd>J</kbd> and <kbd>K</kbd> move through the rows and <kbd>/</kbd> goes to the search; they do nothing while the PO is typing.

**Layouts.** A switch, « Affichage », chooses « Liste et lecture » (the default) or « Tableau par état », a board with one column per state, « À valider », « À renvoyer », « Envoyées dans Plane » and « De côté », where an item opens in a side sheet over the board. The browser remembers the choice.

**Views.** Four views, « Vues », each with its count:

| View | What it holds |
|---|---|
| « Pour vous » (For you) | What needs the PO, in three groups: « En rédaction » (René drafts it now: « René rédige… »), « À valider » (a draft that waits for the PO's decision) and « À renvoyer » (approved, but the sending to Plane failed). |
| « Envoyées » (Sent) | Items approved and sent to Plane, with a bug's later life: « Corrigé dans Plane », « Réouvert ». |
| « De côté » (Set aside) | Items the PO set aside and can take back. |
| « Toutes » (All) | Every item. |

The screen opens on « Pour vous » when something waits there, else on « Toutes ». A search box, « Rechercher une story, une demande… », filters by words. « Filtres » narrows the list by « Type » (« Stories » or « Fiches de bug »), « Demande », « Contrôles » (« INVEST à revoir », « Découpage suggéré ») and « Lot » (a batch, or « Rédigées une à une » for the stories drafted one at a time); « Tout effacer » removes them.

**A row** shows the item's title, its request and facts such as « 8 pts », « INVEST validée » or « INVEST à revoir » (tooltips: « INVEST validée : aucun critère bloquant », « INVEST à revoir : au moins un critère bloquant »), the batch (« lot RUN-<n> ») and its state:

| State | Meaning |
|---|---|
| « René rédige… » | A draft being written now. |
| « À valider » | A draft paused at the review, waiting for the PO. |
| « Validée, envoi à reprendre » | Approved, but sending to Plane failed. |
| « Validée, envoi en cours » | Approved; sending is under way. |
| « Envoyée » | Sent: a work item exists in Plane. |
| « Corrigé dans Plane », « Réouvert » | A bug sheet's life read back from Plane ([Bugs and bug sheets](/app/bugs/)). |
| « De côté » | Set aside by the PO. |

When a view is empty, it says so: « Aucune story n'attend votre validation. » (with a link « Voir toutes les stories »), « Aucune story envoyée dans Plane pour l'instant. », « Aucune story laissée de côté. », « Aucune story ne répond à ces filtres. » or, for « Toutes », « Aucune story pour l'instant : René les rédige à partir d'une demande, dans la conversation. » If the list cannot load: « Les stories ne se chargent pas. L'API ne répond pas : réessayez dans un moment. » with « Réessayer ».

A story also opens on its own page (`/stories/<id>`) and in the [side panel](/app/side-panel/) from other screens; the content is the same.

## Asking René for a story

A story is drafted by René, from a request, on the PO's word. There are three ways to ask, and all of them end in the same list:

1. **« Rédiger avec René »** in the header opens René's window in Story mode: René asks which request, and proposes the first ones of the plan. ([Drafting a story in chat](/assistant/stories-from-chat/) describes the conversation and the `/story` command.)
2. **« Rédiger la story »** in a request's side panel or page writes `/story REQ-<n>` in René's composer and sends nothing; the draft starts when the PO sends it (hint: « Prépare la commande dans le chat, sans quitter la page ; la rédaction démarre quand vous l'envoyez. »).
3. **A batch** drafts several in the background (next section).

A bug cannot be drafted as a story (« Cette demande est un bug : elle part en triage par gravité, pas en user story. »), nor a request that does not exist or has no evidence (« Cette demande n'existe plus, ou n'a aucune preuve. »). A request can hold several stories; a request that already has a draft waiting gets that draft, not a second one.

While René works, the item appears in « En rédaction » as « René rédige la story de REQ-<n>… » with the steps « Rédaction · critique INVEST · révision si besoin · estimation » and the note « Environ une minute sur le modèle local. Vous pouvez relire une autre story : celle-ci arrive dans « Pour vous ». » The steps run on the server, so the PO can leave the page. In the reading pane, a progress note counts the elapsed time (« 12 s écoulées »).

## Drafting the first five

« Rédiger les 5 premières » in the header drafts the top features of the plan in the background; its menu « Options du lot » holds the settings. Its hint says: the first features of the plan, in the horizon; René skips bugs, requests that already have a story and requests already in the backlog; each story then waits for the PO's approval, one by one.

- « Nombre de demandes » (Number of requests): 1 to 20, 5 by default; the button follows (« Rédiger les 5 premières »), « Lancement… » while it starts.
- A checkbox, « Reprendre aussi les demandes dont vous avez laissé la story de côté » (Also take again the requests whose story you set aside).

While the batch runs, a strip over the list reads « Lot RUN-<n> · rédaction en cours : 2 sur 5 » with a thin progress bar; when it ends, « Lot RUN-<n> terminé · 3 rédigées · 2 sautées · 0 en échec » (statuses « en cours », « terminé », « en échec », « arrêté »). « Détail » opens the report and « Masquer le lot » hides the strip. A skipped request does not count as drafted: the batch moves to the next request of the plan. One line per request shows its plan position (« n° 3 », or « hors plan »), its title and an outcome badge: « Rédigée » (with a link to its story), « Sautée » or « Échec » (with the technical detail).

A request is skipped for one reason, shown on its line:

| Reason shown | Meaning |
|---|---|
| « bug : triage par gravité » | A bug has no story. |
| « déjà une story » | The request already has a story. |
| « déjà dans le backlog : CAD-<n> » | The request is already a work item in Plane. |
| « story laissée de côté » | The PO set its story aside, and the checkbox is off. |
| « rédaction déjà en cours » | Another draft of this request is running. |

Without any request handled, the report says « Aucune demande traitée pour l'instant. » Only one batch, prioritization or analysis runs at a time: starting one while another runs shows « Un lot, une priorisation ou une analyse est déjà en cours : attendez qu'il se termine. » The report is followed live and survives a page reload; if tracking is lost it says « Le suivi de ce lot ne répond plus : rechargez la page dans un moment. » When the batch ends, its stories wait in « Pour vous ».

## Reading a draft

A story opens in the reading pane, in the side panel when opened from another screen ([The side panel](/app/side-panel/)) and on its own page. It has the same content in all three. In reading order:

1. **The header and René's line.** The title and a meta line: the state, the request (it opens in the side panel), the place in the plan (« n° 3 du plan ») and, once sent, Plane's key. Under it, René's line (« Rédigée par René », with his chip), the persona and the module. In the pane, the header also holds « Revoir avec René » (it opens the chat on this story), the page, a copy of the key (« Copier … ») and « Plus d'actions ». The state is shown as a badge and a link to the request. A story drafted as a sub-item of an existing work item also links its parent story (« Story parente »).
2. **« Pourquoi »**, which says why the story exists:
   - « Problème traité » (Problem addressed): the problem of the theme the story solves, in violet, with « problème 1 sur 3 du thème » (problem 1 of 3 of the theme).
   - « Les besoins derrière la story » (The needs behind the story): René's statement of each need, then the customer's words (« Le client ») quoted under it, each with its feedback id that opens the message. Counts sit beside the heading (feedback and accounts, then the segments). When feedback arrived after the draft, a line says « 2 nouveaux retours depuis la rédaction » (2 new feedback since the draft). A story drafted before its needs were cited says « Story rédigée avant que les besoins soient cités : ses preuves sont dans les contrôles. »
   - The request's place in the plan when the story was drafted (« n° 3 du plan (RUN-<n>) quand elle a été rédigée »), then « Dans le plan aujourd'hui » (In the plan today) with the current position, MoSCoW category and the same factor chips as [Prioritization](/app/prioritization/).
3. **The words**: the story as sentences, the numbered criteria and the short lists.
4. **The checks** (« Contrôles »).
5. **The Plane preview** (« Aperçu Plane »), folded, and « Détails » with the history.
6. **The decision bar** at the foot while the story needs the PO ([The decision](#the-decision)).

**Editing the words.** Each part of the story has a pencil, shown on hover or focus, like a need's « Reformuler ». The PO clicks it and the field takes the text's place, with the marked edit (the PO's words on the PO's colour inside René's text, [Your edits and René's](/app/your-edits/)). <kbd>Enter</kbd> saves that one part, <kbd>Esc</kbd> cancels it; the hint under the field says « Entrée enregistre · Échap annule ». There is no separate edit mode and no « Enregistrer » button: each part is saved as soon as it is confirmed, and the story stays where it is, waiting. The parts with a pencil:

- « Titre » (Title).
- The sentence « En tant que » … « je veux » … « afin que » …: each of its three parts has its own pencil.
- « Critères d'acceptation » (Acceptance criteria): 2 to 6 criteria, each numbered and made of « Étant donné » (Given), « quand » (when) and « alors » (then). A pencil opens the three parts of a criterion together (<kbd>Tab</kbd> goes from one to the next, <kbd>Enter</kbd> in any of them saves the criterion). A « + » after the last criterion adds one (« Ajouter un critère »), and a ✕ (« Retirer ») removes one at once, within the bounds.
- « Hors périmètre » (Out of scope), « Dépendances » (Dependencies), « Questions ouvertes » (Open questions): lists of up to 5 lines; each line has its pencil and its ✕, and a « + » adds a line.
- The points: « Vos points pour cette story » (Your points for this story), a row of values on the same scale as René's estimate, with « René : 5 » beside them and « estimation à refaire ? » when the PO's points differ from his. Picking a value saves it, <kbd>Esc</kbd> cancels.

Each part the PO changed is marked « modifié » (edited). « Persona » is shown and never edited, and the evidence cannot be edited either: the PO corrects the words, not the proof. While a field is open, the decision bar waits and says « Enregistrez ou annulez le champ ouvert. » (Save or cancel the open field.): the story cannot be approved with a half-edited part. A decided story (approved or sent) is read-only. A story set aside stays editable. If a change is refused (a field is empty or too short), the screen says « La story modifiée a été refusée : vérifiez qu'aucun champ n'est vide ou trop court. »

« Modifier » on René's card in the chat opens the story in the side panel with the title's pencil focused; the words are never edited in the card. René's estimate stays beside the PO's points; they travel with the story (see [The Plane preview](#the-plane-preview)) and, once the story is approved, they are its points in [Prioritization](/app/prioritization/).

## The checks

The « Contrôles » (Checks) block says « Ce que l'agent a vérifié avant de vous soumettre la story. » (What the agent checked before submitting the story to you.) It has three parts. The rules behind them are on [Stories: INVEST, estimate, approval](/method/stories/).

**« INVEST ».** René critiques the story against six criteria, shown as the letters I N V E S T: « Indépendante » (Independent), « Négociable » (Negotiable), « Porteuse de valeur » (Valuable), « Estimable », « Assez petite » (Small), « Testable ». Each criterion is « OK », « Fragile » or « KO », with René's reason and, when useful, a « Piste : » (a fix to try). A story with a KO criterion is revised, 2 times at most, then moves on. The verdict is code's: « Validée = aucun critère KO. Un critère fragile vous est signalé avec une piste, sans révision. » (Passed = no KO criterion. A fragile criterion is flagged to you with a fix, without revision.) The title of the block reads « Validée sans révision », « Validée après 1 révision » (or 2), or « Pas validée : au moins un critère reste KO. » / « Pas validée après 2 révisions : au moins un critère reste KO. »

**« Estimation ».** Points on the Fibonacci scale (1, 2, 3, 5, 8, 13, 21), « relative aux stories de référence » (relative to the reference stories). A table « Comparée aux stories de référence » has three columns, « Cette story est… », « Story de référence » and « Points »: for each reference story it says whether this one is « plus petite que » (smaller than), « comparable à » (comparable to) or « plus grosse que » (bigger than) it. Then « Ce qui fait le coût » (What drives the cost) names the areas that weigh: « Interface », « Serveur », « Données », « Intégration », « Inconnues ». Above 13 points the block says « Plus de 13 points : découpage suggéré » (Over 13 points: suggested split) and lists the suggested pieces, or « Aucun découpage proposé. » Code checks that the comparisons agree with the points before the estimate is accepted.

**« Preuves » (Evidence).** The customer feedback that backs the story, « N retours clients à l'appui. Cliquez pour lire. », each id opening the message in the side panel; « Aucune preuve. » when there is none.

When the PO has edited the words, the checks say they describe René's text: « Critiquée avant vos modifications : le verdict porte sur le texte rédigé par l'agent. » and « Estimée avant vos modifications. » The points stay. A check that fails never blocks the story: it arrives without that aid and says so: « La critique INVEST a échoué : la story vous arrive sans verdict. » or « L'estimation a échoué : la story vous arrive sans points. » If the last revision failed: « La dernière révision de l'agent a échoué : le verdict porte sur le texte affiché. » A story drafted before these checks existed says « Pas de critique INVEST pour cette story (rédigée avant ce contrôle). » or « Pas d'estimation pour cette story (rédigée avant ce contrôle). »

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: A story from draft to Plane
  accDescr: René drafts a story from a request, critiques it against the six INVEST criteria, revises it 2 times at most while a criterion is KO, then estimates it. The story waits for the PO. The PO edits the words and saves, which brings the story back to the review; approves, and only then a work item is created in Plane; regenerates, which restarts the drafting; or sets it aside, and takes it back later. Deleting can be undone.
  request[Request]
  draft[Draft the story]
  critique[Critique with INVEST]
  revise[Revise<br/>2 times at most]
  estimate[Estimate in points]
  review[The PO reviews]
  edit[The PO edits the words]
  aside[Set aside]
  plane[Work item in Plane]
  request --> draft --> critique
  critique -- a KO criterion --> revise --> critique
  critique -- passed or revisions used --> estimate --> review
  review -- approves --> plane
  review -- regenerates --> draft
  review -- edits --> edit -- saves --> review
  review -- sets aside --> aside -- takes back --> review
  class request src
  class draft,critique,revise,estimate step
  class review,edit,aside po
  class plane ext
```

<figcaption>René drafts, checks and estimates; the PO edits, sets aside or approves, and only the approval writes to Plane.</figcaption>
</figure>

## The decision

While a story waits, the decision bar sits at the foot of the reading pane, with the note « Rien ne part sans votre validation. » A story is approved once, and approval is the only door to Plane: no other screen and no tool of the assistant creates a work item.

| Control | What happens |
|---|---|
| « Valider et envoyer dans Plane » (Approve and send to Plane); « Envoi dans Plane… » while it works | The story, with the PO's edits and points, becomes one work item in Plane. The pane then shows « Envoyée dans Plane : CAD-<n> » with « Ouvrir dans Plane » and « Copie exportée : » followed by the key of the Markdown copy kept in storage. If Plane does not answer when the pane is read, it says « Plane ne répond pas : la référence et le lien s'afficheront à son retour. La story est bien envoyée. » |
| « Autres choix » (More choices) | Opens « Régénérer », « Laisser de côté » and « Supprimer », each with its hint. |
| « Régénérer » (Regenerate); « Nouvelle rédaction… » | « René la rédige à nouveau à partir des mêmes retours ; rien ne part d'ici là. » The new draft goes through the same checks and waits again. |
| « Laisser de côté » (Set aside) | « Elle reste dans Stories, « De côté » : reprenez-la quand vous voulez. » The story is kept, editable, and nothing goes to Plane. |
| « Reprendre » (Take back); « Reprise… » | On a story set aside: it comes back to « À valider ». |
| « Supprimer » (Delete); « Suppression… » | Deletes the story: « La story REQ-<n> est supprimée. » with « Annuler » to bring it back (hint: « Annulable depuis le fil ou Stories. »). A story approved or sent to Plane is not deleted: « Une story validée ou envoyée dans Plane ne se supprime pas. » If the story's request was deleted meanwhile, it cannot come back: « La story ne peut pas revenir : sa demande a été supprimée entre-temps. » |

A request can hold several stories, so a story set aside or deleted does not close its request: the PO can ask René for another. In a batch, the checkbox « Reprendre aussi les demandes dont vous avez laissé la story de côté » decides whether such requests are drafted again (skip reason « story laissée de côté »).

A second decision, from another tab or from the chat, is refused: « Cette story n'attend plus cette décision : elle a déjà été validée, laissée de côté ou envoyée. » A story that was not found says « Aucune story avec ce numéro. »

The work item carries the story's own id as its external id, so a sending that runs twice finds the item it already made instead of creating a second one. Once a story is approved, its points (René's estimate, or the PO's own points when they set some) are the Effort of its request in [Prioritization](/app/prioritization/). René can also propose these actions on a story in the chat, as cards the PO accepts ([Proposals](/assistant/proposals/)); the bug sheets use the same decision bar ([Bugs and bug sheets](/app/bugs/)).

## The Plane preview

Before approving, the card « Aperçu Plane » (Plane preview) shows exactly what Plane will receive: « Exactement ce que Plane recevra à la validation. Aucune citation client n'y part. » (Exactly what Plane will receive on approval. No customer quote goes there.)

| Field | What it holds |
|---|---|
| « Titre » | The story's title. |
| « Étiquettes » (Labels) | The label `rené` and the story's module. |
| « Priorité » (Priority) | From the request's MoSCoW category: « Urgente », « Haute », « Moyenne », « Basse » or « Aucune ». |
| « Parent » | The parent work item when the story is a sub-item of one already in the backlog: « Rédigée comme sous-élément de CAD-<n>, déjà au backlog. » |
| « Identifiant externe » (External id) | The story's own id, which prevents duplicates. |
| « Description » | The story, its criteria, out-of-scope, dependencies and open questions, the PO's points when they differ from René's estimate (« Points : 8, choisis par la PO. »), the estimate line, and a « Pourquoi » section: the problem, the needs in René's words and the feedback ids, each linking back to René. Never a customer quote. |

## When sending fails

When the approval succeeds but Plane does not answer, the story moves to « À renvoyer » with the state « Validée, envoi à reprendre ». The story page shows a warning, « Validée, mais l'envoi dans Plane a échoué. Rien n'a été créé en double : réessayez quand Plane répond. », the technical detail of the error, and the button « Réessayer l'envoi » (Send again; « Envoi… » while it works). A retry on a story that was already sent, or is not approved, is refused: « Cet envoi ne peut pas être repris : la story a déjà été envoyée, ou n'est pas validée. » Because the external id is the story's own, a retry never duplicates a work item.

## Statuses

A story is in one of these states, shown on its row and in its header:

| Badge | Meaning |
|---|---|
| « René rédige… » | René is drafting it now. |
| « À valider » | A draft paused at the review: waiting for the PO. (In the story's header: « Brouillon : attend votre décision ».) |
| « Validée, envoi à reprendre » | Approved, but sending to Plane failed. |
| « Validée, envoi en cours » | Approved; sending is under way. |
| « Envoyée » (« Envoyée dans Plane ») | Sent: a work item exists in Plane. |
| « De côté » | Set aside: kept in « De côté », editable, with « Reprendre » to bring it back. |
| « Supprimée » | Deleted: it leaves every list and « Annuler » brings it back for a moment. |

In the demo data, the story « Implémenter l'authentification unique via SAML » is sent with 8 points, and several drafts wait with their INVEST verdict « validée ».

## Related

- [Stories: INVEST, estimate, approval](/method/stories/): the checks, the revision loop and the approval rule in detail.
- [Drafting a story in chat](/assistant/stories-from-chat/): asking René for a story from the chat window.
- [Prioritization](/app/prioritization/): how the story's points feed the Effort of a request.
- [Requests](/app/requests/): the requests a story is drafted from.
- [The story graph](/core/stories/): how the drafting and the push are built.
