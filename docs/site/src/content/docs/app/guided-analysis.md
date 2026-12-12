---
title: "Guided analysis"
description: "How René places new feedback one item at a time in the chat while the PO decides, and the ways to start it."
sidebar:
  order: 60
---

Guided analysis is the way to place new feedback one at a time while the PO decides each step. It answers: how do I take in the feedback that arrived since the last analysis without running a whole analysis? This page is for the PO. René reads one feedback, extracts its needs, checks them against the documentation and proposes where each need goes; the PO answers each proposal. The session runs in René's chat.

A **feedback** (« retour ») is one message from a customer. A **need** (« besoin ») is one thing a feedback asks for. A **request** (« demande ») is a feature or a bug that needs ask for. A **theme** (« thème ») is a group of related requests.

## What guided analysis is

Guided analysis takes the feedback René has never read, oldest first, and handles them in a queue; a session started on a given feedback (`/analyser FB-412`, or « Recevoir un retour client » on Flux) takes that one first. For each feedback René reads the needs it expresses, checks each need against the documentation (it may already exist, be shipped, be a known limit, be a defect or be new) and proposes a placement: put the need in an existing request, or in a new request that René writes from the feedback. Every proposal is a card, and nothing changes before the PO decides.

Guided analysis **places needs on requests**. It does not make themes: a new request is not given a theme by it; a full analysis run does that. [Analysis](/app/analysis/) explains the themes and how a full run is followed.

Code drives the session, not the model. The queue, the order, the counters and the decisions are code; René reads, grounds and writes. A feedback that arrives during a session joins its queue: René takes it when he reaches the end of the queue, after the feedback already in it. One already in the queue is never taken twice, so a reading that failed does not come back in the same session. A feedback whose reading the PO froze by an earlier decision is not unread and is not queued.

## Starting and resuming

The session lives in René's chat; there is one session at a time. Four entry points lead to it:

- **`/analyser`** starts the session, resumes it when it is paused, or shows the proposal that waits ([/analyser: analyse new feedback](/assistant/skill-analyser/)).
- **`/analyser FB-412`** (a feedback key) starts a new session on that feedback first, when it is unread; René then goes on with the other unread feedback, oldest first. When a session already waits, the command shows the waiting session as before: the key does not jump the queue.
- **« Recevoir un retour client »** on [Flux](/app/flux/) writes one fictional feedback; once the PO has sent it and René has read it, René's chat opens and sends `/analyser FB-<n>` by itself, for the new feedback ([Receiving a customer feedback](/app/flux/#receiving-a-customer-feedback)). If an answer is still streaming in the chat at that moment, the command is put in the composer for the PO to send.

**Pausing.** A session waits on a proposal, or it is paused. The chat says why, with one of these sentences:

| Reason | What the chat says |
|---|---|
| The PO paused it | « Session arrêtée. « Reprendre » revient où vous en étiez. » |
| The model server stopped answering | « Le serveur du modèle ne répond plus. « Reprendre » relit le même retour quand il répond. » |
| Several feedback in a row had nothing to propose | « René a passé quelques retours sans rien à proposer. « Reprendre » continue la file. » (in the chat, code resumes this pause by itself, a few times per message) |

The button « Reprendre » continues from where the session stopped. If another run is going on, the chat names it, for instance « L'analyse des retours est en cours. Réessayez dans un instant, quand elle sera terminée. » or « Le classement est en cours de calcul. Réessayez dans un instant, quand il sera terminé. »

## One step

A step runs, then waits for the PO. In the chat it appears as a block drawn by code, with the same elements each time; [/analyser: analyse new feedback](/assistant/skill-analyser/) describes it in detail.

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

A step shows:

- **Progress**: « Retour 3 sur 5 » with the feedback's chip, which opens it in the [side panel](/app/side-panel/), and « Proposition 1 sur 2 » when one feedback leads to several proposals.
- **Notes**, said rather than hidden:
  - « Lecture invalide deux fois : ce retour reste non lu. »
  - « Rien à ranger : ce retour n'exprime aucune demande. »
  - « Retour signalé (consigne suspecte) : René ne rédige rien à partir de ses mots. »
  - « Ses besoins ne rejoignent aucune demande existante : ils restent ouverts. »
  - « Une demande complétée par le code : le modèle n'a pas répondu deux fois. »
