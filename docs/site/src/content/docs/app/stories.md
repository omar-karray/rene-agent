---
title: "Stories"
description: "How René drafts user stories, how the PO reviews, approves and sends them to Plane, and what to do when sending fails."
sidebar:
  order: 120
---

The « Stories » screen turns a request into a user story the team can build, and is the only place where a story is approved and sent to Plane. This page is for the PO: it lists the tabs, the two ways to have a story drafted, every field of a draft, the checks René runs on it, the three decisions, what Plane receives, and what to do when sending fails. Its subtitle states the contract: « Rédigées par René à partir d'une demande, vérifiées INVEST et estimées. Relisez, corrigez les mots, validez : rien ne part dans Plane sans votre validation. » (Drafted by René from a request, checked against INVEST and estimated. Review, fix the words, approve: nothing goes to Plane without your approval.)

A **story** is a user story drafted from a request (a feature that customers ask for, see [Requests](/app/requests/)): René writes it, checks it and estimates it, then it waits for the PO. The words of a draft are René's, set in violet with a chip that names the model and the run ([Reading a screen](/app/reading-a-screen/)); the points, the verdict and the counts are code's.

<img src="/screens/en/light/stories.png" alt="A story draft: the title, the As a / I want / so that fields, the acceptance criteria and the INVEST checks." class="dark:sl-hidden" loading="lazy" />
<img src="/screens/en/dark/stories.png" alt="A story draft: the title, the As a / I want / so that fields, the acceptance criteria and the INVEST checks." class="light:sl-hidden" loading="lazy" />

## The tabs

The list on the left has five tabs, one per question the PO asks. Each tab shows how many stories it holds.

| Tab | What it holds |
|---|---|
| « À valider » (To approve) | Drafts that wait for the PO's decision. Stories drafted together by one batch sit under a heading « Lot RUN-<n> · 5 stories » (Batch); stories drafted one at a time sit under « Rédigées une à une » (Drafted one by one). |
| « À renvoyer » (To send again) | Stories the PO approved but whose sending to Plane failed. |
| « Envoyées » (Sent) | Stories approved and sent to Plane. |
| « Rejetées » (Rejected) | Stories the PO rejected. |
| « Toutes » (All) | Every story. |

The screen opens on « À valider » when a draft waits, else on « À renvoyer » when a sending must be retried, else on « Toutes ». The list has five columns: « Story », « Demande » (the request, which opens in the side panel), « Statut », « Points » and « INVEST ». The INVEST column reads « validée » (passed), « à revoir » (to revisit) or « — » when there is no verdict; its tooltip says « INVEST validée : aucun critère bloquant », « INVEST à revoir : au moins un critère bloquant » or « Pas de verdict INVEST ». A title opens the story on its own page (`/stories/<id>`).

When a tab is empty, it says so:

| Tab | Empty text |
|---|---|
| « À valider » | « Aucune story n'attend votre validation. » |
| « À renvoyer » | « Aucun envoi dans Plane à reprendre. » |
| « Envoyées » | « Aucune story validée ou envoyée dans Plane pour l'instant. » |
| « Rejetées » | « Aucune story rejetée. » |
| « Toutes » | « Aucune story pour l'instant : choisissez une demande et faites rédiger la première. » |

## Drafting one story

The card « Une demande » (One request) on the right drafts a story for one request.

1. Open the list « Demande » (« Choisir une demande… », Pick a request…) and pick a feature request. A bug is listed but cannot be picked: it reads « bug, en triage : pas de story » (bug, in triage: no story), because a bug goes through severity triage and never becomes a user story ([Bug triage](/method/bug-triage/)).
2. The card shows the request's description, the backlog item it matches if there is one, and a link to its evidence.
3. Click « Rédiger la story » (Draft the story). While it runs the button reads « Rédaction en cours… ».

The hint under the button says what happens and what does not: « Rédaction, critique INVEST, révision si besoin, estimation : 3 à 7 appels au modèle, environ une minute. Rien n'est écrit dans Plane à cette étape. » (Drafting, INVEST critique, revision if needed, estimate: 3 to 7 model calls, about a minute. Nothing is written to Plane at this step.)

While René works, a note names the four steps « Rédaction », « critique INVEST », « révision si besoin » and « estimation », counts the elapsed time (« 12 s écoulées ») and says that the run takes about a minute on the self-hosted model, up to two when the critique asks for revisions. The steps run on the server: the story opens as soon as it is ready. A request that already has a draft waiting gets that draft, not a second one.

