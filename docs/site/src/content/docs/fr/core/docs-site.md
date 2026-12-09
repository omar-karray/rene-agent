---
title: "Ce site"
description: "Comment ce site de documentation est construit, vérifié, déployé et lu par René."
sidebar:
  order: 200
---

Cette page décrit comment la documentation que vous lisez est produite et publiée, et comment René l'utilise. Elle s'adresse aux développeurs qui modifient le site. Le site fait partie du produit : chaque brique du système y a une page, en anglais et en français, et René le consulte pour répondre aux questions sur lui-même.

## Construit avec Starlight

Le site est un projet Astro Starlight dans `docs/site/`, géré avec pnpm.

- **Le contenu** est en Markdown et MDX sous `src/content/docs/`. La barre latérale compte six groupes : la page de départ, l'application du produit, l'assistant, la méthode, la console développeur et cette référence Core.
- **Les diagrammes** sont en Mermaid, dessinés dans le navigateur par l'intégration `astro-mermaid`, dans un style commun. Les couleurs viennent de propriétés personnalisées de la feuille de style du site : un diagramme suit donc le commutateur clair et sombre sans être redessiné. Un diagramme utilise quatre classes de nœuds : gris pour une entrée, indigo pour une étape d'agent, ambre pour une décision de la PO et vert pour un système extérieur à René.
- **La recherche** est Pagefind, construit avec le site.
- **L'hébergement** est statique : la construction produit des fichiers simples, servis par un Worker Cloudflare comme ressources statiques. Il n'y a aucun code serveur.

## Deux langues

L'anglais est la référence et se trouve à la racine du site. La traduction française vit sous `/fr/` au même chemin relatif : Starlight apparie ainsi les deux pages et le sélecteur de langue passe de l'une à l'autre. Chaque page anglaise a un jumeau français complet, pas un résumé. Les pages françaises écrivent « la PO » pour le Product Owner et « il » pour René, et les libellés de leurs diagrammes sont en français.

Certains titres sont des ancres figées vers lesquelles d'autres pages et l'application font des liens ; ils gardent leur texte dans chaque langue. Une page déplacée garde une entrée dans `redirects.json`, si bien qu'un lien déjà partagé aboutit à la page finale en une seule étape.

## Règles du lint

`pnpm run build` lance le lint de la documentation après la construction Astro, sur les sources et sur le site construit : une fuite ajoutée par un composant ou par la construction elle-même est donc aussi attrapée. Un échec du lint fait échouer la construction et rien n'est déployé. Le lint échoue sur :

- un secret : une clé privée, un jeton de fournisseur, ou la valeur littérale d'un secret du fichier d'environnement du dépôt ;
- une adresse de réseau privé, ou un nom d'hôte privé (domaine de réseau local, interne ou de tailnet) ;
- une adresse e-mail hors des domaines de test réservés ;
- une référence au document privé de l'énoncé ;
- un diagramme qui n'est pas du Mermaid dans le style commun : de l'art textuel, une image de diagramme, un bloc qui se restyle avec ses propres classes ou directives, ou un bloc sans titre ni description pour les technologies d'assistance.

Aucun commentaire ne désactive une règle. Une page qui doit décrire une règle le fait sans écrire le texte interdit.

## Déploiement

Le site est déployé par Cloudflare Workers Builds depuis le dépôt : une fusion dans la branche de production lance la commande de construction, qui inclut le lint, puis `wrangler deploy` publie le répertoire de sortie, `dist`. La configuration du Worker est dans `wrangler.jsonc`. `make docs-deploy` publie la même construction depuis la machine d'un développeur en cas de besoin. En local, `make docs` lance le serveur de développement.

## René lit ce site

Les pages de ce site sont l'une des deux sources de l'index de connaissances de René (l'autre est le wiki de Cadenza). L'indexeur lit directement les fichiers Markdown du dossier de contenu, anglais et français, les découpe aux titres et stocke les sections avec leurs vecteurs. Le chat de René peut alors chercher dans la documentation et citer une section, et une pastille de citation ouvre la page publique. Seul le dossier de contenu publié est lu : les notes internes du projet sont en dehors et n'entrent jamais dans l'index. Voir [Connaissances](/fr/core/knowledge/) pour le découpage, la recherche et la reconstruction.

## À lire aussi

- [Connaissances](/fr/core/knowledge/) : comment ce site est indexé et interrogé.
- [Stack](/fr/core/stack/) : où le site de documentation se place parmi les services.
- [Commandes](/fr/core/commands/) : les cibles `make` pour la documentation.
- [Confidentialité](/fr/core/privacy/) : les règles que le lint protège.
