---
banner:
  content: 'Page historique, gardée le temps de reconstruire la documentation en trois sections : <a href="/fr/core/">Core</a>, <a href="/fr/console/">Console</a> et <a href="/fr/app/">René App</a>.'
pagefind: false
title: La page Flux
description: "Tous les retours clients à gauche, le backlog Plane à droite : ce que disent les clients et ce qui est dans le backlog, sur un seul écran, chaque côté répondant à l'autre."
---

:::note[Construite et vérifiée en réel]
La page, ses deux points d'entrée et la jointure entre eux sont construits, testés hors ligne sur des réponses de
Plane enregistrées, et vérifiés sur la pile. Une chose reste à confirmer à la main : le lien qui ouvre un élément du
backlog dans Plane ([plus bas](#le-lien-vers-plane-encore-à-confirmer)).
:::

Les autres écrans répondent chacun à une question : ce qui attend le PO aujourd'hui (le tableau de bord), ce que
René a compris (Analyse, [Comprendre](/fr/legacy/product/understand/)), quels besoins existent (Demandes) et dans quel ordre
(Priorisation, [Arbitrer](/fr/legacy/product/prioritize/)), quelle story (Stories, [Formaliser](/fr/legacy/product/formalize/)). Un PO pose aussi la question qui les traverse : **« ce que disent les clients
→ ce qui est dans le backlog »**. Cet élément du backlog, quelqu'un le demande-t-il ? Où est passée cette plainte ? Flux met les deux sur un seul écran : tous les retours à gauche, le
backlog Plane à droite, et les liens entre eux rendus visibles. C'est la règle n° 5, des preuves partout, devenue une
page.

## Les deux côtés

**À gauche, le fil : tous les retours**, du plus récent au plus ancien, venus des quatre canaux.

- **Filtres** : canaux, type, période (les N derniers jours, sur l'horloge de démo), et une recherche dans le texte.
  Le nombre de retours qui correspondent est affiché, et la suite se charge au fil du défilement (« Afficher les
  suivants »).
- **Chaque ligne** : le canal, la date, le compte (l'entreprise et son segment, jamais une personne), un court
  extrait. Cliquée, la ligne reste en surbrillance et le retour s'ouvre dans le panneau latéral, par-dessus la
  colonne du backlog, dans la vue unique d'un retour, la même que sur les autres écrans ([une seule vue du retour](/fr/legacy/product/overview/#un-panneau-latéral-une-page-par-objet)) : la chaîne, le message
  entier, « Lecture de René » en violet (ce que c'est, ce qui est demandé, « La phrase clé » : la
  [provenance IA](/fr/legacy/product/trust/#ce-que-le-modèle-a-écrit-en-violet) des autres écrans), « Où il a mené » (son
  thème et sa demande, chacun s'ouvrant dans le panneau), les éléments du backlog auxquels il mène, chacun avec sa
  raison : « demande rapprochée de cet élément », « story poussée par René », « commentaire sous cet élément »,
  « arrivé comme ticket Intake », puis le compte et la source.
- **Un message signalé** (des instructions adressées à une IA) porte « Signalé » et s'affiche en texte brut ; les
  besoins que l'extraction y a lus ne sont pas renvoyés, puisqu'ils ont été tenus à l'écart du nommage et du score.
  Un message pas encore lu dit « Pas encore lu par René ».

**À droite, le backlog Plane, en lecture seule** : les éléments du backlog du projet, ceux qui ont des retours derrière eux
d'abord, les plus appuyés en haut.

- **Chaque élément** : sa référence (CAD-12), son titre, son état (« À faire », « Prévu », « En cours », « Livré »,
  « Annulé »), « par René » quand c'est une story que René a poussée après validation du PO, le nombre de retours
  distincts derrière lui, les demandes qui lui sont liées avec le verdict du rapprochement (« même besoin », « le
  couvre »…), et ↗ pour l'ouvrir dans Plane.
- **« Relire Plane »** rafraîchit la liste tout de suite, par exemple juste après un envoi.

## Chaque côté répond à l'autre

- **Choisir un retour** à gauche : les éléments du backlog auxquels il mène s'allument à droite, le premier amené à
  l'écran. Si le backlog est replié, son rail les compte (« 2 éléments liés »).
- **Choisir un élément du backlog** à droite : le fil ne garde que les retours derrière lui, sous une pastille qui
  retire le filtre (« Derrière CAD-185 »).
- **Échap** efface d'abord le retour choisi, puis le filtre par élément.

Le panneau couvre la colonne Plane tant qu'il est ouvert ; les éléments du backlog auxquels le retour mène y sont
listés, et le fermer (✕ ou Échap) rend les deux colonnes.

## Comment un retour mène à un élément du backlog

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Comment un retour est relié à un élément du backlog dans Plane
  accDescr: Un retour est derrière un élément du backlog dans Plane par l'un de quatre liens, chacun gardé par son nom. Par sa demande, quand le rapprochement avec le backlog a relié la demande à l'élément. Par la story de sa demande, quand René l'a poussée dans Plane comme cet élément après validation du PO. Comme commentaire client posté sous l'élément. Comme le ticket d'Intake devenu cet élément. Les deux premiers viennent de notre base ; les deux derniers demandent l'instantané de Plane.
  fb[Retour client]
  req[Demande<br/>le besoin qu'il appuie]
  story[Story<br/>validée par le PO]
  item[Élément du backlog<br/>dans Plane]
  fb -- preuve de --> req
  req -- rapprochée par le contrôle du backlog --> item
  req --> story
  story -- poussée par René --> item
  fb -- commentaire sous lui --> item
  fb -- arrivé comme son ticket d'Intake --> item
  class fb src
  class req step
  class story po
  class item ext
```

<figcaption>Quatre chemins d'un retour vers un élément du backlog ; la page dit toujours lequel.</figcaption>
</figure>

La jointure est faite par le code, sans appel au modèle (`app/backlog_links.py`, testé sur des doublures). Les liens
par demande et par story vivent dans notre base et tiennent même quand Plane est arrêté ; les liens par commentaire
et par Intake demandent une lecture de Plane, car un commentaire garde son propre identifiant, pas celui de l'élément
sous lequel il se trouve. Le nombre de retours d'un élément du backlog est le nombre de retours **distincts** derrière lui, quel
que soit le lien.

## L'API

```
GET /feed      tous les retours, du plus récent ; filtres channel, kind (répétables), days, q, backlog_item
GET /backlog   les work items (éléments du backlog) du projet Plane, en lecture seule, joints aux demandes, stories, commentaires et Intake
```

- **`GET /feed` pagine par clé, pas par décalage** : 30 lignes par défaut, 100 au plus, et un curseur opaque pour
  la suite, sur (date de réception, identifiant). Un retour qui arrive pendant que le PO fait défiler ne se répète ni
  ne saute une ligne. `days` compte à rebours depuis l'horloge de démo (`DEMO_NOW`), comme toute fenêtre de temps du
  produit.
- **`q` est une simple recherche de sous-chaîne**, sans tenir compte de la casse, dans le texte enregistré (qui
  commence par l'objet du courriel ou le titre du ticket). Les accents doivent correspondre : « reunion » ne trouve
  pas « réunion ». Quelques centaines de lignes se parcourent en bien moins d'une milliseconde, et une sous-chaîne
  trouve exactement ce que le PO a tapé, identifiants et mots du produit compris ; une recherche plein texte en
  français demanderait une configuration de racinisation, un index et une migration, sans gain à cette taille.
- **`GET /backlog` lit Plane par `PlaneClient`** et garde l'instantané 60 secondes, pour que la page reste rapide
  pendant que le PO clique ; des lecteurs simultanés partagent une seule lecture, et `?refresh=true` relit tout de
  suite. Un instantané coûte une liste de commentaires par élément du backlog (une trentaine d'appels pour le projet de démo),
  le prix de ne pas enregistrer le parent d'un commentaire à la collecte ; l'enregistrer est une étape ultérieure.
- **Quand Plane est arrêté**, `/backlog` répond 503 avec une raison typée (injoignable, ou projet pas encore créé) et
  la page le dit ; un échec est retenu 10 secondes, pour ne pas marteler Plane. **Le fil continue de fonctionner** :
  il montre les liens que notre base connaît et dit que les liens par commentaire et par Intake manquent pour
  l'instant.
- **Rien ici n'écrit**, ni dans Plane ni ailleurs, et aucun texte client n'est traité comme du balisage : titres et
  messages s'affichent en texte brut.

## La mise en page

À partir de 1100 px de large, la page est un espace de travail qui remplit l'écran : la page elle-même ne défile
jamais, chaque colonne défile pour son compte. Un séparateur règle la répartition (7/12 pour le fil par défaut), à la
souris, aux flèches du clavier, et revient au défaut par un double clic. Chaque colonne se replie en un rail étroit,
avec `[` pour le fil et `]` pour le backlog. Répartition et repli sont mémorisés par navigateur. Entre 768 et
1099 px, une colonne à la fois sous des onglets ; sur un téléphone, des onglets aussi, et la page défile comme
d'habitude.

## Le lien vers Plane, encore à confirmer

Le ↗ d'un élément du backlog ouvre `{plane}/{workspace}/browse/CAD-12/`, l'adresse que donne le « copier le lien » de Plane
depuis que ses « issues » sont devenues des « work items ». Elle n'a pas encore été ouverte sur l'instance en
service (le faire depuis un script aurait demandé les identifiants du PO) : elle reste à confirmer d'un clic. La
même adresse sert au fil de la chaîne et à une story envoyée, dans la page Stories. Le format vit en un seul endroit,
`app/core/links.py` : si la route de Plane diffère, une ligne change.

## Mesuré en réel

Sur la pile, avant la troisième vague du jeu de données : le fil comptait 316 retours, avec des liens par une
demande, une story et un commentaire ; le backlog listait 29 éléments, CAD-185 en tête avec 40 retours derrière
lui, une story poussée par René, puis CAD-7 avec 23. Après le chargement de la troisième vague : 486 retours et
37 éléments du backlog.
