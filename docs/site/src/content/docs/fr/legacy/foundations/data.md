---
banner:
  content: 'Page historique, gardée le temps de reconstruire la documentation en trois sections : <a href="/fr/core/">Core</a>, <a href="/fr/console/">Console</a> et <a href="/fr/app/">René App</a>.'
pagefind: false
title: Couche de données
description: Postgres et pgvector pour les retours et les thèmes, des embeddings calculés sur place, et les pauses des graphes qui survivent à un redémarrage.
---

Tout ce que l'agent sait est rangé dans **une seule base Postgres** : les retours clients, leurs vecteurs, les
thèmes, les demandes, les scores, les stories, et l'état des graphes en attente de validation.
Pas de base vectorielle à part, pas de file de messages : pour quelques centaines de retours, ce serait de la
complexité sans gain.

## Le modèle

| Table | Rôle |
|---|---|
| `account` | Les comptes clients (domaine e-mail, segment, offre, MRR, sièges) : la portée d'une demande se compte en comptes |
| `feedback` | Un message client d'un canal (e-mail, intake Plane, commentaire, in-app), son analyse et son vecteur |
| `theme` | Un groupe de retours, avec un **identifiant stable** et son centroïde |
| `feedback_theme` | Qui appartient à quel thème |
| `request` | Une demande extraite des retours, de type fonctionnalité ou bug (au plus une de chaque par thème), rapprochée ou non du backlog Plane |
| `evidence` | Les retours (et la citation) qui justifient chaque demande |
| `score` | Un score dans un cadre (RICE, MoSCoW, valeur/effort), de l'agent ou corrigé par le PO |
| `story` | Une user story et le fil LangGraph qui attend la validation du PO |
| `run` | Chaque exécution d'un graphe : fournisseur, modèle, compteurs |
| `knowledge_chunk` | Une section du wiki de Cadenza ou de ce site, avec son vecteur et son texte intégral ([index de connaissances](#lindex-de-connaissances)) |

Trois garanties sont portées **par le schéma**, pas seulement par le code :

- **Pas de doublon** : un retour est unique par `(canal, référence d'origine)`. Relancer l'ingestion ne crée rien
  de nouveau.
- **Des preuves qui ne peuvent pas disparaître** : thèmes, demandes, scores et stories pointent vers les retours
  par des clés étrangères. Chaque chiffre affiché remonte à des messages réels.
- **Des vocabulaires fermés** (type de retour, statut, cadre de priorisation) vérifiés par des contraintes
  nommées. Ajouter une valeur plus tard est une migration simple.

**Thèmes stables.** Un thème est sa ligne : quand de nouveaux retours arrivent, un retour rejoint un thème s'il est,
en moyenne, assez proche de ses membres (le seuil du regroupement lui-même), et seul le reste est regroupé à nouveau
([détail](/fr/legacy/product/understand/#les-nouveaux-retours-rejoignent-les-thèmes-existants-construit)). Le libellé d'un
thème ne change jamais ; son centroïde est recalculé. Les thèmes ne changent donc pas de nom ni
d'ordre entre la préparation de la démo et la démo.

## Les embeddings, sur notre propre serveur de modèles

Chaque retour devient un vecteur de 768 nombres, calculé avec le modèle **`google/embeddinggemma-300m`**
(multilingue, choisi après mesure lors du spike S3) sur **le serveur de modèles auto-hébergé**, celui qui sert le
modèle de conversation local ([comment, et ce qui se passe quand il est éteint](/fr/legacy/foundations/llm/)).

- **Aucun texte client ne part vers un service cloud** pour être vectorisé, quel que soit le modèle de
  conversation.
- Les vecteurs ne dépendent pas du modèle de chat : basculer entre le modèle local et le cloud ne demande aucun
  recalcul.
- Le vecteur d'un retour est écrit **après** sa lecture, dans un second temps : serveur éteint, la lecture est gardée
  et le retour attend, sans vecteur, l'analyse suivante, qui le vectorise en premier. D'ici là, il n'est dans aucun
  thème ni aucune recherche.
- Chaque vecteur note le moteur qui l'a produit (`embedding_model`). Le même modèle peut aussi tourner dans l'API, en
  repli (ses fichiers, 1,2 Go, téléchargés une fois par `make embeddings-pull` dans un volume dédié) ; les deux ne se
  mélangent jamais dans la table, et `make embeddings-reembed` passe tout de l'un à l'autre en une transaction.
- Les tests utilisent un **faux modèle déterministe** et un faux serveur HTTP : aucun téléchargement, aucun réseau.

La recherche de proximité se fait dans Postgres avec **pgvector**, distance cosinus, et un index **HNSW**. HNSW
plutôt qu'IVFFlat : il est correct même créé sur une table vide (IVFFlat calcule ses listes sur les lignes
présentes à sa création) et ne demande aucun réglage quand les données grandissent.

## L'index de connaissances

L'index de connaissances est la seconde entrée de René, à côté des retours : le wiki de Cadenza et ce site, découpés
en sections. Sa propre page, [L'index de connaissances](/fr/legacy/product/knowledge/), dit ce qui est indexé et ce qui ne
l'est jamais, où tournent ses embeddings et comment il reste à jour. Ici, comment il est stocké.

**Une table, `knowledge_chunk`, une ligne par section.** Une section est connue par sa clé naturelle : source (wiki
ou docs), langue, page et ancre. Une reconstruction écrit sur cette clé (upsert) : une section garde son identifiant
d'une reconstruction à l'autre, et une citation reste valide. Chaque ligne garde le titre de la section, son titre de
page, son texte et son lien public, une empreinte de ce dont son vecteur est fait (seule une section modifiée est
vectorisée à nouveau), et son **vecteur**, calculé par le même modèle, sur le même moteur, que celui des retours : un message client
et une section du wiki vivent dans un même espace de vecteurs.

**Cherché par le sens.** Une question devient un vecteur, et les sections les plus proches d'un site et d'une langue
reviennent, par distance cosinus, avec les mêmes opérateurs pgvector et le même index HNSW que les retours. Avant de
choisir, une recherche par les mots et une combinaison des deux ont été mesurées sur 19 questions : le sens seul a
trouvé la bonne section dans les cinq premières à chaque fois (100 %, contre 68 % pour les mots et 89 % pour la
combinaison) ; la recherche se fait donc par le sens seul. Les mots restent stockés, dans une colonne plein texte que
Postgres calcule lui-même à partir du texte de chaque ligne, dans la langue de la ligne (racinisation française ou
anglaise) : elle ne coûte rien, et l'évaluation la mesure à nouveau à mesure que les sources grandissent. À environ
830 lignes, Postgres compare la question à chaque ligne du site et de la langue demandés, exactement.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Comment l'index de connaissances est stocké et interrogé
  accDescr: Le wiki de Cadenza et ce site sont découpés en sections ; seules les sections nouvelles ou modifiées sont vectorisées, sur le serveur de modèles auto-hébergé, et stockées dans knowledge_chunk avec leur texte. Une question devient un vecteur, et les sections les plus proches d'un site et d'une langue reviennent par distance cosinus.
  wiki[Wiki de Cadenza]
  site[Ce site<br/>anglais et français]
  cut[Découpage en sections]
  embed[Vectorisation de ce qui a changé<br/>sur le serveur de modèles]
  table[knowledge_chunk<br/>vecteur et texte]
  question[Une question<br/>un site, une langue]
  nearest[Sections les plus proches<br/>par distance cosinus]
  wiki --> cut
  site --> cut
  cut --> embed --> table
  question --> nearest
  table --> nearest
  class wiki,site,table,question src
  class cut,embed,nearest step
```

<figcaption>Deux sources publiques, une table, interrogée par le sens.</figcaption>
</figure>

La table fait partie de l'[état de démo](/fr/legacy/foundations/demo-state/). La décision et ses chiffres :
[ADR-052](/fr/core/decisions/).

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
| Les 273 retours du jeu de données | 108 s, un texte par appel, payées une fois au seed ou à la préparation de la démo (le [spike](/fr/legacy/foundations/spikes/) avait mesuré 75 s directement sur la machine, hors conteneur) |
| Recherche « problème d'export du Gantt » sur 3 retours | les deux retours Gantt en tête (distance 0,32 et 0,40, contre 0,86) |
| Pause d'un graphe, relue par une nouvelle connexion, puis reprise | oui |
| Démarrage sans réseau, modèle dans le volume | fonctionne ; sans le volume : erreur claire en 0,6 s |
