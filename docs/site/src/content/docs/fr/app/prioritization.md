---
title: "Priorisation"
description: "Comment lire le plan : l'horizon, les blocs des fonctionnalités et des bugs, les colonnes de score, les alertes et la raison de chaque rang."
sidebar:
  order: 100
---

« Priorisation » répond à une question : dans quel ordre construit-on ? Cette page s'adresse à la PO. Elle explique comment lire le plan sur `/priorisation` : la carte de l'horizon, les blocs des fonctionnalités et des bugs, chaque colonne, les alertes, la raison de chaque rang et le graphique en quadrants. Modifier quelque chose (une lentille, un scénario, une épingle, une correction) se passe dans [Ajuster le plan](/fr/app/adjusting-the-plan/) ; les formules sont dans [Le score RICE](/fr/method/rice/) et [Le plan : horizon, MoSCoW, réserve](/fr/method/plan/).

Une **demande** est une fonctionnalité ou un bug que réclament un ou plusieurs besoins. Le **plan** est la liste ordonnée des fonctionnalités de l'**horizon**, plus les bugs dans leur réserve. L'**horizon** est le nombre de sprints que le plan remplit.

<img src="/screens/fr/light/prioritization.png" alt="L'écran Priorisation : la carte de l'horizon avec la ligne du prochain sprint, puis les fonctionnalités et, en dessous, les bugs." class="dark:sl-hidden" loading="lazy" />
<img src="/screens/fr/dark/prioritization.png" alt="L'écran Priorisation : la carte de l'horizon avec la ligne du prochain sprint, puis les fonctionnalités et, en dessous, les bugs." class="light:sl-hidden" loading="lazy" />

## Ce qu'est le plan

Le plan met chaque demande de fonctionnalité dans un ordre et dit lesquelles tiennent dans l'horizon. L'onglet « Plan » le montre en deux blocs, l'un sous l'autre : les fonctionnalités, dans l'ordre du plan, puis les bugs, triés par gravité dans leur propre réserve. Un bug n'entre jamais dans le classement des fonctionnalités.

