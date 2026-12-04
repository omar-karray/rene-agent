---
title: Couche de données
description: Postgres et pgvector pour les retours et les thèmes, des embeddings calculés sur place, et les pauses des graphes qui survivent à un redémarrage.
---

Tout ce que l'agent sait est rangé dans **une seule base Postgres** : les retours clients, leurs vecteurs, les
thèmes, les demandes de fonctionnalités, les scores, les stories, et l'état des graphes en attente de validation.
Pas de base vectorielle à part, pas de file de messages : pour quelques centaines de retours, ce serait de la
complexité sans gain.

## Le modèle

| Table | Rôle |
|---|---|
| `account` | Les comptes clients (domaine e-mail, segment, offre, MRR, sièges) : la portée d'une demande se compte en comptes |
| `feedback` | Un message client d'un canal (e-mail, intake Plane, commentaire, in-app), son analyse et son vecteur |
| `theme` | Un groupe de retours, avec un **identifiant stable** et son centroïde |
| `feedback_theme` | Qui appartient à quel thème |
| `feature_request` | Un besoin extrait des retours, rapproché ou non du backlog Plane |
| `evidence` | Les retours (et la citation) qui justifient chaque demande |
| `score` | Un score dans un cadre (RICE, MoSCoW, valeur/effort), de l'agent ou corrigé par le PO |
| `story` | Une user story et le fil LangGraph qui attend la validation du PO |
| `run` | Chaque exécution d'un graphe : fournisseur, modèle, compteurs |

Trois garanties sont portées **par le schéma**, pas seulement par le code :

- **Pas de doublon** : un retour est unique par `(canal, référence d'origine)`. Relancer l'ingestion ne crée rien
  de nouveau.
- **Des preuves qui ne peuvent pas disparaître** : thèmes, demandes, scores et stories pointent vers les retours
  par des clés étrangères. Chaque chiffre affiché remonte à des messages réels.
- **Des vocabulaires fermés** (type de retour, statut, cadre de priorisation) vérifiés par des contraintes
  nommées. Ajouter une valeur plus tard est une migration simple.

**Thèmes stables.** Un thème est sa ligne : quand de nouveaux retours arrivent, un retour rejoint un thème s'il est,
en moyenne, assez proche de ses membres (le seuil du regroupement lui-même), et seul le reste est regroupé à nouveau
([détail](/fr/product/understand/#les-nouveaux-retours-rejoignent-les-thèmes-existants-construit)). Le libellé d'un
thème ne change jamais ; son centroïde est recalculé. Les thèmes ne changent donc pas de nom ni
d'ordre entre la préparation de la démo et la démo.

## Les embeddings, calculés sur place

Chaque retour devient un vecteur de 768 nombres, calculé **dans le conteneur de l'API** avec `fastembed` et le
modèle **`google/embeddinggemma-300m`** (multilingue, choisi après mesure lors du spike S3).

- **Aucun texte client ne part vers un service cloud** pour être vectorisé.
- Les vecteurs ne dépendent pas du modèle de chat : basculer entre le modèle local et le cloud ne demande aucun
  recalcul.
- Le modèle est **téléchargé une seule fois** (1,2 Go) par `make embeddings-pull`, qui fait partie de
  `make setup`, dans un volume dédié. Ensuite l'API le lit **uniquement depuis ce volume** : la démo ne dépend pas
  du réseau, et un volume vide échoue tout de suite avec la commande qui répare.
- Les tests utilisent un **faux modèle déterministe** : aucun téléchargement, aucun réseau.

La recherche de proximité se fait dans Postgres avec **pgvector**, distance cosinus, et un index **HNSW**. HNSW
plutôt qu'IVFFlat : il est correct même créé sur une table vide (IVFFlat calcule ses listes sur les lignes
présentes à sa création) et ne demande aucun réglage quand les données grandissent.

## Les pauses des graphes

Quand le graphe des stories atteint la validation du PO, il s'arrête (`interrupt()` de LangGraph). Son état est
écrit dans Postgres par le *checkpointer* de LangGraph, sous l'identifiant du fil. La reprise peut venir d'une
autre requête, ou après un redémarrage de l'API : rien n'est perdu, et rien n'est écrit dans Plane sans cette
reprise.

## Les migrations, une étape explicite

Le schéma évolue avec Alembic. Les migrations sont lancées par **`make migrate`** (appelé par `make setup`), jamais
au démarrage du conteneur :

- une migration qui échoue s'arrête dans le terminal avec son erreur, au lieu de faire redémarrer l'API en boucle ;
- l'API ne modifie jamais un schéma dans le dos du PO, par exemple sur un état de démo restauré ;
- il n'y a qu'un seul auteur de changements de schéma.

`make migrate` applique aussi les tables du checkpointer, que LangGraph versionne lui-même.

## Mesures

| Vérification (`make db-check`, depuis le conteneur de l'API) | Résultat |
|---|---|
| Schéma à jour et identique aux modèles | oui (`alembic check`) |
| Chargement du modèle depuis le volume | ~2 s, ~1 Go de mémoire |
| Embedding d'un retour d'environ 100 mots | 0,4 à 0,6 s |
| Embedding de 10 retours | 4,5 à 5,8 s |
| Les 273 retours du jeu de données | 108 s, un texte par appel, payées une fois au seed ou à la préparation de la démo (le [spike](/fr/foundations/spikes/) avait mesuré 75 s directement sur la machine, hors conteneur) |
| Recherche « problème d'export du Gantt » sur 3 retours | les deux retours Gantt en tête (distance 0,32 et 0,40, contre 0,86) |
| Pause d'un graphe, relue par une nouvelle connexion, puis reprise | oui |
| Démarrage sans réseau, modèle dans le volume | fonctionne ; sans le volume : erreur claire en 0,6 s |
