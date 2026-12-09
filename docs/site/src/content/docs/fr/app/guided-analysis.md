---
title: "Analyse guidée"
description: "Comment René place les nouveaux retours un par un pendant que le PO décide, depuis Flux ou depuis la discussion."
sidebar:
  order: 60
---

L'analyse guidée est la façon de ranger les nouveaux retours un par un pendant que la PO décide à chaque étape. Elle répond à : comment intégrer les retours arrivés depuis la dernière analyse sans lancer une analyse complète ? Cette page s'adresse à la PO. René lit un retour, en tire les besoins, les confronte à la documentation et propose où va chaque besoin ; la PO répond à chaque proposition. La même session tourne à deux endroits, l'écran « Flux » et la discussion avec René.

Un **retour** est un message d'un client. Un **besoin** est une chose qu'un retour demande. Une **demande** est une fonctionnalité ou un bug que des besoins réclament. Un **thème** est un groupe de demandes voisines.

<!-- screen: app-guided-panel.png -->

## Ce qu'est l'analyse guidée

L'analyse guidée prend les retours que René n'a jamais lus, du plus ancien au plus récent, et les traite dans une file ; une session démarrée sur un retour qui vient d'arriver (« Recevoir un retour client » dans Flux) prend celui-là en premier. Pour chaque retour, René lit les besoins exprimés, confronte chaque besoin à la documentation (il peut déjà exister, être livré, être une limite connue, être un défaut ou être nouveau) et propose un rangement : mettre le besoin dans une demande existante, ou dans une nouvelle demande que René rédige à partir du retour. Chaque proposition est une carte, et rien ne change tant que la PO n'a pas décidé.

L'analyse guidée **range des besoins dans des demandes**. Elle ne fabrique pas de thèmes : elle ne donne pas de thème à une nouvelle demande, c'est une analyse complète qui le fait. [Analyse](/fr/app/analysis/) explique les thèmes et comment suivre une analyse complète.

C'est le code qui conduit la session, pas le modèle. La file, l'ordre, les compteurs et les décisions relèvent du code ; René lit, confronte et rédige. La file est fixée au démarrage de la session : un retour qui arrive entre-temps attend la session suivante. Un retour dont la PO a figé la lecture par une décision antérieure n'est pas « non lu » et n'entre pas dans la file.

## Démarrer et reprendre

