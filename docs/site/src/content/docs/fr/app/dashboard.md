---
title: "Tableau de bord"
description: "Le tableau de bord (« Accueil ») : ce qui s'est passé depuis votre dernière visite, bloc par bloc."
sidebar:
  order: 40
---

<!-- to write: opening paragraph: what this page answers and who it is for (PO) -->

## Ce que montre le tableau de bord

<!-- to write: the window since the last visit -->

## Les blocs

<!-- to write: one H3 per block; what it counts, how (code, not the model), what a click opens -->

### Chiffres

<!-- to write: the figures block -->

### Bugs

<!-- to write: the bugs block -->

### Thèmes en hausse

<!-- to write: the rising themes block -->

### Stories

<!-- to write: the stories block -->

### Qui s'exprime

<!-- to write: the who-speaks block -->

## Jours calmes et états vides

<!-- to write: what each block says when there is nothing -->

## À lire aussi

<!-- to write: links to the neighbouring pages, one line each -->

## Texte existant (à retravailler)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

Deux écrans ouvrent la semaine. Le « Tableau de bord » dit ce qui attend le PO aujourd'hui ; « Flux » montre ce que
les clients ont réellement écrit et où chaque message a mené dans le backlog.

#### Tableau de bord

L'écran d'accueil, à l'adresse `/`. Son sous-titre parle au PO : « Ce qui a changé depuis votre dernière visite et ce
qui attend votre décision : les bugs à traiter, les thèmes en hausse, les stories à relire. » Aucun modèle n'est
appelé pour dessiner cette page : chaque nombre vient de l'API tel qu'il a été compté.

La page se lit de haut en bas, du plus large au plus précis : quelques chiffres, puis un bloc par type d'objet, puis
qui écrit.

<figure class="diagram">

```mermaid
flowchart TB
  accTitle: La disposition du Tableau de bord
  accDescr: Quatre chiffres sur une bande en haut. Dessous, deux colonnes, les bugs à traiter à gauche, les thèmes en hausse et les stories à relire à droite. Puis qui parle, sur toute la largeur.
  figures[En chiffres<br/>4 chiffres, chacun un lien]
  bugs[Bugs à traiter<br/>S1 puis S2]
  rising[Thèmes en hausse]
  stories[Stories à relire]
  who[Qui parle<br/>canaux et comptes]
  figures --> bugs
  figures --> rising --> stories
  bugs --> who
  stories --> who
  class figures src
  class bugs,rising,stories step
  class who src
```

<figcaption>Les bugs à gauche, les thèmes et les stories à droite : un type d'objet par bloc, jamais mélangés.</figcaption>
</figure>

##### Depuis votre dernière visite

Sous le sous-titre, « Depuis votre dernière visite » et ses dates. Dans la démo, la dernière visite est fixée à 7 jours
avant la date du jour de la démo : la fenêtre est la même à chaque exécution.

##### Les chiffres

Une bande de quatre chiffres, chacun avec un fait à côté, chacun ouvrant son écran. Un nombre montré dans un bloc plus
bas n'est pas répété ici : les bugs n'ont pas de chiffre, leur bloc dit combien il y en a.

| Chiffre | Le nombre | À côté | Ouvre |
|---|---|---|---|
| « Nouveaux retours » | Les retours reçus depuis la dernière visite | De combien de comptes | « Flux » |
| « Thèmes » | Les thèmes aujourd'hui | Combien sont apparus depuis la dernière visite | « Analyse » |
| « Demandes » | Les demandes aujourd'hui | Combien sont classées | « Demandes » |
| « Stories » | Les stories rédigées | Combien sont dans Plane | « Stories » |

##### Les blocs

