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

Les textes de l'interface sont en français. Quatre écrans, plus un panneau qui montre le travail de l'agent en direct.

| Écran | Ce que le PO y fait |
|---|---|
| **Insights** | Voir les thèmes : volume, tendance, pic, sentiment, citations ; cliquer pour lire les retours d'origine. |
| **Priorisation** | Un tableau classé (RICE, MoSCoW ou valeur/effort), chaque facteur modifiable, un tiroir « Pourquoi ? » avec la justification et les preuves. |
| **User stories** | Relire la story proposée, la corriger, puis *Valider et envoyer dans Plane*, *Régénérer* ou *Rejeter*. |
| **Réglages** | Basculer entre le modèle local, le modèle cloud et le rejeu, sans redémarrage ; voir l'état de chaque service. |

L'en-tête affiche toujours **quel modèle a répondu**, avec le temps et le coût de chaque exécution.

## Ce qui est construit aujourd'hui

Les fondations : la [stack](/fondations/stack/), la [couche LLM](/fondations/llm/), le
[stockage](/fondations/stockage/) et le [jeu de données](/fondations/jeu-de-donnees/). Les trois blocs fonctionnels
arrivent ensuite, d'abord en version fine de bout en bout (un « squelette » qui traverse tout le parcours avec dix
retours), puis en profondeur.