**Depuis Flux.** Le panneau s'ouvre dans la partie droite de [Flux](/fr/app/flux/), à la place du backlog, de deux façons. Après « Recevoir un retour client », une fois le nouveau retour lu, le panneau s'ouvre et la session démarre seule sur ce retour, comme si la PO avait appuyé sur « Commencer » : René le lit en premier, puis les autres retours non lus, du plus ancien au plus récent ([Recevoir un retour client](/fr/app/flux/#recevoir-un-retour-client)). Tant qu'une session attend la PO, le bouton de l'en-tête dit « Reprendre l'analyse » et l'ouvre. Le titre du panneau est « Analyser avec René ». Il commence par une introduction (« René lit un à un les retours pas encore lus, puis propose où ranger chacun de leurs besoins : dans une demande existante, ou dans une nouvelle demande qu'il rédige. Chaque proposition attend votre décision ; rien ne change sans vous. »), puis le nombre de retours non lus (« 3 retours pas encore lus. » ou « Tous les retours sont lus. ») et le bouton « Commencer ». Quand une session est finie et que de nouveaux retours sont arrivés, le bouton dit « Analyser les nouveaux retours ». La croix du panneau, « Fermer le panneau », le ferme (survol : « La session reste où elle en est : rouvrez le panneau pour la reprendre. ») ; la session reste où elle en est et rouvrir le panneau la reprend. Pendant le chargement de la session, le panneau dit « Chargement de la session… ».

**Depuis la discussion.** La commande `/analyser` démarre la même session dans la discussion avec René ([/analyser : analyser les retours](/fr/assistant/skill-analyser/)). La session est partagée : une étape faite dans la discussion rafraîchit le panneau, et inversement. Il y a une seule session, pas deux.

**Les pauses.** Une session attend une proposition, ou elle est en pause. Le panneau et la discussion disent pourquoi, avec l'une de ces phrases :

| Raison | Ce que dit l'écran |
|---|---|
| La PO l'a arrêtée | « Session arrêtée. « Reprendre » revient où vous en étiez. » |
| Le serveur du modèle ne répond plus | « Le serveur du modèle ne répond plus. « Reprendre » relit le même retour quand il répond. » |
| Plusieurs retours de suite n'avaient rien à proposer | « René a passé quelques retours sans rien à proposer. « Reprendre » continue la file. » (le panneau reprend de lui-même cette pause, sauf si la PO a demandé l'arrêt) |

Le bouton « Reprendre » continue là où la session s'était arrêtée. Si une autre analyse tourne, le panneau dit « Une analyse est déjà en cours : attendez qu'elle se termine. »

## Une étape

Une étape s'exécute, puis attend la PO. Pendant que René travaille, le panneau dit « René lit le retour et prépare sa proposition… » et, dessous, « Lecture, besoins, puis rangement : quelques appels au modèle. » Un bouton « Arrêter après ce retour » arrête la session à la fin du retour en cours (« La session s'arrêtera après ce retour. »).

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Une étape de l'analyse guidée
  accDescr: La session prend le prochain retour non lu, René lit ses besoins et les confronte à la documentation, puis propose où va chaque besoin. La PO décide chaque proposition ; la décision est appliquée, et la session passe à la proposition suivante ou au retour suivant.
  pick[Prendre le retour suivant]
  read[Lire les besoins]
  ground[Vérifier dans la documentation]
  place[Proposer un rangement]
  decide[La PO décide]
  apply[Appliquer la modification]
  pick --> read --> ground --> place --> decide --> apply
  apply --> pick
  class pick,apply step
  class read,ground,place step
  class decide po
