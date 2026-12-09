---
title: "Index de connaissances"
description: "Ce que René indexe (ce site et le wiki Cadenza), comment il le découpe et le cherche, et comment fonctionne le lecteur de documentation."
sidebar:
  order: 120
---

Cette page décrit l'index de connaissances : les pages publiées que René peut chercher, la façon dont elles sont découpées en sections, le déroulement d'une recherche et la manière dont l'index reste synchronisé avec ses sources. Elle s'adresse aux développeurs. Deux consommateurs le lisent à travers un seul service, si bien qu'ils ne peuvent pas diverger sur ce que dit la documentation : les outils de chat de René (`search`, `get_items` sur une section) et l'étape d'ancrage de l'analyse, qui confronte chaque besoin au wiki Cadenza.

## Ce qui est indexé

Exactement deux dossiers sont indexés, tous deux publiés sur un site public :

| Source | Dossier | Langue |
|---|---|---|
| Le wiki Cadenza | `seed/docs/` | Français |
| Ce site de documentation | `docs/site/src/content/docs/` | Anglais à la racine, français sous `fr/` |

Rien d'autre n'est lu : ni les documents internes du projet, ni le jeu de données, ni les prompts. L'indexeur ne lit que sous ces deux racines et refuse un fichier qui se résout en dehors (un lien symbolique) ; un test prouve que les fichiers internes sont inaccessibles.

L'index est la table `knowledge_chunk`. Sa clé naturelle est `(source, lang, page_slug, anchor)` : une section garde donc son id tant qu'elle existe, et une citation reste valide d'une réindexation à l'autre.

## Découpage

Une page devient des sections autonomes, par du code pur dans `api/app/retrieval/chunking.py`, dans cet ordre :

