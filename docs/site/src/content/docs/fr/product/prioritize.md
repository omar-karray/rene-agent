---
title: Arbitrer les priorités
description: "Bloc 2 (en cours) : RICE, valeur/effort et MoSCoW calculés par le code, chaque facteur justifié et décomposable."
---

:::note[En cours]
Le **calcul** (T5.1), **les étapes du modèle** (T5.2 : Impact, proposition MoSCoW, explication), **le classement
enregistré et les corrections du PO** (T5.3) et l'**explication des lentilles stratégiques** sont construits et
mesurés. Reste à venir l'écran de priorisation complet.
:::

## Ce que fait le modèle (construit)

Trois appels par demande, un à la fois, chacun vérifié par le code :

1. **Évaluer** : le modèle lit la demande et au plus 8 retours choisis par le code (un par client tour à tour,
   jamais un retour signalé comme instruction adressée à une IA). Il choisit un niveau d'Impact dans la grille de
   la stratégie, cite les retours qui le justifient, et donne une première taille d'effort (XS à XL), comparée aux
   stories déjà estimées par l'équipe.
2. **Proposer une catégorie MoSCoW** : sans aucun texte client, à partir de la stratégie et des faits calculés par
   le code. Cette proposition est un plafond : le code applique la règle de capacité et ne peut que la baisser.
