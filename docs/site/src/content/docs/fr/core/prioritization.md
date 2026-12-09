---
title: "Le graphe de priorisation et le plan"
description: "Comment le graphe de priorisation et les modules de règles produisent le plan, les points d'accès d'aperçu et d'explication, et comment l'obsolescence est détectée."
sidebar:
  order: 70
---

Cette page décrit comment René classe les demandes : le graphe `prioritize`, les modules de règles pures qui calculent chaque nombre, les endpoints qui reconstruisent et prévisualisent le plan, et la façon dont un jugement périmé est détecté. Elle s'adresse aux développeurs et aux relecteurs techniques. Le modèle juge et écrit ; le code calcule : le modèle choisit un niveau d'Impact et un plafond MoSCoW et écrit une courte justification, et tout le reste, score RICE compris, est une fonction pure dans `api/app/prioritization/rules/`.

Le **plan** est la liste ordonnée des fonctionnalités pour un **horizon** de 3 sprints de 40 points, dont 20 % de cette capacité sont gardés comme réserve pour les bugs. Les fonctionnalités sont classées par RICE et placées dans les catégories MoSCoW par une règle de capacité ; les bugs ne sont pas notés mais triés par sévérité.

## Le graphe

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Le graphe prioritize
  accDescr: Les demandes sont chargées avec leurs jugements stockés et les surcharges de la PO. Le code sélectionne les besoins que le modèle peut lire. Le modèle évalue l'Impact. Le code calcule RICE. Le modèle propose un plafond MoSCoW. Le code classe et place le plan. Le modèle explique les rangs des fonctionnalités de l'horizon. Les jugements sont enregistrés.
  load[load_requests]
  select[select_evidence]
  assess[assess_impact<br/>modèle]
  score[score_rice]
  propose[propose_moscow<br/>modèle]
  rank[rank_requests]
  explain[explain_ranks<br/>modèle]
  save[save_judgments]
  load --> select --> assess --> score --> propose --> rank --> explain --> save
  class load,select,score,rank,save step
  class assess,propose,explain ext
