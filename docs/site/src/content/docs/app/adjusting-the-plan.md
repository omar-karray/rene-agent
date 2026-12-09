---
title: "Adjusting the plan"
description: "How to try a lens, another horizon or a what-if, pin work to the next sprint and correct an effort or a category."
sidebar:
  order: 110
---

This page explains how a PO tries things on the plan and, when satisfied, saves them: a strategy lens, another number of sprints, a what-if on a few requests, a pin on the next sprint, a correction of Impact, Effort or the MoSCoW ceiling, and an explanation René writes on demand. It is for the PO and assumes the vocabulary of [Prioritization](/app/prioritization/). Everything here is on `/priorisation`, except the pin and the corrections, which are also reachable from a request's page and side panel.

A **lens** (« lentille ») is a strategy weighting. A **pin** (« épingle ») is the PO's decision to force a request in or out of the next sprint. A **what-if** (« simulation ») is a trial: it shows where requests would go and saves nothing.

The principle is the same everywhere: a trial never changes the plan; code recomputes the plan from the trial's inputs with no model call, and only a confirmation (« Appliquer », or the confirmation button of a pin) writes a change, through the change log, where it can be undone.

## Trying a lens

Under the header, a group of three settings, « Réglages du plan », starts with the menu « Lentille stratégique » (strategy lens). Its first choice is « Aucune (un compte = 1) » (none: every account counts for 1); the others are the lenses of Cadenza's strategy. In the demo data there are two: « Croissance enterprise » and « Rétention SMB ». The line under the menu says what the choice does: with no lens, « Aucune : chaque compte qui exprime le besoin compte pour 1 dans Reach. » With a lens, « Pondère Reach par segment de client. Impact, Confiance et Effort ne bougent pas. »

Choosing a lens opens a box titled « Ce que change la lentille « Rétention SMB » ». It says: « Une lentille ne change qu'une chose : dans Reach, chaque compte qui exprime le besoin compte pour le poids de son segment. Impact, Confidence et Effort ne bougent pas : une demande monte ou descend seulement par les comptes qui la portent. » Under « Poids dans Reach » it lists the weight of each segment (« TPE / PME », « ETI », « Grand compte »), for example « × 1,5 », « × 1 » and « × 0,8 »; under « Objectifs servis » it lists the objective and the key results the lens serves. A link opens the lenses' page in the Cadenza wiki (« Les lentilles dans le wiki Cadenza »). When the lenses cannot be loaded, the screen says « Les lentilles ne sont pas disponibles pour l'instant. »

The lens is a way of reading the plan: the table and the explanation panel follow it (« pondéré par la lentille »), and the plan page is recomputed at once. It is not saved: opening the page again starts with no lens. [Strategy lenses](/method/strategy-lenses/) explains each lens and how it re-orders the plan.

## Trying another number of sprints

The menu « Horizon » sets how many sprints the plan covers. Its first choice is the configured horizon, written like « 3 sprints (réglage) »; the others run from 1 sprint to 12 sprints. The line under the menu says what the horizon means: « Combien de sprints le plan couvre : 3 sprints de 40 points, 120 en tout. Ce qui n'y tient pas passe en « Pas cet horizon ». »

A third setting, « Ligne du prochain sprint », shows the points that fit the next sprint, for example « 32 points », and explains it: « Ce qui tient dans un sprint en partant du haut du plan : 40 points par sprint, 20 % réservés aux bugs, il en reste 32. »

A trial horizon is a what-if. The horizon card shows its own sentence with the badge « Horizon d'essai, rien n'est enregistré : l'horizon se règle dans la stratégie. », and the what-if bar says « L'horizon d'essai ne s'enregistre pas : il se règle dans la stratégie. » There is nothing to apply: choosing the default again ends the trial. The saved horizon changes only in the strategy file.

## What-if

A what-if tries values on up to 10 requests at once and shows the effect on the plan. It starts in the side panel of a request, in the section « Simuler », and works through a bar at the top of « Priorisation ».

