---
title: Vue d'ensemble du produit
description: Ce que le Product Owner voit et fait dans PO Copilot, de la boîte de réception au backlog.
---

PO Copilot s'adresse à **Camille**, PO fictive de Cadenza. Le lundi matin, elle ouvre PO Copilot plutôt que trois
boîtes de réception.

<figure class="diagram">
  <img src="/diagrams/pipeline.svg" alt="Trois canaux alimentent Comprendre, puis Arbitrer, puis Formaliser ; le PO valide avant toute écriture dans Plane." />
  <figcaption>Le parcours d'un retour client.</figcaption>
</figure>

## Les canaux

| Canal | Dans la démo | Comment l'agent le lit |
|---|---|---|
| E-mails | Mailpit, une fausse messagerie (serveur SMTP de test avec une API) | API REST de Mailpit |
| Tickets | La file de tri *Intake* de Plane | API REST de Plane |
| Commentaires | Commentaires sur les éléments du backlog dans Plane, et commentaires in-app déposés dans le stockage | API de Plane et stockage S3 |

## Les écrans prévus

Les textes de l'interface sont en français par défaut, avec une version anglaise. Cinq écrans : les quatre ci-dessous
et l'[état du système](#létat-du-système), déjà construit ; plus un panneau qui montre le travail de l'agent en direct.

| Écran | Ce que le PO y fait |
|---|---|
| **Insights** | Voir les thèmes : volume, tendance, pic, sentiment, citations ; cliquer pour lire les retours d'origine. |
| **Priorisation** | Un tableau classé (RICE, MoSCoW ou valeur/effort), chaque facteur modifiable, un tiroir « Pourquoi ? » avec la justification et les preuves. |
| **User stories** | Relire la story proposée, la corriger, puis *Valider et envoyer dans Plane*, *Régénérer* ou *Rejeter*. |
| **Réglages** | Basculer entre le modèle local, le modèle cloud et le rejeu, sans redémarrage ; voir l'état de chaque service. |

L'en-tête affiche toujours **quel modèle a répondu**, avec le temps et le coût de chaque exécution.

## Le cadre de l'application

Chaque écran s'affiche dans le même cadre, **en français par défaut, ou en anglais** :

- **l'en-tête** porte le nom du produit, la navigation, le **badge du modèle** et un sélecteur **FR | EN**. Le choix
  de langue est mémorisé dans le navigateur d'une visite à l'autre. Il ne concerne que l'interface : le contenu produit
  à partir des retours clients (thèmes, stories, justifications) reste en français, comme les retours eux-mêmes ;
- **le badge du modèle** dit quel modèle répond, par exemple
  « Modèle : Local · gemma-4-26b-a4b-qat ». Le badge se met à jour tout seul toutes les 30 secondes. Il passe au rouge
  si le modèle actif ne répond pas (« injoignable », « mal configuré », « modèle absent »), au violet en mode
  **Rejeu** (les réponses viennent d'enregistrements, aucun modèle n'est appelé). Un clic ouvre l'état du système ;
- **la navigation** liste Insights, Priorisation, User stories, Réglages et État du système. Un écran pas encore
  construit reste cliquable : il ouvre une page « À venir » qui dit ce qu'il fera, et porte la mention « bientôt » dans
  le menu. Les adresses sont donc fixées dès maintenant ;
- la console développeur reste accessible par un lien discret en bas de page.

## L'état du système

La page **État du système** (`/etat`) répond à la question « est-ce que tout marche ? » sans jargon :

- un état global : *Tout fonctionne*, *Fonctionnement dégradé* (un service répond mal ou un service optionnel est
  arrêté) ou *Service indisponible* (un service indispensable ne répond pas) ;
- une ligne par service vérifié (base de données, stockage, messagerie, Plane, modèles), avec son état, s'il est
  indispensable ou optionnel, son temps de réponse et un détail en clair ;
- l'heure de la **dernière vérification**, une actualisation automatique toutes les 15 secondes et un bouton
  *Vérifier maintenant*.

Quand le système est indisponible, l'API répond quand même avec le détail complet : la page affiche alors ce détail
plutôt qu'une erreur. Si l'API elle-même ne répond pas, la page le dit simplement et réessaie toute seule. Le nom de
chaque service suit la langue choisie ; le détail renvoyé par l'API reste en français.

## Ce qui est construit aujourd'hui

- **Les fondations** : la [stack](/fr/foundations/stack/), la [couche LLM](/fr/foundations/llm/), le
  [stockage](/fr/foundations/storage/), la [couche de données](/fr/foundations/data/) et le
  [jeu de données](/fr/foundations/dataset/).
- **[Comprendre](/fr/product/understand/)** : la collecte des quatre canaux, l'extraction par le modèle et le
  regroupement en thèmes, puis une demande par besoin, rapprochée du backlog Plane.
- **[Arbitrer](/fr/product/prioritize/)** : le calcul RICE, valeur/effort et MoSCoW par le code, et les étapes du modèle
  (Impact, proposition MoSCoW, explication).
- **[Formaliser](/fr/product/formalize/)** : le brouillon de la story, la validation par le PO et l'envoi dans Plane,
  vérifiés sur la pile (un seul work item créé dans Plane).
- **L'interface** : le cadre de l'application, le badge du modèle et l'état du système.

Ces blocs se lancent aujourd'hui par l'API ou en ligne de commande. Restent à venir les quatre écrans de travail, les tendances et les pics,
le rapprochement avec le backlog, la critique INVEST et l'estimation, puis un premier parcours complet de bout en
bout, de la collecte au work item dans Plane, sur le modèle local et sur le modèle cloud.