```

<figcaption>Le code (indigo) charge, calcule, classe et enregistre ; le modèle (vert) juge l'Impact, propose un plafond et explique.</figcaption>
</figure>

| Étape | Qui | Ce qu'elle fait |
|---|---|---|
| `load_requests` | code | Chaque demande avec ses besoins, son jugement stocké et les surcharges de la PO. Seules les fonctionnalités dont le jugement est manquant, modifié ou incomplet sont à juger ; `rejudge_all` (« Tout réévaluer ») les juge toutes |
| `select_evidence` | code | Les besoins que le modèle peut lire pour chaque demande : jamais un retour signalé, jamais un besoin auquel la documentation répond, un par compte à tour de rôle, au plus un nombre fixe |
| `assess_impact` | modèle | Un appel par demande à juger : un niveau d'Impact selon la grille de la stratégie, l'OKR qu'elle sert, une taille d'effort en T-shirt et des citations des besoins montrés |
| `score_rice` | code | Reach, Impact, Confidence, Effort et RICE pour chaque fonctionnalité, jugée maintenant ou avant, avec les surcharges de la PO appliquées |
| `propose_moscow` | modèle | Un plafond MoSCoW à partir des faits du code, sans texte client |
| `rank_requests` | code | Le plan sous l'horizon : rang, quadrant, catégories par la règle de capacité, ligne de coupe, les faits de chaque fonctionnalité |
| `explain_ranks` | modèle | Une justification de 2 ou 3 phrases pour les fonctionnalités de l'horizon dont la justification est manquante ou périmée |
| `save_judgments` | code | Les jugements, avec empreinte et faits, une ligne par demande jugée |

Une étape de modèle qui perd son fournisseur lève un drapeau d'arrêt : les étapes de modèle suivantes ne demandent rien, les étapes de code calculent et classent quand même, et `save_judgments` enregistre ce qui a été jugé avant la perte. Un jugement enregistré sans son plafond est terminé par le passage suivant. Un passage est lancé par `POST /prioritize/run`, et à la fin d'une analyse qui a modifié des demandes.

## Modules de règles

Tout ce qui est numérique vit dans des modules purs qui prennent leurs paramètres dans `seed/world/strategy.yaml`. Aucun module ne lit l'horloge ni n'appelle un modèle.

| Module | Contient |
|---|---|
| `rules/scoring.py` | Reach, Impact, les formules de valeur et de RICE, le quadrant valeur/effort sur les médianes, l'ordre des rangs, la règle de capacité MoSCoW |
| `rules/factors.py` | Confidence à partir de quatre critères et Effort à partir de trois sources, composés en score d'une demande |
| `rules/capacity.py` | L'horizon, la réserve pour les bugs, le plafond des signaux faibles, la ligne de coupe du prochain sprint |
| `rules/plan.py` | Le plan en deux voies, les épingles de sprint, l'empreinte, les faits, les déplacements entre deux plans, le mouvement, les cumuls par thème |
| `rules/triage.py` | La sévérité des bugs S1 à S3 d'après les signalements, comptée en comptes |

**Comment le score RICE est calculé.**

- **Reach** est le nombre de comptes distincts dans les preuves. Sous une lentille de stratégie, c'est la somme du poids de segment de chaque compte, un poids par compte, jamais par message.
- **Impact** est la valeur du niveau du modèle : minimal 0,25, faible 0,5, moyen 1, élevé 2, massif 3. Un niveau que la PO surcharge le remplace.
- **Confidence** compte quatre critères : au moins 3 comptes distincts, au moins 2 canaux distincts, un accord d'au moins 70 % entre les messages dans un sens (les messages neutres comptent des deux côtés), et au moins un besoin que la documentation confirme (une limite connue ou un défaut). Trois critères donnent 1,0, deux donnent 0,8, moins donnent 0,5 ; des preuves venant d'un seul compte la plafonnent à 0,5 et lèvent un drapeau `single_account_pressure`.
- **Effort** vient de la surcharge de la PO ; sinon de la somme des points des stories approuvées ou poussées de la demande ; sinon de la taille T-shirt du modèle (XS 1, S 2, M 5, L 8, XL 13 points).
- **RICE** est Reach × Impact × Confidence ÷ Effort. Les rangs trient RICE par ordre décroissant ; une égalité va à l'Effort le plus bas, puis à l'id de demande le plus bas. RICE est comparé arrondi à 9 décimales pour que le bruit des flottants ne tranche jamais une égalité.

**Comment MoSCoW est placé.** La catégorie du modèle est un plafond ; sans proposition, c'est Must. Un signal faible (un seul compte, ou une Confidence basse) plafonne à Could le plafond du modèle, dans le code. Les éléments sont placés plafond par plafond, dans l'ordre des rangs, chacun prenant la catégorie la plus haute, de son plafond jusqu'à Could, qui respecte tous les budgets cumulés : Must au plus 60 % de la capacité des fonctionnalités, Must plus Should au plus 80 %, les trois au plus 100 %. Si rien ne tient, c'est Won't. La capacité des fonctionnalités est celle des 120 points de l'horizon moins la réserve de 24 points pour les bugs, soit 96 points. Le plafond propre à la PO n'est jamais plafonné.

**L'ordre du plan** est la catégorie (Must, Should, Could, Won't), puis RICE à l'intérieur d'une catégorie. La **ligne de coupe** marque le prochain sprint : les fonctionnalités qui tiennent dans la part d'un sprint réservée aux fonctionnalités, 32 points (40 moins 20 %), comme un préfixe du plan.

## Aperçu et explication

Aucun endpoint de lecture n'appelle un modèle, et chaque nombre d'une réponse est celui du code.

| Endpoint | Fait |
|---|---|
| `GET /prioritize` | Reconstruit le plan à partir des jugements stockés, des besoins actuels des demandes et des surcharges de la PO, sous une lentille facultative et un horizon d'essai de 1 à 12 sprints qui n'est jamais enregistré |
| `POST /prioritize/preview` | Un et si : le plan avec des surcharges hypothétiques (niveau d'Impact, Effort, plafond, une épingle), comparé au plan actuel sous forme de déplacements ; rien n'est écrit |
| `POST /prioritize/run` | Lance un passage en arrière-plan (202 avec l'id du passage) ; `rejudge_all` juge chaque fonctionnalité |
| `GET /prioritize/run` | Le dernier passage lancé par ce processus et s'il est en cours |
| `POST /prioritize/explain/{request_id}` | « Expliquer » : un appel au modèle qui écrit la justification d'une fonctionnalité hors de l'horizon, ou d'une justification périmée |

Le plan qu'un passage enregistre et le plan qu'une lecture reconstruit viennent des deux mêmes fonctions pures, `ranking.score_features` et `ranking.rank_features` : ils ne divergent donc jamais sur ce que fait une surcharge, un plafond ou le plafond des signaux faibles. Un aperçu compare le plan tel qu'il est au plan tel qu'il serait, sous la même lentille. L'outil `simulate_ranking` de l'assistant lit le même aperçu.

Les faits « Pourquoi ce rang ? » d'une fonctionnalité sont écrits par le code (`why_lines`) : ce qui fixe sa place, ce qui la porte, ce qui retient son score et ce qui la ferait bouger, avec des seuils formulés comme des hypothèses. Le modèle n'écrit que les deux ou trois phrases de justification, dont on vérifie qu'elles ne contiennent aucun chiffre inventé et qu'elles respectent le nombre de phrases.

## Empreinte et obsolescence

Un jugement stocke l'**empreinte** de ce que le modèle a lu : un hachage du titre montré de la demande, de sa description et des ids triés de ses besoins ouverts. Quand l'empreinte diffère de celle d'aujourd'hui, la demande est jugée de nouveau par le passage suivant.

Un jugement stocke aussi les **faits** sur lesquels il a été écrit : besoins, comptes, Reach, Confidence, RICE, rang, catégorie, lentille, capacité des fonctionnalités et versions des prompts. Une justification est périmée quand l'un de ces faits diffère maintenant, les nombres étant comparés à 9 décimales ; l'écran la marque alors comme écrite avant les derniers retours. Chaque passage garde les positions de tout son plan, afin que le plan suivant puisse montrer le mouvement par rapport au passage précédent, pour le plan simple seulement (sans lentille, horizon par défaut).

## Les épingles

La PO peut épingler une demande **dans** ou **hors** du prochain sprint. Une épingle est un champ de la surcharge de la demande, avec le niveau d'Impact, l'Effort et le plafond, stockée dans les `details` d'une ligne `score` de la PO et consignée comme une modification `reprioritize` avec son inverse : elle s'annule donc comme n'importe quelle modification. Une épingle n'agit que sur la ligne du prochain sprint : les fonctionnalités épinglées dedans passent d'abord au-dessus de la ligne, le code remplit la place restante dans l'ordre du plan et saute celles épinglées dehors, et MoSCoW sur l'horizon est calculé comme sans épingles. Les points épinglés dedans qui dépassent les points du sprint sont signalés, jamais supprimés. Une réinitialisation garde les surcharges des demandes que la PO a priorisées ; voir [Modifications et annulation](/fr/core/changes/).

## À lire aussi

- [Le graphe d'analyse](/fr/core/analysis/) : ce qui produit les demandes classées ici.
- [Le graphe des stories](/fr/core/stories/) : ce que devient ensuite un Must.
- [Modifications et annulation](/fr/core/changes/) : surcharges et épingles comme modifications consignées.
- [Le score RICE](/fr/method/rice/) et [MoSCoW](/fr/method/plan/#moscow) : la méthode derrière ces formules.
