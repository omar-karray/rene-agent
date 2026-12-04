---
title: Le pipeline, étape par étape
description: Toute la chaîne dans l'ordre, des messages clients à une story dans Plane, avec la commande ou le bouton qui lance chaque étape.
---

## L'image des post-its

La façon la plus simple d'expliquer PO Copilot, c'est un mur de post-its.

- **Ingest : ramasser les post-its.** Chaque message client est un post-it : un e-mail, un ticket Intake, un
  commentaire sur un élément du backlog, un commentaire in-app. Ils finissent tous sur le même mur, une fois chacun.
- **Analyze : les regrouper en tas.** C'est une carte d'affinités. Le modèle lit chaque post-it et note son type, son
  sentiment, son urgence et la fonctionnalité demandée. Le code regroupe ensuite les post-its en thèmes. Chaque tas
  qui demande quelque chose devient une **demande de fonctionnalité**, rapprochée du backlog dans Plane.
- **Prioritize : ordonner les tas.** C'est le vote par gommettes d'un atelier PO, sauf que chaque chiffre se
  décompose :
  - **Reach** (portée) : le nombre de comptes clients derrière le tas, compté par le code ;
  - **Impact** : jugé par le modèle, qui doit citer les retours qui le justifient ;
  - **Confiance** : calculée par le code à partir du volume, du nombre de canaux, de l'accord entre les messages et
    de la pression d'un compte unique ;
  - **Effort** : les points de story du backlog, ou la taille de T-shirt donnée par le modèle.

  Le code calcule `RICE = Reach × Impact × Confiance ÷ Effort` et les catégories MoSCoW sous la capacité du sprint.
  Les bugs restent hors du classement : ils reçoivent une gravité à la place, calculée par le code à la lecture de
  l'écran ([tri des bugs](/fr/product/understand/#le-tri-des-bugs-construit)).
- **Stories : rédiger le tas du haut.** Il devient une user story, que le PO valide avant qu'elle parte dans Plane.

## Les étapes

| # | Étape | Commande | Bouton | Ce qu'elle fait | Appel au modèle ? |
|---|---|---|---|---|---|
| 0 | Stack | `make up`, puis `make migrate` | aucun | Démarre tous les services et met le schéma de la base à jour. Sur une nouvelle machine, `make setup` fait les deux, plus le téléchargement du modèle d'embeddings et la configuration de Plane | non |
| 1 | Seed | `make seed` (`make seed T=plane` pour une seule cible) | aucun | Écrit les données fictives de Cadenza dans les canaux : les comptes clients, les e-mails dans Mailpit, les tickets Intake et les commentaires dans Plane, les commentaires in-app dans le stockage, et le backlog dans Plane | non |
| 2 | Ingest | `make ingest` | Console développeur → *Graphs & runs* → *Run ingest* (même chose que `POST /ingest/run`, qui la lance en arrière-plan) | Lit les quatre canaux dans la table `feedback` : écarte les doublons, rattache chaque message à son compte client, archive le message brut | non |
| 3 | Analyze | `make analyze` | Console développeur → *Graphs & runs* → *Run analyze* | Un appel au modèle par retour pas encore lu ; embeddings calculés en local, dans le processus ; les nouveaux retours rejoignent les thèmes existants, puis le reste est regroupé, par le code ; le modèle nomme les nouveaux thèmes ; demandes de fonctionnalité rédigées et rapprochées du backlog | oui |
| 4 | Prioritize | `docker compose exec copilot-api python -m app.graphs.prioritize --run` | Écran Priorisation → « Relancer l'analyse des priorités », ou *Run prioritize* dans la console | Le modèle juge chaque demande une fois ; le code calcule tout le reste et enregistre le passage | oui |
| 5 | Ajuster | aucune | Écran Priorisation : modifier l'Impact, l'Effort ou le MoSCoW, avec une note | Le code reclasse aussitôt. Une explication qui ne correspond plus au classement est signalée comme dépassée | non |
| 6 | Story | aucune | Écran User stories → choisir une demande → « Rédiger la story » | Le modèle rédige la story ; le PO corrige les mots si besoin | oui |
| 7 | Envoi dans Plane | aucune | Écran User stories → « Valider et envoyer dans Plane » | Crée l'élément de travail dans Plane, seulement sur validation du PO. Une seconde validation est refusée | non |

**Le seed n'existe que parce que les données sont fictives.** Cadenza et ses clients sont inventés : il faut donc
que quelqu'un dépose leurs messages dans les canaux. Chez un vrai client, ce sont les clients qui remplissent les
canaux eux-mêmes, en écrivant des e-mails, en ouvrant des tickets, en laissant des commentaires ; le pipeline commence
à l'étape 2.

