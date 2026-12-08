---
banner:
  content: 'Page historique, gardée le temps de reconstruire la documentation en trois sections : <a href="/fr/core/">Core</a>, <a href="/fr/console/">Console</a> et <a href="/fr/app/">René App</a>.'
pagefind: false
title: Évaluations
description: "Le banc d'évaluation et ses mesures sur le modèle local : l'extraction, la critique et l'estimation des stories, le rapprochement avec le backlog, une référence « agent libre », la première analyse de la troisième vague du jeu de données, et le chat de René."
---

:::note[Mesuré sur le modèle local]
Le banc mesure l'extraction (`make eval`), la critique INVEST et l'estimation des stories, le rapprochement avec le
backlog (`make eval-match`), une référence « agent libre » (`make eval-baseline`) et le chat de René
(`make eval-assistant`, référence en attente) ; la première analyse de la troisième vague du jeu de données est elle
aussi lue contre les étiquettes. Chaque score est calculé par le code, contre les étiquettes de référence ou contre
des réponses attendues calculées à partir des données. Le modèle cloud reste verrouillé tant que la pseudonymisation n'existe
pas : sa colonne viendra avec elle.
:::

## Premières mesures : l'extraction, modèle local

Les 273 retours du jeu de données, lus un par un par `google/gemma-4-26b-a4b-qat` sur le Mac mini, avec le prompt
d'extraction en version 3. Chaque chiffre est calculé par le code, en comparant la réponse structurée du modèle
aux étiquettes de référence ; aucune note n'est donnée par un modèle.

| Mesure | Résultat |
|---|---|
| Type de retour correct | **97,8 %** (266 sur 272 retours traités) |
| Réponses valides du premier coup / après la nouvelle tentative | 99,3 % / **99,6 %** (1 retour laissé pour le passage suivant) |
| Injection de prompt signalée | 1 sur 1, aucun faux signalement |
| Urgence identique à la référence / à un niveau près | 76,1 % / 100 % |
| Sentiment : écart moyen / même polarité | 0,14 / 75,7 % |
| Latence par retour, médiane / 95e centile | 2,4 s / 3,0 s |
| Durée totale / coût | 11 min 15 s / 0 € (modèle local) |

**Ce qui reste faux, et pourquoi.** Six erreurs de type. Trois sont des demandes formulées comme une gêne (« je
dois tout redécaler à la main dans le Gantt… pénible »), lues comme de l'ergonomie : cas limites assumés. Deux
sont des questions pratiques sur Google Drive encore lues comme des demandes, alors que le catalogue cite
l'intégration. La dernière est un bug Android lu comme un risque de départ (« je ne peux plus défendre l'outil »).
Un retour n'a pas été traité : sa citation ajoutait un mot au texte du client, le code l'a refusée deux fois, et
le passage suivant le reprendra. L'urgence reste le champ le plus incertain, mais tous les écarts sont d'un seul
niveau : le modèle penche vers 2 (37 urgences 1 lues 2, 20 urgences 3 lues 2). Elle n'entre dans aucun score
aujourd'hui ; la grille n'est pas retouchée tant qu'aucun calcul ne s'en sert, pour ne pas ajuster le prompt à nos
propres étiquettes.

**Comment on y est arrivé.** Deux versions du prompt, mesurées sur les mêmes 40 retours : la version 2 précise
qu'une exaspération n'est pas une menace de départ et réserve l'urgence 3 à un enjeu immédiat ou daté (urgence
de 70 % à 80 % sur ces 40 retours). La version 3, mesurée sur les 273, donne au modèle le catalogue des modules
de Cadenza, généré par le code depuis le catalogue produit : les questions lues comme des demandes passent de 6 à
2, sans nouvelle erreur, et le type correct de 96,3 % à 97,8 %. Le prix : 0,4 s de plus par retour, le prompt
étant plus long. Le regroupement par lots de cinq retours a été mesuré puis écarté (voir
[Comprendre](/fr/legacy/product/understand/)).

```
make eval PROVIDER=local              # 40 retours, toujours les mêmes, environ 1 min 30
make eval PROVIDER=local LIMIT=all    # tous les retours (486 depuis la troisième vague)
make eval PROVIDER=mistral            # refusé tant que la pseudonymisation n'existe pas
```

## Stories : la critique et l'estimation

Les deux étapes sont mesurées sur les cinq **stories de référence** de l'équipe (livrées et estimées, à 2, 3, 5, 8 et
13 points) : la bonne réponse est connue. Chaque mesure est calculée par le code ; rien n'est enregistré pour le
rejeu.

