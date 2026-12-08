---
banner:
  content: 'Page historique, gardée le temps de reconstruire la documentation en trois sections : <a href="/fr/core/">Core</a>, <a href="/fr/console/">Console</a> et <a href="/fr/app/">René App</a>.'
pagefind: false
title: Du problème à l'agent
description: Le chemin de quatre hypothèses à un agent qui fonctionne, les itérations mesurées, les impasses et ce qui n'est pas encore prouvé.
---

Comment René est passé d'un énoncé de problème à une chaîne qui fonctionne, raconté à partir du journal du
projet. Chaque chiffre de cette page vient d'une entrée du journal, d'une décision tracée ou du rapport d'évaluation.

*Vérifié contre le journal jusqu'au 2026-12-04 · dernière entrée : la décision sur le design des écrans.*

## En cinq lignes

1. Nous sommes partis de quatre hypothèses sur la douleur d'un PO ; aucune n'est encore vérifiée auprès d'un vrai PO.
2. Un plan écrit, par phases, a été relu par un second modèle, qui a jugé l'estimation trop basse d'environ 40 % ; il a été réestimé.
3. Les risques d'abord dans le plan : quatre spikes ont mesuré Plane, le stockage, le modèle local et la chaîne de la documentation.
4. Puis une chaîne mince, du retour client à une story validée dans Plane, puis la profondeur et la confiance, sur un jeu fictif de 316 retours, puis 486.
5. Chaque changement de cap ci-dessous vient d'une mesure ou d'un fait vérifié ; la dernière section liste ce qui n'est pas encore prouvé.

## Le point de départ

