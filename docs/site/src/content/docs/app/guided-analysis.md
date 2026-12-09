---
title: "Guided analysis"
description: "How René places new feedback one item at a time while the PO decides, from Flux or from the chat."
sidebar:
  order: 60
---

Guided analysis is the way to place new feedback one at a time while the PO decides each step. It answers: how do I take in the feedback that arrived since the last analysis without running a whole analysis? This page is for the PO. René reads one feedback, extracts its needs, checks them against the documentation and proposes where each need goes; the PO answers each proposal. The same session runs in two places, the « Flux » screen and René's chat.

A **feedback** (« retour ») is one message from a customer. A **need** (« besoin ») is one thing a feedback asks for. A **request** (« demande ») is a feature or a bug that needs ask for. A **theme** (« thème ») is a group of related requests.

<!-- screen: app-guided-panel.png -->

## What guided analysis is

Guided analysis takes the feedback René has never read, oldest first, and handles them in a queue; a session started on a feedback that just arrived (« Recevoir un retour client » on Flux) takes that one first. For each feedback René reads the needs it expresses, checks each need against the documentation (it may already exist, be shipped, be a known limit, be a defect or be new) and proposes a placement: put the need in an existing request, or in a new request that René writes from the feedback. Every proposal is a card, and nothing changes before the PO decides.

Guided analysis **places needs on requests**. It does not make themes: a new request is not given a theme by it; a full analysis run does that. [Analysis](/app/analysis/) explains the themes and how a full run is followed.

Code drives the session, not the model. The queue, the order, the counters and the decisions are code; René reads, grounds and writes. The queue is fixed when the session starts: a feedback that arrives meanwhile waits for the next session. A feedback whose reading the PO froze by an earlier decision is not unread and is not queued.

## Starting and resuming

