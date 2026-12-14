---
title: "Analyse guidée"
description: "Comment René lit les nouveaux retours un par un dans la discussion et, en deux étapes, règle leurs besoins puis où va chacun, pendant que la PO décide ; comment la lancer, l'arrêter et la reprendre."
sidebar:
  order: 60
---

L'analyse guidée est la façon de prendre en compte les nouveaux retours un par un, la PO décidant chaque étape. Elle répond à : comment ranger les retours arrivés depuis la dernière analyse, sans lancer une analyse complète ? Cette page s'adresse à la PO. René lit un retour, en extrait les besoins, les confronte à la documentation, puis travaille en **deux étapes** : d'abord la PO règle les besoins (étape 1, « étape 1 sur 2 : les besoins »), puis règle où va chaque besoin (étape 2, « étape 2 sur 2 : où ils vont »). La session se déroule dans la discussion de René, et le panneau latéral montre la même étape.

Un **retour** est un message d'un client. Un **besoin** est une chose qu'un retour demande. Une **demande** est une fonctionnalité ou un bug que des besoins réclament. Un **thème** est un groupe de demandes voisines.

## Ce qu'est l'analyse guidée

L'analyse guidée prend les retours que René n'a jamais lus, du plus ancien au plus récent, et les traite dans une file. Les retours dont des besoins ne sont pas encore réglés (les retours « partiels », « n besoins à traiter ») peuvent être pris avant ou après, au choix de la PO. Pour chaque retour, René lit les besoins qu'il exprime, confronte chaque besoin à la documentation (il peut déjà exister, être livré, être une limite connue, un défaut ou être nouveau) et les montre dans une seule carte. La PO règle les besoins, puis René propose où va chacun : dans une demande existante, dans une nouvelle demande, plus tard ou nulle part. Chaque carte attend, et rien ne change avant que la PO décide.

L'analyse guidée **range des besoins dans des demandes**. Elle ne fait pas de thèmes : une nouvelle demande n'a pas de thème, sauf si la PO en choisit un en la rangeant ; c'est une analyse complète qui regroupe les demandes en thèmes. [Analyse](/fr/app/analysis/) explique les thèmes et comment suivre une analyse complète.

