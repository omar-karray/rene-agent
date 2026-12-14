---
title: "Tableau de bord"
description: "Le tableau de bord (« Accueil ») : ce qui s'est passé depuis votre dernière visite, bloc par bloc."
sidebar:
  order: 40
---

Le « Tableau de bord », à l'adresse racine de l'application, répond à une seule question : qu'est-ce qui a changé depuis ma dernière visite, et qu'est-ce qui m'attend ? C'est le premier écran de la semaine de la PO. Chaque nombre y est compté par le code à partir de l'analyse de René ; aucun modèle n'est appelé pour dessiner la page. Cette page liste chaque bloc, ce qu'il compte, comment ses lignes sont choisies et ordonnées, et ce qu'ouvre un clic.

<img src="/screens/fr/light/dashboard.png" alt="Le tableau de bord : les quatre compteurs, les bugs à traiter, les thèmes en hausse et les stories à relire." class="dark:sl-hidden" loading="lazy" />
<img src="/screens/fr/dark/dashboard.png" alt="Le tableau de bord : les quatre compteurs, les bugs à traiter, les thèmes en hausse et les stories à relire." class="light:sl-hidden" loading="lazy" />

## Ce que montre le tableau de bord

La page s'ouvre sur la ligne du produit, « René, le copilote des Product Owners de Cadenza », puis le titre « Tableau de bord » et son sous-titre : ce qui a changé depuis votre dernière visite et ce qui attend votre décision. Dessous, la fenêtre est énoncée : « Depuis votre dernière visite · du 27 nov. 2026 au 4 déc. 2026 ».

La fenêtre est la période écoulée depuis la dernière visite de la PO. Dans la démo, la dernière visite est fixée à 7 jours avant la date de l'horloge de démo, si bien que la fenêtre est la même à chaque exécution ; l'infobulle dit « Votre dernière visite est fixée à 7 jours avant la date du jour de la démo. » Dans les données de démo, 123 nouveaux retours sont arrivés dans la fenêtre, de 52 comptes.

Sous la fenêtre viennent quatre chiffres dans une même bande, puis les blocs : « Bugs à traiter » à gauche, « Thèmes en hausse » et « Stories à relire » à droite, et « Qui parle » sur toute la largeur en bas. Un nombre montré dans un bloc n'est pas répété dans les chiffres. Si les chiffres ne se chargent pas, une note rouge remplace le contenu de la page.

## Les blocs

Chaque bloc nomme une sorte d'objet, dit combien il y en a et comment ils sont ordonnés, et porte un lien « Voir tout » vers l'écran qui les contient tous. Le code choisit et ordonne les lignes ; René a écrit les titres, qui sont violets. Chaque ligne ouvre son objet dans [le panneau latéral](/fr/app/side-panel/).

Un titre que la PO a écrit ou renommé porte la marque de la PO et la pastille « Vous » à la place du violet de René ([Vos modifications et celles de René](/fr/app/your-edits/)). Un titre que René est en train de réécrire se joue en direct pendant qu'il l'écrit ([René au travail](/fr/app/rene-at-work/)).

### Chiffres

« En chiffres » est une bande de quatre tuiles. Chaque tuile est un lien vers son écran.

| Tuile | Compte | À côté du chiffre | Ouvre |
|---|---|---|---|
| « Nouveaux retours » | Les retours reçus dans la fenêtre | « de 52 comptes » | « Flux » |
| « Thèmes » | Tous les thèmes | « aucun nouveau » ou « 2 nouveaux » (thèmes nés dans la fenêtre) | « Analyse » |
| « Demandes » | Toutes les demandes | « aucune classée » ou « 55 classées » (demandes classées par la dernière priorisation) | « Demandes » |
| « Stories » | Toutes les stories | « aucune dans Plane » ou « 2 dans Plane » (stories poussées dans Plane) | « Stories » |

Dans les données de démo, il y a 25 thèmes, 55 demandes classées et 12 stories dont 2 sont dans Plane. Les bugs n'ont pas de tuile : leur bloc le dit.

### Bugs

« Bugs à traiter » liste les bugs de gravité S1 et S2, ceux qui bloquent les clients ; les bugs S3 n'y figurent pas. L'indication sous le titre donne la répartition, par exemple « 11 en S1, 1 en S2. À gravité égale, le plus de comptes touchés en tête. » Le nombre à côté du titre est S1 plus S2.

Les bugs S1 viennent d'abord, puis les S2 ; à l'intérieur d'une gravité, le bug signalé par le plus de comptes vient en premier. Le code décide la gravité d'après le nombre de comptes bloqués et le nombre de comptes, ou la présence d'un grand compte, qui signalent le bug ([Le tri des bugs](/fr/method/bug-triage/) énonce la règle). Une ligne montre :