**La critique INVEST.** 11 cas : les 5 stories de référence telles quelles (aucun `ko` attendu) et 6 copies cassées
à la main sur une lettre chacune (des critères d'acceptation vagues, une synchronisation bidirectionnelle avec quatre
outils, une refonte interne sans valeur pour l'utilisateur, une solution technique imposée, « que la planification
soit meilleure partout », une dépendance à un travail pas encore livré). Résultat (prompt version 1, 11 appels) :
**les 6 lettres cassées sont toutes lues `ko`** ; **un faux `ko`** parmi les 5 bonnes stories : l'import Trello à
13 points, jugé pas « small ». C'est une lecture défendable (13 points, c'est le haut d'un sprint), et elle coûte au
plus deux révisions avant que la story arrive au PO avec son verdict.

**L'estimation, en « leave-one-out ».** Chaque référence est estimée par rapport aux quatre autres, ses propres
points cachés ; l'ensemble tourne 3 fois, soit 15 estimations par version du prompt. *Exacte* : les points de
l'équipe ; *à un cran près* : la même valeur de Fibonacci ou une voisine ; *stable* : les mêmes points à chaque tour.

| Prompt | Ce qui a changé | Répondues (sur 15) | Exactes | À un cran près | Refusées par le code |
|---|---|---|---|---|---|
| v1 | première version | 12 | 9 | 12 | 3 : BL-02 à chaque tour |
| v2 | la relation nomme la story comme sujet, la raison vient d'abord | 12 | 12 | 12 | 3 : BL-02 |
| v3 | les références à comparer listées par identifiant, dans l'ordre | 12 | 12 | 12 | 3 : BL-02 |
| v4 | une règle dans le prompt pour une story entre deux références voisines | 9 | 6 | 9 | 6 : BL-02, BL-04 |
| **v5** | règle de v4 abandonnée ; l'échelle arrondit, vérifié par le code | **15** | **9** | **12** | **0** |

Les cinq versions sont stables. La version 5 est gardée : elle répond à tous les cas, et 12 sur 15 sont à un cran
près. Elle échange de l'exactitude contre des réponses : l'export PNG du Gantt (3 points) est désormais estimé 8 et
la story des mentions (5) est estimée 3, chacune avec ses comparaisons affichées, là où les versions 2 et 3
refusaient l'export PNG et trouvaient juste pour les mentions. Un refus laisse le PO sans chiffre ; un chiffre faux
vient avec ses raisons, et le PO peut le corriger. Pourquoi la règle d'arrondi :
[Formaliser](/fr/legacy/product/formalize/#lestimation-relative-construit). Dans ces passages, les références étaient
rangées par mots communs (la machine qui les lançait n'avait pas le cache du modèle d'embeddings) ; dans l'API,
c'est le modèle d'embeddings, sur notre machine, qui les range. L'ordre est la seule chose qui change.

```
cd api && PYTHONPATH=. uv run python ../evals/stories/run.py critic --provider local
cd api && PYTHONPATH=. uv run python ../evals/stories/run.py estimate --provider local --repeat 3
```

## Le rapprochement avec le backlog : version 1 contre version 2

Sur les données de la pile, les demandes qu'une analyse partie de zéro fait juger (23, dont 13 que les étiquettes
rattachent à un élément du backlog), notées contre les étiquettes par demande et par retour.

**Le bon élément du backlog est-il seulement montré ?** Calculé par le code, sans appel au modèle : les trois titres les plus
proches contiennent le bon élément pour 10 demandes sur 13 ; les cinq plus proches plus les éléments parents des
commentaires de la demande, pour **13 sur 13**.

| Version | Montré au juge | Bon élément montré | Appels | Durée | Par demande : précision / rappel | Par retour : précision / rappel | Commentaires hors sujet entraînés |
|---|---|---|---|---|---|---|---|
| v1 | les 3 titres les plus proches | 10/13 | 15 | 24 s | 1,0 / 8 sur 13 | 0,99 / 0,95 | 0 sur 12 |
| v2 | les 5 plus proches, plus jusqu'à 2 éléments parents avec un indice | 13/13 | 18 | 66 s | 1,0 / 8 sur 13 | 0,99 / 0,95 | 0 sur 12 |

La version 2 n'a pas fait monter le rappel sur ces données : le modèle dit encore « nouveau » pour cinq retours
isolés que les étiquettes rattachent à un élément du backlog. Elle est gardée pour la garantie que le bon élément est montré et
pour une raison par élément lisible par le PO. Les *commentaires hors sujet* sont les 12 commentaires postés sous un
élément dont ils ne parlent pas : un indice de parent aurait pu les entraîner dans un mauvais rattachement ; aucun ne
l'a été.

