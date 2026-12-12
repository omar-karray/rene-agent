---
title: "Analyse guidée"
description: "Comment René place les nouveaux retours un par un pendant que le PO décide, dans la discussion pendant que le PO décide, et les façons de la lancer."
sidebar:
  order: 60
---

L'analyse guidée est la façon de ranger les nouveaux retours un par un pendant que la PO décide à chaque étape. Elle répond à : comment intégrer les retours arrivés depuis la dernière analyse sans lancer une analyse complète ? Cette page s'adresse à la PO. René lit un retour, en tire les besoins, les confronte à la documentation et propose où va chaque besoin ; la PO répond à chaque proposition. La session tourne dans la discussion avec René.

Un **retour** est un message d'un client. Un **besoin** est une chose qu'un retour demande. Une **demande** est une fonctionnalité ou un bug que des besoins réclament. Un **thème** est un groupe de demandes voisines.

## Ce qu'est l'analyse guidée

L'analyse guidée prend les retours que René n'a jamais lus, du plus ancien au plus récent, et les traite dans une file ; une session démarrée sur un retour donné (`/analyser FB-412`, ou « Recevoir un retour client » dans Flux) prend celui-là en premier. Pour chaque retour, René lit les besoins exprimés, confronte chaque besoin à la documentation (il peut déjà exister, être livré, être une limite connue, être un défaut ou être nouveau) et propose un rangement : mettre le besoin dans une demande existante, ou dans une nouvelle demande que René rédige à partir du retour. Chaque proposition est une carte, et rien ne change tant que la PO n'a pas décidé.

L'analyse guidée **range des besoins dans des demandes**. Elle ne fabrique pas de thèmes : elle ne donne pas de thème à une nouvelle demande, c'est une analyse complète qui le fait. [Analyse](/fr/app/analysis/) explique les thèmes et comment suivre une analyse complète.

C'est le code qui conduit la session, pas le modèle. La file, l'ordre, les compteurs et les décisions relèvent du code ; René lit, confronte et rédige. Un retour qui arrive pendant une session rejoint sa file : René le prend en arrivant au bout de la file, après les retours qui y sont déjà. Un retour déjà dans la file n'est jamais pris deux fois : une lecture qui a échoué ne revient pas dans la même session. Un retour dont la PO a figé la lecture par une décision antérieure n'est pas « non lu » et n'entre pas dans la file.

## Démarrer et reprendre

La session vit dans la discussion avec René ; il y a une seule session à la fois. Quatre points d'entrée y mènent :

