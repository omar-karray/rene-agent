---
title: L'index de connaissances
description: "La seconde entrée de René : le wiki de Cadenza et ce site, découpés en sections, vectorisés dans la pile, tenus à jour par empreinte et interrogés par le sens."
---

René travaille à partir de **deux entrées**. Les retours disent ce que les clients écrivent ; l'index de
connaissances dit ce qui est écrit : sur le produit de Cadenza (ses modules, leurs limites connues, les notes de
version) dans le wiki de Cadenza, et sur René lui-même (sa méthode, ses décisions) sur ce site. Les retours sont
collectés par le graphe ingest ; l'index de connaissances est construit à partir des deux sites, découpés en
sections, chacune enregistrée une fois avec son vecteur.

:::note[Construit, pas encore lu par René]
L'index est construit, mesuré et tenu à jour (cette page). Rien dans René ne le lit encore. Deux lecteurs viennent
ensuite : les outils de recherche de l'assistant, pour que René réponde à « peut-on exporter le Gantt en PDF ? » ou
« comment est calculé le RICE ? » à partir d'une page qu'il cite plutôt que de mémoire, et l'analyse, qui vérifiera
une demande au regard de ce que le produit fait déjà.
:::

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: L'index de connaissances, des deux sites à René
  accDescr: Le wiki de Cadenza et ce site sont découpés en sections. L'empreinte de chaque section est comparée à la table ; seules les sections nouvelles ou modifiées sont vectorisées, dans copilot-api, puis écrites dans la table knowledge_chunk en une transaction. Les outils de recherche de l'assistant et l'analyse la liront ; aucun ne le fait encore.
  wiki[Wiki de Cadenza<br/>français]
  site[Ce site<br/>anglais et français]
  cut[Découpage en sections<br/>empreintes comparées]
  embed[Ce qui a changé, vectorisé<br/>dans copilot-api]
  table[knowledge_chunk<br/>une ligne par section]
  tools[Outils de recherche<br/>de l'assistant, à venir]
  analysis[Analyse<br/>à venir]
  wiki --> cut
  site --> cut
  cut --> embed --> table
  table -.-> tools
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
- **Une section par décision** sur la page des [décisions](/fr/decisions/).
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

**Aujourd'hui : dans la pile, dans copilot-api, sur son processeur.** Le modèle est EmbeddingGemma
(`google/embeddinggemma-300m`, 768 dimensions, multilingue), exécuté par `fastembed` sur ONNX Runtime. Ses fichiers
(1,2 Go environ) sont téléchargés une fois par `make embeddings-pull` dans le volume `copilot-models`, puis chargés
depuis ce volume seulement : l'API ne télécharge jamais de modèle, la démo ne peut donc pas bloquer sur un
téléchargement. Un texte par appel, volontairement : un lot est complété jusqu'à la longueur de son texte le plus
long, et sur des textes de longueurs variées ce remplissage coûte plus que le lot ne fait gagner (mesuré sur les
retours).

C'est le **même modèle** que celui des retours : un seul espace de vecteurs, si bien qu'un message client et une
section du wiki se comparent directement. L'analyse s'appuiera là-dessus.

Pourquoi là, et pas ailleurs :

- **Aucun texte ne part vers un service cloud** pour être vectorisé. Les embeddings ne sont jamais calculés par une
  API cloud.
- **Indépendant du modèle de conversation.** Passer du modèle auto-hébergé à l'API cloud dans les Réglages ne change
  rien ici : aucune revectorisation, et l'index continue de fonctionner quand le serveur de modèle est éteint.
- **Déterministe.** Les mêmes fichiers donnent les mêmes vecteurs ; les tests utilisent un faux modèle, par hachage
  des mots, sans téléchargement ni réseau.

Ce que cela coûte, mesuré en réel le 2026-12-05 sur le processeur d'un ordinateur portable :

| Reconstruction | Sections vectorisées | Durée |
|---|---|---|
| Première construction complète | 827 | 17 min 31 s |
| Après une modification de la doc (2 sections ajoutées, 18 mises à jour) | 4 (les 16 autres n'avaient que bougé) | 10,4 s |
| Rien n'a changé | 0 (le modèle n'est même pas chargé) | 0,1 s |

La première construction se paie une fois ; ensuite, un changement coûte quelques secondes. La table fait partie de
l'[état de démo](/fr/foundations/demo-state/) : une démo restaurée ne reconstruit jamais tout.

**La direction : le serveur de modèle auto-hébergé.** Le serveur de modèle que nous faisons tourner (le Mac mini
aujourd'hui, n'importe quel serveur que nous faisons tourner demain) est la place des embeddings à terme : la façon
habituelle de servir des modèles, et l'objectif que s'est fixé le porteur du projet. Pour l'instant, ils restent dans
la pile. Le déplacement n'est pas fait ; il demanderait trois choses :

1. servir le même modèle sur ce serveur ;
2. une revectorisation complète des retours et de l'index, parce que des vecteurs produits par un autre moteur
   d'exécution ne sont pas interchangeables avec ceux-ci ;
3. une ingestion qui supporte que le serveur soit éteint (aujourd'hui, elle n'en dépend jamais).

Un service de vectorisation séparé, dans la pile, est une autre possibilité, si le processeur de l'API devenait un
jour le goulot. Une API d'embeddings dans le cloud n'est pas une option, à aucune échelle.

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
taille bien plus grande. Voir l'[ADR-052](/fr/decisions/) et la [couche de données](/fr/foundations/data/#lindex-de-connaissances).