Les [quatre hypothèses](/fr/start/#le-problème) de la page « Commencer » sont le point de départ du projet. Elles **ne sont pas
encore validées** : le plan prévoit une conversation avec un vrai PO, et elle n'a pas eu lieu.

Notre lecture de la façon dont elles ont orienté la conception (une lecture, pas un fait consigné) :

| Hypothèse | Les décisions qui semblent en découler |
|---|---|
| La douleur est le volume et la dispersion | Des workflows fixes qui agrègent tous les canaux et gardent les preuves ([ADR-002](/fr/core/decisions/#lagent)) |
| Un PO ne fait pas confiance à un score qu'il ne peut pas démonter | Le code calcule chaque nombre ; le modèle ne fait que juger, avec une grille et des citations ([ADR-003](/fr/core/decisions/#lagent)) |
| Le PO reste le décideur | Rien n'est écrit dans le backlog avant la validation du PO ([ADR-008](/fr/core/decisions/#lagent)) |
| Les retours clients sont des données sensibles | Un modèle local par défaut, le cloud en option derrière une pseudonymisation ([ADR-004](/fr/core/decisions/#les-modèles-de-langage)) |

## Le parcours par phases

| Phase | Quand | Ce qui en est sorti | Comment ça a été montré | Source |
|---|---|---|---|---|
| Conception | 26 nov. | Stack, architecture, premières décisions | Relu contre les trois blocs fonctionnels et les critères de notation | Design |
| Le plan, puis la relecture | 3 déc. | Plan v1, relu par un agent indépendant sur un autre modèle : « approuvé avec changements » ; v2 avec une marge de 20 %, des lignes de coupe à 3, 5 et 8 semaines, un script de démo par horizon | Le verdict de la relecture et la réestimation | Planning ; en-tête de PLAN.md |
| Les spikes de risque | 3 déc. | Plane : 9 vérifications sur 11 passent, les 2 échecs portent sur l'antidatage. Modèle local : 31 réponses structurées valides sur 31, une story complète en 17,3 s, sous le seuil de 90 s : feu vert pour des stories locales en direct. Stockage : un aller-retour en 0,02 s. Site de documentation : la construction échoue sur une adresse privée plantée | Un script par spike, rejoué par commande | S1, S2, S3, S4 |
| Le jeu de données comme du code | 3–4 déc. | Une entreprise fictive écrite comme un canon ; 273 emplacements de retours générés à partir de lui, rédigés par des agents, étiquettes dérivées par le code ; le canon validé par le responsable du projet ; une seconde vague porte le total à 316, une troisième (4 déc.) à 486 | Reproductible à l'octet près ; contrôles d'intégrité dans les tests | T2.0, T2.1, vague 2 |
| Le squelette qui marche | 3 déc. | Collecte de 273 retours depuis quatre sources en 2,28 s ; prompt d'extraction v1 → v3 ; 11 thèmes ; un premier classement ; une story envoyée dans Plane seulement après la validation du PO, une seconde validation refusée | Des passages réels sur la pile, chacun avec sa commande | T3.2, T4.1, T4.2, T5.2, T6.4 |
| Profondeur et confiance | 4 déc. | L'état de démo restauré en 31 à 37 s ; les messages relayés par l'équipe commerciale rattachés et plafonnés ; les nouveaux retours qui rejoignent les thèmes existants et un signal de thème en hausse ; l'injection rendue visible au PO ; les bugs triés en trois niveaux de gravité | Des tests, puis une vérification réelle par tâche | T9.4, TT.3, T4.3, TT.2, TT.4 |
| La suite | En cours | La première porte de bout en bout, sur le modèle local seulement (ci-dessous) ; puis une passe sur l'interface ; puis le storyboard, une répétition et une vidéo de secours | Pas encore de résultat | Décisions du 4 déc. |

### La première porte : en local seulement, pour l'instant

La règle du plan veut que chaque phase se termine par les évaluations sur les **deux** fournisseurs de modèle. Le
responsable du projet a mis de côté pour l'instant le fournisseur cloud et le fournisseur de rejeu hors ligne. La
première porte devient donc une **vérification de la logique, en local seulement** : toute la chaîne, d'un état
alimenté mais jamais analysé jusqu'à une story validée dans Plane, vérifiée contre les étiquettes du jeu de données.
Elle est **en cours, sans résultat pour l'instant**. La règle des deux fournisseurs n'est pas tenue tant que le
fournisseur cloud est de côté ; elle sera revue à son retour. Le storyboard, la répétition et la vidéo de secours
passent après une passe sur l'interface, parce que les écrans vont changer avant que des supports de démo vaillent
la peine d'être enregistrés.

## Les itérations mesurées

Le prompt d'extraction a connu trois versions. Chaque ligne compare deux versions sur les mêmes retours ; les deux
lignes utilisent des échantillons différents, leurs chiffres ne s'enchaînent donc pas.

| Changement | Mêmes retours | Type de retour correct | Urgence, exacte | Ce qui a changé dans le prompt |
|---|---|---|---|---|
| v1 → v2 | 40 | 97,5 % → 97,5 % | 70 % → 80 % | Une exaspération n'est pas une menace de départ ; urgence 3 seulement pour un enjeu immédiat ou daté |
| v2 → v3 | 273 | 96,3 % → 97,8 % | 72,2 % → 76,1 % | Le catalogue des modules de Cadenza, généré par le code, dans le prompt |

Ce que la v3 a coûté : 97,8 %, c'est 266 retours sur 272 traités, avec 1 retour laissé non traité ; les réponses
valides après la nouvelle tentative passent de 100 % à 99,6 % ; la latence médiane par appel passe de 2,0 s à
2,4 s. Le détail et les erreurs restantes sont sur la page
[Évaluations](/fr/legacy/foundations/evaluations/#premières-mesures--lextraction-modèle-local).

## Impasses et changements de cap

Chaque entrée dit ce qui a été tenté, ce qui a montré que c'était faux et ce qui a changé, avec la leçon retenue. La
colonne source nomme l'entrée du journal.

### Le plan et l'infrastructure

| Ce qui a été tenté | Ce qui a montré que c'était faux | Ce qui a changé · la leçon | Source |
|---|---|---|---|
| Un premier plan estimé à 28 jours | Le relecteur indépendant a jugé l'estimation trop basse d'environ 40 %, et vu que le premier palier ne couvrait pas le script de démo promis | Réestimé avec une marge de 20 % et des lignes de coupe ; un script de démo par horizon. *Un second modèle relit le plan avant tout code.* | Planning |
| Un stockage objet sur un service cloud (Cloudflare R2), choisi le matin | Les envois de fichiers de Plane exigent le *presigned POST*, que R2 ne propose pas, et un stockage cloud ajoutait une dépendance réseau à la démo | Abandonné le jour même pour un stockage S3 auto-hébergé, partagé avec Plane ([ADR-023](/fr/core/decisions/#le-stockage)). *Vérifier les exigences dures d'une intégration avant de choisir.* | Decision: storage |
| Plane configuré à la main, avec des dates antidatées envoyées par son API | Son API ignore les dates de création (lu dans son code source) ; la page des jetons avait changé de place ; une première installation à partir de zéro semblait finie, mais Plane gardait son état en cache 2 heures | Les dates vivent dans notre base, Plane montre les siennes (modifier la base de Plane a été écarté) ; un amorçage sans clic, idempotent, qui vide ce cache. *Prouver le chemin à partir de zéro, pas le chemin déjà chaud.* | S1, Decision: backdating, TB.0 |

### Le modèle

| Ce qui a été tenté | Ce qui a montré que c'était faux | Ce qui a changé · la leçon | Source |
|---|---|---|---|
| Le modèle local avec son mode « réflexion » actif, pour des réponses structurées | La première génération de story s'est bloquée trois fois 120 s : le modèle bouclait dans le JSON et laissait fuiter son raisonnement dans les champs | De petites sondes ont isolé la cause : réflexion coupée pour les appels structurés, JSON propre en 8 s. *Trouver la cause par de petites sondes, pas par de gros relancements.* | S3 |
| Le petit modèle Mistral comme point de comparaison cloud | Il ignorait les longueurs maximales des schémas et a échoué deux fois à l'estimation de la story | `mistral-medium-2604` : 31 valides sur 31. Règle pour la suite : pas de longueur maximale imposée dans un schéma, la longueur est demandée dans le prompt. | S3, cloud half |

### Les données et les algorithmes

| Ce qui a été tenté | Ce qui a montré que c'était faux | Ce qui a changé · la leçon | Source |
|---|---|---|---|
| Des noms d'entreprises inventés | Une recherche web a trouvé de vraies entreprises au nom identique ou proche, dans le même domaine | Chaque nom inventé est vérifié par une recherche web ; sept ont été changés (le nom de l'entreprise elle-même et six comptes). | Decision: name, T2.0, vague 2 |
| Cinq retours par appel au modèle, pour gagner du temps | D'abord 0 % de réponses valides du premier coup (le schéma ne fixait pas le nombre) ; corrigé et remesuré, le regroupement ne faisait gagner que 8 %, et une seule citation fausse annulait les cinq réponses | Un retour par appel. *Remesurer la version corrigée avant de décider.* | T4.1 |
| Une grille plus stricte pour corriger les erreurs de type restantes | La plupart des erreurs étaient des questions pratiques sur des fonctions que Cadenza a déjà : il manquait au modèle la connaissance du produit, pas des règles | Le catalogue des modules est entré dans le prompt (96,3 % → 97,8 %). Deux retours restants et l'urgence ont été laissés tels quels ([ADR-029](/fr/core/decisions/#les-modèles-de-langage), [ADR-030](/fr/core/decisions/#les-modèles-de-langage)). *Ne pas ajuster le prompt à une poignée de retours.* | Decisions 3–5 |
| Le coût des embeddings écrit dans la décision : 75 s pour le jeu de données | Dans le conteneur de l'API, il a fallu 201 s : le regroupement complétait chaque texte jusqu'à la longueur du plus long | Un texte par appel : 108 s, et la décision a été corrigée. *Mesurer là où le code tourne vraiment.* | T1.2–T1.4 |
| Des thèmes à partir du seul vecteur du texte | Le texte seul coupait les thèmes en deux ou trois ; le besoin seul les fusionnait | Texte plus besoin a retrouvé 11 thèmes sur 11 ; un fragment de 3 retours a fixé la taille minimale d'un groupe à 4 ([ADR-032](/fr/core/decisions/#les-données)). | T4.2 |
| Rapprocher les demandes du backlog avec un simple seuil de similarité | Aucun seuil ne marche : une mauvaise paire obtenait 0,829, au-dessus d'une bonne paire à 0,691 | Le code présélectionne, un modèle juge : précision 6 sur 6, rappel 6 sur 10 ([ADR-037](/fr/core/decisions/#les-données)). | T4.4 |
| Une règle de thème en hausse à 5 retours récents, sur des semaines calendaires | Mesuré pour chaque date de démo : 5 faisait monter de petits thèmes par hasard ; les semaines calendaires rataient le pic planté | Au moins 8 retours récents sur deux fenêtres de 14 jours : seul le pic Gantt planté ressort ([ADR-041](/fr/core/decisions/#les-données)). *Mesurer un seuil sur une plage de dates.* | T4.3 |

### Les règles produit

| Ce qui a été tenté | Ce qui a montré que c'était faux | Ce qui a changé · la leçon | Source |
|---|---|---|---|
| La règle de capacité MoSCoW appliquée dans l'ordre RICE | Au premier classement réel, le SSO, proposé Must, a fini Won't : trois Could classés au-dessus avaient pris la capacité | Les Must sont engagés d'abord ([ADR-035](/fr/core/decisions/#lagent)). *Dire dans quel ordre la capacité est engagée.* | T5.2, T5.1 follow-up |
| Des passages horodatés avec l'horloge figée de la démo | Vu en relecture : chaque passage durait 0 s au même instant, et la remise à zéro de la démo pouvait prendre un traitement en cours pour un traitement planté | Les durées viennent de l'horloge de la base ; l'horloge de démo reste pour la logique temporelle du produit ([ADR-022](/fr/core/decisions/#les-données)). | Run clock fix |
| Un contrôle strict : la citation du modèle doit être le texte exact du client | Un retour échouait à chaque passage d'analyse, pour deux appels à chaque fois : le modèle citait deux lignes de liste sans leurs tirets | Une puce en début de ligne compte désormais comme de la mise en page, comme un espace ; la citation enregistrée garde les caractères du client. | Quote check |
| Un retour autorisé à appuyer plus d'une demande | Quand un message commercial a reçu son compte, il appuyait aussi une seconde demande et ajoutait un faux +1 à la portée | Un retour appuie une demande au plus, imposé par la base ([ADR-037](/fr/core/decisions/#les-données)). *Un nouveau lien peut révéler un ancien double compte.* | TT.3 |

### La méthode

| Ce qui a été tenté | Ce qui a montré que c'était faux | Ce qui a changé · la leçon | Source |
|---|---|---|---|
| Des agents en parallèle dans un seul arbre de travail partagé (seul l'agent de la seconde vague de données avait le sien) | Le lint passait au rouge sur des fichiers qu'un autre agent était en train d'écrire, et les durées d'évaluation d'un agent peuvent inclure l'usage du serveur de modèle par un autre | Les agents restent hors des documents partagés et l'agent principal fusionne leurs notes. *Des agents en parallèle ont besoin de leur propre arbre, sinon leurs résultats se mélangent.* | T5.1, T1.2–T1.4, T4.2 review |

## Ce qui n'est pas encore prouvé

| Manque | Ce que ça veut dire pour votre confiance |
|---|---|
| Les quatre hypothèses ne sont pas vérifiées auprès d'un vrai PO | Le cadrage du problème est le nôtre. Lisez le produit comme une réponse à une douleur supposée. |
| Le responsable du projet n'a pas encore lu chaque texte généré, dont les 43 de la seconde vague | Les étiquettes sont vraies par construction, mais certains textes peuvent sonner faux pour un vrai PO. |
| La référence « agent libre » repose sur 3 passages de 10 retours | « Des workflows plutôt qu'un agent autonome » est désormais mesuré une fois : l'agent libre a eu juste sur les identifiants et l'injection mais a raté l'arithmétique (3 scores RICE sur 5 contredisaient ses propres facteurs, à chaque passage). n = 3 est une anecdote, pas une statistique ([la référence](/fr/legacy/foundations/evaluations/#un-agent-libre-mesuré--la-référence)). |
| Le fournisseur cloud est de côté | Pas de comparaison local contre cloud sur le produit, et la pseudonymisation n'est pas construite ; les seuls chiffres cloud viennent du spike. |
| Les évaluations n'ont pas été relancées après la seconde vague, ni après le changement du contrôle des citations | Les chiffres d'extraction décrivent les 273 premiers retours et l'ancienne règle de citation. |
| Le rappel des thèmes et le rapprochement avec le backlog sont mesurés dans le journal mais encore « en attente » dans le rapport d'évaluation | Ils viennent de passages réels uniques, notés par script : à lire comme une observation, pas comme une mesure répétable. |
| L'évaluation de l'extraction mesure le respect de la grille du jeu de données | 97,8 % dit que le modèle suit notre grille ; cela ne dit rien des retours de vrais clients. |
| Les prompts de priorisation sont hors de `make eval` | Les jugements d'Impact et MoSCoW sont tenus par des contrôles du code et des tests sur des modèles factices, pas mesurés contre des étiquettes ; le modèle local a encore jugé « massif » l'impact d'une demande faible, et seul le code a gardé son score bas. |
| L'intégration continue hébergée est coupée par le responsable du projet | La porte, c'est `make lint` et `make test` sur une seule machine, consignés dans le journal ; aucun exécuteur indépendant ne le confirme. |
| Beaucoup de points « à vérifier par l'humain » n'ont pas d'entrée qui les confirme | Nous ne revendiquons une vérification humaine que là où une entrée la consigne ([la liste](/fr/legacy/approach/ai/#vérifié-ou-décidé-à-la-main)). |