- **The proposal card.** Its title says the kind: « Proposition de rattachement » (a need goes into an existing request) or « Proposition de nouvelle demande » (a request René writes: its « Titre », its « Description », and « Le besoin qu'elle rangera » or « Les n besoins qu'elle rangera »). The card shows « Avant » and « Après » and the words in violet, written by René. Three choices: « Appliquer », « Modifier » (change the title of a new request: the field « Titre à appliquer » then « Valider »; the title must not be empty, too long or the proposed one) and « Ignorer ».
- **Side buttons**: « Passer » (ignore this proposal and the following ones of the same feedback: its needs stay open), « Arrêter » (the session stops here and the proposal stays waiting) and « Reprendre ».

The PO answers with the card's buttons, with « oui » or « non », or with the buttons « Passer », « Arrêter » and « Reprendre ». The thread repeats the answer (« Appliquer », « Modifier : « … » », « Ignorer », « Passer ») and confirms what it did: « Proposition appliquée. », « Proposition appliquée avec votre titre. », « Proposition ignorée. » or « Retour passé : ses besoins restent ouverts. » Code refuses an answer that does not fit, and says why: « Cette proposition n'est plus celle à l'écran : la session a avancé (depuis Flux ou un autre message). Voici où elle en est. », « Aucune proposition n'attend votre décision. », « La session n'est pas en pause : rien à reprendre. », « Une étape de l'analyse est déjà en cours (ici, dans le panneau de Flux ou ailleurs). Réessayez dans un instant, quand elle sera terminée. », « Titre refusé, rien n'a changé : … » (« le titre est vide. », « le titre est trop long. », « le titre est celui proposé. », « cette proposition n'a pas de titre à modifier. ») or « L'analyse guidée n'est pas disponible ici. » While René works on a turn, the thread shows his state: « En attente du modèle : il termine une autre demande… », « Réflexion… », « Consultation des données… », « Rédaction de la réponse… » and « Vérification des chiffres… ».

When the session ends, « Vos décisions » counts the outcomes: « appliquée », « modifiée », « ignorée », « passée » and « périmée » (stale: the analysis changed under the proposal, so nothing was applied).

## What a decision changes

An answer of « Appliquer » (or « Modifier » then « Valider ») writes a change in the PO's change log: a **placement** (« Rattachement ») when a need joins an existing request, or a **new request** (« Nouvelle demande ») when René's request is created. The change is attributed to René, accepted by the PO, and made from the chat. Three properties follow:

- It **holds**. A later analysis leaves the placed need where it is, and "Reset analysis" in the console keeps it unless the reset is told to forget the PO's decisions ([What a re-analysis keeps](/app/changing-the-analysis/#what-a-re-analysis-keeps)).
- It is **undoable**. The request's history lists it with « Annuler » ([Changing the analysis](/app/changing-the-analysis/#undo)).
- It is **checked at the last moment**. If the analysis changed between the proposal and the decision, the proposal is « périmée » and nothing is applied.

« Ignorer » changes nothing: the need stays open and the next analysis can place it.

## When the queue is empty

When no feedback is unread, the chat says « Aucun retour à analyser : tous sont déjà lus. ». When the session has read the whole queue, it says « La file est terminée : chaque retour a été lu. » with the tally of the decisions. In the demo data, the last session took 5 feedback and applied 2 proposals; 3 feedback stayed unread because their reading failed twice (« Lecture invalide deux fois : ce retour reste non lu. »).

## Related

- [/analyser: analyse new feedback](/assistant/skill-analyser/): the session in René's chat, step by step.
- [Flux](/app/flux/): « Recevoir un retour client ».
- [Changing the analysis](/app/changing-the-analysis/): undo, history and what a reset keeps.
- [From feedback to themes](/method/understanding-feedback/): how needs are read, grounded and placed.
