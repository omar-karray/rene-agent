---
title: "Analyse : les thèmes"
description: "L'écran « Analyse » : les thèmes, les thèmes en hausse, les demandes hors thème et la page d'un thème."
sidebar:
  order: 70
---

« Analyse » répond à une question : qu'est-ce que René a compris des retours des clients ? René lit chaque retour, en tire les besoins exprimés, transforme les besoins en demandes et rassemble les demandes en thèmes. Cette page s'adresse à la PO : elle liste ce que l'écran montre, comment chaque chiffre est calculé et où mène chaque clic. L'écran est à l'adresse `/analyse`.

Un **retour** est un message d'un client. Un **thème** est un groupe de demandes voisines. Une **demande** est une fonctionnalité ou un bug que réclament un ou plusieurs besoins. [La méthode de René](/fr/method/understanding-feedback/) explique comment les thèmes se forment ; les pages voisines couvrent [Demandes](/fr/app/requests/) et [Corriger l'analyse](/fr/app/changing-the-analysis/).

<img src="/screens/fr/light/analysis.png" alt="L'écran Analyse : l'onglet Thèmes, une grille de cartes de thème avec leur tendance et leurs demandes." class="dark:sl-hidden" loading="lazy" />
<img src="/screens/fr/dark/analysis.png" alt="L'écran Analyse : l'onglet Thèmes, une grille de cartes de thème avec leur tendance et leurs demandes." class="light:sl-hidden" loading="lazy" />

## Les thèmes

Deux onglets, regroupés sous le libellé « Vue de l'analyse », se trouvent sous l'en-tête de la page : « Thèmes » et « Hors thème ». Chacun affiche son nombre. L'onglet est gardé dans l'adresse (`?tab=hors-theme` pour le second), donc un lien rouvre la même vue. L'en-tête dit « Analyse » ; son sous-titre rappelle que René a lu chaque retour, en a tiré les besoins, les a transformés en demandes rapprochées du backlog et rassemblées par thème.

L'onglet « Thèmes » commence par un décompte (« 25 thèmes » dans les données de démonstration), puis une carte par thème, le plus gros d'abord, en grille. Une carte montre, de haut en bas :

| Élément | Ce que c'est | Qui l'écrit |
|---|---|---|
| Le nom du thème | Ouvre le thème dans le [panneau latéral](/fr/app/side-panel/) | René (violet, avec la marque de René), ou la PO si le thème a été renommé ou créé par elle (la couleur de la PO, avec la marque de personne et la puce « Vous ») |
| Le premier problème utilisateur, puis « + n autres problèmes » | La difficulté que décrivent les clients | René (violet) |
| Une puce de provenance | Le modèle et le run qui ont nommé le thème | Affichée par l'écran |
| Une courbe en barres, légendée « 8 sem. » | Les retours par semaine sur les 8 dernières semaines, du plus ancien au plus récent | Calculée par le code |
| Des badges | « En hausse », la gravité d'un bug ou « Bug : part en triage », l'état au backlog de sa demande fonctionnelle, « Retour signalé » | Calculés par le code |
| Les chiffres | Retours, comptes, canaux avec leurs icônes | Calculés par le code |
| « Créé à partir de n retours, de n comptes » | Ouvre les retours du thème dans le panneau latéral | Calculé par le code |
| « Sa demande » / « Ses demandes » | Une puce par demande du thème ; une puce ouvre la demande | René (les titres) |

Un clic n'importe où sur une carte ouvre le thème dans le panneau latéral ; les boutons à l'intérieur de la carte gardent leur propre action. Un thème sans demande affiche « Aucune demande liée pour l'instant. ».

Le badge de backlog de la demande fonctionnelle dit « Déjà au backlog : CAD-<n> » quand la demande a été rapprochée d'un élément existant, « Au backlog : CAD-<n> » quand une story validée par la PO l'a créé, et « Pas encore au backlog » sinon. Le badge « Retour signalé » compte les retours qui contenaient des instructions adressées à une IA. Un tel retour est lu une seule fois comme une donnée, jamais remontré à un modèle ensuite et jamais compté dans un score ; il reste compté dans le volume du thème. Le texte au survol le dit : « Contient des instructions adressées à l'IA. Lu une fois comme donnée à l'extraction, qui l'a signalé ; jamais remontré à un modèle ensuite, jamais compté dans le score. Il reste compté dans le volume du thème. »

Tant qu'aucune analyse n'a tourné, l'onglet dit « Aucun thème pour l'instant : les retours n'ont pas encore été analysés. ». À la fin de la liste, un lien tel que « 21 demandes hors thème → » ouvre le second onglet ; son texte au survol dit « Des demandes nées de retours trop isolés pour former un thème : l'onglet « Hors thème » les liste. »

### Nouveau thème