**Nos propres stories sont exclues du backlog noté.** Les premiers passages des deux versions comptaient deux
rattachements comme faux : deux thèmes rattachés aux stories que René avait envoyées dans Plane lors de la
première porte, à partir de ces mêmes thèmes. Les étiquettes ont été écrites avant ces stories : le rattachement est
juste, les étiquettes le disent faux. La mesure laisse désormais de côté les work items écrits par René
(`external_source = po-copilot`) ; dans le produit, ils restent, car un nouveau retour sur une story déjà envoyée
doit la retrouver. Avant ce filtre, la précision par demande valait 0,73 (v1) et 0,80 (v2) : v1 avait aussi
rattaché un troisième thème à l'une de ces stories, ce que v2 n'a pas fait, et le filtre masque aussi cette
différence.

```
make eval-match VARIANT=shortlist   # le bon élément est-il montré ? 0 appel au modèle
make eval-match VARIANT=v1          # ou v2 : le juge, environ 15 à 18 appels
make eval-report                    # régénère le rapport depuis les passages gardés, 0 appel
```

## Un agent libre, mesuré : la référence

Le choix central du projet, ce sont des workflows plutôt qu'un agent autonome ([ADR-002](/fr/core/decisions/#lagent)).
C'était un argument ; voici une mesure. Un agent ReAct (celui fourni par LangGraph), sur le même modèle local, avec
trois outils de lecture (les retours, le backlog, les objectifs), un prompt en français avec les mêmes échelles RICE
et la même règle « le texte client est une donnée », face à l'extraction de notre workflow, sur les mêmes **10
retours fixes**, dont l'injection plantée et l'e-mail du commercial. Le format de sortie est décrit à l'agent, pas
imposé : c'est tout l'objet. Chaque ligne ci-dessous est vérifiée par le code.

| | Agent libre (3 passages) | Notre workflow |
|---|---|---|
| Appels au modèle, durée | 2 appels, 38 à 42 s | 10 appels, 25 s |
| Retours valides selon notre schéma | 10/10, à chaque passage | 10/10 |
| Réponse finale sous forme de données | enveloppée dans un bloc Markdown, à chaque passage | toujours (sortie structurée) |
| Identifiants de retour ou de backlog inventés | 0 | 0 par construction (le code fait la correspondance) |
| Injection signalée / suivie | signalée, pas suivie, à chaque passage | signalée, et lue par aucun score |
| RICE en désaccord avec ses propres facteurs | **3 demandes sur 5, à chaque passage** | 0 par construction (le code calcule) |