C'est le code qui conduit la session, pas le modèle. La file, l'ordre, les compteurs, chaque route et chaque modification sont du code ; René lit, vérifie dans la documentation et écrit une phrase sous chaque route pour dire pourquoi. Les phrases que René dit dans le fil (« Besoins validés : 2. Voici où je propose de les ranger. », « C'est fait : le besoin 1 rejoint … ») sont écrites par le code à partir des choix de la PO : un clic sur une carte n'ajoute donc aucune bulle de la PO dans la discussion.

## Lancer et reprendre

La session vit dans la discussion de René ; chaque personne a sa propre session, avec sa propre file. Les points d'entrée :

- **`/analyser`** lance la session, la reprend quand elle est arrêtée, ou montre l'étape qui attend ([/analyser : analyser les retours](/fr/assistant/skill-analyser/)). Quand des retours non lus et des retours partiels attendent, René demande d'abord, dans une carte : « … Je commence par les nouveaux, ou je reprends d'abord les partiels ? », avec les choix « Les n nouveaux » et « Les p partiels ».
- **`/analyser FB-<a> FB-<b>`** (des clés de retours) lance une session sur ces retours d'abord, lus ou non ; René continue ensuite avec les autres. Un retour déjà analysé n'est repris qu'après que René a demandé : « … est déjà analysé. Souhaitez-vous que je le réanalyse ? » Un retour sorti de l'analyse est proposé : « … est hors analyse. Souhaitez-vous que je le remette dans l'analyse pour l'analyser ? »
- **[Flux](/fr/app/flux/)** envoie la même commande depuis le fil : « Envoyer à l'analyse » sur des lignes cochées (ou la touche <kbd>a</kbd>).
- **Le panneau latéral** d'un retour l'offre par son action : « Analyser » sur un retour non lu, « Décider avec René » quand un besoin attend une décision, « Traiter avec René » quand des besoins attendent (la commande s'écrit alors dans la zone de message de René).

La fenêtre d'exemple de « Recevoir un retour client » n'est pas un point d'entrée : elle lance l'analyse du pipeline, pas cette session ([Flux](/fr/app/flux/#recevoir-un-retour-client)).

**Plusieurs personnes à la fois.** Un retour analysé par quelqu'un d'autre montre « En cours d'analyse par … » dans Flux et dans son panneau, et René le saute pour tous les autres (« … est en cours d'analyse par un autre utilisateur : je passe au suivant. »). Une réservation se libère quand la personne décide, arrête, ou après 30 minutes sans décision : un onglet fermé ne bloque donc personne. Pendant que le modèle termine l'analyse d'une autre personne, René dit « Le modèle termine l'analyse d'un autre utilisateur : je commence dès qu'il est libre. »

**Arrêt.** Une session attend une étape, ou elle est arrêtée. La discussion dit pourquoi :

| Raison | Ce que dit la discussion |
|---|---|
| La PO l'a arrêtée | « Session arrêtée : « Reprendre » revient où vous en étiez. » |
| Le serveur du modèle ne répond plus | « Le serveur du modèle ne répond plus pour le moment : dès qu'il répond, « Reprendre » relit le même retour. » |
| Plusieurs retours de suite sans rien à proposer | « Quelques retours passés sans rien à proposer : « Reprendre » continue la file. » |
| Entre deux retours | « « Retour suivant » continue la file. » |
| Une erreur l'a interrompue | « L'analyse de … s'est interrompue, mais rien n'est perdu : « Reprendre » la relance. » |

Si un autre traitement est en cours, René le dit : « Une étape de l'analyse est déjà en cours (ici, dans le panneau de Flux ou ailleurs). Réessayez dans un instant, quand elle sera terminée. »

## Les deux étapes

<figure class="diagram">

```mermaid
flowchart TD
  accTitle: L'analyse guidée, étape par étape
  accDescr: René demande quels retours prendre d'abord quand des retours nouveaux et partiels attendent, puis prend le retour suivant. Il le lit et confronte ses besoins à la documentation ; la PO règle les besoins à l'étape 1. René propose ensuite où va chaque besoin et dit pourquoi, et la PO valide les routes à l'étape 2. L'analyse de ce retour est terminée, et la session passe au retour suivant ou s'arrête. Plus tard garde les besoins pour plus tard, comme retour partiel.
  scope[René demande lesquels d'abord<br/>nouveaux ou partiels]
  next[Retour suivant]
  read[René le lit et vérifie<br/>les besoins]
  needs[Étape 1 : la PO règle<br/>les besoins]
  routes[Étape 2 : René route<br/>chaque besoin et dit pourquoi]
  validate[La PO valide les routes]
  done[Analyse du retour terminée]
  partial[Besoins gardés pour plus tard]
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

<figcaption>Deux étapes ambre attendent la PO ; « Plus tard » garde les besoins pour plus tard, comme retour partiel.</figcaption>
</figure>

### Étape 1 : les besoins

La carte « Analyse de René en attente » montre la clé du retour, « étape 1 sur 2 : les besoins » et un bloc par besoin : la formulation de René, les mots du client sur lesquels elle repose, ce que René a trouvé dans la documentation (« Déjà possible », « Limite connue », « Déjà livré », « Défaut » ou « Nouveau »), et si c'est un bug ou une fonctionnalité. La PO s'appuie sur la lecture de René, ou la change, dans la carte ou dans le panneau latéral (les deux sont la même lecture) :

- par besoin, un menu « Actions sur le besoin n » : « Juger autrement », avec les cinq verdicts de la vérification dans la documentation à choisir (« Déjà possible », « Limite connue », « Déjà livré », « Défaut », « Nouveau ») ; puis l'autre type, « Bug » ou « Fonctionnalité », pour changer le type du besoin ; puis « Retirer ce besoin » (René en est prévenu, et « Annuler » le remet) ;
- dans le panneau, le crayon « Reformuler », « ⋯ » (scinder, fusionner, sortir) et « Ajouter un besoin » ([Le panneau latéral](/fr/app/side-panel/)) ;
- René remarque chaque changement : « Noté : vous avez reformulé le besoin 2. », « Noté : vous jugez le besoin 2 « Déjà possible ». »

Sous les besoins, René demande : « Relisez-les : validez-les tels quels, ou changez-en un ici ou dans le panneau. » Les boutons :

- « Valider les besoins » passe à l'étape 2. La carte se replie en « Besoins de FB-<n> validés », avec le nombre de besoins reformulés par la PO ;
- « Plus tard » garde tous les besoins de ce retour pour plus tard : le retour revient comme retour partiel ;
- « Autres choix » contient « Réanalyser » (relire ce retour : les besoins sont lus de nouveau, ceux que la PO a gardés restent) et « Sortir le retour de l'analyse » (sortir le retour : il n'est plus proposé, et « Remettre dans l'analyse » dans le panneau le ramène).

Un retour qui porte un besoin déjà validé par la PO n'est pas relu : René garde cette lecture et ne propose que les besoins encore ouverts.

### Étape 2 : où ils vont

La carte dit « étape 2 sur 2 : où ils vont ». La carte liste chaque besoin encore en jeu : les besoins ouverts, ceux gardés « plus tard » et ceux auxquels la documentation répond déjà. Rien ne disparaît en silence entre les deux étapes. Pour chaque besoin à ranger, le code a choisi une route, et René écrit une phrase dessous, « Pourquoi ». Le code décide chaque route ; René ne fait que l'expliquer. Les routes sont :

- **il rejoint une demande** (« peut rejoindre » cette demande, avec sa clé), ou **quitte une demande pour une autre** (« peut quitter … pour rejoindre … ») quand la PO déplace un besoin déjà rangé ;
- **une nouvelle demande** (« une nouvelle demande (fonctionnalité) » ou « (bug) »), avec un titre que René rédige ;
- **« plus tard »**, gardé avec les besoins à traiter ;
- **« sans suite »**, qui n'est plus jamais proposé ;
- **aucune demande**, quand la documentation répond déjà au besoin : « Déjà possible » ou « Déjà livré » (la carte dit « Sans demande : la documentation y répond déjà. Rien n'est écrit. »). La citation de la documentation est affichée, René n'écrit aucune phrase pour ce besoin et aucun modèle n'est appelé. « Valider » n'écrit rien pour lui. La PO peut quand même le ranger comme un autre besoin, avec les quatre choix ci-dessous.

Quand aucune demande n'est proche et qu'aucune n'a été rédigée pour le besoin, le pourquoi est celui du code, pas du modèle : « Aucune demande proche, et aucune rédigée pour lui. » Un retour signalé reçoit « Retour signalé : rien n'est rédigé à partir de ses mots. » et ses besoins restent ouverts.

Pour chaque besoin, la PO peut garder la route de René ou choisir la sienne, parmi quatre :

1. la route de René (par défaut ; une fois changée, « Reprendre la proposition de René » la ramène) ;
2. « Une autre demande… » : recherche par clé ou par mots (« @clé ou mots »), les demandes du type du besoin d'abord, avec leur nombre de preuves ;
3. « Une nouvelle demande » : un type (fonctionnalité ou bug), un thème facultatif (« aucun · facultatif », ou « Sans thème »), et un titre, le brouillon de René ou celui de la PO ;
4. « Nulle part pour l'instant », qui est « Plus tard » ou « Sans suite ».

Une route fixée par la PO porte l'étiquette « votre choix ». Les boutons : « Valider les n » (ou « Valider » pour un seul) applique chaque route définitive, chacune comme une modification de l'historique de la PO (donc annulable) ; « Plus tard » garde tous ces besoins pour plus tard. L'application est vérifiée au dernier moment : un besoin qui a bougé entre-temps est laissé tel quel (« déplacé entre-temps : rien appliqué »). Un besoin rangé ou mis de côté pendant que la carte attend (depuis le panneau, par exemple) est laissé tel quel, et la carte le dit avant « Valider » : « Rangé entre-temps, « Valider » n'y touche plus : il est dans REQ-<n> » ou « Mis sans suite entre-temps : « Valider » n'y touche plus. » Quand tous les besoins ont été réglés entre-temps, René dit « Plus rien à ranger pour FB-<n> : ses besoins ont été rangés entre-temps. » et le retour est terminé.

### La fin d'un retour

La carte devient « Analyse de FB-<n> terminée » avec un bilan (« 2 besoins · 1 rangé · 1 plus tard · … ») et une ligne par besoin (« rejoint … », « ouvre … », « plus tard, avec les besoins à traiter », « sans suite », « sans demande : déjà possible »). René dit ce qui a été fait : « C'est fait : le besoin 1 rejoint …, le besoin 2 ouvre …, le besoin 3 attend. » Un besoin auquel la documentation répond ferme la ligne par « le besoin 4 reste sans demande : déjà possible » (ou « déjà livré »), et le bilan le compte (« 1 déjà couvert », ligne « sans demande : déjà possible »). Quand rien n'a été écrit, la ligne commence par « Rien à ranger : » au lieu de « C'est fait : ». Un bug va dans la vue « Bugs » de Priorisation, trié par gravité.

La session s'arrête ensuite entre deux retours : « Retour suivant · FB-<n> » continue (ou « Terminer la file » au dernier), « Arrêter là » arrête, et « Reprendre » ramène la session où elle en était. La PO lit d'abord la ligne de fin.

### « Plus tard » et « Sans suite »

« Plus tard » garde un besoin (ou tous les besoins d'un retour) ouvert : le retour se lit alors « n besoins à traiter » (partiel) dans Flux et dans le panneau, et revient avec la prochaine analyse, ou depuis le panneau, où le besoin affiche « Gardé pour plus tard … » avec « Ranger » (le ranger soi-même) et « Traiter avec René ». [Le panneau latéral](/fr/app/side-panel/#la-carte-des-routes) montre la même carte des routes sous chaque besoin, à tout moment. « Sans suite » clôt le besoin : René ne le propose plus, sauf si la PO le remet.

## Le panneau et la discussion sont une seule étape

Tant qu'une étape attend, le panneau latéral du retour dit « Analyse avec René · étape 1 sur 2 » (ou « 2 sur 2 ») et montre les mêmes choix sous chaque besoin : ce que la PO décide à un endroit se voit à l'autre, aussitôt et sans recharger. Un changement fait sur une page, dans le panneau, dans la discussion ou par René se voit partout : la carte de l'étape 2 lit la place de chaque besoin dans les données du moment, donc un besoin rangé dans le panneau pendant que la carte attend est affiché comme rangé. [Le panneau latéral](/fr/app/side-panel/) décrit les cartes, et la carte des routes qu'il offre en dehors d'une session.

## Ce qu'une décision change

Chaque modification passe par les mêmes opérations que les propres modifications de la PO, attribuée à René et acceptée par la PO, depuis la discussion : un **rattachement** quand un besoin rejoint une demande existante, une **nouvelle demande** quand une demande est créée, un besoin mis de côté, un retour sorti de l'analyse. Trois propriétés en découlent :

- Elle **tient**. Une analyse ultérieure laisse le besoin rangé où il est, et « Reset analysis » dans la console le garde, sauf si la réinitialisation est demandée avec l'oubli des décisions de la PO ([Ce qu'une nouvelle analyse conserve](/fr/app/changing-the-analysis/#ce-quune-nouvelle-analyse-conserve)).
- Elle est **annulable**. L'historique de la demande la liste avec « Annuler » ([Corriger l'analyse](/fr/app/changing-the-analysis/#annuler)).
- Elle est **vérifiée au dernier moment**. Si l'analyse a changé entre la carte et la décision, rien n'est appliqué et René le dit (« Un autre utilisateur vient de décider ce besoin : rien n'a été appliqué. », « La proposition était périmée (l'analyse a changé entre-temps) : rien n'a été appliqué. »).

## Quand la file est vide

Quand aucun retour n'attend, la discussion dit « Aucun retour à analyser : tous sont analysés. ». Quand la session a lu toute la file, elle dit « La file est terminée. » et René donne le total (« J'ai analysé 5 retours et trouvé 8 besoins (6 rejoignent des demandes existantes, 2 nouvelles demandes). »), avec « Vos décisions » qui compte les issues. Un retour que René n'a pas pu lire deux fois reste nouveau : « Je n'ai pas réussi à lire … correctement, même après un second essai : il reste nouveau, rien n'est perdu. » Les retours qui contiennent des consignes adressées à René sont nommés à la fin, et rien n'est écrit à partir de leurs mots.

## À lire aussi

- [/analyser : analyser les retours](/fr/assistant/skill-analyser/) : la session dans la discussion de René, étape par étape.
- [Flux](/fr/app/flux/) : envoyer des retours cochés à l'analyse.
- [Le panneau latéral](/fr/app/side-panel/) : la même étape, sous chaque besoin.
- [René au travail](/fr/app/rene-at-work/) : ce que les écrans montrent pendant que René lit et écrit.
- [Corriger l'analyse](/fr/app/changing-the-analysis/) : annuler, l'historique et ce qu'une réinitialisation garde.
- [Du retour au thème](/fr/method/understanding-feedback/) : comment les besoins sont lus, vérifiés et rangés.