- **`/analyser`** démarre la session, la reprend quand elle est en pause, ou montre la proposition qui attend ([/analyser : analyser les retours](/fr/assistant/skill-analyser/)).
- **`/analyser FB-412`** (une clé de retour) démarre une nouvelle session sur ce retour en premier, quand il est non lu ; René poursuit ensuite avec les autres retours non lus, du plus ancien au plus récent. Quand une session attend déjà, la commande montre la session en attente comme avant : la clé ne passe pas devant la file.
- **« Recevoir un retour client »** dans [Flux](/fr/app/flux/) fait écrire un retour fictif ; une fois que la PO l'a envoyé et que René l'a lu, la discussion de René s'ouvre et envoie d'elle-même `/analyser FB-<n>`, pour le nouveau retour ([Recevoir un retour client](/fr/app/flux/#recevoir-un-retour-client)). Si une réponse est encore en cours d'écriture dans la discussion à ce moment-là, la commande est placée dans la zone de saisie pour que la PO l'envoie.

**Les pauses.** Une session attend une proposition, ou elle est en pause. La discussion dit pourquoi, avec l'une de ces phrases :

| Raison | Ce que dit la discussion |
|---|---|
| La PO l'a arrêtée | « Session arrêtée. « Reprendre » revient où vous en étiez. » |
| Le serveur du modèle ne répond plus | « Le serveur du modèle ne répond plus. « Reprendre » relit le même retour quand il répond. » |
| Plusieurs retours de suite n'avaient rien à proposer | « René a passé quelques retours sans rien à proposer. « Reprendre » continue la file. » (dans la discussion, le code reprend de lui-même cette pause, quelques fois par message) |

Le bouton « Reprendre » continue là où la session s'était arrêtée. Si un autre traitement tourne, la discussion le nomme, par exemple « L'analyse des retours est en cours. Réessayez dans un instant, quand elle sera terminée. » ou « Le classement est en cours de calcul. Réessayez dans un instant, quand il sera terminé. »

## Une étape

Une étape s'exécute, puis attend la PO. Dans la discussion, elle apparaît comme un bloc dessiné par le code, avec les mêmes éléments à chaque fois ; [/analyser : analyser les retours](/fr/assistant/skill-analyser/) le décrit en détail.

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

Une étape montre :

- **L'avancement** : « Retour 3 sur 5 » avec la puce du retour, qui l'ouvre dans le [panneau latéral](/fr/app/side-panel/), et « Proposition 1 sur 2 » quand un retour mène à plusieurs propositions.
- **Des notes**, dites plutôt que cachées :
  - « Lecture invalide deux fois : ce retour reste non lu. »
  - « Rien à ranger : ce retour n'exprime aucune demande. »
  - « Retour signalé (consigne suspecte) : René ne rédige rien à partir de ses mots. »
  - « Ses besoins ne rejoignent aucune demande existante : ils restent ouverts. »
  - « Une demande complétée par le code : le modèle n'a pas répondu deux fois. »
- **La carte de proposition.** Son titre dit le genre : « Proposition de rattachement » (un besoin va dans une demande existante) ou « Proposition de nouvelle demande » (une demande que René rédige : son « Titre », sa « Description », et « Le besoin qu'elle rangera » ou « Les n besoins qu'elle rangera »). La carte montre « Avant » et « Après » et les mots en violet, écrits par René. Trois choix : « Appliquer », « Modifier » (changer le titre d'une nouvelle demande : le champ « Titre à appliquer » puis « Valider » ; le titre ne doit être ni vide, ni trop long, ni identique à celui proposé) et « Ignorer ».
- **Des boutons à côté** : « Passer » (ignorer cette proposition et les suivantes du même retour : ses besoins restent ouverts), « Arrêter » (la session s'arrête ici et la proposition reste en attente) et « Reprendre ».

La PO répond avec les boutons de la carte, avec « oui » ou « non », ou avec les boutons « Passer », « Arrêter » et « Reprendre ». Le fil répète la réponse (« Appliquer », « Modifier : « … » », « Ignorer », « Passer ») et confirme ce qui a été fait : « Proposition appliquée. », « Proposition appliquée avec votre titre. », « Proposition ignorée. » ou « Retour passé : ses besoins restent ouverts. » Le code refuse une réponse qui ne convient pas, et dit pourquoi : « Cette proposition n'est plus celle à l'écran : la session a avancé (depuis Flux ou un autre message). Voici où elle en est. », « Aucune proposition n'attend votre décision. », « La session n'est pas en pause : rien à reprendre. », « Une étape de l'analyse est déjà en cours (ici, dans le panneau de Flux ou ailleurs). Réessayez dans un instant, quand elle sera terminée. », « Titre refusé, rien n'a changé : … » (« le titre est vide. », « le titre est trop long. », « le titre est celui proposé. », « cette proposition n'a pas de titre à modifier. ») ou « L'analyse guidée n'est pas disponible ici. » Pendant que René travaille sur un tour, le fil montre son état : « En attente du modèle : il termine une autre demande… », « Réflexion… », « Consultation des données… », « Rédaction de la réponse… » et « Vérification des chiffres… ».

Quand la session se termine, « Vos décisions » compte les issues : « appliquée », « modifiée », « ignorée », « passée » et « périmée » (l'analyse a changé sous la proposition, donc rien n'a été appliqué).

## Ce que change une décision

Une réponse « Appliquer » (ou « Modifier » puis « Valider ») écrit une modification dans l'historique de la PO : un **rattachement** (« Rattachement ») quand un besoin rejoint une demande existante, ou une **nouvelle demande** (« Nouvelle demande ») quand la demande de René est créée. La modification est attribuée à René, acceptée par la PO, et faite depuis la discussion. Trois propriétés en découlent :

- Elle **tient**. Une analyse ultérieure laisse le besoin rangé où il est, et « Reset analysis » dans la console la garde, sauf si la réinitialisation est réglée pour oublier les décisions de la PO ([Ce qu'une nouvelle analyse conserve](/fr/app/changing-the-analysis/#ce-quune-nouvelle-analyse-conserve)).
- Elle est **annulable**. L'historique de la demande la liste avec « Annuler » ([Corriger l'analyse](/fr/app/changing-the-analysis/#annuler)).
- Elle est **vérifiée au dernier moment**. Si l'analyse a changé entre la proposition et la décision, la proposition est « périmée » et rien n'est appliqué.

« Ignorer » ne change rien : le besoin reste ouvert et la prochaine analyse peut le ranger.

## Quand la file est vide

Quand aucun retour n'est non lu, la discussion dit « Aucun retour à analyser : tous sont déjà lus. ». Quand la session a lu toute la file, elle dit « La file est terminée : chaque retour a été lu. » avec le bilan des décisions. Dans les données de démonstration, la dernière session a pris 5 retours et appliqué 2 propositions ; 3 retours sont restés non lus parce que leur lecture a échoué deux fois (« Lecture invalide deux fois : ce retour reste non lu. »).

## À lire aussi

- [/analyser : analyser les retours](/fr/assistant/skill-analyser/) : la session dans la discussion avec René, étape par étape.
- [Flux](/fr/app/flux/) : « Recevoir un retour client ».
- [Corriger l'analyse](/fr/app/changing-the-analysis/) : annuler, historique et ce qu'une réinitialisation garde.
- [Du retour au thème](/fr/method/understanding-feedback/) : comment les besoins sont lus, confrontés à la documentation et rangés.
