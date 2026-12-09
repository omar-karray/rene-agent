---
title: "Priorisation"
description: "Comment lire le plan : l'horizon, les couloirs, les colonnes de score, les alertes et la raison de chaque rang."
sidebar:
  order: 100
---

<!-- to write: opening paragraph: what this page answers and who it is for (PO) -->

## Ce qu'est le plan

<!-- to write: features in plan order plus the bug reserve; René ranks, code computes -->

## La carte de l'horizon

<!-- to write: sprints x points, feature capacity, reserve, next-sprint line -->

## Les couloirs

<!-- to write: Must / Should / Could / « Pas cet horizon », bugs -->

## Les colonnes

<!-- to write: one row per column -->

## Les alertes

<!-- to write: single-account pressure, weak signal, suspicious evidence excluded -->

## Jugements périmés

<!-- to write: when a judgment is older than the latest feedback -->

## Pourquoi ce rang

<!-- to write: the « Pourquoi ce rang ? » panel -->

## Le graphique en quadrants

<!-- to write: value vs effort -->

## Lancer la priorisation

<!-- to write: progress -->

## À lire aussi

<!-- to write: links to the neighbouring pages, one line each -->

## Texte existant (à retravailler)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

« Priorisation » répond à une seule question : dans quel ordre construire ? Son sous-titre dit qui fait quoi :
« Le code classe les fonctionnalités (RICE, MoSCoW, valeur/effort) ; René juge l'Impact, et la taille quand le
backlog n'en donne pas. Les bugs ne sont jamais classés : le code les trie par gravité. »

Deux onglets partagent la page : « Classement », les demandes de fonctionnalité dans l'ordre, et « Bugs · triage »,
les bugs par gravité. Chaque onglet affiche son nombre.

#### Qui juge, qui calcule

René porte les jugements dont un PO débattrait, une fois par exécution ; le code en fait un classement, et le refait
aussitôt dès que le PO change une entrée.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Comment se fait un classement
  accDescr: Chaque demande de fonctionnalité vient avec ses retours. René juge chaque demande une fois par exécution : un niveau d'Impact qui cite les retours, une taille de T-shirt quand aucune story n'est estimée, et une proposition MoSCoW. Le code compte Reach et Confiance à partir des retours et calcule RICE, le rang et ce qui tient dans la capacité du sprint. Les choix du PO, une lentille stratégique, une capacité d'essai et des corrections de l'Impact, de l'Effort ou du plafond MoSCoW, vont directement au code, qui reclasse sans appeler le modèle.
  requests[Demandes de fonctionnalité<br/>et leurs retours]
  judge[René juge une fois<br/>Impact, taille, proposition MoSCoW]
  compute[Le code calcule<br/>Reach, Confiance, RICE, rang, MoSCoW]
  ranking[Le classement<br/>chaque score décomposé]
  choices[Le PO choisit<br/>lentille, capacité, corrections]
  requests --> judge --> compute --> ranking
  requests --> compute
  choices --> compute
  class requests,ranking src
  class judge,compute step
  class choices po