1. Le front matter est analysé puis écarté ; son `title` est le titre de la page. Le décalage d'une note de version par rapport à l'horloge de démo va dans les métadonnées du chunk, jamais une date.
2. Le MDX est nettoyé : lignes `import` et `export`, composants, enveloppes HTML, marqueurs d'encadré (qui gardent leur titre). Un lien garde ses mots, pas son URL. Un bloc Mermaid devient une ligne qui nomme le diagramme, car la source d'un diagramme n'est pas de la prose. Les autres blocs de code restent entiers, et un `#` à l'intérieur n'est jamais un titre.
3. Sections : le texte avant le premier `##` (l'ouverture de la page), puis une section par `##`. Une section de plus de 350 mots est coupée à ses titres `###`, et une partie encore trop longue en séries de paragraphes entiers de taille à peu près égale. Un paragraphe, un tableau ou un bloc de code n'est jamais coupé.

Chaque chunk renvoie à la page publiée : son fragment est l'id que le site donne au titre, calculé comme le fait le moteur de rendu Markdown du site. Un hachage de ce dont le vecteur du chunk est calculé décide s'il est de nouveau vectorisé.

## Recherche

Une recherche couvre une source et une langue. Un résultat porte son id, le titre de la page, le titre de la section, un extrait de 700 caractères au plus, son URL publique, son rang et les scores des deux moitiés.

- **Cosinus, par défaut.** La requête est vectorisée comme une requête (le modèle d'embedding est asymétrique : les sections sont des documents) et comparée aux vecteurs des sections par distance cosinus sur l'index HNSW. Le cosinus seul est le défaut parce qu'il a obtenu les meilleures mesures sur les requêtes de référence de `make knowledge-eval`.
- **Plein texte et hybride.** Deux autres modes existent pour l'évaluation : le plein texte de Postgres sur le titre et le texte, et un hybride qui fusionne les deux classements par Reciprocal Rank Fusion avec `k = 60`, sans échelle de score à régler.

**Le français d'abord.** René cherche dans ce site en français : la PO écrit en français, et chaque page a sa jumelle française, donc la section française partage les mots mêmes de la question. L'anglais n'est cherché que si l'index français ne contient aucune section pour la requête, et le résultat le dit alors. Le wiki est uniquement en français.

Quand le serveur de modèles est arrêté, la requête ne peut pas être vectorisée : les outils de René indiquent à la PO que la recherche par le sens est indisponible, et l'étape d'ancrage arrête le passage.

## Le lecteur de documentation et la réécriture des clés

Les outils de René lisent l'index par `api/app/assistant/tools/readers/knowledge.py`. Une recherche renvoie au plus 5 sections par défaut, la profondeur à laquelle elle a été mesurée ; une section lue en entier (`get_items` sur `wiki:<n>` ou `doc:<n>`) donne son texte jusqu'à 2 500 caractères, sa page et les autres sections de sa page par clé et par titre. Le lien public de chaque section sert à la pastille de la PO, qui l'ouvre dans un nouvel onglet ; le modèle ne le lit jamais.

**Réécriture des clés d'objet.** Une page publiée peut citer des clés, comme `REQ-<n>` ou `CAD-<n>`, en exemple. Le lecteur les traite ainsi :

- Une clé dont l'objet existe dans les données du jour rejoint les références du résultat : la réponse peut la citer et sa pastille ouvre l'objet réel.
- Toute autre clé est réécrite pour cesser d'être une clé, par exemple « REQ n°<n> (non retrouvé dans les données) », afin que le modèle ne puisse pas citer une clé que le contrôle de la réponse refuserait.
- Un id de backlog du jeu de données tel que `BL-<n>`, qu'écrit le wiki, est converti par l'instantané du backlog en la clé `CAD-<n>` de l'élément quand il existe, et réécrit comme introuvable sinon.
- La clé d'un passage n'est jamais recherchée.

Cela s'applique partout où un lecteur rend un texte de connaissance : recherches, lecture d'une section, raison d'ancrage d'un besoin, limites d'un module. Les pages nomment donc les objets par leur titre, et ne montrent un format de clé que comme espace réservé.

**Sécurité.** Même une page publiée est un texte que le modèle lit. Chaque texte passe par la même neutralisation et le même plafond de taille que le texte client, à l'intérieur de `<donnees_outil>`, une adresse e-mail est remplacée même sur une page publiée, et les deux outils de connaissance comptent comme une lecture de texte non fiable.

## Reconstruction

L'indexeur compare chaque chunk à sa ligne par la clé naturelle. Un chunk dont le hachage a changé, ou un nouveau, est vectorisé par l'embedder configuré ; un chunk qui a seulement bougé est réécrit sans nouveau vecteur ; une ligne dont la section a disparu est supprimée ; le reste est intact. Chaque vecteur est calculé avant l'unique transaction d'écriture : un passage dont l'embedder échoue laisse donc l'index tel qu'il était.

| Comment | Quoi |
|---|---|
| `make knowledge-index` | Reconstruit l'index depuis le conteneur, enregistré comme un passage `knowledge` aux étapes `read_sections`, `embed_sections` et `save_sections` |
| La carte connaissances de la console | La même reconstruction, suivie en direct |
| Rafraîchissement au démarrage | Quand `KNOWLEDGE_REFRESH_ON_START` est activé, comme dans la stack, l'API lit l'état au démarrage et reconstruit seulement si une section est périmée, manquante ou orpheline ; sans changement, aucun passage |
| `make knowledge-check` | Échoue sur toute ligne périmée, manquante ou orpheline |
| `make embeddings-reembed` | Recalcule tous les vecteurs, ceux des sections compris, après un changement d'environnement d'exécution des embeddings |

Il n'y a aucun observateur de fichiers : une modification de la documentation est prise en compte au démarrage suivant, ou par le bouton de la console.

## À lire aussi

- [Modèles et fournisseurs](/fr/core/models/) : le modèle d'embedding et ses deux environnements d'exécution.
- [Le graphe d'analyse](/fr/core/analysis/) : l'ancrage lit le wiki à travers cet index.
- [Ce site](/fr/core/docs-site/) : comment sont écrites les pages que lit René.
- [Commandes](/fr/core/commands/) : les cibles de connaissances.