- le badge de gravité, « S1 » ou « S2 », dont l'infobulle donne le niveau (« Bloquant et large », « Bloquant ou large ») ;
- le titre écrit par René pour la demande de bug, avec sa clé dessous (`REQ-<n>`) ;
- « Nouveau », avec l'infobulle « Premier signalement depuis votre dernière visite », sur un bug signalé pour la première fois depuis la dernière visite ;
- « +6 signalements depuis votre visite », quand des signalements sont arrivés dans la fenêtre ;
- le nombre de comptes qui l'ont signalé, avec l'infobulle « Comptes qui ont signalé ce bug ».

Douze lignes au plus s'affichent ; le reste est à un clic : « 3 autres bugs dans la priorisation ». « Voir tout » ouvre les bugs de « Priorisation ». Dans les données de démo, les bugs S1 comprennent « Rétablir les notifications push sur Android et iOS », signalé par 11 comptes.

### Thèmes en hausse

« Thèmes en hausse » liste les thèmes dont les retours augmentent : les retours des 14 derniers jours contre les 14 jours d'avant. L'indication le dit : « Retours des 14 derniers jours contre les 14 d'avant, la plus forte hausse en tête. » Le code signale un thème en hausse (« En hausse ») quand son volume récent bondit ([Du retour au thème](/fr/method/understanding-feedback/) donne la règle) ; le bloc montre ces thèmes, la plus forte hausse d'abord, puis le retour le plus récent, pour que l'ordre ne bouge jamais entre deux chargements.

Une ligne montre le nom que René a donné au thème, un petit histogramme de ses huit dernières semaines, et la hausse sous la forme « 34 contre 18 » (infobulle « Retours des 14 derniers jours, contre les 14 jours d'avant »). Dans les données de démo, six thèmes sont en hausse, en tête « Exportation des vues et tâches » (34 contre 18) et « Notifications et alertes » (30 contre 15). Six lignes au plus s'affichent ; « 2 autres thèmes en hausse dans l'analyse » ouvre le reste. « Voir tout » ouvre « Analyse ».

### Stories

« Stories à relire » liste les stories que René a rédigées et qui attendent l'approbation de la PO avant de pouvoir aller dans Plane : « Rédigées par René, elles attendent votre validation avant d'aller dans Plane. » Elles apparaissent dans l'ordre de l'API, six au plus, et le reste est à un clic : « 4 autres stories à relire ». Une ligne montre le titre écrit par René, la clé de la story, le verdict INVEST (« INVEST validée » en encre neutre, « INVEST à revoir » en ambre, rien quand il n'y a pas de verdict) et son estimation en points. Dans les données de démo, 10 stories attendent une relecture. « Voir tout » ouvre « Stories ».

### Qui s'exprime

« Qui parle » montre qui a écrit les nouveaux retours : « Les nouveaux retours par canal et les comptes les plus actifs, depuis votre dernière visite. »

- « Par canal » : une barre empilée et une liste avec le compte de chaque canal, « E-mail », « Ticket Intake », « Commentaire Plane » et « In-app ». Dans les données de démo : 47, 38, 17 et 21.
- « Les plus actifs » : les comptes qui ont le plus écrit, avec leur segment (« TPE / PME », « ETI », « Grand compte »).
- Dessous, « n sans compte identifié » et, en ambre, « 4 retours signalés : instructions adressées à l'IA ».
- Un bouton « Voir les 50 plus récents » (quand plus de 50 retours sont arrivés) ou « Voir les n retours » ouvre les plus récents dans le panneau latéral (« Voir le retour » quand il n'y en a qu'un), sous le titre « Nouveaux retours depuis votre dernière visite ». « Voir tout » ouvre « Flux ».

## Jours calmes et états vides

Chaque bloc dit quelque chose de calme quand il n'a rien à montrer.

| Bloc | Quand il est vide |
|---|---|
| « Bugs à traiter » | « Aucun bug S1 ou S2 : rien ne bloque vos clients aujourd'hui. » |
| « Thèmes en hausse » | « Aucun thème en hausse sur les 14 derniers jours. » |
| « Stories à relire » | « Aucune story n'attend votre relecture. » |
| « En chiffres » | Les tuiles disent « aucun nouveau », « aucune classée » et « aucune dans Plane ». |

Pendant le chargement d'un bloc, des gabarits gris tiennent sa place. Quand les thèmes en hausse ou les stories ne se chargent pas, ce bloc affiche sa note d'erreur et les autres restent.

## À lire aussi

- [Analyse : les thèmes](/fr/app/analysis/) : l'écran où mènent « Thèmes en hausse » et les chiffres.
- [Le tri des bugs](/fr/method/bug-triage/) : comment un bug devient S1 ou S2.
- [Du retour au thème](/fr/method/understanding-feedback/) : comment une tendance est calculée et ce qu'est un signalement.
- [Flux](/fr/app/flux/) : les retours derrière « Qui parle ».
