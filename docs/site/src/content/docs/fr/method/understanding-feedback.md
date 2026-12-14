---
title: Du retour au thème
description: Comment René lit les retours clients en besoins, les vérifie dans la documentation, les regroupe en demandes et en thèmes, et signale les signaux faibles ou suspects.
sidebar:
  order: 20
---

Cette page explique comment René transforme un retour (un message d'un client) en besoins, en demandes et en thèmes. Elle s'adresse aux PO qui veulent savoir pourquoi une demande existe, et aux relecteurs qui vérifient ce que décide le modèle.

## Du retour au thème

L'analyse se déroule en quatre étapes. Chaque exécution ne lit que les retours qu'elle n'a pas encore lus. Le modèle écrit (besoins, demandes, noms de thèmes) et juge (ce que dit la documentation) ; le code regroupe, compte et tranche.

Quand la PO analyse les retours un par un avec René, le même travail se fait en deux étapes : d'abord les besoins (ce que le retour demande), puis où va chaque besoin (la demande qu'il rejoint). Voir [Deux étapes avec la PO](#deux-étapes-avec-la-po) plus bas.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: L'analyse en quatre étapes
  accDescr: Les nouveaux retours sont lus en besoins, les besoins sont ancrés dans la documentation, regroupés en demandes rapprochées du backlog, puis les demandes sont regroupées en thèmes.
  fb[Nouveaux retours]
  read[Lire les retours]
  ground[Ancrer les besoins]
  plan[Regrouper en demandes]
  themes[Regrouper en thèmes]
  fb --> read --> ground --> plan --> themes
  class fb src
  class read,ground,plan,themes step
```

<figcaption>Chaque étape garde les ids des retours derrière son résultat.</figcaption>
</figure>

### Lire les besoins

Un besoin est une chose que le produit devrait faire ou cesser de faire, écrite par René avec les citations du client. Un retour peut contenir plusieurs besoins : jusqu'à 6. Les retours sont lus par paquets de 25. Un retour qui tente de donner des instructions à une IA est signalé à cette étape (voir Signalements plus bas), et son texte n'atteint plus jamais un modèle.

Les besoins sont des objets que René et la PO modifient tous les deux : la PO peut reformuler un besoin, le scinder en deux, le fusionner avec un autre besoin du même retour, ajouter un besoin que René a manqué, en supprimer un, ou demander à René de le juger autrement (« Juger autrement »). Chaque modification est gardée dans l'historique, et René la remarque au tour suivant. Un besoin porte une clé de la forme `BES-<n>` dans l'API ; ce n'est pas une pastille cliquable à l'écran.

### Ancrer un besoin

L'ancrage vérifie un besoin dans la documentation de Cadenza (son wiki, en français). Le code cherche les 4 sections les plus proches du besoin. Si la meilleure similarité est sous 0,45, ou s'il n'y a aucune section, le code tranche seul : « défaut » quand la lecture y a vu un bug, sinon « nouveau ». Sinon le modèle rend un verdict par besoin et cite les sections sur lesquelles il repose.

| Résolution | Sens | Devient une demande |
|---|---|---|
| existe | La documentation le décrit comme disponible | Non |
| livré | Une note de version dit qu'il est livré | Non |
| limite connue | La documentation le décrit comme une limite ou une absence | Oui, comme fonctionnalité |
| défaut | La documentation le décrit comme disponible, et le client dit que ça ne marche pas | Oui, comme bug |
| nouveau | La documentation n'en dit rien | Oui |

Un retour que la PO sort de l'analyse est mis à part, et peut y être remis. Le code vérifie la réponse : chaque besoin est jugé une fois, chaque citation figure parmi les sections montrées, un verdict autre que « nouveau » repose sur au moins une section, et « livré » repose sur une note de version. Une réponse erronée repart une fois vers le modèle. Quand le modèle se trompe deux fois, le code tranche seul, sur la même règle que plus haut (« défaut » quand la lecture y a vu un bug, sinon « nouveau »), marque le verdict comme tranché par le code et en donne la raison : « Le modèle n'a pas pu justifier son verdict deux fois de suite : le code a tranché seul, sans citer la documentation. » Un retour dont tous les besoins sont répondus par la documentation devient une question, pas une demande. Un besoin confirmé (une limite connue ou un défaut dont le verdict cite une section) est aussi l'un des quatre critères de la [Confiance](/fr/method/rice/#confiance) ; un défaut tranché par le code, sans section, ne l'est pas.

### Demandes

Une demande est une fonctionnalité ou un bug que réclament un ou plusieurs besoins. Les besoins sont regroupés par type, jamais un bug avec une fonctionnalité, par regroupement hiérarchique sur des vecteurs calculés sur notre machine : les groupes fusionnent tant que leur distance cosinus moyenne reste au plus 0,395. Un groupe peut n'avoir qu'un besoin : une voix isolée n'est jamais perdue. Un nouveau besoin rejoint une demande existante de son type quand sa similarité atteint au moins 0,605. Un groupe peu cohérent (cohésion sous 0,85) est montré au modèle en paquets de besoins presque identiques, et le modèle dit lesquels forment une même demande, 4 demandes au plus par groupe.

Chaque demande est ensuite rapprochée du backlog (les éléments déjà dans Plane). Le code montre au plus 5 tickets dont le titre est le plus proche de la demande (similarité d'au moins 0,6), plus jusqu'à 2 tickets sous lesquels sont postés des commentaires de la demande. Le modèle donne à chacun une relation (même besoin, le couvre, en partie, voisin, différent) et une raison. Le code tranche : l'unique « même besoin », sinon l'unique « le couvre » ; une égalité ou rien donne une nouvelle demande, laissée à la PO.

### Thèmes

Un thème regroupe des demandes voisines, bugs et fonctionnalités ensemble. Le code fusionne les demandes tant que leur distance cosinus moyenne reste au plus 0,22. Un groupe devient un thème s'il réunit au moins 2 demandes ou au moins 4 retours distincts ; sinon ses demandes restent sans thème (« Hors thème ») et sont regroupées à nouveau à l'analyse suivante. Une nouvelle demande rejoint un thème existant quand sa similarité atteint au moins 0,78, et la rejoindre ne change jamais le nom du thème. Le modèle lit les demandes les plus appuyées du groupe et écrit un nom, un résumé et de 1 à 4 problèmes d'utilisateur, sans aucun chiffre.

### Deux étapes avec la PO

Dans une analyse guidée, René s'arrête deux fois pour chaque retour.

1. **Étape 1, les besoins.** René montre les besoins qu'il a lus, chacun avec sa citation et son type (bug ou fonctionnalité). La PO les modifie, en ajoute un, en retire un ou demande un autre jugement, puis valide les besoins.
2. **Étape 2, où ils vont.** Pour chaque besoin, le code choisit la route : il rejoint une demande existante, la quitte pour une autre, devient une nouvelle demande, attend (« Plus tard »), s'arrête sans suite (« Sans suite »), ou ne prend aucune demande parce que la documentation y répond déjà (« Déjà possible », « Déjà livré » : rien n'est écrit pour lui, sauf si la PO le range). Chaque besoin encore en jeu est sur la carte. René écrit seulement une phrase pour dire pourquoi (« Pourquoi »). Quand le modèle ne donne pas de raison, le code écrit la sienne, par exemple « Aucune demande proche, et aucune rédigée pour lui. ». La PO peut garder la route de René, choisir une autre demande, créer une nouvelle demande (type, thème, titre) ou laisser le besoin pour l'instant.

« Plus tard » garde le besoin : le retour apparaît alors comme partiel (« n besoins à traiter ») et le besoin revient à la prochaine décision. « Sans suite » est une décision : le besoin n'est plus proposé.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Les deux étapes d'une analyse guidée
  accDescr: René lit les besoins d'un retour et la PO les arrête à l'étape 1. À l'étape 2 le code choisit la route de chaque besoin, René dit pourquoi en une phrase, et la PO valide ou choisit une autre route.
  read[René lit les besoins]
  needs[Étape 1<br/>la PO arrête les besoins]
  routes[Étape 2<br/>le code choisit les routes]
  why[René dit pourquoi]
  decide[La PO valide<br/>ou choisit une autre route]
  done[Demandes et thèmes]
  read --> needs --> routes --> why --> decide --> done
  class read,why step
  class routes,done src
  class needs,decide po
```

<figcaption>Le code choisit chaque route ; René ne fait que l'expliquer.</figcaption>
</figure>

Le parcours des écrans est dans [L'analyse guidée](/fr/app/guided-analysis/).

## Tendances

Un thème est en hausse (« En hausse ») quand il a au moins 8 retours dans les 14 derniers jours et plus de 50 % de croissance par rapport aux 14 jours d'avant. Le code compte sur l'horloge de démo quand il lit les thèmes ; le résultat n'est jamais enregistré. Un retour daté après l'horloge de démo compte comme récent.

## Signalements

| Signalement | Quand | Effet |
|---|---|---|
| Consigne suspecte | Un retour tente de donner des instructions à une IA | Exclu de tous les facteurs du score et du tri des bugs, listé avec sa raison, plus jamais montré à un modèle ; la PO le lit en entier dans le panneau latéral |
| Pression d'un compte unique | Toute la demande vient d'un seul compte, ou seulement de collaborateurs de Cadenza | La confiance est plafonnée à faible ; Reach garde le vrai nombre de comptes |
| Signal faible | La confiance est faible | La demande ne peut pas être proposée au-dessus de Could |

## Voir aussi

- [Le score RICE](/fr/method/rice/) : comment une demande est notée.
- [Référence de la méthode (générée)](/fr/method/reference/) : les mêmes constantes, lues dans le code.

## Sous le capot

Les graphes qui exécutent ces étapes sont décrits dans [Le graphe d'analyse](/fr/core/analysis/).
