---
title: "Guided analysis"
description: "How René reads new feedback one item at a time in the chat and, in two steps, settles its needs and where each goes, while the PO decides; how to start, pause and resume it."
sidebar:
  order: 60
---

Guided analysis is the way to take in new feedback one item at a time while the PO decides each step. It answers: how do I place the feedback that arrived since the last analysis, without running a whole analysis? This page is for the PO. René reads one feedback item, extracts its needs, checks them against the documentation, then works in **two steps**: first the PO settles the needs (step 1, « étape 1 sur 2 : les besoins »), then settles where each need goes (step 2, « étape 2 sur 2 : où ils vont »). The session runs in René's chat, and the side panel shows the same step.

A **feedback item** (« retour ») is one message from a customer. A **need** (« besoin ») is one thing a feedback item asks for. A **request** (« demande ») is a feature or a bug that needs ask for. A **theme** (« thème ») is a group of related requests.

## What guided analysis is

Guided analysis takes the feedback René has never read, oldest first, and handles them in a queue. Feedback with needs the PO has not settled yet (the « partial » ones, « n besoins à traiter ») can be taken first or after, at the PO's choice. For each feedback item René reads the needs it expresses, checks each need against the documentation (it may already exist, be shipped, be a known limit, be a defect or be new) and shows them as one card. The PO settles the needs, then René proposes where each need goes: into an existing request, into a new request, later or nowhere. Every card waits, and nothing changes before the PO decides.

Guided analysis **places needs on requests**. It does not make themes: a new request is not given a theme unless the PO picks one while routing it; a full analysis run groups requests into themes. [Analysis](/app/analysis/) explains the themes and how a full run is followed.

Code drives the session, not the model. The queue, the order, the counters, every route and every change are code; René reads, grounds, and writes one sentence under each route to say why. The lines René says in the thread (« Besoins validés : 2. Voici où je propose de les ranger. », « C'est fait : le besoin 1 rejoint … ») are written by code from the PO's choices, so a click on a card adds no chat bubble of the PO's own.

## Starting and resuming

The session lives in René's chat; each person has their own session, with their own queue. Entry points:

- **`/analyser`** starts the session, resumes it when it is paused, or shows the step that waits ([/analyser: analyse new feedback](/assistant/skill-analyser/)). When both unread and partial feedback wait, René asks first, in one card: « … Je commence par les nouveaux, ou je reprends d'abord les partiels ? », with the choices « Les n nouveaux » and « Les p partiels ».
- **`/analyser FB-<a> FB-<b>`** (feedback keys) starts a session on those feedback items first, read or not; René then goes on with the others. A feedback item already analysed is only taken again after René asks: « … est déjà analysé. Souhaitez-vous que je le réanalyse ? » A feedback item taken out of the analysis is offered back: « … est hors analyse. Souhaitez-vous que je le remette dans l'analyse pour l'analyser ? »
- **[Flux](/app/flux/)** sends the same command from the feed: « Envoyer à l'analyse » on checked rows (or the key <kbd>a</kbd>).
- **The side panel** of a feedback item offers the same through its action: « Analyser » on an unread one, « Décider avec René » when a need waits for a decision, « Traiter avec René » when needs wait (the command is then written in René's message box).

The sample window of « Recevoir un retour client » is not an entry point: it starts the pipeline's analysis run, not this session ([Flux](/app/flux/#receiving-a-customer-feedback)).

**Several people at once.** A feedback item being analysed by someone else shows « En cours d'analyse par … » in Flux and in its panel, and René skips it for everyone else (« … est en cours d'analyse par un autre utilisateur : je passe au suivant. »). A claim is freed when the person decides, stops, or after 30 minutes without a decision, so a closed tab never blocks anyone. While the model is finishing another person's analysis, René says « Le modèle termine l'analyse d'un autre utilisateur : je commence dès qu'il est libre. »

**Pausing.** A session waits on a step, or it is paused. The chat says why:

| Reason | What the chat says |
|---|---|
| The PO stopped it | « Session arrêtée : « Reprendre » revient où vous en étiez. » |
| The model server stopped answering | « Le serveur du modèle ne répond plus pour le moment : dès qu'il répond, « Reprendre » relit le même retour. » |
| Several feedback items in a row had nothing to propose | « Quelques retours passés sans rien à proposer : « Reprendre » continue la file. » |
| Between two feedback items | « « Retour suivant » continue la file. » |
| An error interrupted it | « L'analyse de … s'est interrompue, mais rien n'est perdu : « Reprendre » la relance. » |

If another run is going on, René says so: « Une étape de l'analyse est déjà en cours (ici, dans le panneau de Flux ou ailleurs). Réessayez dans un instant, quand elle sera terminée. »

## The two steps

<figure class="diagram">

```mermaid
flowchart TD
  accTitle: The guided analysis, step by step
  accDescr: René asks which feedback to take first when both new and partial ones wait, then takes the next feedback. He reads it and checks its needs; the PO settles the needs in step 1. René then proposes where each need goes and says why, and the PO validates the routes in step 2. The analysis of that feedback is done, and the session goes to the next feedback or stops. Plus tard keeps the needs for later as partial.
  scope[René asks which first<br/>new or partial]
  next[Next feedback]
  read[René reads it<br/>and checks the needs]
  needs[Step 1: the PO settles<br/>the needs]
  routes[Step 2: René routes<br/>each need and says why]
  validate[The PO validates the routes]
  done[Analysis of the feedback is done]
  partial[Needs kept for later]
  scope --> next --> read --> needs
  needs -- Valider les besoins --> routes --> validate --> done
  needs -- Plus tard --> partial
  validate -- Plus tard --> partial
  done -- Retour suivant --> next
  partial --> next
  class scope,needs,validate po
  class next,read,routes step
  class done,partial src
```

<figcaption>Two amber steps wait for the PO; « Plus tard » keeps the needs for later, as partial feedback.</figcaption>
</figure>

### Step 1: the needs

The card « Analyse de René en attente » shows the feedback's key, « étape 1 sur 2 : les besoins » and one block per need: René's statement, the customer's words it rests on, René's finding in the documentation (« Déjà possible », « Limite connue », « Déjà livré », « Défaut » or « Nouveau »), and whether it is a bug or a feature. The PO relies on René's reading, or changes it, on the card or in the side panel (the two are the same reading):

- per need, a menu « Actions sur le besoin n »: « Juger autrement » (Judge otherwise), the five verdicts of the documentation check to pick from (« Déjà possible », « Limite connue », « Déjà livré », « Défaut », « Nouveau »); then the other kind, « Bug » or « Fonctionnalité », to change the need's type; then « Retirer ce besoin » (Remove this need: René is told, and « Annuler » puts it back);
- in the panel, the pencil « Reformuler », « ⋯ » (split, merge, take out) and « Ajouter un besoin » ([The side panel](/app/side-panel/));
- René notices each change: « Noté : vous avez reformulé le besoin 2. », « Noté : vous jugez le besoin 2 « Déjà possible ». »

Under the needs, René asks: « Relisez-les : validez-les tels quels, ou changez-en un ici ou dans le panneau. » The buttons:

- « Valider les besoins » (Validate the needs) goes to step 2. The card folds to « Besoins de FB-<n> validés », with how many the PO reworded;
- « Plus tard » (Later) keeps every need of this feedback for later: the feedback comes back as a partial one;
- « Autres choix » (More choices) holds « Réanalyser » (read this feedback again: the needs are read anew, those the PO kept stay) and « Sortir le retour de l'analyse » (take the feedback out: it is not offered again, and « Remettre dans l'analyse » in the panel brings it back);