L'en-tête de « Analyse » porte « Nouveau thème ». Il ouvre une boîte avec « Libellé » (le nom), « Ses demandes » (les demandes que le thème contient, filtrées avec « Filtrer les demandes » ; chaque demande montre la clé de son thème, ou « hors thème ») et « Résumé, en une phrase (facultatif) ». Il faut au moins une demande (« Choisissez au moins une demande. »). « Créer le thème » l'écrit, et la page affiche « C'est fait : … » avec « Annuler ». Le nouveau thème apparaît dans la liste avec la couleur et la marque de la PO, et une nouvelle analyse le garde avec ses demandes. [Corriger l'analyse](/fr/app/changing-the-analysis/) liste les autres opérations sur les thèmes (renommer, fusionner, supprimer quand il est vide).

## Pendant que René travaille

Quand une analyse tourne, les cartes de « Analyse » changent en direct ([René au travail](/fr/app/rene-at-work/)) : une carte de thème en brouillon apparaît pendant que René réunit des demandes (« regroupe les demandes »), puis le nomme (« nomme le thème »), avec le nombre de demandes réunies (« n réunies ») ; un thème existant qui reçoit des demandes montre « range n demandes ici » ; un thème fusionné ou supprimé s'efface à sa place. La marque de René se pose aussi à côté de « Analyse » dans la navigation tant qu'un run travaille sur la page (« travaille sur cette page »).

## Les thèmes en hausse

Un thème est **en hausse** (« En hausse ») quand ses retours récents dépassent nettement ceux de la période précédente. Le code calcule la règle à partir des dates des retours, sur l'horloge de démonstration :

- La **fenêtre récente** couvre les 14 derniers jours ; la **fenêtre précédente** couvre les 14 jours d'avant.
- Un thème est en hausse quand il compte au moins 8 retours dans la fenêtre récente et davantage que 1,5 fois ceux de la fenêtre précédente (croissance supérieure à 50 %).

Le détail du badge, affiché dans le panneau latéral et sur la page du thème, dit par exemple « 34 retours ces 14 derniers jours, contre 18 les 14 jours d'avant ». Dans les données de démonstration, « Exportation des vues et tâches » compte 34 retours contre 18 et « Notifications et alertes » en compte 30 contre 15 : les deux sont en hausse. « Gestion des tâches et du planning » en compte 18 contre 16 : il ne l'est pas.