Chaque bloc contient un seul type d'objet et dit, dans son en-tête, son nom, combien il y en a et dans quel ordre ils
viennent. « Voir tout » ouvre l'écran qui les contient tous. Chaque ligne ouvre son objet dans le
[panneau latéral](/fr/app/reading-a-screen/#le-panneau-latéral) ; la page reste où elle est.

- **« Bugs à traiter »** : les demandes bug en S1, puis en S2 ; à gravité égale, celle qui touche le plus de comptes
  en tête. Une ligne montre la gravité, le titre de René, la clé de la demande (REQ-…), combien de signalements sont
  arrivés depuis la dernière visite (« +6 signalements depuis votre visite »), « Nouveau » quand le bug a été signalé
  pour la première fois depuis, et les comptes qui l'ont signalé. Jusqu'à douze lignes ; un lien dit combien d'autres
  attendent dans Priorisation.
- **« Thèmes en hausse »** : les thèmes marqués « En hausse » dans Analyse, la plus forte hausse en tête. Une ligne
  montre le nom du thème, les barres de ses 8 dernières semaines (les deux dernières, les 14 jours qui comptent, en
  ambre) et la hausse elle-même : « 34 contre 18 », les retours des 14 derniers jours contre les 14 d'avant.
- **« Stories à relire »** : les stories rédigées par René qui attendent la validation du PO avant d'aller dans
  Plane. Une ligne montre le titre de la story, sa clé (US-…), son verdict INVEST et son estimation en points.

Un bloc vide le dit en une ligne, par exemple « Aucun bug S1 ou S2 : rien ne bloque vos clients aujourd'hui. »

Ce qui fait un bug S1 ou S2, et quand un thème compte comme en hausse, sont des règles du code aux seuils fixes :
[le tri des bugs](/fr/app/method/#le-tri-des-bugs-s1-à-s3) et [les thèmes en hausse](/fr/app/method/#les-thèmes-en-hausse-pic).

##### Qui parle

**« Qui parle »**, sur toute la largeur : depuis la dernière visite, la part des nouveaux retours par canal à côté des
comptes les plus actifs, combien de messages viennent d'aucun compte identifié, et combien ont été signalés comme
instructions adressées à une IA. « Voir les n plus récents » ouvre les nouveaux messages dans le panneau latéral ;
« Voir tout » ouvre Flux.

##### Sur un écran étroit

Les chiffres passent sur deux colonnes et les blocs s'empilent en une seule : bugs, thèmes en hausse, stories, puis
qui parle.

#### Flux

Flux met les deux bouts de la chaîne sur un même écran : « Les retours clients à gauche, à mesure qu'ils arrivent,
avec la lecture de René ; le backlog Plane à droite. » Chaque côté répond à l'autre.

Deux boutons discrets dans l'en-tête ouvrent les outils derrière la page dans un nouvel onglet : « Ouvrir Mailpit », la
boîte support où arrivent les e-mails des clients, et « Ouvrir Plane », l'espace de l'équipe avec le backlog. Leurs
adresses viennent de l'API (`GET /system/links`, lues dans `MAILPIT_PUBLIC_URL` et `PLANE_PUBLIC_URL`) ; un outil
sans adresse, comme Mailpit en production, n'a pas de bouton.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Comment les deux côtés de Flux se répondent
  accDescr: Un clic sur un retour à gauche l'ouvre dans le panneau latéral et éclaire à droite les éléments du backlog auxquels il mène. Un clic sur un élément du backlog à droite ne garde à gauche que les retours qui sont derrière lui, sous une étiquette que le PO peut retirer.
  feed[Retours clients<br/>du plus récent au plus ancien]
  pick[Le PO clique<br/>un retour]
  lit[Ses éléments du backlog<br/>éclairés à droite]
  choose[Le PO clique<br/>un élément du backlog]
  behind[Seuls les retours<br/>derrière lui, à gauche]
  backlog[Backlog Plane<br/>en lecture seule]
  feed --> pick --> lit
  backlog --> choose --> behind
  class feed src
  class backlog ext
  class pick,choose po
  class lit,behind step
```

<figcaption>De gauche à droite : où un message a mené. De droite à gauche : quels messages sont derrière un élément.</figcaption>
</figure>

##### Les retours, à gauche

Chaque message client des quatre canaux, du plus récent au plus ancien, chargé au fil du défilement (« Vous avez tout
vu. » à la fin). Chaque ligne montre le canal, la date, le compte (ou « Sans compte identifié » ; « relayé par
l'équipe » quand l'équipe Cadenza l'a écrit pour un client), un extrait du texte, la lecture de René sur une ligne
discrète en violet (type, urgence sur 3, thème), et les éléments du backlog auxquels le message mène. Un message que
René n'a pas encore lu affiche « Pas encore lu par René » ; un message qui a tenté de donner des instructions à une
IA est marqué « Signalé ».

Les filtres sont au-dessus de la liste :

- **« Rechercher… »** cherche dans le texte des messages.
- **La période** : « Toute la période », ou les 7, 30 ou 90 derniers jours.
- **Le type**, tel que René l'a lu : « Bug », « Demande de fonctionnalité », « Ergonomie », « Question »,
  « Compliment », « Risque de départ ».
- **Les canaux**, chacun un interrupteur : « E-mail », « Ticket Intake », « Commentaire Plane », « In-app ».

« Effacer les filtres » les remet tous à zéro.

##### Le backlog, à droite

Le backlog Plane, en lecture seule, les éléments qui ont le plus de retours derrière eux en tête. Chaque ligne montre
son état (« À faire », « Prévu », « En cours », « Livré », « Annulé »), sa référence (CAD-…), son titre, combien de
retours sont derrière lui, et « par René » quand l'élément est une story écrite par René et validée par le PO. ↗
ouvre l'élément dans Plane ; « Relire Plane » rafraîchit la liste.

Sélectionner un élément déplie « Demandes liées » : les demandes rapprochées de lui, avec le jugement de René sur le
rapprochement (« rapprochée par René · même besoin », ou « le couvre », « en partie »…) et la story poussée depuis
elle. La règle d'un rapprochement est dans
[la méthode](/fr/app/method/#le-rapprochement-avec-le-backlog).

##### Chaque côté répond à l'autre

- **Un retour cliqué à gauche** s'ouvre dans le panneau latéral, par-dessus la colonne du backlog, avec sa
  [vue complète](/fr/app/reading-a-screen/#un-retour). Sa ligne reste sélectionnée et les éléments du backlog auxquels
  il mène s'éclairent à droite : fermer le panneau montre où il a mené. Une référence du backlog dans le panneau
  (« CAD-185 ») ferme le panneau et montre cet élément.
- **Un élément du backlog cliqué à droite** ne garde à gauche que les retours qui sont derrière lui, sous une
  étiquette « Derrière CAD-… » qui retire le filtre. Derrière veut dire l'un de quatre liens : une demande rapprochée
  de l'élément, une story poussée par René, un commentaire posté dessous, ou un message arrivé comme ticket Intake.
- **Échap** ferme le panneau, puis désélectionne le retour choisi, puis retire le filtre du backlog.

##### Quand Plane ne répond pas

Les retours restent consultables ; le côté droit affiche « Plane ne répond pas pour l'instant. Les retours restent
consultables ; le backlog reviendra dès que Plane répondra. » avec un bouton « Réessayer », et le côté gauche prévient
que les liens par commentaire et par ticket Intake manquent pour l'instant.

##### Disposition

Sur un écran large (1 100 px et plus), les deux colonnes remplissent la fenêtre et défilent chacune de leur côté ; un
séparateur règle la répartition (un double-clic la rétablit), et chaque colonne se replie en un mince rail avec `[` et
`]`. Plus étroit, une colonne à la fois sous deux onglets, « Retours » et « Backlog Plane ».