```

<figcaption>Le modèle juge une fois ; chaque changement du PO est reclassé par le code, en un instant, sans appel au modèle.</figcaption>
</figure>

- **René juge** : pour chaque demande, un niveau d'Impact sur une grille de cinq crans, en citant les retours qui le
  justifient ; une taille de T-shirt quand aucune story de la demande n'est encore estimée ; une proposition MoSCoW ;
  et une courte explication du rang.
- **Le code calcule** tout le reste à partir des retours eux-mêmes : Reach (les comptes distincts, jamais les
  messages), Confiance (trois critères comptables), l'Effort en points de story, RICE, l'ordre, et quelles demandes
  tiennent dans la capacité du sprint. Un modèle ne compte, ne trie et ne calcule jamais.

#### Les commandes

Au-dessus du classement :

- **« Lentille stratégique »** : « Aucune (un compte = 1) », ou l'une des lentilles de la stratégie. Un encadré dit
  alors ce que change la lentille : « Une lentille ne change qu'une chose : dans Reach, chaque compte qui exprime le
  besoin compte pour le poids de son segment. » Impact, Confiance et Effort ne bougent pas. Les poids et les objectifs
  servis par chaque lentille sont listés dans l'encadré
  ([la règle des lentilles](/fr/app/method/#les-lentilles-stratégiques)).
- **« Capacité du sprint »** : une capacité d'essai, de 0 à 500 points, jamais enregistrée. « Elle ne change que
  MoSCoW, jamais RICE ni le rang. »
- **« Recharger le classement »** le relit.
- **« Relancer l'analyse des priorités »** : René relit chaque demande, ce qui prend quelques minutes. Un panneau
  suit l'exécution étape par étape : « Chargement des demandes », « Évaluation de l'impact », « Proposition MoSCoW »,
  « Calcul du classement », « Explication des rangs », « Enregistrement des scores », avec le nombre d'appels au
  modèle et le temps écoulé. Le PO peut quitter la page ; l'exécution continue et la page la retrouve. Une exécution
  qui échoue ou s'arrête n'enregistre rien : le classement affiché reste le précédent. Une exécution ne peut pas
  démarrer pendant qu'une autre, ou une analyse des retours, est en cours.

Sous les commandes, une ligne date les jugements (« Jugements du modèle : run #n, … ») et rappelle la capacité
utilisée, puis la légende violette : « En violet, ce que le modèle a jugé ou écrit. Le reste est calculé par le
code. »

#### Trois vues d'un même classement

L'onglet « Classement » montre le même classement selon trois cadres, un onglet chacun. L'ordre est toujours celui du
code.

##### RICE

Une ligne par demande : « Rang », « Demande », « Reach », « Impact », « Confiance », « Effort », « RICE », « MoSCoW »,
« Signaux », et « Pourquoi ? ».

- **Reach et Confiance sont en lecture seule.** Leurs en-têtes disent pourquoi : « Compté à partir des retours : non
  modifiable. Pour le changer, ce sont les preuves qui changent. »
- **L'Impact est un menu**, violet tant que c'est le niveau de René (Minimal, Faible, Moyen, Fort, Massif), neutre
  avec une marque « PO » dès que le PO le fixe.
- **L'Effort est un champ en points.** Entrée applique, Échap annule : une faute de frappe ne reclasse jamais ; vide
  puis Entrée efface la valeur du PO.
- **MoSCoW** montre la catégorie retenue par le code ; quand le code a rétrogradé la proposition de René pour tenir
  dans la capacité, la proposition s'affiche d'abord, « Must → Should ».
- **Les signaux** pointent ce qui mérite un second regard : « Pression d'un seul compte », « Retour suspect écarté »,
  « Signal faible », « Sans preuve ».
- Une demande rapprochée d'un élément existant du backlog le dit sous son titre (« au backlog : CAD-… »), et celle
  qu'aucun thème ne porte est marquée « signal isolé ».

Les formules et leurs chiffres : [RICE](/fr/app/method/#le-score-rice), [Reach](/fr/app/method/#reach-portée),
[Impact](/fr/app/method/#impact), [Confiance](/fr/app/method/#confidence-confiance), [Effort](/fr/app/method/#effort).

##### MoSCoW

Les demandes regroupées par catégorie, Must, Should, Could, Won't, chaque groupe avec son budget cumulé (« 24 / 24
points cumulés »). La règle est écrite sur la page : « Must ≤ 60 % de la capacité, Must + Should ≤ 80 %, l'ensemble ≤
100 % : les plafonds sont cumulés. » René propose une catégorie ; le code place d'abord les Must, puis les Should,
puis les Could, chacun dans l'ordre du classement, et rétrograde ce qui ne tient pas. Une proposition est un plafond :
le code peut rétrograder une demande, jamais la promouvoir. Chaque placement garde sa raison (« dans la capacité du
sprint », « rétrogradée : la capacité est dépassée »…). [La règle de capacité](/fr/app/method/#moscow-et-la-capacité).

##### Valeur / effort

Un graphique de la valeur (Reach × Impact × Confiance) contre l'effort en points, un point par demande marqué de son
rang, et les deux médianes en pointillés. Les quatre quadrants sont listés sous le graphique pour le clavier et les
lecteurs d'écran : « Gain rapide », « Gros pari », « Bouche-trou », « Gouffre ».
[Comment une demande est placée](/fr/app/method/#la-vue-valeur--effort).

##### Les demandes pas encore classées

Sous le classement, « Demandes non classées », chacune avec sa raison : pas encore évaluée par René (ou son évaluation
a échoué à la dernière exécution), ou aucun retour d'un compte client identifié, si bien que Reach n'a rien à
compter.

#### Corriger le classement

Le PO corrige les jugements, pas les comptages : « Vous corrigez les jugements, pas les comptages : Reach et Confiance
viennent des retours. »

| Le PO change | Où | Ce qui se passe |
|---|---|---|
| Le niveau d'Impact | Le menu du tableau RICE | Le code reclasse aussitôt |
| L'Effort, en points | Le champ du tableau RICE | Le code reclasse aussitôt |
| Le plafond MoSCoW | Panneau « Pourquoi ? », « Plafond MoSCoW » | Le code replace MoSCoW dans la capacité |
| Une note sur le pourquoi | Panneau « Pourquoi ? », « Note (pourquoi cette correction) » | Gardée avec la correction, 500 caractères au plus |

Chaque changement est enregistré comme valeur du PO à côté de celle de René, et la réponse est le classement entier
recalculé : aucun modèle n'est appelé, le tableau se met à jour sur place, et les lignes dont le rang a bougé sont
surlignées (« Rang modifié par votre dernière action »). L'explication de René peut alors décrire un ordre plus
ancien ; elle le dit : « Explication écrite pour un classement précédent : le rang ou les facteurs ont changé depuis
(correction ou lentille). » « Revenir aux valeurs du modèle » efface toutes les corrections d'une demande.

#### « Pourquoi ? » : chaque score décomposé

« Pourquoi ? » ouvre la demande dans le [panneau latéral](/fr/app/reading-a-screen/#le-panneau-latéral), à
« Pourquoi ce rang ? ». De haut en bas :

1. **La formule avec les valeurs de la demande** : « RICE = Reach × Impact × Confiance ÷ Effort », chaque facteur sous
   sa valeur, l'Impact en violet tant que c'est celui de René, le résultat marqué « calculé ».
2. **« Les facteurs »** :
   - Reach : combien de comptes distincts, par segment, « pondéré par la lentille » quand une lentille est active, et
     les retours écrits par l'équipe commerciale pour un compte, listés.
   - Confiance : combien de retours sur combien de canaux, le niveau, et les trois critères cochés ou non : « Volume
     suffisant », « Plusieurs canaux », « Retours concordants ». « Plafonnée : la pression vient d'un seul compte »
     quand un seul compte porte toute la demande.
   - Impact : le niveau, la pastille de René (ou « fixé par la PO »), et la justification de René en violet.
   - Effort : les points, et s'ils viennent d'une story estimée ou de la taille de T-shirt donnée par René.
   - Un retour écarté parce qu'il adressait des instructions à une IA est nommé, avec « le score est le même sans
     lui ».
3. **« Pourquoi ce rang »** : l'explication du rang par René, en violet avec son exécution.
4. **« Les preuves »** : les identifiants cités par René pour l'Impact et dans l'explication, les retours relayés par
   l'équipe commerciale, et les retours écartés, en étiquettes « #id » qui ouvrent chaque message dans le même
   panneau.
5. **« Votre correction »** : le plafond MoSCoW, la note et la remise à zéro.

Sur « Priorisation », le panneau suit la lentille et la capacité d'essai affichées sur la page, et une correction
faite dans le panneau éclaire les lignes qu'elle a déplacées.

#### Bugs · triage

Un bug n'est jamais classé : RICE pèse la valeur de quelque chose de nouveau, un bug est quelque chose de déjà vendu
qui ne marche pas. L'onglet le dit simplement : « Un bug n'entre jamais dans le classement : le code le trie par
gravité, du plus grave au moins grave. »

Chaque bug montre sa gravité et les faits qui la fondent, comptés en comptes, jamais en messages :

| Gravité | Libellé |
|---|---|
| S1 | « Bloquant et large » |
| S2 | « Bloquant ou large » |
| S3 | « Ni bloquant ni large » |

Puis combien de comptes sont bloqués, combien sont touchés (dont les grands comptes), les dates du premier et du
dernier signalement, les signalements des 14 derniers jours, et « Voir les n signalements lus ». L'ancienneté
s'affiche mais ne change jamais la gravité. Aucun modèle n'intervient : [la règle du tri](/fr/app/method/#le-tri-des-bugs-s1-à-s3).

Les signalements de bug d'un thème deviennent une demande bug à part seulement quand ils viennent d'assez de comptes,
ou quand le thème ne contient qu'eux ; sinon ils restent dans la demande de fonctionnalité, hors de son score RICE, et
son panneau le dit.