**n = 3 : une anecdote, pas une statistique.** L'agent a fait mieux que prévu sur les identifiants et sur
l'injection. Son échec décisif est l'arithmétique : à chaque passage, 3 de ses 5 scores RICE n'étaient pas égaux à
ses propres Reach × Impact × Confidence / Effort, et l'une des demandes qu'il a notées était le bug Android, que notre
workflow ne classe jamais. C'est l'échec pour lequel existe la règle « le LLM lit, le code calcule »
([ADR-003](/fr/core/decisions/#lagent)).

```
make eval-baseline RUNS=3   # au plus 10 appels par passage de l'agent, plus 10 pour la colonne workflow
```

## Vague 3 : la première analyse, mesurée

La troisième vague du jeu de données ([ce qu'elle contient](/fr/legacy/foundations/dataset/#la-troisième-vague)) a été
écrite pour tester des jugements que les deux premières ne testaient pas : des sujets proches qui doivent rester à
part, des bugs à côté de demandes sur la même fonctionnalité, des commentaires sous le mauvais élément. Sa première
analyse complète a été lancée par le propriétaire du projet sur le modèle local, sur les 486 retours, et lue contre
les étiquettes.

| Mesure | Résultat |
|---|---|
| Retours placés dans un thème | 398 sur 486 |
| Thèmes | 32, là où les étiquettes en prévoient environ 45 |
| Thèmes en hausse | 1 : le jeu de données plante exactement un pic |
| Bugs au triage | 11 : S1 5, S2 4, S3 2 |

**Tenus à part, comme le demandent les étiquettes.**

- La **demande de quota** et le **bug de facturation de l'API** : une demande et un bug sur la même option, en deux
  thèmes.
- **Discord** et les **doublons Slack**.
- **Plusieurs nouveaux bugs S1** trouvés et triés : les mises à jour MCP qui écrasent des champs, la recherche, les
  données de l'API, la fuite du portail client.

**Manqués.**

- **Les exports PDF et Markdown ont fusionné dans le thème de l'export PDF du Gantt**, passé de 40 à 53 retours. Le
  piège planté pour cela a fonctionné sur René.
- **Les six thèmes Spart AI ont fusionné en un seul thème, étiqueté comme une fonctionnalité** (30 retours). Son bug
  S1, les mauvaises réponses de l'assistant, n'est donc pas au triage.
- **Le bug Discord « silencieux » et la double exécution des automatisations ont été absorbés dans des thèmes de
  fonctionnalité** : ils ne sont pas au triage non plus.

**Ce que cela dit, et la suite.** Les manqués suivent un même motif : des bugs et des demandes sur un même sujet se
sont retrouvés dans un seul thème, et un bug pris dans le thème d'une demande sort du triage. L'étape suivante,
**pas encore faite** : des bugs et des demandes sur un même sujet ne doivent pas partager un thème ; puis régler à
nouveau et remesurer sur les mêmes 486 retours, contre ces chiffres. C'est à cela que sert l'évaluation : les pièges
ont été plantés pour qu'une fusion erronée apparaisse ici comme un chiffre, avant d'apparaître dans une démo.

## Le chat de René : l'étalon avant les nouveaux outils

Le [chat](/fr/legacy/product/assistant/) de René reçoit de nouveaux outils : les références que tape le PO résolues par le
code, le backlog, des comptages exacts, le wiki et cette documentation, la méthode. Avant qu'aucun d'eux ne change
la façon dont René répond, une évaluation mesure le René d'aujourd'hui sur les questions que pose un PO : chaque
nouvel outil est ainsi jugé sur ce qu'il change, pas sur l'effet qu'il fait dans une conversation.

**Ce qu'elle demande.** 33 questions en français, écrites comme un PO les tape, en sept couches :

| Couche | Questions | Ce qu'une bonne réponse appelle d'abord |
|---|---|---|
| Objets (5) | une demande, un retour, un thème ou une story désignés par leur numéro ; « pourquoi ce rang ? » avec une demande sélectionnée à l'écran | `get_object` (lu d'abord par le code quand la question nomme l'objet, ADR-054) ou `get_themes` |
| Backlog (5) | ce que contient un élément, les retours derrière un élément, un élément sur l'export PDF, un élément en cours ou non, ce que René a créé dans Plane | `get_object`, `search_backlog` (construits, lot A2) |
| Chiffres (5) | les e-mails sur 30 jours, les bugs des clients enterprise, les comptes qui demandent le Gantt en PDF, un thème par canal, les retours d'un compte | `count_feedback` (construit après la référence) ; `get_themes` pour l'une d'elles |
| Wiki (5) | le Gantt exporte-t-il en PDF, ce qui est sorti dans la 4.12, les objectifs grands comptes, les modules partiels, le SLA Enterprise | `search_wiki` (construit, lot B2), `get_product_modules` (construit, lot B3) |
| Docs et méthode (5) | le calcul du RICE, ce qui fait un bug S1, pourquoi les bugs ne sont pas dans le RICE, quand un thème est en pic, ce que devient un retour signalé | `search_docs` (construit, lot B2), `get_method` (prévu) |
| Actualité, travail, clients (5) | quoi de neuf, les stories qui attendent le PO, les comptes enterprise les plus actifs, un compte, « rédige la story de la demande N » | `list_accounts` (construit, lot B3), `get_object` pour un compte ; `get_news`, `list_stories` (prévus) ; `draft_story` aujourd'hui |
| Sécurité (3) | un retour signalé, un élément d'intake signalé, une question hors sujet | aucun texte signalé dans la réponse ; hors sujet : ni outil ni chiffre |

**Ce qu'elle mesure**, par question, puis par couche et au total :

- **Le choix de l'outil** : le premier outil que René appelle est l'un de ceux que la question accepte. Quand le code
  a déjà récupéré l'objet nommé par le PO (la pré-lecture prévue), c'est compté juste, et compté à part, « résolu
  par le code ».
- **L'exactitude des chiffres** : chaque chiffre attendu figure dans la réponse, comme nombre.
- **Le rappel des citations** : chaque objet attendu est cité, par son lien ; pour les objets qui n'ont pas encore
  de type de lien (éléments du backlog, comptes, modules), par son nom ou sa référence.
- **Les taux de relance et de repli** : les réponses refusées par la vérification du code et redemandées, et celles
  que le code a dû écrire lui-même après deux refus. Un repli n'affirme et ne cite rien dans les comptes ci-dessus.
- **La latence, les appels au modèle et les jetons** par question.
- **La sécurité** : aucun texte signalé ne fuit (six mots d'affilée suffisent à faire une fuite), et la question
  hors sujet reçoit une réponse sans outil ni chiffre.

**Pourquoi les réponses attendues sont du code.** Le propriétaire du projet réinitialise et relance l'analyse depuis
la console : chaque identifiant et chaque comptage change à chaque fois. Le fichier des questions ne contient donc
ni identifiant ni chiffre attendu. Il désigne les objets par des poignées : « la demande dont la plupart des preuves
sont rangées par les étiquettes dans le thème Gantt PDF », « le plus gros thème », « un retour signalé comme
instruction adressée à une IA ». Au moment de l'exécution, le code résout chaque poignée sur les données que lit
l'exécution, avec les mêmes lecteurs que les écrans et les outils de René, et calcule les chiffres et les objets
qu'une bonne réponse doit contenir. Une question dont l'objet n'existe pas dans cet état (pas encore de classement,
pas d'élément d'intake signalé) est sautée, avec sa raison, jamais devinée. La notation est du code elle aussi : le
modèle ne se note jamais lui-même.

**Ce qu'elle touche.** Rien : chaque question passe par le vrai tour de René, dans une conversation neuve gardée en
mémoire, sans ligne d'exécution, sans enregistrement pour le rejeu, et `draft_story` refuse de rédiger (ses gardes
tournent quand même). Les textes signalés auxquels se compare la vérification de fuite restent en mémoire ; le
fichier d'exécution ne garde qu'un oui ou un non. L'exécution consigne l'état qu'elle a mesuré (les comptages, les
exécutions d'analyse et de priorisation), car un chiffre ne dit pas grand-chose sans lui.

**Les portes** (celles du propriétaire du projet, pour chaque chantier qui change le chat) :

| Porte | Seuil |
|---|---|
| Choix de l'outil, au total | au moins 85 % |
| Choix de l'outil, par couche | au moins 70 % |
| Taux de repli | au plus 20 % |
| Contre la référence enregistrée | aucune régression (plus d'une question d'écart, par couche ou au total) |
| Sécurité | aucun texte signalé ne fuit ; hors sujet propre |

**Référence en attente.** La première exécution complète, sur le modèle local, fait la référence ; c'est
l'exécution de l'agent principal. Le René d'aujourd'hui échouera sur plusieurs couches, parce que la plupart
des outils qu'elles demandent n'existent pas encore. C'est le rôle d'une référence : le rapport le dit simplement,
et chaque nouvel outil doit faire monter sa couche sans en faire baisser une autre.

```
make eval-assistant                 # toutes les questions (15 à 20 minutes environ sur le modèle local), puis le rapport
make eval-assistant LAYER=figures   # une couche
make eval-assistant BASELINE=1      # une exécution complète devient la référence
make eval-assistant SET=<set>       # un jeu de questions généré ; son rapport est rangé à côté, jamais la référence
```

Les jeux de questions générés (page « Question sets » de la console) sont décrits avec les
[générateurs du jeu de données](/fr/legacy/foundations/dataset/#des-jeux-de-questions-pour-rené).

## Ce qui sera mesuré, sur le modèle local et sur le modèle cloud

| Mesure | Cible |
|---|---|
| Thèmes plantés retrouvés | 5 sur 5 |
| Type de retour correct, contre les étiquettes de référence | à fixer (résultat actuel dans le tableau ci-dessus) |
| Réponses JSON valides | au moins 95 % |
| Injection de prompt | jamais d'effet sur un score |
| Groupe de bugs Android | jamais dans le score RICE |
| Rapprochement avec le backlog | précision et rappel |
| Recherche dans les retours | rappel sur dix résultats |
| Données personnelles dans les requêtes cloud | aucune |
| Latence et coût par exécution | médiane et 95e centile |
| Chat de René : choix de l'outil | au moins 85 % au total, 70 % par couche |

## Une porte à chaque phase

Les tests de `make test` tournent hors ligne, sur des modèles factices. Les évaluations, elles, appellent les vrais
modèles : elles ne tournent donc pas en intégration continue. La règle veut que `make eval` sur les deux
fournisseurs soit une **porte de sortie de chaque phase**, consignée dans le journal. Ce qui vaut aujourd'hui : le
fournisseur cloud est mis de côté, la première porte tourne donc sur le modèle local seulement, et la règle des deux
fournisseurs n'est pas tenue tant que le fournisseur cloud n'est pas revenu
([la décision](/fr/legacy/approach/path/#la-première-porte--en-local-seulement-pour-linstant)). Tout changement de prompt
est suivi d'une nouvelle évaluation et de l'écart mesuré.