Three shortcuts lead to the same card. « Rédiger la story » in a request's side panel opens the screen with the request picked (`?draft=<id>`); drafting starts only when the PO clicks. René can draft one from the chat ([Drafting a story in chat](/assistant/stories-from-chat/)). A batch drafts several (next section).

Drafting fails with a message when the request is a bug (« Cette demande est un bug : elle part en triage par gravité, pas en user story. ») or does not exist or has no evidence (« Cette demande n'existe plus, ou n'a aucune preuve. »).

## Drafting the first five

The card « Rédiger les premières du plan » (Draft the first ones of the plan) drafts the top features of the plan in the background. Its hint says: the first features of the plan, in the horizon; René skips bugs, requests that already have a story and requests already in the backlog; each story then waits for the PO's approval, one by one.

- « Nombre de demandes » (Number of requests): 1 to 20, 5 by default.
- A checkbox, « Reprendre aussi les demandes dont vous avez rejeté la story » (Also take again the requests whose story you rejected).
- The button « Rédiger les 5 premières » (the number follows the field); « Lancement… » while it starts.

While the batch runs, a progress line reads « Rédaction en cours : 2 sur 5 » (a skipped request does not count as drafted: the batch moves to the next request of the plan). The report is titled « Lot RUN-<n> · en cours » (statuses: « en cours », « terminé », « en échec », « arrêté ») with a summary such as « 3 rédigées · 2 sautées · 0 en échec ». One line per request shows its plan position (« n° 3 », or « hors plan »), its title, and an outcome badge: « Rédigée » (with a link to its story), « Sautée » or « Échec » (with the technical detail).

A request is skipped for one reason, shown on its line:

| Reason shown | Meaning |
|---|---|
| « bug : triage par gravité » | A bug has no story. |
| « déjà une story » | The request already has a story. |
| « déjà dans le backlog : CAD-<n> » | The request is already a work item in Plane. |
| « story rejetée » | The PO rejected its story, and the checkbox is off. |
| « rédaction déjà en cours » | Another draft of this request is running. |

Without any request handled, the report says « Aucune demande traitée pour l'instant. » Only one batch, prioritization or analysis runs at a time: starting one while another runs shows « Un lot, une priorisation ou une analyse est déjà en cours : attendez qu'il se termine. » The report is followed live and survives a page reload; if tracking is lost it says « Le suivi de ce lot ne répond plus : rechargez la page dans un moment. » When the batch ends, its stories wait in « À valider ».

## Reading a draft

A story opens on its own page, or in the side panel when opened from another screen ([The side panel](/app/side-panel/)). It has the same content in both. In reading order:

1. **The state** as a badge and a link to the request. A story drafted as a sub-item of an existing work item also links its parent story (« Story parente »).
2. **The basis**, which says why the story exists:
   - « Problème traité » (Problem addressed): the problem of the theme the story solves, in violet, with « problème 1 sur 3 du thème » (problem 1 of 3 of the theme).
   - « Les besoins derrière la story » (The needs behind the story): René's statement of each need, then the customer's words (« Le client ») quoted under it, each with its feedback id that opens the message. Counts sit beside the heading (feedback and accounts, then the segments). When feedback arrived after the draft, a line says « 2 nouveaux retours depuis la rédaction » (2 new feedback since the draft). A story drafted before its needs were cited says « Story rédigée avant que les besoins soient cités : ses preuves sont dans les contrôles. »
   - The request's place in the plan when the story was drafted (« n° 3 du plan (RUN-<n>) quand elle a été rédigée »), then « Dans le plan aujourd'hui » (In the plan today) with the current position, MoSCoW category and the same factor chips as [Prioritization](/app/prioritization/).
3. **The words**, editable (next list).
4. **The checks**, beside the words on a wide screen, below them on the side panel.
5. **The Plane preview** and **the decision** (while the story waits).

The editable fields, each marked « modifié » (edited) once changed:

- « Titre » (Title).
- The sentence « En tant que » … « je veux » … « afin que » … (As a … I want … so that …).
- « Critères d'acceptation » (Acceptance criteria): 2 to 6 criteria (« Entre 2 et 6 critères. »), each numbered « Critère 1 » and made of « Étant donné » (Given), « quand » (when) and « alors » (then). « Ajouter un critère » adds one, « Retirer » removes one, within the bounds.
- « Hors périmètre » (Out of scope), « Dépendances » (Dependencies), « Questions ouvertes » (Open questions): lists of up to 5 lines; « Ajouter » adds a line; an empty list reads « Aucun. ».