A feedback item with a need the PO has already validated is not read again: René keeps that reading and only offers the needs still open.

### Step 2: where they go

The card says « étape 2 sur 2 : où ils vont ». The card lists every need still in play: the open ones, those kept « plus tard » (later) and those the documentation already answers. Nothing silently disappears between the two steps. For each need to place, code has chosen a route, and René writes one sentence under it, « Pourquoi » (why). Code decides every route; René only explains it. The routes are:

- **it joins a request** (« peut rejoindre » that request, with its key), or **leaves one for another** (« peut quitter … pour rejoindre … ») when the PO moves a need that was already placed;
- **a new request** (« une nouvelle demande (fonctionnalité) » or « (bug) »), with a title René drafts;
- **« plus tard »**, kept with the needs still to settle;
- **« sans suite »**, never proposed again;
- **no request**, when the documentation already answers the need: « Déjà possible » or « Déjà livré » (the card says « Sans demande : la documentation y répond déjà. Rien n'est écrit. »). The documentation's citation is shown, René writes no sentence for it and no model is called. « Valider » writes nothing for this need. The PO may still route it like any other need, with the four choices below.

When no request is close and none was written for the need, the why is code's, not the model's: « Aucune demande proche, et aucune rédigée pour lui. » A flagged feedback item gets « Retour signalé : rien n'est rédigé à partir de ses mots. » and its needs stay open.

For each need the PO may keep René's route or choose their own, one of four:

1. René's route (the default; once changed, « Reprendre la proposition de René » brings it back);
2. « Une autre demande… »: search by key or words (« @clé ou mots »), the requests of the need's kind first, with their evidence count;
3. « Une nouvelle demande »: a type (feature or bug), an optional theme (« aucun · facultatif », or « Sans thème »), and a title, René's draft or the PO's own;
4. « Nulle part pour l'instant », which is « Plus tard » or « Sans suite ».

A route the PO set carries the tag « votre choix ». The buttons: « Valider les n » (or « Valider » for one) applies every final route, each as a change in the PO's history (so each can be undone); « Plus tard » keeps all these needs for later. Applying is checked at the last moment: a need that moved in the meantime is left alone (« moved »: « déplacé entre-temps : rien appliqué »). A need placed or set aside while the card waits (from the panel, for instance) is left as it is, and the card says so before « Valider »: « Rangé entre-temps, « Valider » n'y touche plus : il est dans REQ-<n> » or « Mis sans suite entre-temps : « Valider » n'y touche plus. » When every need was settled meanwhile, René says « Plus rien à ranger pour FB-<n> : ses besoins ont été rangés entre-temps. » and the feedback is done.

### The end of a feedback item

The card becomes « Analyse de FB-<n> terminée » with a tally (« 2 besoins · 1 rangé · 1 plus tard · … ») and one row per need (« rejoint … », « ouvre … », « plus tard, avec les besoins à traiter », « sans suite », « sans demande : déjà possible »). René says what was done: « C'est fait : le besoin 1 rejoint …, le besoin 2 ouvre …, le besoin 3 attend. » A need the documentation answers closes the line as « le besoin 4 reste sans demande : déjà possible » (or « déjà livré »), and the tally counts it (« 1 déjà couvert »). When nothing was written at all, the line begins « Rien à ranger : » instead of « C'est fait : ». A bug goes to the « Bugs » view of Priorisation, sorted by severity.

Then the session pauses between two feedback items: « Retour suivant · FB-<n> » goes on (or « Terminer la file » at the last one), « Arrêter là » (Stop here) stops, and « Reprendre » brings the session back where it was. The PO reads the end line first.

### « Plus tard » and « Sans suite »

« Plus tard » keeps a need (or all the needs of a feedback item) open: the feedback then reads « n besoins à traiter » (partial) in Flux and in the panel, and comes back with the next analysis, or from the panel, where the need shows « Gardé pour plus tard … » with « Ranger » (file it yourself) and « Traiter avec René ». [The side panel](/app/side-panel/#the-routes-card) shows the same routes card under every need, at any time. « Sans suite » (No follow-up) closes the need: René does not propose it again, unless the PO puts it back.

## The panel and the chat are one step

While a step waits, the feedback's side panel says « Analyse avec René · étape 1 sur 2 » (or « 2 sur 2 ») and shows the same choices under each need: what the PO decides in one place shows in the other, at once and without reloading. A change made on a page, in the panel, in the chat or by René shows everywhere: the card of step 2 reads each need's place from the current data, so a need placed in the panel while the card waits is shown as placed. [The side panel](/app/side-panel/) describes the cards, and the routes card the panel offers outside a session.

## What a decision changes

Every change goes through the same operations as the PO's own edits, attributed to René and accepted by the PO, from the chat: a **placement** (« Rattachement ») when a need joins an existing request, a **new request** (« Nouvelle demande ») when one is created, a need set aside, a feedback item taken out. Three properties follow:

- It **holds**. A later analysis leaves the placed need where it is, and "Reset analysis" in the console keeps it unless the reset is told to forget the PO's decisions ([What a re-analysis keeps](/app/changing-the-analysis/#what-a-re-analysis-keeps)).
- It is **undoable**. The request's history lists it with « Annuler » ([Changing the analysis](/app/changing-the-analysis/#undo)).
- It is **checked at the last moment**. If the analysis changed between the card and the decision, nothing is applied and René says so (« Un autre utilisateur vient de décider ce besoin : rien n'a été appliqué. », « La proposition était périmée (l'analyse a changé entre-temps) : rien n'a été appliqué. »).

## When the queue is empty

When no feedback item is waiting, the chat says « Aucun retour à analyser : tous sont analysés. ». When the session has read the whole queue, it says « La file est terminée. » and René gives the total (« J'ai analysé 5 retours et trouvé 8 besoins (6 rejoignent des demandes existantes, 2 nouvelles demandes). »), with « Vos décisions » counting the outcomes. A feedback item that René could not read twice stays new: « Je n'ai pas réussi à lire … correctement, même après un second essai : il reste nouveau, rien n'est perdu. » Feedback with instructions addressed to René are named at the end, and nothing is written from their words.

## Related

- [/analyser: analyse new feedback](/assistant/skill-analyser/): the session in René's chat, step by step.
- [Flux](/app/flux/): sending checked feedback to the analysis.
- [The side panel](/app/side-panel/): the same step, under each need.
- [René at work](/app/rene-at-work/): what the screens show while René reads and writes.
- [Changing the analysis](/app/changing-the-analysis/): undo, history and what a reset keeps.
- [From feedback to themes](/method/understanding-feedback/): how needs are read, grounded and placed.
