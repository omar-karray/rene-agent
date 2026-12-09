---
title: "Architecture"
description: "La page « Architecture » de la console : les services, leur état et les graphes sur la carte."
sidebar:
  order: 20
---

<!-- to write: opening paragraph: what this page answers and who it is for (console user, developer) -->

## Ce que montre la page

<!-- to write: overview -->

## Les services et leur état

<!-- to write: states -->

## Les graphes sur la carte

<!-- to write: the graphs -->

## À lire aussi

<!-- to write: links to the neighbouring pages, one line each -->

## Texte existant (à retravailler)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

Trois endroits disent si la stack est prête pour un passage : la page **Architecture** pour chaque service, la carte
**Knowledge index** du lanceur pour la seconde entrée de René, et les **vérifications** sous le lanceur pour un vrai
aller-retour à travers chaque partie.

#### La page Architecture

La page Architecture (`/console`) dessine la stack en cartes, une par composant, groupées par couche et rafraîchies
toutes les dix secondes : Edge (Traefik, seul point d'entrée HTTP), Published sites (ce site et le wiki de Cadenza),
Applications (l'application web et l'API), Data (Postgres avec pgvector, le stockage objet S3, notre client de
stockage), Integrations (Mailpit, Plane) et AI (les fournisseurs de modèles de chat et les vecteurs). Chaque carte
porte un état (ok, degraded, down, planned), sa latence et sa version quand elles s'appliquent, et quelques détails
lus par la sonde (des comptes, jamais de secret ni de texte client). Les composants pas encore construits sont listés
comme « planned » : la page est aussi une carte de ce qui reste à faire. Chaque groupe se replie, et la page s'en
souvient.

En dessous, `GET /system/overview` (`api/app/platform/system.py`) lance une sonde par composant, en parallèle, chacune avec son
propre délai court : un service lent passe sa propre carte à « down » et ne bloque jamais la page.

##### Le choix du modèle

En haut à droite, un sélecteur fixe le **modèle de chat actif** pour tout le produit, à chaud, sans redémarrage : le
modèle auto-hébergé, le modèle cloud, ou Replay (des réponses enregistrées, un recours hors ligne). Le fournisseur est
un réglage, pas un élément de la conception de René. Le modèle cloud s'affiche sur sa carte « behind PII
redaction » : l'agent de René le refuse tant que les données personnelles ne sont pas masquées, et le lanceur y
refuse l'analyse et la priorisation (voir [Passages](/fr/console/runs/)).

##### La carte « Embeddings »

Les vecteurs (embeddings) transforment un retour, un besoin ou une section de documentation en un vecteur, pour la
recherche par le sens. Ils sont calculés par EmbeddingGemma (768 dimensions) sur le serveur de modèles auto-hébergé
par défaut, ou dans l'API en recours ; jamais par une API cloud ([ADR-055](/fr/core/)). La carte dit quel
moteur est configuré et le sonde : sur le serveur de modèles, elle demande au serveur si le modèle répond (ok,
degraded, ou down si le serveur est injoignable) ; dans le processus, elle vérifie que les fichiers du modèle sont
dans le volume et si ce processus les a chargés. Le serveur éteint, une analyse enregistre ses lectures sans vecteur
et s'arrête avant de regrouper ; le passage suivant calcule d'abord leurs vecteurs.

#### La carte de l'index de connaissances

L'index de connaissances est la seconde entrée de René : le wiki de Cadenza et ce site de documentation, découpés en
sections et vectorisés, pour que René puisse citer ce qui est écrit ([ADR-052](/fr/core/)). Sa carte, dans
le lanceur, affiche une ligne d'état que l'API lit à partir des empreintes des pages, sans charger de modèle ni lire
de vecteur (`GET /console/knowledge/status`) :

- « up to date · 829 sections from 80 pages » (les chiffres sont un exemple), ou
- ce que ferait une reconstruction : « 2 stale, 1 missing · rebuild », avec le nombre de sections à vectoriser.

« Rebuild » lance un passage en trois étapes, `read_sections`, `embed_sections` (seulement les sections nouvelles et
modifiées) et `save_sections` (une transaction), suivi en direct comme les autres passages. Si le calcul des vecteurs
échoue, le passage échoue et l'index reste tel qu'il était. L'index se rafraîchit aussi au démarrage de l'API,
seulement si une section a changé ; il n'y a pas de surveillance des fichiers. Code : `api/app/console/knowledge.py`,
l'indexation dans `api/app/retrieval/knowledge.py`.

#### Vérifications

Sous le lanceur, cinq autovérifications font tourner le même Python que leur cible `make`, dans l'API, et répondent en
quelques secondes par une liste réussi/échoué :

| Vérification | Cible `make` | Ce qu'elle fait |
|---|---|---|
| « Model » | `llm-check` | La santé de chaque fournisseur, puis un vrai appel structuré sur le fournisseur actif, sur un texte fictif |
| « Connectors » | `connectors-check` | Un tour en lecture seule des clients Plane et Mailpit : projets, work items, intake, courrier du support |
| « Storage » | `storage-check` | La santé des deux moteurs de stockage, puis un aller-retour écrire, lire, lister, supprimer sur le moteur actif |
| « Database » | `db-check` | Le schéma à la dernière migration, le modèle de vecteurs, des vecteurs insérés puis annulés, l'index vectoriel, un checkpoint mis en pause puis repris |
| « Knowledge index » | `knowledge-check` | Les pages du wiki et du site lues maintenant face à l'index (sections périmées, manquantes, orphelines), et une sonde plein texte |

Chaque ligne dit ce qui a été vérifié, en combien de temps, et si un échec est bloquant. Le dernier rapport de chaque
vérification depuis le démarrage de l'API est gardé en mémoire ; une vérification n'est pas un passage et n'a pas de
ligne dans l'historique. La vérification « Model » attend tant qu'un passage utilise le modèle. Les commandes qui
pilotent Docker (`make up`, `demo-bake`, `demo-reset`, les déploiements) restent dans `make` : l'API tourne dans un
conteneur et ne pilote jamais Docker. Code : `api/app/console/checks.py`.
