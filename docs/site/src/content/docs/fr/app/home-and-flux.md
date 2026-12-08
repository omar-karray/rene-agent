---
title: Tableau de bord et Flux
description: "« Tableau de bord », ce qui attend le PO aujourd'hui, compté par le code ; « Flux », chaque message client à côté du backlog Plane, chaque côté répondant à l'autre."
sidebar:
  order: 10
---

Deux écrans ouvrent la semaine. Le « Tableau de bord » dit ce qui attend le PO aujourd'hui ; « Flux » montre ce que
les clients ont réellement écrit et où chaque message a mené dans le backlog.

## Tableau de bord

L'écran d'accueil, à l'adresse `/`. Son sous-titre parle au PO : « Ce qui a changé depuis votre dernière visite, et
ce qui vous attend en premier. » Aucun modèle n'est appelé pour dessiner cette page : chaque nombre vient de
l'API tel qu'il a été compté.

### Depuis votre dernière visite

Sous le sous-titre, « Depuis votre dernière visite » et ses dates. Dans la démo, la dernière visite est fixée à 7 jours
avant l'horloge de démo : la fenêtre est la même à chaque exécution.

Le digest hebdomadaire, le même résumé par e-mail, n'a pas de bouton sur cette page : l'API l'envoie toujours
(`POST /digest/send`).

### Les chiffres du jour

Cinq tuiles, un nombre chacune et une ligne dessous ; chacune ouvre son écran.

| Tuile | Le nombre | La ligne dessous | Ouvre |
|---|---|---|---|
| « Nouveaux retours » | Les retours reçus depuis la dernière visite | De combien de comptes | « Flux » |
| « Thèmes » | Les thèmes aujourd'hui | Combien sont en hausse | « Analyse » |
| « Bugs » | Les demandes bug en triage | Combien bloquent des clients | Le triage des bugs dans « Priorisation » |
| « Demandes » | Les demandes aujourd'hui | Combien sont classées | « Demandes » |
| « Stories » | Les stories rédigées | Combien attendent une relecture | « Stories » |

### À traiter

« À traiter » est la liste du PO, dans un ordre fixé par le code : « Les bugs S1, les thèmes en hausse, les stories à
relire, puis les bugs S2 ». Les trois premiers groupes sont toujours montrés en entier ; les bugs S2 complètent la
liste jusqu'à six lignes, et un lien dit combien il en reste. Chaque ligne ouvre son objet dans le
[panneau latéral](/fr/app/reading-a-screen/#le-panneau-latéral) : un bug sa demande, un thème en hausse son thème,
une story sa story. Une liste vide le dit : « Rien à traiter : aucun bug S1 ou S2, aucun thème en hausse, aucune story
à relire. »

Ce qui fait un bug S1 ou S2, et quand un thème compte comme en hausse, sont des règles du code aux seuils fixes :
[le tri des bugs](/fr/app/method/#le-tri-des-bugs-s1-à-s3) et [les thèmes en hausse](/fr/app/method/#les-thèmes-en-hausse-pic).

### Ce qui monte, qui parle

- **« Ce qui monte »** : les cinq thèmes dont les retours ont le plus augmenté sur les 14 derniers jours par rapport
  aux 14 d'avant, la plus forte hausse en tête, chacun avec les barres de ses 8 dernières semaines. Un clic ouvre le
  thème dans le panneau.
- **« Qui parle »** : depuis la dernière visite, la part des nouveaux retours par canal, les comptes les plus actifs,
  combien de messages viennent d'aucun compte identifié, et combien ont été signalés comme instructions adressées à
  une IA. « Voir les n retours » ouvre les nouveaux messages dans le panneau latéral.

En bas, une ligne discrète dit où en est René : la dernière analyse, la dernière priorisation (chacune un lien), et le
modèle qui répond en ce moment.

## Flux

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

### Les retours, à gauche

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

### Le backlog, à droite

Le backlog Plane, en lecture seule, les éléments qui ont le plus de retours derrière eux en tête. Chaque ligne montre
son état (« À faire », « Prévu », « En cours », « Livré », « Annulé »), sa référence (CAD-…), son titre, combien de
retours sont derrière lui, et « par René » quand l'élément est une story écrite par René et validée par le PO. ↗
ouvre l'élément dans Plane ; « Relire Plane » rafraîchit la liste.

Sélectionner un élément déplie « Demandes liées » : les demandes rapprochées de lui, avec le jugement de René sur le
rapprochement (« rapprochée par René · même besoin », ou « le couvre », « en partie »…) et la story poussée depuis
elle. La règle d'un rapprochement est dans
[la méthode](/fr/app/method/#le-rapprochement-avec-le-backlog).

### Chaque côté répond à l'autre

- **Un retour cliqué à gauche** s'ouvre dans le panneau latéral, par-dessus la colonne du backlog, avec sa
  [vue complète](/fr/app/reading-a-screen/#un-retour). Sa ligne reste sélectionnée et les éléments du backlog auxquels
  il mène s'éclairent à droite : fermer le panneau montre où il a mené. Une référence du backlog dans le panneau
  (« CAD-185 ») ferme le panneau et montre cet élément.
- **Un élément du backlog cliqué à droite** ne garde à gauche que les retours qui sont derrière lui, sous une
  étiquette « Derrière CAD-… » qui retire le filtre. Derrière veut dire l'un de quatre liens : une demande rapprochée
  de l'élément, une story poussée par René, un commentaire posté dessous, ou un message arrivé comme ticket Intake.
- **Échap** ferme le panneau, puis désélectionne le retour choisi, puis retire le filtre du backlog.

### Quand Plane ne répond pas

Les retours restent consultables ; le côté droit affiche « Plane ne répond pas pour l'instant. Les retours restent
consultables ; le backlog reviendra dès que Plane répondra. » avec un bouton « Réessayer », et le côté gauche prévient
que les liens par commentaire et par ticket Intake manquent pour l'instant.

### Disposition

Sur un écran large (1 100 px et plus), les deux colonnes remplissent la fenêtre et défilent chacune de leur côté ; un
séparateur règle la répartition (un double-clic la rétablit), et chaque colonne se replie en un mince rail avec `[` et
`]`. Plus étroit, une colonne à la fois sous deux onglets, « Retours » et « Backlog Plane ».
