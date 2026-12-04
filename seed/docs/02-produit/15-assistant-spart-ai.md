---
title: Assistant Spart AI
book: Produit
slug: module-assistant-spart-ai
tags: [module, spart ai, assistant ia, bêta, résumé, offres]
sources: [product.spart_ai, BL-31, BL-32, release 4.10, company.plans]
---

# Assistant Spart AI

**Statut : partiel**

## Assistant Spart AI : rôle du module

Spart AI est l'assistant IA intégré à Cadenza. Il s'ouvre dans un panneau latéral, depuis un projet ou depuis une
tâche, et aide les membres à lire et à rédiger plus vite : résumer une discussion, écrire une description, retrouver
où en est un projet. Il est en bêta depuis la version 4.10.

Spart AI ne doit pas être confondu avec le serveur MCP (page « API, webhooks et serveur MCP ») : le serveur MCP
permet à un client de connecter **son propre** assistant IA à Cadenza, alors que Spart AI est l'assistant fourni par
Cadenza, dans l'interface de Cadenza.

## Assistant Spart AI : fonctionnalités disponibles

- **Résumer une tâche** : un résumé de la description et du fil de commentaires de la tâche, avec les décisions prises
  et les questions restées ouvertes.
- **Rédiger une description** : à partir de quelques mots, Spart AI propose une description de tâche ; il peut aussi
  reformuler une description existante. Le texte n'est enregistré que si l'utilisateur l'insère dans la tâche.
- **Répondre à des questions sur un projet** : avancement, tâches en retard, qui travaille sur quoi. Spart AI répond
  à partir des tâches et des commentaires du projet, cite les tâches sur lesquelles il s'appuie, et indique quand il
  ne trouve pas l'information dans le projet.
- **Suggérer un responsable et une échéance** pour une nouvelle tâche, d'après les tâches comparables du projet. La
  suggestion n'est appliquée que si l'utilisateur la valide.

Spart AI répond en français ou en anglais, dans la langue de la question posée.

## Assistant Spart AI : accès et offres

- Bêta ouverte aux espaces de travail des offres **Business** et **Enterprise**, sans supplément de prix pendant la
  bêta. Les offres Gratuit et Team n'y ont pas accès.
- Désactivé par défaut : un administrateur l'active pour tout l'espace de travail, depuis les paramètres de
  l'espace.
- Son utilisation ne consomme pas le quota journalier de l'API publique.

## Assistant Spart AI : données et confidentialité

- Spart AI agit avec les droits de l'utilisateur qui l'interroge : il ne lit que les projets, tâches et commentaires
  que cet utilisateur peut voir.
- Il ne lit pas le contenu des pièces jointes.
- Les contenus transmis à Spart AI ne servent pas à entraîner de modèle d'IA.
- Les échanges ne sont pas conservés d'une session à l'autre : fermer le panneau efface la conversation.
- Les questions détaillées sur le traitement des données par Spart AI (lieu de traitement, sous-traitants) sont
  transmises à l'équipe produit, comme toute question d'hébergement (page « Sécurité et conformité »).

## Assistant Spart AI : limites connues

- Bêta sans engagement de disponibilité.
- Réservé aux offres Business et Enterprise (BL-31).
- Activation pour tout l'espace de travail seulement, pas projet par projet (BL-32).
- Ne lit pas le contenu des pièces jointes.
- Ne crée ni ne modifie de tâche par lui-même : il propose un texte ou une suggestion que l'utilisateur valide.

## Assistant Spart AI : pourquoi le statut est « partiel »

Spart AI est en bêta, n'est pas proposé à toutes les offres, et un administrateur ne peut pas encore choisir les
projets sur lesquels il est actif.

## Assistant Spart AI : éléments de backlog liés

| Id | Titre | Type | État | Priorité | Points |
|---|---|---|---|---|---|
| BL-31 | Spart AI : ouvrir la bêta à l'offre Team | story | Backlog | moyenne | non estimé |
| BL-32 | Spart AI : activer ou désactiver l'assistant par projet | story | Backlog | moyenne | non estimé |
