---
title: Confiance et sécurité
description: Pseudonymisation avant le cloud, textes clients traités comme des données, détection des pressions.
---

Les retours clients sont à la fois des **données personnelles** et des **entrées non fiables**. Une partie des
garde-fous existe déjà dans le code ; le reste est prévu.

## Déjà en place

- **Le cloud est verrouillé sans pseudonymisation.** Le fournisseur cloud ne peut pas être construit sans un
  composant de pseudonymisation : la règle est appliquée par le code, pas par une consigne. Tant que ce composant
  n'existe pas, l'application refuse de basculer sur le cloud (réponse HTTP 409).
- **Embeddings calculés en local**, dans le processus de l'API : aucun texte client n'est envoyé à une API cloud
  d'embeddings.
- **Stockage auto-hébergé** : les retours bruts restent dans notre infrastructure.
- **Données fictives** : le jeu de données n'utilise que des noms inventés et des adresses en `.test`, vérifiés par
  des validateurs.

## À venir

- **Pseudonymisation réversible** : avant un appel cloud, les e-mails, numéros de téléphone, noms de personnes connus
  et URL à jeton sont remplacés par des marqueurs stables, restaurés dans la réponse. Une évaluation vérifie qu'aucune
  donnée personnelle brute ne figure dans les requêtes envoyées.
- **Garde contre l'injection de prompt** : chaque retour est délimité comme une donnée dans le prompt. Un retour qui
  tente de donner des instructions est signalé (`suspicious_instruction`), affiché avec un badge et exclu du score
  (sauf du comptage). Le jeu de données contient un tel e-mail ; le spike montre que le modèle local et le modèle
  cloud le signalent déjà.
- **Pression d'un compte unique** : une demande portée par un seul compte, ou seulement par un commercial, est
  signalée et abaisse la confiance.
- **Incertitude honnête** : sous un seuil de preuves, l'agent parle de « signal faible » et propose des clients à
  interroger plutôt qu'un score.