La console développeur est une page interne pour qui fait tourner la stack ; le PO travaille dans les écrans du
produit.

### Chaque bouton montre le passage en direct

Ingest, analyze et prioritize démarrent tous en arrière-plan : le bouton reçoit aussitôt le numéro du passage, puis
le suit en direct, étape par étape, jusqu'à la fin. Chaque étape s'affiche dans l'ordre : en attente (gris), en cours
(qui pulse), terminée (✓ et sa durée) ou en échec (rouge). Sous les étapes : une barre de progression quand le nombre
d'éléments est connu (« 12/24 » demandes évaluées), le nombre d'appels au modèle, le temps écoulé, et l'erreur si le
passage échoue.

- **Console développeur → *Graphs & runs* → *Live run*** : *Run ingest*, *Run analyze* et *Run prioritize*, avec
  les noms des nœuds du graphe. Un seul passage à la fois depuis la carte ; un passage que l'API refuse (un autre
  tourne déjà) affiche sa raison. À la fin d'un ingest, une ligne donne ce que chaque canal a ajouté.
- **Écran Priorisation** : la même progression, dans les mots du PO : « Collecte des demandes ✓ → Évaluation de
  l'impact 12/24 → Proposition MoSCoW → Calcul du classement → Explications → Enregistrement ». Le classement se
  recharge tout seul à la fin du passage. Une page rechargée, ou ouverte en plein passage, retrouve le passage et
  continue de le suivre.

Le suivi en direct ne montre que des noms et des nombres, jamais les mots d'un client. Il est gardé en mémoire par
l'API : un passage lancé en ligne de commande (`make ingest`, `make analyze`) n'a pas de suivi en direct et apparaît
dans la table des passages à sa fin.

### Étape 4 : la commande et ses options

| Option | Effet |
|---|---|
| `--run` | Classe les demandes de fonctionnalité et enregistre les jugements du modèle : c'est ce qu'affiche l'écran Priorisation |
| `--dry-run` | Classe sans rien enregistrer d'autre que le journal du passage |
| `--list` | Liste les candidates : aucun appel au modèle, aucune écriture |
| `--lens <id>` | Pondère les segments avec une lentille stratégique : `croissance_enterprise` (« Croissance enterprise ») ou `retention_smb` (« Rétention SMB »). S'utilise avec `--run` ou `--dry-run` |

Il n'y a pas de cible `make` pour cette étape : la commande ci-dessus, ou le bouton.

## Bon à savoir

- **Chaque étape peut être relancée sans risque.** Un second seed ne crée rien, un second ingest n'ajoute rien, un
  second analyze sans rien de nouveau ne lit rien et n'appelle pas le modèle. Un second passage de priorisation juge
  à nouveau et enregistre un nouveau passage.
- **Lancer analyze et prioritize l'un après l'autre, jamais en même temps.** Les deux utilisent l'unique modèle
  local, et une analyse change les demandes à juger. L'API refuse de lancer l'une pendant que l'autre
  tourne ; la ligne de commande ne vérifie pas : attendez la fin de l'analyse.
- **Un seul passage de chaque sorte à la fois.** L'API refuse un second ingest, analyze ou prioritize tant que le
  premier tourne (HTTP 409), et les écrans disent pourquoi.
- **Le seed remplit les canaux, seul l'ingest remplit la table des retours.** Lancer analyze juste après le seed lit
  0 retour : il faut passer par l'ingest entre les deux.
- **Les étapes 1 et 2 ne comptent que quand les données changent** : un nouveau jeu de données, ou de nouveaux
  messages dans les canaux. La boucle de tous les jours, c'est 3 → 4 → 5, puis 6 → 7 pour la demande que le PO
  choisit.
- C'est le PO qui écrit dans le backlog. L'étape 7 n'a lieu que sur sa validation : le graphe des stories se met en
  pause (un `interrupt()` LangGraph) et attend cette décision. Voir [Confiance et sécurité](/fr/product/trust/).

:::note[État de démo]
`make demo-reset` remet toute la stack dans un état connu en une seule commande : voir [État de démo](/fr/foundations/demo-state/).
:::

## Chaque étape en détail

| Étape | Page |
|---|---|
| 0. Stack | [Stack et infrastructure](/fr/foundations/stack/) |
| 1. Seed | [Jeu de données Cadenza](/fr/foundations/dataset/) |
| 2. Ingest | [Comprendre les retours](/fr/product/understand/), et les [connecteurs](/fr/foundations/connectors/) par lesquels il lit |
| 3. Analyze | [Comprendre les retours](/fr/product/understand/) |
| 4–5. Prioriser et ajuster | [Arbitrer les priorités](/fr/product/prioritize/) |
| 6–7. Story et envoi | [Formaliser les stories](/fr/product/formalize/) |
