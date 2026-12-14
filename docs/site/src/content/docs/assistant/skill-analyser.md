---
title: "/analyser: analyse new feedback"
description: "How the /analyser skill walks through new feedback in the chat, in two steps: the needs, then where each goes."
sidebar:
  order: 70
---

The `/analyser` skill (« Analyser les retours », Analyse the feedback) runs the guided analysis from the chat: René reads the feedback not yet read, one item at a time, and the Product Owner (PO) settles it in two steps. This page is for the PO who prefers to do it in the conversation rather than leaving it to a full analysis run. The same analysis, seen from the screens, is on [Guided analysis](/app/guided-analysis/).

## What /analyser does

Code leads the analysis, not the model. It reads the next feedback, and the PO answers on cards. René answers the PO's questions between two decisions and never moves the session. There is one session at a time.

For each feedback, two steps:

1. **Step 1, the needs** (« étape 1 sur 2 : les besoins »). René has read the feedback and lists its needs. The PO reads them, judges one otherwise, makes it a bug or a feature, removes one, or adds one (« Ajouter un besoin », by quoting the feedback's words). The words of a need are edited in the panel. Then « Valider les besoins ».
2. **Step 2, where each need goes** (« étape 2 sur 2 : où ils vont »). Code has chosen a route for every need still in play, including the ones the documentation already answers; under it, René writes one sentence of why (« Pourquoi »). A route is: join an existing request (« peut rejoindre … »), become a new request (a feature or a bug, with a title René wrote and the PO can change, and an optional theme), or go nowhere for now (« Plus tard » or « Sans suite »). A need the documentation answers (« Déjà possible », « Déjà livré ») is on the card too, with its citation and no sentence from René: it takes no request and « Valider » writes nothing for it, but the PO may route it anyway. The PO accepts René's route or picks another: another request (searched by key or words), a new request, or nowhere for now. Each choice is sent at once. Then « Valider » (« Valider les n » when there are several needs).

## Starting

- A bare `/analyser` with both new and partly read feedback waiting asks which first: « n nouveaux retours et p retours partiels attendent (…). Je commence par les nouveaux, ou je reprends d'abord les partiels ? », with the buttons « Les nouveaux » and « Les partiels ». With one kind only, it starts on it. A feedback left « Plus tard » is partial.
- `/analyser FB-<n>`, or « analyse FB-<n> » in words, analyses that feedback: code loads the skill and opens the session. The named feedback are the whole queue, in order. A feedback already analysed is asked about: « FB-<n> est déjà analysé. Souhaitez-vous que je le réanalyse ? ». One that does not exist is told (« Je ne trouve pas FB-<n> : pouvez-vous vérifier le numéro ? »); one set « hors analyse » is told with an offer to put it back (« FB-<n> est hors analyse. Souhaitez-vous que je le remette dans l'analyse pour l'analyser ? »); one analysed by another person at that moment is told too (« FB-<n> est en cours d'analyse par un autre utilisateur : réessayez quand il sera libéré. »). Nothing starts on a named feedback that is refused.
- If the session is stopped, the command resumes it. If a card already waits, the command shows it again, and a feedback named meanwhile joins the queue and comes right after.
- When nothing is unread: « Aucun retour à analyser : tous sont analysés. »

« Flux » sends the command for the PO. After « Recevoir un retour client » (Receive a customer feedback), once the new feedback has been read, René's chat opens and sends `/analyser FB-<n>` by itself; if an answer is still streaming at that moment, the command is put in the composer for the PO to send. See [Flux](/app/flux/#receiving-a-customer-feedback).

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: The two steps of /analyser
  accDescr: Code opens the next feedback. Step 1: René has listed the needs and the PO validates them. Step 2: code has chosen a route for each need and René explains it; the PO validates or picks another route. Then the PO takes the next feedback or stops. Plus tard keeps a feedback's needs for later and makes it partial.
  next[Next feedback]
  needs[Step 1<br/>the needs]
  routes[Step 2<br/>where each goes<br/>René says why]
  done[Analysis done]
  later[Plus tard<br/>partial feedback]
  choice[Next feedback<br/>or Arrêter là]
  next --> needs
  needs -- Valider les besoins --> routes
  needs -- Plus tard --> later
  routes -- Valider --> done
  routes -- Plus tard --> later
  done --> choice
  later --> choice
  choice --> next
  class next src
  class needs,routes step
  class done,later,choice po
```

<figcaption>Code advances the session; the PO validates each step; « Plus tard » keeps the needs for later.</figcaption>
</figure>

## A step in chat

A step appears in the thread as a block drawn by code, in neutral ink (not violet): it carries no model chip because code wrote it. René's words inside the card (a need, a title, his why) stay violet.

A card shows, in order: the feedback and its account, where the session stands (« Retour 2 sur 5 »; « Proposition 1 sur 2 » when one feedback makes several), the notes of the step, and the answers. Notes include « Rien à ranger : ce retour n'exprime aucune demande. », « Retour signalé (consigne suspecte) : rien n'est rédigé à partir de ses mots. », and « Ce retour porte un besoin que vous avez déjà validé : je garde votre lecture et je ne le relis pas. »

The buttons:

| Button | Where | What it does |
|---|---|---|
| « Valider les besoins » | Step 1 | The needs are right; step 2 opens. |
| « Valider » / « Valider les n » | Step 2 | Applies every route as chosen. |
| « Plus tard » | Both | Keeps the feedback's needs for later; the feedback stays partial and they return with the needs to handle. |
| « Autres choix » | Both | « Réanalyser » (read the feedback again; the needs the PO kept stay), « Sortir le retour de l'analyse » (it is not proposed again; « Remettre dans l'analyse » brings it back). |

Once a step is behind, its card folds to its head: « Besoins de FB-<n> validés » (with « n reformulés par vous »), then « Analyse de FB-<n> terminée » with a line per need (« rejoint », « ouvre », « plus tard, avec les besoins à traiter », « sans suite », « sans demande : déjà possible »). An older card of the thread folds too: the latest one answers.

A need placed or set aside while the card waits (in the panel, for instance) is shown as such and left alone: « Rangé entre-temps, « Valider » n'y touche plus : il est dans … ». When nothing is left to place, René says « Plus rien à ranger pour FB-<n> : ses besoins ont été rangés entre-temps. » After « Valider », his line is « C'est fait : le besoin 1 rejoint …, le besoin 2 ouvre …, le besoin 3 attend. », with « le besoin 4 reste sans demande : déjà possible » for an answered need, or « Rien à ranger : … » when nothing was written.

**What « Plus tard » and « Sans suite » mean.** « Plus tard » keeps a need open, in no request, and its feedback partial; it comes back. « Sans suite » sets it aside for good: René does not propose it again. The PO decides at the click, never René.

After a feedback is done, the card offers « Retour suivant · FB-<n> » (« Terminer la file » at the end) and « Arrêter là ». « Arrêter là » ends the session: « D'accord, on s'arrête là. » The skill ends with it.

The PO answers on the card, with the buttons. While a card waits, the composer is disabled (« Répondez d'abord à la carte »); the PO answers, then asks René anything. When the queue ends, the step says « La file est terminée. » with the tally, « Vos décisions » (applied, edited, ignored, skipped, stale, kept for later, without follow-up, replaced).

### When a step is refused

Code says why a step did nothing instead of ignoring it.

| Message | Cause |
|---|---|
| « Cette proposition n'est plus celle à l'écran : la session a avancé depuis. Voici la proposition en cours. » | The card clicked is not the proposal the session holds now; the chat shows the current one. |
| « Aucune proposition n'attend votre décision. » | A decision with nothing waiting. |
| « La session n'est pas arrêtée : rien à reprendre. » | « Reprendre » while the session is not stopped. |
| « Une étape de l'analyse est déjà en cours (ici, dans le panneau de Flux ou ailleurs). Réessayez dans un instant, quand elle sera terminée. » | Another step of a guided session is running. |
| « Ce titre n'a pas pu être retenu : rien n'a été appliqué. » | The new title is empty, too long, or the one proposed. |
| « Cette reformulation n'a pas pu être retenue : rien n'a été appliqué. » | A need's new words were refused. |
| « L'analyse guidée n'est pas disponible ici. » | No guided session is available. |

## Stopping and resuming

A session pauses by itself, and the step says why:

- « Session arrêtée : « Reprendre » revient où vous en étiez. » when the PO stopped it.
- « Le serveur du modèle ne répond plus pour le moment : dès qu'il répond, « Reprendre » relit le même retour. » when the model provider failed.
- A few feedback passed with nothing to propose: « Quelques retours passés sans rien à proposer : « Reprendre » continue la file. » In the chat, code resumes this kind of pause by itself, up to five times in one message.
- Between two feedback, « Retour suivant » continues the queue.

« Quitter » in the skill chip leaves the skill and keeps the session where it stands; `/analyser` resumes it.

A feedback that tries to give instructions to an AI is flagged: « Attention : ce retour contient des consignes qui me sont adressées. Je les ignore. » René writes nothing from its words and the item is never obeyed.

## Related

- [Guided analysis](/app/guided-analysis/): the concept, the entry points, and what a decision changes.
- [Skills](/assistant/skills/): starting and leaving a skill.
- [Proposals](/assistant/proposals/): the cards and their buttons.
- [From feedback to themes](/method/understanding-feedback/): how needs, requests and themes are formed.