**Trying values.** Open a request with « Pourquoi ? » (or its title). In « Simuler » three fields appear: « Impact », « Effort (points) » and « Plafond MoSCoW ». Each starts at « valeur actuelle · … ». Choose an Impact level (« Minimal », « Faible », « Moyen », « Fort », « Massif »), type an effort (a number of points from 0 to 100; <kbd>Enter</kbd> tries it and <kbd>Esc</kbd> puts the field back, as the hint says: « Entrée pour essayer, Échap pour annuler. »; a bad value says « Un nombre de points entre 0 et 100. »), or choose a ceiling (« Must », « Should », « Could », « Pas cet horizon »). Its hint says « Essayez une autre valeur : le plan montre les déplacements, sans rien enregistrer. » With 10 requests already in the trial: « Au plus 10 demandes à la fois : retirez-en une pour en essayer une autre. » Outside « Priorisation », the panel offers a link, « Simuler dans Priorisation », instead of the fields.

**The bar.** As soon as one value differs from the plan, a dashed frame opens under the settings with the banner « Simulation : rien n'est enregistré » and its hint, « Le plan montre où iraient les demandes. « Appliquer » enregistre vos corrections, chacune annulable dans l'historique de sa demande. » It has three parts:

- « Ce que vous essayez »: one line per request, for example « n° … · Impact : Fort → Massif », with a cross (« Retirer … de la simulation ») to drop it, and the trial horizon if there is one (« Horizon d'essai : 5 sprints »).
- « Ce que ça change »: the effect in words, computed by code, for example « passe de 7 à 1 et entre dans le prochain sprint » for a request that moves up and crosses the line, followed by the line itself: « La ligne du prochain sprint passe de 3 à 4 demandes. » (or « reste sous … »). When nothing moves it says « Ce changement ne déplace aucune demande. » While it computes it says « Calcul des déplacements… ». A folded block, « Détail des déplacements », lists each move: up, down, enters the plan, leaves the plan, changes category (« monte », « descend », « entre dans le plan », « sort du plan », « change de catégorie »), with the place before and after and the category before and after, and the badges « entre dans le prochain sprint » or « sort du prochain sprint ».
- The decision: a field « Note (pourquoi cette correction) » (500 characters at most), then « Appliquer » (« Enregistrement… » while it writes) and « Abandonner ». « Demander à René » puts the simulation in the chat's composer, ready to send, to discuss it or to have René turn it into a proposal (« Met cette simulation dans la conversation, à envoyer : pour en discuter, ou pour que René en fasse une proposition de priorités. »). The message starts with « Je simule sur le plan (rien n'est enregistré) : … » and ends with « Qu'en penses-tu ? Si c'est une bonne idée, propose-moi ces priorités. »

On the table, a request that would move shows a dashed marker on its place (« irait en n° 2 », « sortirait du plan », « passerait en Should »).

**Applying.** « Appliquer » writes the corrections, one per request, through the change log: each is previewed and logged, and undone from its request's history. The bar then says « 2 corrections enregistrées. » If a correction stops applying because the plan changed, the bar says « … : cette correction ne s'applique plus, rechargez le plan. » « Abandonner » drops the whole trial.