**From Flux.** The panel opens in the right-hand pane of [Flux](/app/flux/), in place of the backlog, in two ways. After « Recevoir un retour client » (Receive a customer feedback), once the new feedback has been read, the panel opens and the session starts by itself on that feedback, as if the PO had pressed « Commencer »: René reads it first, then the other unread feedback, oldest first ([Receiving a customer feedback](/app/flux/#receiving-a-customer-feedback)). While a session waits for the PO, the header's button reads « Reprendre l'analyse » (Resume the analysis) and opens it. The panel's title is « Analyser avec René ». It starts with an introduction (« René lit un à un les retours pas encore lus, puis propose où ranger chacun de leurs besoins : dans une demande existante, ou dans une nouvelle demande qu'il rédige. Chaque proposition attend votre décision ; rien ne change sans vous. »), then the count of unread feedback (« 3 retours pas encore lus. » or « Tous les retours sont lus. ») and the button « Commencer ». When a session has finished and new feedback has arrived, the button reads « Analyser les nouveaux retours ». The cross of the panel, « Fermer le panneau », closes it (hover: « La session reste où elle en est : rouvrez le panneau pour la reprendre. »); the session stays where it is and reopening the panel resumes it. While the session loads, the panel says « Chargement de la session… ».

**From the chat.** The command `/analyser` starts the same session in René's chat ([/analyser: analyse new feedback](/assistant/skill-analyser/)). The session is shared: a step taken in the chat refreshes the panel, and the other way round. There is one session, not two.

**Pausing.** A session waits on a proposal, or it is paused. The panel and the chat say why, with one of these sentences:

| Reason | What the screen says |
|---|---|
| The PO paused it | « Session arrêtée. « Reprendre » revient où vous en étiez. » |
| The model server stopped answering | « Le serveur du modèle ne répond plus. « Reprendre » relit le même retour quand il répond. » |
| Several feedback in a row had nothing to propose | « René a passé quelques retours sans rien à proposer. « Reprendre » continue la file. » (the panel resumes this pause by itself, unless the PO asked to stop) |

The button « Reprendre » continues from where the session stopped. If another analysis is running, the panel says « Une analyse est déjà en cours : attendez qu'elle se termine. »

## One step

A step runs, then waits for the PO. While René works, the panel says « René lit le retour et prépare sa proposition… » and, under it, « Lecture, besoins, puis rangement : quelques appels au modèle. » A button « Arrêter après ce retour » stops the session at the end of the feedback in progress (« La session s'arrêtera après ce retour. »).

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: One step of the guided analysis
  accDescr: The session picks the next unread feedback, René reads its needs and checks them against the documentation, then proposes where each need goes. The PO decides each proposal; the decision is applied, and the session moves to the next proposal or the next feedback.
  pick[Pick the next feedback]
  read[Read the needs]
  ground[Ground the needs]
  place[Propose a placement]
  decide[The PO decides]
  apply[Apply the change]
  pick --> read --> ground --> place --> decide --> apply
  apply --> pick
  class pick,apply step
  class read,ground,place step
  class decide po
```

<figcaption>René proposes; the session waits at the amber step for the PO’s answer.</figcaption>
</figure>

While a proposal waits, the panel shows, from top to bottom:

- **Progress**: « Retour 3 sur 5 » with a thin bar (« Avancement de la file »), and the counter of the panel header, « n retours restants ».
- **« Retour en cours »**: the feedback being analysed, as a chip that opens it in the [side panel](/app/side-panel/), and « Proposition 1 sur 2 » when one feedback leads to several proposals.
- **Notes**, said rather than hidden:
  - « Lecture invalide deux fois : ce retour reste non lu. »
  - « Rien à ranger : ce retour n'exprime aucune demande. »
  - « Retour signalé (consigne suspecte) : René ne rédige rien à partir de ses mots. »
  - « Ses besoins ne rejoignent aucune demande existante : ils restent ouverts. »
  - « Une demande complétée par le code : le modèle n'a pas répondu deux fois. »
- **The proposal card.** Its title says the kind: « Proposition de rattachement » (a need goes into an existing request) or « Proposition de nouvelle demande » (a request René writes: its « Titre », its « Description », and « Le besoin qu'elle rangera » or « Les n besoins qu'elle rangera »). The card shows « Avant » and « Après » and the words in violet, written by René. Three choices: « Appliquer », « Modifier » (change the title of a new request: the field « Titre à appliquer » then « Valider »; the title must not be empty, too long or the proposed one) and « Ignorer ».
- **Two side buttons**: « Passer ce retour » (hover text: « Ignore cette proposition et les suivantes de ce retour : ses besoins restent ouverts. ») and « Arrêter » (« La session s'arrête ici, la proposition reste en attente : « Reprendre » y revient. »).

Under the step, « Vos décisions » counts the outcomes of the session: « appliquée », « modifiée », « ignorée », « passée » and « périmée » (stale: the analysis changed under the proposal, so nothing was applied). « Retours vus » lists the feedback already handled with the number of proposals each led to (« aucune proposition », « 1 proposition »).

**In the chat**, the step appears as a card titled « Analyse guidée » with the same progress, chip, notes and proposal card. The PO answers with the card's buttons, with « oui » or « non », or with the buttons « Passer », « Arrêter » and « Reprendre ». The thread repeats the answer (« Appliquer », « Modifier : « … » », « Ignorer », « Passer ») and confirms what it did: « Proposition appliquée. », « Proposition appliquée avec votre titre. », « Proposition ignorée. » or « Retour passé : ses besoins restent ouverts. » Code refuses an answer that does not fit, and says why: « Cette proposition n'est plus celle à l'écran : la session a avancé (depuis Flux ou un autre message). Voici où elle en est. », « Aucune proposition n'attend votre décision. », « La session n'est pas en pause : rien à reprendre. », « Une analyse est déjà en cours : réessayez quand elle sera terminée. », « Titre refusé, rien n'a changé : … » (« le titre est vide. », « le titre est trop long. », « le titre est celui proposé. », « cette proposition n'a pas de titre à modifier. ») or « L'analyse guidée n'est pas disponible ici. » While René works on a turn, the thread shows his state: « En attente du modèle : il termine une autre demande… », « Réflexion… », « Consultation des données… », « Rédaction de la réponse… » and « Vérification des chiffres… ».

## What a decision changes

An answer of « Appliquer » (or « Modifier » then « Valider ») writes a change in the PO's change log: a **placement** (« Rattachement ») when a need joins an existing request, or a **new request** (« Nouvelle demande ») when René's request is created. The change is attributed to René, accepted by the PO, and made from the screen or the chat. Three properties follow:

- It **holds**. A later analysis leaves the placed need where it is, and "Reset analysis" in the console keeps it unless the reset is told to forget the PO's decisions ([What a re-analysis keeps](/app/changing-the-analysis/#what-a-re-analysis-keeps)).
- It is **undoable**. The request's history lists it with « Annuler » ([Changing the analysis](/app/changing-the-analysis/#undo)).
- It is **checked at the last moment**. If the analysis changed between the proposal and the decision, the proposal is « périmée » and nothing is applied.

« Ignorer » changes nothing: the need stays open and the next analysis can place it.

## When the queue is empty

When no feedback is unread, the panel says « Tous les retours sont lus. » and the chat says « Aucun retour à analyser : tous sont déjà lus. ». When the session has read the whole queue, it says « La file est terminée : chaque retour a été lu. » with the tally of the decisions. In the demo data, the last session took 5 feedback and applied 2 proposals; 3 feedback stayed unread because their reading failed twice (« Lecture invalide deux fois : ce retour reste non lu. »).

## Related

- [/analyser: analyse new feedback](/assistant/skill-analyser/): the same session in René's chat.
- [Flux](/app/flux/): the screen where the panel opens.
- [Changing the analysis](/app/changing-the-analysis/): undo, history and what a reset keeps.
- [From feedback to themes](/method/understanding-feedback/): how needs are read, grounded and placed.
