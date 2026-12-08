---
banner:
  content: 'Page historique, gardée le temps de reconstruire la documentation en trois sections : <a href="/fr/core/">Core</a>, <a href="/fr/console/">Console</a> et <a href="/fr/app/">René App</a>.'
pagefind: false
title: L'index de connaissances
description: "La seconde entrée de René : le wiki de Cadenza et ce site, découpés en sections, vectorisés sur le serveur de modèles auto-hébergé, tenus à jour par empreinte et interrogés par le sens."
---

René travaille à partir de **deux entrées**. Les retours disent ce que les clients écrivent ; l'index de
connaissances dit ce qui est écrit : sur le produit de Cadenza (ses modules, leurs limites connues, les notes de
version) dans le wiki de Cadenza, et sur René lui-même (sa méthode, ses décisions) sur ce site. Les retours sont
collectés par le graphe ingest ; l'index de connaissances est construit à partir des deux sites, découpés en
sections, chacune enregistrée une fois avec son vecteur.

:::note[Lu par la conversation de René ; l'analyse ensuite]
L'index est construit, mesuré et tenu à jour (cette page). La conversation de René le lit par deux outils,
`search_wiki` et `search_docs`, pour qu'il réponde à « peut-on exporter le Gantt en PDF ? » ou « comment est calculé
le RICE ? » à partir d'une section qu'il cite plutôt que de mémoire
([Questions sur le wiki et la documentation](/fr/legacy/product/assistant/#questions-sur-le-wiki-et-la-documentation)). Le
second lecteur vient ensuite : l'analyse, qui vérifiera une demande au regard de ce que le produit fait déjà.
:::

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: L'index de connaissances, des deux sites à René
  accDescr: Le wiki de Cadenza et ce site sont découpés en sections. L'empreinte de chaque section est comparée à la table ; seules les sections nouvelles ou modifiées sont vectorisées, sur le serveur de modèles auto-hébergé, puis écrites dans la table knowledge_chunk en une transaction. La conversation de René la lit par ses deux outils de recherche ; l'analyse la lira ensuite.
  wiki[Wiki de Cadenza<br/>français]
  site[Ce site<br/>anglais et français]
  cut[Découpage en sections<br/>empreintes comparées]
  embed[Ce qui a changé, vectorisé<br/>sur le serveur de modèles]
  table[knowledge_chunk<br/>une ligne par section]
  tools[Conversation de René<br/>search_wiki, search_docs]
  analysis[Analyse<br/>à venir]
  wiki --> cut
  site --> cut
  cut --> embed --> table
  table --> tools
  table -.-> analysis
  class wiki,site,table src
  class cut,embed,tools,analysis step
```

<figcaption>Deux sites publics en entrée, une table en sortie ; seul ce qui a changé coûte un vecteur.</figcaption>
</figure>

## Ce qui est indexé, et ce qui ne l'est jamais

Exactement deux dossiers, tous deux déjà publiés sur un site public :

| Source | Langue | Pages | Sections |
|---|---|---|---|
| Le wiki de Cadenza | français | 36 | 288 |
| Ce site | anglais | 22 | 270 |
| Ce site | français | 22 | 271 |

Rien d'autre, jamais : ni les documents internes du dépôt (plans, tâches, journal du projet), ni le jeu de retours,
ni les prompts. Rien dans l'index n'est moins public que les deux sites. Le code ne lit qu'à l'intérieur de ces deux
dossiers et refuse un fichier qui mène au dehors (un lien qui pointe ailleurs). Un test hors ligne construit un dépôt
avec les fichiers internes posés juste à côté des pages et prouve qu'aucun n'est lu ; un autre parcourt le vrai dépôt
et vérifie que chaque page trouvée est bien sous l'un des deux dossiers.

## Sections et ancres

Une page entière est trop longue pour être comparée à une question, une phrase trop courte pour avoir un sens seule.
René découpe au niveau où une personne citerait :

- **Une section par titre `##`**, avec le titre de la page, pour qu'une section se lise seule.
- **Une section longue est recoupée.** Au-delà de 350 mots environ, à ses titres `###`, puis en paragraphes ou en
  éléments de liste entiers de taille voisine. Un tableau ou un bloc de code n'est jamais coupé. La section médiane
  fait une centaine de mots.
- **Une section par décision** sur la page des [décisions](/fr/core/decisions/).
- **Ce qui n'est pas du texte est écarté.** Composants, imports et enveloppes de page disparaissent ; un diagramme
  laisse une ligne avec son titre ; un lien garde ses mots.
- **Une note de version garde le nombre de jours avant la date de démo où elle est sortie**, jamais une date figée :
  sa date est calculée à la lecture, à partir de l'horloge de démo.
- **Chaque section mène à son titre sur le site public**, avec l'identifiant exact que le site donne à ce titre (la
  même règle que le site ; vérifié sur les deux sites construits, aucun titre des 80 pages ne manque). René citera
  une section en ouvrant la page au bon endroit.

Une section est connue par sa source, sa langue, sa page et son ancre. Cette clé ne change pas tant que le titre
reste : une section garde son identifiant d'une reconstruction à l'autre, et une citation reste valide.

## Où tournent les embeddings

**Sur le serveur de modèles auto-hébergé**, depuis l'[ADR-055](/fr/core/decisions/) : le serveur qui sert déjà le modèle de
conversation `local` de René sert aussi EmbeddingGemma (`google/embeddinggemma-300m`, 768 dimensions, multilingue),
et René lui envoie les sections 32 par 32. Comment fonctionne le client, ce qu'il vérifie et ce qui se passe quand
le serveur est éteint : page [Couche LLM](/fr/legacy/foundations/llm/). Pour l'index, deux choses comptent :

- **Le même modèle et le même moteur que pour les retours** : un seul espace de vecteurs, si bien qu'un message
  client et une section du wiki se comparent directement. Tous les vecteurs sont calculés avant la moindre
  écriture : serveur éteint, une reconstruction échoue avec la raison et l'index reste exactement tel quel ;
  `search_wiki` et `search_docs` répondent alors par une courte note disant que la recherche par le sens est
  indisponible, et la conversation continue.
- **Jamais une API cloud.** Quel que soit le modèle de conversation, aucune section n'est vectorisée par un service
  cloud.

Le même modèle tourne aussi dans l'API (`fastembed`, sur son processeur), comme repli choisi par un réglage
(`EMBEDDINGS_BACKEND=local`), jamais tout seul. Passer d'un moteur à l'autre, c'est une commande,
`make embeddings-reembed`, qui recalcule les vecteurs de l'index avec ceux des retours, en une transaction.

Ce que cela coûtait **dans le processus**, mesuré en réel le 2026-12-05 sur le processeur d'un ordinateur portable,
avant le déplacement (les durées du serveur de modèles seront mesurées au changement) :

| Reconstruction | Sections vectorisées | Durée |
|---|---|---|
| Première construction complète | 827 | 17 min 31 s |
| Après une modification de la doc (2 sections ajoutées, 18 mises à jour) | 4 (les 16 autres n'avaient que bougé) | 10,4 s |
| Rien n'a changé | 0 (le modèle n'est même pas appelé) | 0,1 s |

La première construction se paie une fois ; ensuite, un changement coûte quelques secondes. La table fait partie de
l'[état de démo](/fr/legacy/foundations/demo-state/) : une démo restaurée ne reconstruit jamais tout.

**Le modèle est fixé par le schéma.** La colonne est un `vector(768)` : changer de modèle, c'est une migration de la
base plus une revectorisation complète, jamais un réglage.

## Comment les changements sont pris en compte

Chaque section porte une **empreinte** (un hachage) de ce dont son vecteur est fait : le titre de la page, son titre
de section et son texte. Une reconstruction lit les deux sites, les découpe et compare chaque section à sa ligne :

| La section | Ce que fait la reconstruction |
|---|---|
| est nouvelle | la vectorise et l'insère |
| a changé (titre, titre de section ou texte) | la vectorise à nouveau, garde son identifiant |
| a seulement bougé (sa position, son lien) | réécrit la ligne, garde son vecteur |
| a disparu | supprime sa ligne |
| est inchangée | rien |

Le tout en **une transaction** : une reconstruction qui échoue en route laisse l'index tel qu'il était.

**Personne n'a à y penser.** La reconstruction se lance :

- **au démarrage de l'API**, en arrière-plan, seulement quand une section est périmée, manquante ou orpheline. Si
  rien n'a changé, elle ne lance aucune exécution et ne charge aucun modèle. Elle ne retarde jamais le démarrage ni le
  contrôle de santé, et une table absente (avant `make migrate`) ou des sources manquantes sont notées dans le journal
  et ignorées. Elle est enregistrée comme toute exécution, la console la montre donc. Active dans la pile, éteinte
  dans les tests (`KNOWLEDGE_REFRESH_ON_START`) ;
- **depuis la console développeur**, dont le lanceur montre l'index de connaissances à côté des retours, comme
  seconde entrée de René, avec son état (« up to date · 829 sections from 80 pages », ou « 2 stale, 1 missing ·
  rebuild » : la console est en anglais) et sa dernière reconstruction ; le bouton *Rebuild* suit l'exécution en
  direct, étape par étape : `read_sections` (lecture), `embed_sections` (vectorisation), `save_sections`
  (enregistrement) ;
- **à la main** : `make knowledge-index`.

`make knowledge-check` (et le contrôle « Knowledge index » de la console) échoue dès qu'une section est périmée,
manquante ou orpheline. Ni surveillance de fichiers ni service de plus : une modification de la doc est prise en
compte au prochain démarrage de l'API, ou par le bouton. Une reconstruction attend la fin de toute autre exécution
(l'API la refuse entre-temps avec un HTTP 409).

## La recherche par le sens

Une question est cherchée dans **un site et une langue** à la fois ; c'est l'appelant qui choisit. La question devient
un vecteur, avec le préfixe que le modèle prévoit pour les requêtes, et les sections les plus proches en distance
cosinus reviennent, même quand elles emploient d'autres mots que la question. Un résultat porte le titre de sa page,
son titre de section, un extrait d'au plus 700 caractères et le lien vers son titre sur le site public.

**Mesuré avant de décider.** 19 questions écrites avec les mots du PO, chacune avec les sections qui y répondent, ont
été cherchées de trois façons sur l'index réel (`make knowledge-eval`, 2026-12-05) :

| Mode | Rappel à 5 | Rang réciproque moyen |
|---|---|---|
| **Par le sens (cosinus)** | **100 %** | **0,84** |
| Par les mots (plein texte Postgres, n'importe quel mot, racinisé) | 68 % | 0,58 |
| Les deux, fusionnés par rang (hybride) | 89 % | 0,73 |

Avec les accents retirés des questions en français, le plein texte tombe à 64 % et l'hybride à 86 %.

**Décision : la recherche par le sens seule.** La règle était fixée avant la mesure : la moitié « mots » ne reste que
si la combinaison bat le sens seul. Ce n'est pas le cas : une recherche sur n'importe lequel des mots de la question
apporte du bruit, qui fait sortir de bonnes sections des cinq premières (sur le niveau de service Enterprise et le
quota de l'API, par exemple). La colonne plein texte et les deux autres modes restent : ils ne coûtent rien, et
l'évaluation les mesure à nouveau à mesure que les sources et les questions grandissent. À environ 830 lignes, Postgres
compare la question à chaque ligne du site et de la langue demandés, exactement ; un index approché ne compte qu'à une
taille bien plus grande. Voir l'[ADR-052](/fr/core/decisions/) et la [couche de données](/fr/legacy/foundations/data/#lindex-de-connaissances).