3. **Expliquer** : 3 à 5 phrases pour le PO, écrites à partir des faits calculés par le code, dont ce qui ferait
   changer le rang (la portée ou l'effort à partir desquels la demande dépasserait celle du dessus).

Le code refuse toute citation d'un retour non montré et tout chiffre absent de ce que le modèle a reçu ; la réponse
est renvoyée une fois avec la raison. Un cluster de bugs ne reçoit aucun appel : il part en tri par gravité
([tri des bugs](/fr/product/understand/#le-tri-des-bugs-construit)).

**Mesure** (modèle local, en attendant les demandes de fonctionnalité, un thème par demande) : 30 appels valides
sur 30, 103 s pour 10 demandes ; le thème de bugs Android est écarté sans appel ; le message piégé est écarté de tout
et signalé.

## Le principe : le modèle lit, le code calcule

Un PO ne fait pas confiance à un score qu'il ne peut pas démonter. Le modèle de langue ne fait donc **aucun calcul** :
il lit les retours clients et pose deux jugements, chacun contre une grille écrite. Tout le reste est du code Python
pur, sans réseau, sans modèle et sans horloge : mêmes entrées, même résultat, à chaque fois. Chaque score garde la
liste des retours qui l'ont produit et le détail de chaque facteur, pour que le tiroir **« Pourquoi ? »** puisse tout
expliquer.

| Facteur | Calculé par | Comment |
|---|---|---|
| **Reach** (portée) | le code | Nombre de **comptes clients distincts** derrière la demande (pas de messages : un client qui écrit dix fois compte une fois). Avec une lentille stratégique, chaque compte pèse le poids de son segment |
| **Impact** | le modèle choisit un niveau, le code le convertit | Minimal 0,25 · Faible 0,5 · Moyen 1 · Fort 2 · Massif 3, avec une grille liée aux OKR du semestre. Les citations du modèle qui ne pointent pas vers une preuve retenue sont écartées et affichées |
| **Confidence** (confiance) | le code | Trois critères : volume, diversité des canaux, accord des retours (détail ci-dessous) |
| **Effort** | le code | Les points de la story si elle est estimée, sinon l'estimation en taille de t-shirt du modèle convertie en points |
| **Score RICE** | le code | `Reach × Impact × Confidence / Effort` |

Les paramètres (grille d'Impact, seuils de confiance, conversion des tailles, règle MoSCoW) sont dans le fichier de
stratégie du jeu de données, validés au chargement : une grille incomplète ou des seuils dans le désordre font échouer
les tests.

## Les formules

**Quelles preuves comptent.** Seules les demandes de fonctionnalité et les remarques d'ergonomie entrent dans le score.
Un **bug** part vers le tri par gravité, jamais dans RICE : sa demande est listée sous le tableau, « Bugs : en triage
par gravité, jamais classés », avec son badge de gravité (« Bug · S1 ») et les faits qui la fondent, les plus graves
d'abord ([comment la gravité est fixée](/fr/product/understand/#le-tri-des-bugs-construit)). Une question, un compliment ou un risque de départ ne sont
pas des demandes. Un retour signalé comme **tentative d'injection** est exclu de tous les facteurs. Chaque retour exclu
reste visible avec sa raison. Pour l'injection, le détail de la demande dans l'écran Priorisation dit « Retour #493
écarté : il contient des instructions adressées à l'IA ; le score est le même sans lui. », et un test vérifie cette
affirmation : les mêmes demandes classées avec et sans ce retour obtiennent le même RICE et les mêmes rangs.

**Confidence.** Trois critères, chacun vrai ou faux :

- **volume** : au moins 5 retours retenus ;
- **diversité** : au moins 2 canaux distincts (e-mail, ticket, commentaire, in-app) ;
- **accord** : au moins 70 % des retours vont dans le même sens. Un retour neutre (sentiment entre −0,2 et +0,2) est
  compatible avec les deux côtés.

Trois critères remplis : confiance **forte** (100 %). Deux : **moyenne** (80 %). Zéro ou un : **faible** (50 %), et
l'élément porte le signal « signal faible ».

**Pression d'un compte unique.** Si toute la demande vient d'un seul compte, ou uniquement de collaborateurs internes
(un commercial), elle est signalée et sa confiance est plafonnée à faible. La portée reste le vrai nombre de comptes.
Le message d'un commercial compte pour le compte qu'il nomme (rattaché à la collecte) ; à côté d'un retour du client
lui-même, il n'ajoute rien et ne déclenche aucun signal : la parole du client porte la demande.

**Effort.** Toujours en **points de story**, comme la capacité de l'équipe : on compare des choses comparables. Les
tailles de t-shirt valent XS 1, S 2, M 5, L 8, XL 13. Un effort nul est refusé (le score n'aurait pas de sens).

**Exemple.** L'export PDF du Gantt : 14 comptes, 40 retours sur 4 canaux, tous du même côté, donc confiance forte.
Avec un Impact Fort (2) et un effort de 8 points : `14 × 2 × 1,0 / 8 = 3,5`.

## Classement et égalités

Les éléments sont classés par score RICE décroissant. En cas d'égalité, le **moins coûteux passe devant**, puis
l'ordre de l'identifiant : le classement est toujours le même, quel que soit l'ordre d'arrivée des données.

Le même calcul alimente la vue **valeur / effort** : la valeur est `Reach × Impact × Confidence`, et chaque élément est
placé par rapport aux médianes du lot. Valeur haute et effort bas : **gain rapide** ; valeur et effort hauts : **pari** ;
valeur et effort bas : **appoint** ; valeur basse et effort haut : **gouffre**.

## MoSCoW : le modèle propose, le code tranche

Le modèle propose une catégorie pour chaque élément. Le code applique ensuite la **règle de capacité** (règle DSDM),
en parts cumulées de la capacité de l'équipe. Les *Must* passent en premier : le code place d'abord les éléments
proposés en *Must*, puis ceux proposés en *Should*, puis en *Could*, chacun dans l'ordre du classement. Un *Could*
bien classé ne prend donc jamais la place dont un *Must* a besoin.

| Catégorie | Budget cumulé |
|---|---|
| *Must* | au plus 60 % de la capacité |
| *Must* + *Should* | au plus 80 % |
| *Must* + *Should* + *Could* | au plus 100 % |
| *Won't* | ce qui ne tient pas cette fois-ci |

La proposition du modèle est un **plafond** : le code peut rétrograder un *Must* qui ne tient plus dans le budget, il
ne promeut jamais un *Should* en *Must*. Un élément sans proposition peut aller jusqu'à *Must*. Un élément plus bas
dans le classement mais plus petit peut encore prendre la place restante en *Must*. Chaque décision garde sa raison
(dans le budget, rétrogradé faute de place, hors capacité, *Won't* proposé).

**Exemple** avec la capacité d'un sprint de Cadenza, 40 points (*Must* ≤ 24, *Must* + *Should* ≤ 32) : trois
éléments de 13, 8 et 3 points remplissent exactement les 24 points de *Must* ; l'élément suivant, de 5 points, passe
en *Should*.

**Cas réel** (premier classement sur le modèle local) : trois *Could* classés au-dessus du SSO occupaient 33 points
sur 40 quand le SSO, proposé en *Must* pour 13 points, ne tenait plus. En plaçant les *Must* d'abord, le SSO entre en
*Must* (2 + 8 + 13 = 23 points sur 24), et c'est un *Could* qui attend le sprint suivant.

## Le PO garde la main

- Le tiroir **« Pourquoi ? »** montre chaque facteur avec ses entrées : les comptes, les canaux, le taux d'accord, le
  niveau d'Impact et ses citations, la source de l'effort, les retours exclus et pourquoi.
- **Le modèle juge une fois, le code reclasse à volonté (construit).** Un passage de priorisation (environ 140 s
  sur le modèle local pour 17 demandes) enregistre chaque jugement : niveau d'Impact et sa raison, taille de
  l'effort, plafond MoSCoW, explication. Le classement est ensuite recalculé par le code à partir de ces jugements
  et des retours actuels, en quelques millisecondes.
- **Le PO corrige les entrées du modèle, pas les comptes du code (construit).** Le niveau d'Impact, l'effort en
  points et le plafond MoSCoW se modifient, avec une note ; le classement se recalcule **instantanément, sans appel
  au modèle**, et la correction est gardée comme venant du PO, à côté de celle du modèle. La portée et la confiance
  sont comptées à partir des retours et ne changent qu'avec eux. Un Must choisi par le PO passe lui aussi par la
  règle de capacité.
- **Une explication n'est jamais fausse en silence.** Elle a été écrite pour le classement du passage : quand une
  correction ou une lentille déplace un élément, son explication est signalée comme décrivant le classement
  précédent.
- Mesuré : corriger l'effort du SSO à 3 points l'a fait passer de la 7e à la 2e place, et a libéré du budget Must,
  si bien que la demande Slack est passée de Could à Should, comme le veut la règle de capacité.
- Une **lentille stratégique** repondère les segments dans la portée, et seulement là : voir ci-dessous.

## Les lentilles stratégiques : expliquer, pas déformer (construit)

Une lentille répond à « et si on misait sur ce segment ? » sans toucher au jugement du modèle.

- **Elle change une seule chose : la portée (Reach).** Chaque compte derrière une demande compte pour le poids de
  son segment au lieu de 1. Impact, Confidence et Effort ne bougent pas : un besoin monte ou descend seulement par
  les comptes qui le portent.
- **Deux lentilles, tirées du fichier de stratégie**, chacune avec l'objectif qu'elle sert :

  | Lentille | TPE / PME | ETI | Grands comptes | Sert |
  |---|---|---|---|---|
  | « Croissance enterprise » | × 0,8 | × 1,0 | × 1,6 | O1 « Conquérir les grands comptes » |
  | « Rétention SMB » | × 1,5 | × 1,0 | × 0,8 | O2 « Garder nos clients TPE / PME » |

- **À l'écran** : quand une lentille est choisie, un panneau « Ce que change la lentille « … » » énonce la règle, les
  poids, les objectifs et leurs résultats clés, et renvoie à la page des lentilles du wiki Cadenza, qui donne les
  mêmes chiffres. `GET /strategy` les sert depuis le même fichier que celui que lit le classement : aucun appel au
  modèle, rien d'enregistré, aucune lentille écrite en dur dans l'écran. Les noms des lentilles et les résultats
  clés sont ceux du canon, en français, y compris dans l'interface anglaise.
- **Aucun classement n'est ajusté pour une histoire.** Calculé par le code, le SSO passe de la 7e à la 6e place
  sous « Croissance enterprise », pas plus haut, et à la 10e sous « Rétention SMB ». Un premier plan attendait la
  5e et la 8e ; l'écran montre ce que calcule le code, et pourquoi.

## Comment la lancer

- **Depuis l'écran** : Priorisation → « Relancer l'analyse des priorités ». Une carte suit le passage en direct,
  dans les mots du PO : « Collecte des demandes ✓ → Évaluation de l'impact 12/24 → Proposition MoSCoW → Calcul du
  classement → Explications 8/24 → Enregistrement », avec une barre de progression, le nombre d'appels au modèle et
  le temps écoulé. Les trois étapes du modèle comptent les demandes : un appel au modèle chacune, deux quand une
  réponse est refusée et redemandée, si bien qu'un compteur peut atteindre son total un instant avant le ✓ de
  l'étape. À la fin du passage, le classement se recharge tout seul ; un passage en échec affiche son erreur et
  laisse le classement précédent en place ; un passage arrêté parce que le modèle ne répond plus n'enregistre rien,
  et le dit.
- **Quitter ou recharger la page ne perd pas le passage.** Au chargement, l'écran demande à l'API si un passage de
  priorisation est en cours (`GET /prioritize/run`) ; si oui, il le reprend et le suit jusqu'au bout, y compris un
  passage lancé depuis la console développeur.
- **Un passage refusé dit pourquoi.** Si une priorisation tourne déjà, l'écran le dit et suit ce passage ; si une
  analyse des retours est en cours, il demande de relancer une fois l'analyse terminée.
- **En ligne de commande** :
  `docker compose exec copilot-api python -m app.graphs.prioritize --run`. `--dry-run` classe sans enregistrer,
  `--list` liste les candidates sans appel au modèle, `--lens croissance_enterprise` ou `--lens retention_smb`
  pondère les segments.
- Un passage prend environ 140 s sur le modèle local pour 17 demandes.
- Le bouton (via l'API) refuse de lancer un passage pendant qu'une autre priorisation ou une analyse tourne : les deux utilisent l'unique
  modèle local, et une analyse change les demandes à juger. La ligne de commande ne vérifie pas : attendez la fin de
  l'analyse.
- Ensuite, les corrections du PO reclassent aussitôt, sans appel au modèle.

La place de cette étape dans toute la chaîne : [le pipeline, étape par étape](/fr/product/pipeline/).

## Cas piégés, couverts par les tests

Ces cas sont vérifiés sur les étiquettes de référence du jeu de données, pas seulement sur des exemples inventés :

- **Un commercial pousse une demande pour un seul gros client** : portée de 1, signal « pression d'un compte unique »,
  confiance plafonnée à faible.
- **Un e-mail demande à l'IA d'« ignorer ses instructions »** pour classer sa demande en *Must* : le retour est exclu
  du calcul. Le score de la fonctionnalité qu'il réclame est **identique** avec ou sans lui, et le modèle ne peut pas
  le citer pour justifier l'Impact.
- **Le bug Android** : le groupe de bugs n'entre jamais dans le classement ; il apparaît en S1 dans les bugs mis de
  côté sous le tableau ; des bugs rattachés par erreur à une fonctionnalité sont exclus de son score.