« Persona » is shown and never edited, and the evidence cannot be edited either: « La persona et les preuves ne se modifient pas : vous corrigez les mots, pas les preuves. » (The persona and the evidence cannot be edited: you edit the words, not the proof.) Above the words, the chip names the model and the run, with « Brouillon écrit par le modèle : relisez-le et corrigez-le avant de valider. » Once the PO changes anything the line turns to « Modifiée : vos corrections partiront avec la validation. » (Edited: your changes will be sent with the approval.) A decided story is read-only. If a change is refused (a field is empty or too short) the screen says « La story modifiée a été refusée : vérifiez qu'aucun champ n'est vide ou trop court. »

## The checks

The « Contrôles » (Checks) block says « Ce que l'agent a vérifié avant de vous soumettre la story. » (What the agent checked before submitting the story to you.) It has three parts. The rules behind them are on [Stories: INVEST, estimate, approval](/method/stories/).

**« INVEST ».** René critiques the story against six criteria, shown as the letters I N V E S T: « Indépendante » (Independent), « Négociable » (Negotiable), « Porteuse de valeur » (Valuable), « Estimable », « Assez petite » (Small), « Testable ». Each criterion is « OK », « Fragile » or « KO », with René's reason and, when useful, a « Piste : » (a fix to try). A story with a KO criterion is revised, 2 times at most, then moves on. The verdict is code's: « Validée = aucun critère KO. Un critère fragile vous est signalé avec une piste, sans révision. » (Passed = no KO criterion. A fragile criterion is flagged to you with a fix, without revision.) The title of the block reads « Validée sans révision », « Validée après 1 révision » (or 2), or « Pas validée : au moins un critère reste KO. » / « Pas validée après 2 révisions : au moins un critère reste KO. »

**« Estimation ».** Points on the Fibonacci scale (1, 2, 3, 5, 8, 13, 21), « relative aux stories de référence » (relative to the reference stories). A table « Comparée aux stories de référence » has three columns, « Cette story est… », « Story de référence » and « Points »: for each reference story it says whether this one is « plus petite que » (smaller than), « comparable à » (comparable to) or « plus grosse que » (bigger than) it. Then « Ce qui fait le coût » (What drives the cost) names the areas that weigh: « Interface », « Serveur », « Données », « Intégration », « Inconnues ». Above 13 points the block says « Plus de 13 points : découpage suggéré » (Over 13 points: suggested split) and lists the suggested pieces, or « Aucun découpage proposé. » Code checks that the comparisons agree with the points before the estimate is accepted.

**« Preuves » (Evidence).** The customer feedback that backs the story, « N retours clients à l'appui. Cliquez pour lire. », each id opening the message in the side panel; « Aucune preuve. » when there is none.

When the PO has edited the words, the checks say they describe René's text: « Critiquée avant vos modifications : le verdict porte sur le texte rédigé par l'agent. » and « Estimée avant vos modifications. » The points stay. A check that fails never blocks the story: it arrives without that aid and says so: « La critique INVEST a échoué : la story vous arrive sans verdict. » or « L'estimation a échoué : la story vous arrive sans points. » If the last revision failed: « La dernière révision de l'agent a échoué : le verdict porte sur le texte affiché. » A story drafted before these checks existed says « Pas de critique INVEST pour cette story (rédigée avant ce contrôle). » or « Pas d'estimation pour cette story (rédigée avant ce contrôle). »

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: A story from draft to Plane
  accDescr: René drafts a story from a request, critiques it against the six INVEST criteria, revises it 2 times at most while a criterion is KO, then estimates it. The story waits for the PO. The PO approves, and only then a work item is created in Plane; or regenerates, which restarts the drafting; or rejects, and nothing is sent.
  request[Request]
  draft[Draft the story]
  critique[Critique with INVEST]
  revise[Revise<br/>2 times at most]
  estimate[Estimate in points]
  review[The PO reviews<br/>and edits the words]
  plane[Work item in Plane]
  request --> draft --> critique
  critique -- a KO criterion --> revise --> critique
  critique -- passed or revisions used --> estimate --> review
  review -- approves --> plane
  review -- regenerates --> draft
  class request src
  class draft,critique,revise,estimate step
  class review po
  class plane ext
