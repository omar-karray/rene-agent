---
title: "/analyser: analyse new feedback"
description: "How the /analyser skill walks through new feedback in the chat."
sidebar:
  order: 70
---

The `/analyser` skill (« Analyser les retours », Analyse the feedback) runs the guided analysis from the chat: René reads the feedback not yet read, one item at a time, and proposes where each need goes. This page is for the Product Owner (PO) who prefers to do it in the conversation rather than leaving it to a full analysis run.

## What /analyser does

Typing `/analyser` opens the guided analysis; the session runs here, in the chat, and there is one session at a time. See [Guided analysis](/app/guided-analysis/) for what the analysis reads and what a decision changes.

- If no session is running, the command starts one.
- If the session is stopped, the command resumes it.
- If a proposal already waits, the command shows it again.
- `/analyser FB-412` (a feedback key) starts a new session on that feedback first, when it is unread; René then goes on with the other unread feedback, oldest first. If a session already waits, the command shows that session as before: the key does not jump the queue.

« Flux » sends the command for the PO. After « Recevoir un retour client » (Receive a customer feedback), once the new feedback has been read, René's chat opens and sends `/analyser FB-<n>` by itself; if an answer is still streaming at that moment, the command is put in the composer for the PO to send. While a session runs, `/analyser FB-<n>` does not start another: the feedback joins the running session's queue, and René takes it at the queue's end. See [Flux](/app/flux/#receiving-a-customer-feedback).

Code leads the analysis, not the model. Code reads the next feedback item, proposes where each of its needs goes (into an existing request, or into a new request written from the feedback) and waits for the PO. A step run from the chat makes no call to René's model for the decision itself. René answers only the questions the PO asks between two decisions.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: A step of /analyser
  accDescr: Code reads the next unread feedback and proposes a placement for each need. The PO decides on the card. René answers questions between two decisions without moving the session.
  next[Next unread feedback]
  propose[Propose where each need goes]
  decide[The PO decides]
  apply[Apply or ignore]
  ask[René answers a question]
  next --> propose --> decide --> apply --> next
  decide -.-> ask -.-> decide
  class next src
  class propose,apply,ask step
  class decide po
```

<figcaption>Code advances the session; the PO decides each proposal; questions never move it.</figcaption>
</figure>

## A step in chat

A step appears in the thread as a block drawn by code, in neutral ink (not violet): it carries no model chip because code wrote it. The card inside it keeps René's words violet, as everywhere.

A step shows, in order:

1. What the PO's last answer did, or why it was refused (see below).
2. Where the session stands: « Retour 2 sur 5 » (Feedback 2 of 5) with the feedback's chip, and « Proposition 1 sur 2 » (Proposal 1 of 2) when one feedback item makes several proposals.
3. The notes of the step, such as « Rien à ranger : ce retour n'exprime aucune demande. » (Nothing to place: this feedback expresses no request.) or « Retour signalé (consigne suspecte) : René ne rédige rien à partir de ses mots. » (Flagged feedback: René writes nothing from its words.)
4. The proposal card, with its buttons « Appliquer » (Apply), « Modifier » (Edit, to change the title of a new request before applying) and « Ignorer » (Ignore), and the buttons « Passer » (Skip) and « Arrêter » (Stop).

The PO answers in one of three ways, all read by code and never by the model:

- **A button** on the card. The button names the proposal it answers; a click on a card that is not the one on screen now is refused.
- **A typed answer.** Inside the skill, a message that is exactly « oui » applies the proposal and « non » ignores it. The words « passer », « arrêter » and « reprendre » do what the buttons do.
- **A question.** Any other message is a question for René, who answers with his reading tools (reading an object, listing, searching) and ends by saying that the proposal still waits for a decision. A question never moves the session.

When the queue ends, the step says « La file est terminée : chaque retour a été lu. » (The queue is finished: every feedback item has been read) with the tally, « Vos décisions » (Your decisions): applied, edited, ignored, skipped, stale. When nothing is unread it says « Aucun retour à analyser : tous sont déjà lus. » (No feedback to analyse: all are already read.)

### When a step is refused

Code says why a step did nothing instead of ignoring it.

| Message | Cause |
|---|---|
| « Cette proposition n'est plus celle à l'écran : la session a avancé (depuis Flux ou un autre message). Voici où elle en est. » | The card clicked is not the proposal the session holds now; the chat shows the current one. |
| « Aucune proposition n'attend votre décision. » | A decision with nothing waiting. |
| « La session n'est pas en pause : rien à reprendre. » | « Reprendre » while the session is not stopped. |
| « Une étape de l'analyse est déjà en cours (ici, dans le panneau de Flux ou ailleurs). Réessayez dans un instant, quand elle sera terminée. » | Another step of a guided session is running. |
| « L'analyse des retours est en cours. Réessayez dans un instant, quand elle sera terminée. » | A full analysis run is going on. |
| « Le classement est en cours de calcul. Réessayez dans un instant, quand il sera terminé. » | A prioritization run is going on. |
| « Une remise à zéro de l'analyse est en cours. Réessayez quand elle sera terminée. » | A reset of the analysis is going on. |
| « Des stories sont en cours de rédaction. Réessayez dans un instant, quand elles seront prêtes. » | A batch of stories is being drafted. |
| « Titre refusé, rien n'a changé : » followed by the reason | The new title is empty, too long, or the one proposed. |
| « L'analyse guidée n'est pas disponible ici. » | No guided session is available. |

## Stopping and resuming

« Arrêter » stops the session at the current proposal, which stays waiting; « Reprendre » (Resume) continues from there. A session also pauses by itself, and the step says why:

- « Session arrêtée. « Reprendre » revient où vous en étiez. » when the PO stopped it.
- « Le serveur du modèle ne répond plus. « Reprendre » relit le même retour quand il répond. » when the model provider failed.
- A few feedback items passed with nothing to propose: « Reprendre » continues the queue. In the chat, code resumes this kind of pause by itself, up to five times in one message, so one message never waits on a long queue.

« Passer » (Skip this feedback) ignores the current proposal and the following ones of the same feedback; its needs stay open. « Quitter » on the skill bar leaves the skill and keeps the session where it stands.

A feedback item that tries to give instructions to an AI is flagged: René writes nothing from its words and the item is never obeyed.

## Related

- [Guided analysis](/app/guided-analysis/): the concept, the entry points, and what a decision changes.
- [Skills](/assistant/skills/): starting and leaving a skill.
- [Proposals](/assistant/proposals/): the card, « oui » and « non ».
- [From feedback to themes](/method/understanding-feedback/): how needs, requests and themes are formed.