René et le code se partagent le travail. René juge ce qu'une PO discuterait, une fois par run : un niveau d'**Impact** pour chaque fonctionnalité, une taille en T-shirt quand aucune story ne l'estime, et une proposition MoSCoW. Le code calcule tout le reste à partir des retours eux-mêmes : le **Reach** (comptes distincts, jamais des messages), la **Confiance**, l'**Effort** en points, le **RICE** (Reach × Impact × Confiance ÷ Effort), l'ordre, et ce qui tient dans la capacité. Un modèle ne compte, ne trie ni ne calcule jamais, donc les mêmes entrées donnent toujours le même plan. Quand la PO change une entrée, le code recalcule le plan sans appel au modèle.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Comment le plan est fait
  accDescr: Les jugements de René sur l'Impact, la taille et le plafond MoSCoW alimentent le calcul. Le code calcule le score RICE de chaque fonctionnalité, la place dans une catégorie MoSCoW selon la capacité, ordonne le plan avec MoSCoW d'abord et RICE à l'intérieur de chaque catégorie, remplit l'horizon et trace la ligne du prochain sprint.
  judge[Jugements de René<br/>Impact, taille, plafond MoSCoW]
  rice[Calculer le RICE]
  moscow[Placer dans une catégorie MoSCoW]
  order[Ordonner le plan]
  fill[Remplir l'horizon]
  line[Tracer la ligne du prochain sprint]
  judge --> rice --> moscow --> order --> fill --> line
  class judge src
  class rice,moscow,order,fill,line step
```

<figcaption>Les jugements de René sont des entrées ; chaque étape qui suit est calculée par le code.</figcaption>
</figure>

L'en-tête de la page dit « Priorisation ». Dessous, une ligne dit qui a jugé le plan : la puce de provenance de René et « Évaluations : run #n, date ». Avant tout run, elle dit « Aucune priorisation encore : lancez-en une pour obtenir un plan. » Deux boutons se trouvent dans l'en-tête : « Recharger le plan » et « Relancer la priorisation » ([Lancer la priorisation](#lancer-la-priorisation)). Deux onglets, « Plan » et « Valeur / effort » (le libellé du groupe est « Vue du plan »), basculent entre le plan et le [graphique en quadrants](#le-graphique-en-quadrants). La légende de tout le produit s'applique : ce que René a jugé ou écrit est en violet, ce que le code a calculé est neutre ([Lire un écran](/fr/app/reading-a-screen/)).

## La carte de l'horizon

Sous les réglages du plan, une carte énonce l'horizon en une phrase calculée : « Horizon : 3 sprints · 120 points · 24 réservés aux bugs · 96 pour les fonctionnalités ». Dans les données de démonstration, l'horizon est de 3 sprints de 40 points : 120 points en tout, dont 20 % (24 points) sont réservés aux bugs et 96 points forment la **capacité des fonctionnalités**. À droite, la carte dit ce qui est engagé : « 96 points engagés sur 96 pour les fonctionnalités ».

Sous la phrase, une barre (« Capacité de l'horizon ») montre la capacité en segments, chacun avec ses points dans le texte au survol et dans la légende : « Must : 53 points », « Should : 20 points », « Could : 23 points », « Libre » (creux) et « Réserve bugs » (hachuré). Un trait vertical marque la **ligne du prochain sprint** avec son étiquette, « Prochain sprint : 32 points ». Le prochain sprint compte 32 points parce qu'un sprint de 40 points en réserve 20 % aux bugs.

Quand la PO essaie un autre nombre de sprints, la carte montre sa propre phrase avec le badge « Horizon d'essai, rien n'est enregistré : l'horizon se règle dans la stratégie. » ([Essayer un autre nombre de sprints](/fr/app/adjusting-the-plan/#essayer-un-autre-nombre-de-sprints)).

## Fonctionnalités et bugs

L'onglet « Plan » contient deux blocs pleine largeur, l'un sous l'autre. Chacun s'ouvre par un en-tête qui le replie : son titre et un compte court, « Fonctionnalités · 55 » et « Bugs · 18 · 11 S1 » dans les données de démonstration (le compte des S1 n'apparaît que lorsque des bugs S1 attendent). Un clic sur un en-tête, ou <kbd>Entrée</kbd> dessus, replie ou déplie son bloc. Les deux sont ouverts la première fois ; le navigateur retient ceux qui sont repliés. Pendant un [scénario](/fr/app/adjusting-the-plan/), le cadre autour des deux blocs passe en pointillés, comme le bandeau de la simulation.

Le premier bloc, « Fonctionnalités », liste les demandes de fonctionnalité dans l'ordre du plan. Son texte d'aide dit : « Dans l'ordre du plan : MoSCoW d'abord, RICE à l'intérieur de chaque catégorie. Le rang RICE reste en colonne. Les demandes épinglées au prochain sprint passent en tête. » Chaque catégorie s'ouvre par une ligne d'en-tête qui la nomme avec ses points :

| Catégorie | En-tête | Sens |
|---|---|---|
| « Must » | « Must » et ses points | Indispensable dans l'horizon |
| « Should » | « Should » et ses points | Important, après les Must |
| « Could » | « Could » et ses points | Souhaitable, après les Should |
| « Pas cet horizon » | « Au-delà de la capacité de l'horizon, ou proposées en Won't : à revoir au prochain horizon. » | Ne tient pas dans l'horizon, ou René a proposé Won't |

La règle des catégories est cumulative : les Must prennent au maximum 60 % de la capacité des fonctionnalités, les Must et les Should ensemble 80 %, les trois ensemble 100 % ; ce qui ne tient pas va dans « Pas cet horizon ». Un Must qui ne tient pas est rétrogradé, et la raison est conservée ([Les colonnes](#les-colonnes), [Pourquoi ce rang](#pourquoi-ce-rang)). Dans les données de démonstration, 6 fonctionnalités sont Must (53 points sur 57,6 permis), 3 sont Should et 3 sont Could, et les 43 autres sont « Pas cet horizon ».

Une ligne pointillée, « Ligne du prochain sprint · 32 points au-dessus », coupe la liste après la dernière demande qui tient dans le prochain sprint ; les demandes au-dessus portent le badge « Prochain sprint ». Le code ne place jamais au-dessus une demande « Pas cet horizon ». Quand des demandes épinglées au-dessus de la ligne totalisent davantage de points que le sprint n'en contient, le bloc dit « 41 points épinglés pour 32 de capacité : toutes les demandes épinglées restent dans le prochain sprint. » (les nombres varient). Sous le tableau, « Non classées » liste les demandes que le plan ne peut pas encore placer (« Les demandes que le plan ne peut pas encore placer, et pourquoi. »), chacune avec sa raison : « Aucun retour d'un compte client identifié : Reach ne peut rien compter », « Pas encore évaluée par René : relancez la priorisation » ou « L'évaluation de René a échoué deux fois au dernier passage ». Quand le plan est vide, il dit « Aucune fonctionnalité dans le plan pour l'instant. »

Le second bloc, « Bugs », liste les bugs par gravité, dans la réserve : « Triés par gravité, dans la réserve. Un bug n'est jamais classé avec les fonctionnalités. » Une seconde ligne dit où ils vont : « Les bugs ne partent pas dans Plane : transmettez-les à l'équipe. » René trie les bugs ; les transmettre à l'équipe revient à la PO. Quand des bugs S1 attendent, un bandeau dit « 11 bugs S1 à traiter maintenant » (le nombre varie), et l'en-tête garde le compte, « 11 S1 », quand le bloc est replié. Chaque bug montre son badge (« Bug · S1 »), son titre et ses faits : « bloquant », « large », le nombre de comptes, les comptes par segment (« TPE / PME », « ETI », « Grand compte ») et « dernier signalement le … ». Sans bug, le bloc dit « Aucun bug en triage. » [Demandes](/fr/app/requests/#bugs-et-gravité) explique les gravités.

## Les colonnes

Le tableau des fonctionnalités a une ligne par demande et ces colonnes, de gauche à droite :

| Colonne | Ce qu'elle montre | Qui la calcule |
|---|---|---|
| « N° » | La place dans le plan | Le code |
| « Demande » | Le titre (il ouvre la demande dans le [panneau latéral](/fr/app/side-panel/)), puis des badges : « Prochain sprint », « au backlog : CAD-<n> » quand elle est rapprochée d'un élément, « signal isolé » quand aucun thème ne la contient, « Évaluée avant les derniers retours » pour un jugement périmé, et les alertes | René écrit le titre ; le code le reste |
| « Rang RICE » | Le rang selon le seul score RICE, sans MoSCoW | Le code |
| « RICE » | Le score, à deux décimales | Le code |
| « Reach » | Les comptes distincts qui expriment le besoin (« 7 comptes ») ; une seconde ligne, « thème : n comptes », quand le thème a davantage de comptes que la demande | Le code |
| « Impact » | Le niveau de René : « Minimal », « Faible », « Moyen », « Fort » ou « Massif » (violet) ; une petite marque « PO » quand la PO l'a fixé | René juge ; le code le transforme en nombre |
| « Confiance » | « faible », « moyenne » ou « forte » | Le code |
| « Effort » | Des points, avec l'étiquette de source | Le code |
| « Depuis » | Le mouvement depuis le run précédent | Le code |
| (bouton) « Pourquoi ? » | Ouvre [l'explication](#pourquoi-ce-rang) | |

**L'étiquette d'effort** dit d'où viennent les points : « PO » (survol : « Valeur fixée par vous »), « stories » (« Somme des points de ses stories validées ») ou « René » (« Taille estimée par René », en violet). **Le mouvement** compare la place au run précédent : « nouvelle » (nouvelle dans le plan), « = » (même place), « ↑3 » (monte de trois places) ou « ↓2 » (descend de deux places). Un point violet avant un titre signifie que René propose un changement sur cette demande et attend la PO dans la discussion (« René propose un changement : voyez la conversation »). Une petite épingle avant un titre est l'épingle de la PO sur le prochain sprint ([Les épingles](/fr/app/adjusting-the-plan/#les-épingles)). Une demande dont des retours écrits par l'équipe ont été comptés dit « Relayé par l'équipe ».

Dans les données de démonstration, la première demande, « Journaliser et exporter les actions des administrateurs », est n° 1 avec le rang RICE 8 : c'est un Must, Reach de 7 comptes, Impact « Massif » (3), Confiance « forte » (1,0) et un effort de 8 points issus de la taille L estimée par René ; son RICE vaut 7 × 3 × 1,0 ÷ 8, soit environ 2,6. La deuxième, « Mettre en œuvre l'authentification unique via SAML », a un Reach de 6, le même Impact et la même Confiance, et un effort de 8 points tiré de sa story. La troisième, « Garantir l'hébergement des données dans l'Union européenne », a un effort de 13 points issus de la taille XL de René.

## Les alertes

Une alerte marque une demande qui mérite un second regard. Le code la pose à partir des preuves ; elle ne change jamais l'ordre à elle seule.

| Alerte | Sens |
|---|---|
| « Pression d'un seul compte » | Un seul compte porte toute la demande ; la Confiance est plafonnée et la proposition MoSCoW de René ne peut pas dépasser Could |
| « Signal faible » | Peu de preuves ; le même plafond s'applique |
| « Retour suspect écarté » | Un retour adressait des instructions à une IA et a été écarté ; le score est le même sans lui |
| « Sans preuve » | Aucun retour analysé n'appuie la demande |
| « Relayé par l'équipe » | Des retours ont été écrits par l'équipe de Cadenza pour le compte du client |

La confiance plafonnée se lit « Plafonnée : la pression vient d'un seul compte ». Un plafond MoSCoW abaissé par un signal faible se lit « abaissé : signal faible (un seul compte ou peu de preuves) ». Dans les données de démonstration, la première demande porte « Retour suspect écarté » : un retour qui contenait des instructions pour une IA a été écarté, et l'explication le nomme.

## Jugements périmés

René juge une demande une fois par run. Quand un retour arrive après le jugement, la demande affiche le badge « Évaluée avant les derniers retours », et l'en-tête en donne le nombre : « 1 évaluation antérieure aux derniers retours ». Les nouvelles demandes que René n'a pas encore jugées sont comptées comme « n nouvelles demandes non évaluées ». Les comptes, les scores et les rangs suivent toujours les derniers retours ; seuls les jugements de René (Impact, taille, proposition MoSCoW) attendent le run suivant. Le panneau d'explication le dit aussi : « Évaluée avant les derniers retours de cette demande : relancez la priorisation pour la réévaluer. » L'explication écrite par René peut elle aussi être périmée : « Écrite pour un plan précédent ; depuis, ont changé : … » suivi des faits qui ont changé (« les besoins », « les comptes », « le Reach », « la confiance », « le RICE », « le rang RICE », « la place dans le plan », « la catégorie », « la lentille », « l'horizon »).

## Pourquoi ce rang

Le bouton « Pourquoi ? » d'une ligne (nommé « Pourquoi cette place : … » pour les technologies d'assistance) ouvre la demande dans le panneau latéral, sur « Pourquoi ce rang ? ». Le panneau est le même depuis le plan, la page de la demande et le catalogue. De haut en bas :

1. **La place** : « n° 2 sur 55 », « rang RICE 11 », le badge de catégorie, « Prochain sprint » si elle y tient, le mouvement, puis la formule avec les valeurs propres de la demande, « RICE = Reach × Impact × Confiance ÷ Effort », chaque facteur sous sa valeur, l'Impact en violet tant qu'il est celui de René, le résultat marqué « calculé ». Les alertes et l'avertissement de jugement périmé suivent, puis le contrôle de l'épingle ([Les épingles](/fr/app/adjusting-the-plan/#les-épingles)).
2. **« Pourquoi ce rang ? »** : **« L'explication de René »**, en violet avec sa puce de provenance et les retours cités ; ou, quand aucune n'est écrite, « René n'a pas encore expliqué cette place : les explications sont écrites pour les demandes de l'horizon, et à la demande pour les autres. » avec le bouton « Expliquer » ([Demander une explication](/fr/app/adjusting-the-plan/#demander-une-explication)). Dessous, le détail que le code a écrit, titré « Le détail, calculé par le code », en blocs (un bloc vide est omis) : « Ce qui fixe sa place », « Ce qui la porte », « Ce qui la freine » et « Ce qui la ferait monter » (marqué « hypothèses, pas des faits »).
3. **« Les facteurs »** :
   - Reach : « 7 comptes distincts », « pondéré par la lentille » quand une lentille est active, les comptes par segment, le thème (« Thème « … » : n comptes en tout »), les demandes sœurs (« Ses autres demandes : ») et les retours écrits par l'équipe.
   - Confiance : « n comptes sur n canaux », son niveau et sa valeur, et quatre contrôles, cochés ou non : « Assez de comptes », « Plusieurs canaux », « Retours concordants » et « Besoin confirmé par la documentation ».
   - Impact : le niveau, la puce de René (ou « PO »), l'objectif servi (« sert O1 ») et la justification de René en violet, avec les retours cités.
   - Effort : les points et leur source : « fixé par vous », « somme de ses stories validées » (avec les stories listées) ou « taille estimée par René · taille L ».
   - Un retour écarté est nommé : « … écarté : instructions adressées à l'IA ; le score est le même sans lui. »
4. **« Plafond MoSCoW »** : « Placée en Must · dans la capacité », avec la proposition de René (« proposé par René : Must »), le plafond appliqué le cas échéant, et le plafond propre à la PO (« votre plafond : … »). Les raisons d'une place sont « dans la capacité », « rétrogradée : sa catégorie est pleine », « au-delà de la capacité de l'horizon » et « proposée en Won't ». Quand René n'a pas pu proposer de catégorie : « René n'a pas pu proposer de catégorie : le plafond est Must. »
5. **« Simuler »** et **« Votre correction »** : les champs du scénario et la correction actuelle de la PO ([Ajuster le plan](/fr/app/adjusting-the-plan/)).

Pour un bug, le panneau dit « Bug S1, dans la réserve : trié par gravité, jamais classé avec les fonctionnalités. » et une demande hors du plan dit « Pas dans le plan. »

<!-- screen: app-why-panel.png -->

## Le graphique en quadrants

L'onglet « Valeur / effort » place chaque fonctionnalité du plan en point : la valeur sur l'axe vertical (« Valeur (R × I × C) », Reach × Impact × Confiance) et l'effort sur l'axe horizontal (« Effort (points) »). Chaque point est étiqueté de sa place dans le plan ; le survol montre son titre, sa valeur et son effort. Deux lignes pointillées marquent les médianes de la valeur et de l'effort sur le plan, et la légende les énonce : « Lignes : médianes de la valeur (5) et de l'effort (5). » Les lignes coupent le graphique en quatre zones : valeur haute et effort bas en haut à gauche (les gains faciles), valeur haute et effort haut en haut à droite (les gros paris), valeur basse et effort bas en bas à gauche (les petits bouche-trous), valeur basse et effort haut en bas à droite (les coûteuses). Le graphique se lit à l'œil ; la position est calculée par le code. Une alternative textuelle dit « Graphique valeur / effort de 55 demandes, détaillé dans les listes ci-dessous. » Quand rien n'est classé : « Rien à placer : aucune fonctionnalité classée. » [Le score RICE](/fr/method/rice/#valeur--effort) explique les axes de valeur et d'effort.

## Lancer la priorisation

Le bouton « Relancer la priorisation » demande à René de juger à nouveau. Son texte au survol dit : « René réévalue les demandes nouvelles ou modifiées ; les autres gardent leur évaluation. Quelques minutes. » Un run lit les retours et ne juge que les demandes nouvelles ou modifiées. Un panneau d'avancement titré « Priorisation · run #n » suit six étapes, chacune avec un état (« en attente », « en cours », « terminé », « en échec », « non exécuté ») :

1. « Chargement des demandes »
2. « Évaluation de l'impact »
3. « Proposition MoSCoW »
4. « Calcul du plan »
5. « Explication des places »
6. « Enregistrement des évaluations »

Le panneau montre le nombre d'appels au modèle (dont ceux qui ont échoué), « Temps écoulé : … » et, pour une étape en échec, « Erreur : » avec le détail technique. Il dit « René évalue les demandes nouvelles ou modifiées, une à la fois. Vous pouvez quitter la page : la priorisation continue, et la page la retrouve à votre retour. » La PO peut quitter la page ; le run continue et la page le retrouve. À la fin, le plan se recharge et le panneau dit l'une de ces phrases :

- « Terminé : le plan ci-dessous est celui de ce run. » suivi de « n demandes évaluées, n évaluations reprises » (et le nombre d'échecs) ;
- « La priorisation a échoué : le plan ci-dessous est toujours celui d'avant. » ;
- « Le modèle ne répond plus : la priorisation s'est arrêtée avant la fin. Ce qui a été évalué est enregistré. » ;
- « Le suivi en direct de ce run n'est plus disponible. Rechargez le plan dans quelques minutes. ».

Un run ne peut pas démarrer pendant qu'une autre priorisation ou une analyse est en cours : l'écran dit « Une priorisation ou une analyse est déjà en cours : attendez qu'elle se termine. », « Une priorisation était déjà en cours : voici où elle en est. » ou « L'analyse des retours est en cours : relancez la priorisation quand elle sera terminée. » Les erreurs renvoyées par l'API s'affichent en note ; le vocabulaire commun est dans [Lire un écran](/fr/app/reading-a-screen/#erreurs-et-états-vides).

## À lire aussi

- [Ajuster le plan](/fr/app/adjusting-the-plan/) : lentille, sprints, scénario, épingles, corrections.
- [Le score RICE](/fr/method/rice/) : Reach, Impact, Confiance, Effort et valeur / effort.
- [Le plan : horizon, MoSCoW, réserve](/fr/method/plan/) : les règles qui remplissent l'horizon.
- [Demandes](/fr/app/requests/) : le catalogue d'où vient le plan.