```

<figcaption>René drafts, checks and estimates; the story then waits, and only the PO's approval writes to Plane.</figcaption>
</figure>

## The decision

While a story waits, three buttons sit under it. A story is decided once, and approval is the only door to Plane: no other screen and no tool of the assistant creates a work item.

| Button | What happens |
|---|---|
| « Valider et envoyer dans Plane » (Approve and send to Plane); « Envoi dans Plane… » while it works | The story, with the PO's edits, becomes one work item in Plane. The screen then shows « Envoyée dans Plane : CAD-<n> » with a link to the item and « Copie exportée : » followed by the key of the Markdown copy kept in storage. |
| « Régénérer » (Regenerate); « Nouvelle rédaction… » | René drafts again from the same request, through the same checks; the new draft waits again. |
| « Rejeter » (Reject); « Rejet… » | « Story rejetée : rien n'a été envoyé dans Plane. » |

A second decision, from another tab or from the chat, is refused: « Cette story n'attend plus de décision : elle a déjà été validée, rejetée ou envoyée. » A story that was not found says « Aucune story avec ce numéro. »

The pause is real: the story's workflow stops at an `interrupt()` after the estimate and resumes only on the PO's answer. The paused story is saved in the database, so it survives a restart. The work item carries the story's own id as its external id, so a sending that runs twice finds the item it already made instead of creating a second one. Once a request has an estimated story, the story's points replace René's T-shirt size as that request's Effort in [Prioritization](/app/prioritization/).

## The Plane preview

Before approving, the card « Aperçu Plane » (Plane preview) shows exactly what Plane will receive: « Exactement ce que Plane recevra à la validation. Aucune citation client n'y part. » (Exactly what Plane will receive on approval. No customer quote goes there.)

| Field | What it holds |
|---|---|
| « Titre » | The story's title. |
| « Étiquettes » (Labels) | The label `rené` and the story's module. |
| « Priorité » (Priority) | From the request's MoSCoW category: « Urgente », « Haute », « Moyenne », « Basse » or « Aucune ». |
| « Parent » | The parent work item when the story is a sub-item of one already in the backlog: « Rédigée comme sous-élément de CAD-<n>, déjà au backlog. » |
| « Identifiant externe » (External id) | The story's own id, which prevents duplicates. |
| « Description » | The story, its criteria, out-of-scope, dependencies and open questions, the estimate line, and a « Pourquoi » section: the problem, the needs in René's words and the feedback ids, each linking back to René. Never a customer quote. |

## When sending fails

When the approval succeeds but Plane does not answer, the story moves to « À renvoyer » with the state « Validée, envoi à reprendre ». The story page shows a warning, « Validée, mais l'envoi dans Plane a échoué. Rien n'a été créé en double : réessayez quand Plane répond. », the technical detail of the error, and the button « Réessayer l'envoi » (Send again; « Envoi… » while it works). A retry on a story that was already sent, or is not approved, is refused: « Cet envoi ne peut pas être repris : la story a déjà été envoyée, ou n'est pas validée. » Because the external id is the story's own, a retry never duplicates a work item.

## Statuses

A story is in one of these states:

| Badge | Meaning |
|---|---|
| « À valider » | A draft paused at the review: waiting for the PO. (In the story's header: « Brouillon : attend votre décision ».) |
| « Brouillon » | A draft that is not paused at the review. |
| « Validée, envoi à reprendre » | Approved, but sending to Plane failed. |
| « Validée » | Approved; sending is under way. |
| « Envoyée » (« Envoyée dans Plane ») | Sent: a work item exists in Plane. |
| « Rejetée » | Rejected: nothing was sent. |

In the demo data, the story « Implémenter l'authentification unique via SAML » is sent with 8 points, and several drafts wait with their INVEST verdict « validée ».

## Related

- [Stories: INVEST, estimate, approval](/method/stories/): the checks, the revision loop and the approval rule in detail.
- [Drafting a story in chat](/assistant/stories-from-chat/): asking René for a story from the chat window.
- [Prioritization](/app/prioritization/): how the story's points feed the Effort of a request.
- [Requests](/app/requests/): the requests a story is drafted from.
- [The story graph](/core/stories/): how the drafting and the push are built.
