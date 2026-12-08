---
banner:
  content: 'Page historique, gardée le temps de reconstruire la documentation en trois sections : <a href="/fr/core/">Core</a>, <a href="/fr/console/">Console</a> et <a href="/fr/app/">René App</a>.'
pagefind: false
title: Ce site
description: Comment cette documentation est construite, publiée et vérifiée avant chaque publication.
---

Ce site est le livrable « Documentation » du projet, écrit pour un lecteur extérieur. Il existe **en français et en
anglais** (sélecteur de langue en haut de page) : l'anglais est la version de référence et le français sa
traduction ; chaque tâche met à jour les deux. Le code, ses commentaires et la documentation interne de développement sont en anglais.

## Construction et publication

- **Astro Starlight** : un site statique avec navigation, recherche intégrée et thème clair ou sombre, sans serveur.
  Le thème par défaut est gardé, avec une couleur d'accent.
- **Cloudflare Workers**, qui sert les fichiers statiques du site, branché sur le dépôt Git (Workers Builds) : chaque
  push sur la branche principale reconstruit et republie le site. Pas de pipeline à maintenir. L'accès est protégé
  par Cloudflare Access.
- **Échec par défaut** : la construction du site lance le contrôle décrit plus bas juste après la génération des
  pages. S'il trouve un problème, la construction échoue et rien n'est publié.
- **Deux langues** : l'anglais à la racine, le français sous `/fr/`, chaque page appariée à sa traduction par son
  chemin. Les extraits réels du produit cités sur une page (extraits de prompts, sorties du modèle, citations de
  clients, libellés de l'interface française) restent en français dans la version anglaise, avec une courte glose :
  le contenu généré par le produit est en français par conception.
- **Schémas** : écrits en Mermaid à côté du texte qu'ils illustrent, et dessinés dans le navigateur dans le style du
  site (une même palette pour les entrées, les étapes du code, les décisions du PO et les systèmes extérieurs, en
  mode clair comme sombre). La bibliothèque de dessin ne se charge que sur les pages qui ont un schéma, et la
  construction n'a besoin d'aucun navigateur sans interface.

## Ce qui n'est jamais publié

- L'énoncé du test, qui appartient à Thiga.
- Les documents internes destinés aux agents de code et le journal brut : [Du problème à l'agent](/fr/legacy/approach/path/) en publie un résumé.
- Tout secret, adresse réseau privée, nom de machine privé ou vraie adresse e-mail.

## Le contrôle avant publication

Un script vérifie à la fois **les sources** du site et **le site construit** : une fuite ajoutée par un composant,
une extension ou la construction elle-même serait aussi détectée. Il échoue, et bloque le lint du projet, sur :

| Règle | Ce qui est bloqué |
|---|---|
| Secrets | Clés privées, jetons de fournisseurs (cloud, GitHub, Slack, Plane…), affectations du type « mot de passe = valeur » ; et la valeur exacte de chaque secret de la configuration locale, signalée par son nom, jamais par sa valeur |
| Adresses IP privées | Les plages 10/8, 172.16/12, 192.168/16 et 100.64/10 (réseaux privés et Tailscale) |
| Noms de machines privés | Les domaines locaux ou internes (`.local`, `.lan`, `.internal`, `.home.arpa`) et les noms Tailscale |
| Adresses e-mail | Toute adresse hors des domaines réservés aux exemples (`.test`, `.example`, `example.com`, `example.org`) |
| Documents privés | Le nom du fichier de l'énoncé, et toute mention de l'énoncé de Thiga comme source citée |

Il n'existe pas de commentaire pour ignorer une règle : une page qui doit parler d'une règle le fait sans écrire la
valeur interdite, comme celle-ci. Les adresses locales en `*.localhost` sont permises : elles désignent la machine
de chacun.

```bash
make docs        # serveur de développement
make docs-build  # construction du site statique
make docs-lint   # construction, puis contrôle des sources et du site construit (inclus dans make lint)
```