La courbe en barres raconte la même chose : les huit dernières semaines, du plus ancien au plus récent, une barre par semaine. Quand le thème est en hausse, les deux dernières barres (les 14 jours de la fenêtre récente) sont ambrées ; sinon elles sont neutres. Les chiffres exacts sont dans le texte au survol, « Retours par semaine sur les 8 dernières semaines, de la plus ancienne à la plus récente : … ». Le bloc des thèmes en hausse du tableau de bord applique la même règle ([Tableau de bord](/fr/app/dashboard/#les-blocs)).

## Hors thème

« Hors thème » liste les demandes qu'aucun thème ne contient. Elles viennent de retours trop isolés pour former un thème : un besoin exprimé par peu de clients, ou trop différent des autres. René en a quand même tiré ces demandes, et elles sont classées avec les autres dans « Priorisation ».

L'onglet s'ouvre sur un titre (« 21 demandes hors thème », « 1 demande hors thème » ou « Demandes hors thème ») et une phrase qui donne les chiffres de l'ensemble des retours : combien de retours, sur le total, ne rejoignent aucun thème. Dans les données de démonstration, 89 retours sur 557 ne rejoignent aucun thème. La phrase termine en rappelant que ces retours restent consultables dans « Flux ».

Deux affichages montrent les mêmes demandes, choisis avec un sélecteur nommé « Affichage » : « Cartes » (par défaut) et « Liste » (un tableau compact). Le navigateur retient le choix. Les demandes sont triées par portée, celles de davantage de comptes d'abord. Chacune porte l'étiquette « signal isolé » ; son texte au survol dit que la demande ne vient d'aucun thème et repose sur quelques retours, trop peu nombreux ou trop différents pour en former un. Quand rien n'est hors thème, l'onglet dit « Aucune demande hors thème. ». Les cartes et le tableau sont ceux de [Demandes](/fr/app/requests/#cartes-et-tableau).

## La page d'un thème

Un thème a une page complète, `/analyse/themes/<id>`, atteinte avec la flèche à côté de son nom dans le panneau latéral (« Ouvrir la page dans un nouvel onglet »). De haut en bas :

- **Le nom et le résumé**, écrits par René (violet) avec le run qui les a écrits. Un bouton « Renommer » fixe le libellé de la PO : le libellé généré reste visible sous la forme « libellé généré » et la marque « fixé par la PO » dit de qui est le libellé affiché ([Corriger l'analyse](/fr/app/changing-the-analysis/)).
- **« Problème utilisateur » / « Problèmes utilisateur »** : les difficultés que décrivent les clients.
- **« En chiffres »** : la courbe, les badges et les nombres. Les lignes sont « Retours » (retours et comptes), « Canaux » (retours par canal : « E-mail », « Ticket Intake », « Commentaire Plane », « In-app ») et « Ton des retours ». René lit le ton de chaque retour de -1 (exaspéré) à +1 (enthousiaste) ; le texte au survol de la ligne dit « René lit le ton de chaque retour, de -1 (exaspéré) à +1 (enthousiaste) : sa température, pas la gravité du sujet. Le code les classe en négatifs, neutres et positifs autour d'une bande neutre fixée dans la stratégie, et les compte. » Le code classe les tons en « négatifs », « neutres », « positifs » ou « non analysés » autour d'une bande neutre fixée dans la stratégie, et les compte. Le ton est une température, pas la gravité du sujet.
- **« Sa demande » / « Ses demandes »** : une demande, ou deux quand le thème contient à la fois des demandes de fonctionnalité et des signalements de bug. Chacune s'ouvre dans le panneau latéral et porte le menu « Modifier » de [Corriger l'analyse](/fr/app/changing-the-analysis/).
- **« Historique »** : les modifications faites au thème, chacune avec « Annuler ».
- **« Les plus représentatifs »** : les retours les plus proches du centre du thème, retours signalés exclus, chacun avec sa phrase clé ; le texte d'aide dit « Les 3 retours les plus proches du centre du thème, hors retours signalés, chacun avec sa citation clé : ceux qui le résument le mieux. » (avec un seul retour : « Le retour le plus proche du centre du thème … »). Un bouton « Voir les n retours » (« Voir le retour » pour un seul) les ouvre dans le panneau latéral. Un retour signalé comme adressé à une IA est listé à part sous « Retours signalés », avec « Voir le message » ; ses mots ne sont jamais cités sur la page.
- **« Tous les retours (n), du plus récent au plus ancien »** : chaque retour du thème. Un clic l'ouvre dans le panneau latéral.

Un thème introuvable, par exemple parce qu'une nouvelle analyse l'a remplacé, affiche « Ce thème est introuvable : il a peut-être été remplacé lors d'une nouvelle analyse. »

## Lancer l'analyse

L'écran « Analyse » ne lance aucun run lui-même : il suit l'analyse qui tourne quand la page s'ouvre. Un run se lance depuis la console développeur ([Analyse dans la console](/fr/console/analysis/)) ou, dans l'application de la PO, depuis la boîte « Recevoir un retour client » de « Flux » avec « Lancer l'analyse » ([Flux](/fr/app/flux/)) ; la page le retrouve après un rechargement. Pendant qu'il tourne, un panneau sous l'en-tête, titré « Analyse des retours · RUN-<n> », suit cinq étapes, chacune avec un état :

1. « Lecture des retours »
2. « Vérification dans la documentation » (les besoins sont confrontés à la documentation)
3. « Regroupement en thèmes »
4. « Rapprochement avec le backlog »
5. « Rédaction des demandes »

Les états sont « en attente », « en cours », « terminé », « en échec » et « non exécuté ». Le panneau montre aussi le nombre d'appels au modèle (dont ceux qui ont échoué) et « Temps écoulé : … » ; une étape en échec affiche « Erreur : » avec le détail technique. Pendant le run il dit « Le modèle lit les nouveaux retours un par un. Vous pouvez quitter la page : l'analyse continue, et la page la retrouve à votre retour. »

Quand le run se termine, les cartes de thèmes se rechargent et marquent ce qui a changé : un nouveau thème porte « Nouveau thème », et un thème existant qui a reçu des retours porte « +n au dernier run ». Le panneau dit alors l'une de ces phrases :

- « Terminé : n retours lus, n nouveaux thèmes. » ; un run qui n'ajoute aucun thème précise que les retours rejoignent des thèmes existants ou attendent d'être assez nombreux ; « Terminé : aucun nouveau retour à analyser. » quand rien n'était non lu ;
- « L'analyse a échoué : les thèmes ci-dessous sont ceux d'avant. » ;
- « Le modèle ne répond plus : l'analyse s'est arrêtée avant la fin. Ce qui est lu est gardé ; relancez pour finir. » ;
- « Le suivi en direct de ce run n'est plus disponible. Rechargez la page dans quelques minutes. ».

Pour ranger les nouveaux retours un par un au lieu de lancer l'analyse complète, utilisez l'[Analyse guidée](/fr/app/guided-analysis/).

## À lire aussi

- [René au travail](/fr/app/rene-at-work/) : ce que montrent les écrans pendant qu'un run travaille.
- [Demandes](/fr/app/requests/) : le catalogue de toutes les demandes, fonctionnalités et bugs.
- [Corriger l'analyse](/fr/app/changing-the-analysis/) : renommer, fusionner, déplacer, mettre de côté, annuler.
- [Le panneau latéral](/fr/app/side-panel/) : les vues thème et demande ouvertes depuis une carte.
- [Du retour au thème](/fr/method/understanding-feedback/) : comment se fabriquent les besoins, les demandes et les thèmes.