```

<figcaption>René propose ; la session attend à l'étape ambre que la PO réponde.</figcaption>
</figure>

Pendant qu'une proposition attend, le panneau montre, de haut en bas :

- **L'avancement** : « Retour 3 sur 5 » avec une fine barre (« Avancement de la file »), et le compteur de l'en-tête du panneau, « n retours restants ».
- **« Retour en cours »** : le retour analysé, sous la forme d'une puce qui l'ouvre dans le [panneau latéral](/fr/app/side-panel/), et « Proposition 1 sur 2 » quand un retour mène à plusieurs propositions.
- **Des notes**, dites plutôt que cachées :
  - « Lecture invalide deux fois : ce retour reste non lu. »
  - « Rien à ranger : ce retour n'exprime aucune demande. »
  - « Retour signalé (consigne suspecte) : René ne rédige rien à partir de ses mots. »
  - « Ses besoins ne rejoignent aucune demande existante : ils restent ouverts. »
  - « Une demande complétée par le code : le modèle n'a pas répondu deux fois. »
- **La carte de proposition.** Son titre dit le genre : « Proposition de rattachement » (un besoin va dans une demande existante) ou « Proposition de nouvelle demande » (une demande que René rédige : son « Titre », sa « Description », et « Le besoin qu'elle rangera » ou « Les n besoins qu'elle rangera »). La carte montre « Avant » et « Après » et les mots en violet, écrits par René. Trois choix : « Appliquer », « Modifier » (changer le titre d'une nouvelle demande : le champ « Titre à appliquer » puis « Valider » ; le titre ne doit être ni vide, ni trop long, ni identique à celui proposé) et « Ignorer ».
- **Deux boutons à côté** : « Passer ce retour » (texte au survol : « Ignore cette proposition et les suivantes de ce retour : ses besoins restent ouverts. ») et « Arrêter » (« La session s'arrête ici, la proposition reste en attente : « Reprendre » y revient. »).

Sous l'étape, « Vos décisions » compte les issues de la session : « appliquée », « modifiée », « ignorée », « passée » et « périmée » (l'analyse a changé sous la proposition, donc rien n'a été appliqué). « Retours vus » liste les retours déjà traités avec le nombre de propositions de chacun (« aucune proposition », « 1 proposition »).

**Dans la discussion**, l'étape apparaît comme une carte titrée « Analyse guidée » avec le même avancement, la même puce, les mêmes notes et la même carte de proposition. La PO répond avec les boutons de la carte, avec « oui » ou « non », ou avec les boutons « Passer », « Arrêter » et « Reprendre ». Le fil répète la réponse (« Appliquer », « Modifier : « … » », « Ignorer », « Passer ») et confirme ce qui a été fait : « Proposition appliquée. », « Proposition appliquée avec votre titre. », « Proposition ignorée. » ou « Retour passé : ses besoins restent ouverts. » Le code refuse une réponse qui ne convient pas, et dit pourquoi : « Cette proposition n'est plus celle à l'écran : la session a avancé (depuis Flux ou un autre message). Voici où elle en est. », « Aucune proposition n'attend votre décision. », « La session n'est pas en pause : rien à reprendre. », « Une analyse est déjà en cours : réessayez quand elle sera terminée. », « Titre refusé, rien n'a changé : … » (« le titre est vide. », « le titre est trop long. », « le titre est celui proposé. », « cette proposition n'a pas de titre à modifier. ») ou « L'analyse guidée n'est pas disponible ici. » Pendant que René travaille sur un tour, le fil montre son état : « En attente du modèle : il termine une autre demande… », « Réflexion… », « Consultation des données… », « Rédaction de la réponse… » et « Vérification des chiffres… ».

## Ce que change une décision

Une réponse « Appliquer » (ou « Modifier » puis « Valider ») écrit une modification dans l'historique de la PO : un **rattachement** (« Rattachement ») quand un besoin rejoint une demande existante, ou une **nouvelle demande** (« Nouvelle demande ») quand la demande de René est créée. La modification est attribuée à René, acceptée par la PO, et faite depuis l'écran ou la discussion. Trois propriétés en découlent :

- Elle **tient**. Une analyse ultérieure laisse le besoin rangé où il est, et « Reset analysis » dans la console la garde, sauf si la réinitialisation est réglée pour oublier les décisions de la PO ([Ce qu'une nouvelle analyse conserve](/fr/app/changing-the-analysis/#ce-quune-nouvelle-analyse-conserve)).
- Elle est **annulable**. L'historique de la demande la liste avec « Annuler » ([Corriger l'analyse](/fr/app/changing-the-analysis/#annuler)).
- Elle est **vérifiée au dernier moment**. Si l'analyse a changé entre la proposition et la décision, la proposition est « périmée » et rien n'est appliqué.

« Ignorer » ne change rien : le besoin reste ouvert et la prochaine analyse peut le ranger.

## Quand la file est vide

Quand aucun retour n'est non lu, le panneau dit « Tous les retours sont lus. » et la discussion dit « Aucun retour à analyser : tous sont déjà lus. ». Quand la session a lu toute la file, elle dit « La file est terminée : chaque retour a été lu. » avec le bilan des décisions. Dans les données de démonstration, la dernière session a pris 5 retours et appliqué 2 propositions ; 3 retours sont restés non lus parce que leur lecture a échoué deux fois (« Lecture invalide deux fois : ce retour reste non lu. »).

## À lire aussi

- [/analyser : analyser les retours](/fr/assistant/skill-analyser/) : la même session dans la discussion avec René.
- [Flux](/fr/app/flux/) : l'écran où s'ouvre le panneau.
- [Corriger l'analyse](/fr/app/changing-the-analysis/) : annuler, historique et ce qu'une réinitialisation garde.
- [Du retour au thème](/fr/method/understanding-feedback/) : comment les besoins sont lus, confrontés à la documentation et rangés.