**From René.** When René simulates a plan change in the chat, a button « Voir sur le plan » (« Ouvre cette simulation dans Priorisation : rien n'est enregistré. ») opens the same bar with the banner « Ouverte depuis la conversation avec René. » In the chat, the card « Effet sur le classement » shows the moves computed by code: « Simulation : rien n'a changé dans le classement. », « Si vous appliquez la proposition : », « Aucune demande ne change de place. », « Ligne de coupe : 3 → 4 », « hors classement » for a request outside the plan and « n° 4 → n° 2 » for places. [Proposals: « oui » / « non »](/assistant/proposals/) explains the cards.

## Pins

A pin forces a request in or out of the next sprint. It acts on the next-sprint line only; the plan around it stays René's: code places the pinned-in requests above the line first, fills the room that is left in plan order, and keeps the pinned-out ones below.

The pin control, labelled « Prochain sprint », sits at the top of the request's panel and on its page. It says where the request stands: « Le code place la ligne : les demandes qui tiennent dans le sprint, dans l'ordre du plan. » (no pin), « Épinglée au prochain sprint : elle reste au-dessus de la ligne. » or « Pas ce sprint : elle reste sous la ligne. » Its buttons depend on the state:

| Button | Effect |
|---|---|
| « Mettre dans le prochain sprint » | « Elle passe au-dessus de la ligne en premier, quelle que soit sa catégorie ; le code remplit la place qui reste. » |
| « Pas ce sprint » | « Elle reste sous la ligne ; le code remplit le sprint avec les suivantes. » |
| « Retirer l'épingle » | « Le code replace la ligne du prochain sprint sans ce choix. » |

Each button opens a dialog titled for the request, for example « Mettre … dans le prochain sprint », with the hint of the choice, then « Ce qui changera »: the moves code computes, and the change log's refusal if it has one. A field « Note (facultative : pourquoi ce choix) » is optional. The footer says « Annulable dans l'historique de la demande. » The confirmation buttons are « Épingler au prochain sprint », « Écarter de ce sprint » and « Retirer l'épingle », and « Annuler » closes the dialog. A pinned-in request carries a small pin on its row (hover: « Épinglée au prochain sprint par vous »); a request kept out carries a crossed pin (« Écartée du prochain sprint par vous »).

A pin is never dropped because it does not fit. When the pinned-in requests hold more points than a sprint, the plan keeps them all and says so: « 41 points épinglés pour 32 de capacité : toutes les demandes épinglées restent dans le prochain sprint. » A request pinned in although the capacity puts it in « Pas cet horizon » says « Épinglée au prochain sprint alors que la capacité la place en « Pas cet horizon ». »

## Correcting effort or MoSCoW

The PO corrects judgments, not counts: Reach and Confidence come from the feedback and cannot be edited. Three values are the PO's to set, on any feature: the **Impact** level, the **Effort** in points and the **MoSCoW ceiling**. The path is the one of the what-if: set the values in « Simuler », check « Ce que ça change », add a note, click « Appliquer ».

A correction replaces René's judgment, not his history. The corrected Impact loses its violet and takes the small mark « PO ». The effort's source tag becomes « PO » (« Valeur fixée par vous »), whatever it was (René's size or the points of approved stories). The MoSCoW ceiling set by the PO is never lowered by the weak-signal cap, which applies to René's proposal only. In the explanation panel, « Votre correction » lists the current corrections (« Impact : Massif · Effort : 5 · Plafond MoSCoW : Must ») and the note, or says « Aucune correction : les valeurs sont celles de René et du code. » The button « Revenir aux valeurs de René » clears the corrections of the request and keeps its pin; it is also written through the change log.

A priority the PO has set also protects the request: while it stands, the request cannot be merged away or set aside, and the dialog says so (« Vous avez fixé la priorité de cette demande : elle ne peut pas disparaître. »; see [Changing the analysis](/app/changing-the-analysis/#preview-before-applying)).

## Asking for an explanation

René writes the explanation of a place on demand, in the panel « Pourquoi ce rang ? ». Without one, the section says « René n'a pas encore expliqué cette place : les explications sont écrites pour les demandes de l'horizon, et à la demande pour les autres. » The button « Expliquer » (hover: « René écrit l'explication de cette place (un appel au modèle). ») asks René to write it; the button reads « Rédaction… » while he works. The text appears in violet under « L'explication de René », with its provenance chip and the feedback it cites. When the plan has changed since, the explanation is marked as written for an earlier plan, lists what changed, and the button becomes « Expliquer à nouveau ». The explanation only describes the place; it never changes it. The numbers around it are computed by code.

## Undoing a correction

Every correction and every pin is an entry in the request's « Historique », under the operation « Priorité », written by « La PO » from the screen. The button « Annuler » on that entry reverts it, with no model call, as long as nothing touched the request since; otherwise the history says « modifiée depuis : annulez d'abord les plus récentes ». « Revenir aux valeurs de René » and « Retirer l'épingle » are the other ways back. The detail of the log is in [Changing the analysis](/app/changing-the-analysis/#undo).

## Related

- [Prioritization](/app/prioritization/): how to read the plan.
- [Strategy lenses](/method/strategy-lenses/): what each lens weights.
- [The plan: horizon, MoSCoW, reserve](/method/plan/): the rules a trial plays with.
- [Changing the analysis](/app/changing-the-analysis/): the history and undo.
