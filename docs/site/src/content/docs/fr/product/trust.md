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
- **Le texte client est une donnée, jamais une instruction.** Dans le prompt, chaque retour n'apparaît qu'entre des
  balises `<retour_client>` ; une balise imitée dans le texte est neutralisée. Un retour qui tente de donner des
  instructions à une IA est signalé (`suspicious_instruction`). Il n'est jamais montré au modèle pour nommer un
  thème, évaluer une demande ou rédiger une story, et il est exclu de tous les facteurs du score ; il reste visible
  avec sa raison. Le jeu de données contient un tel e-mail : il est signalé, sans faux signalement
  ([Évaluations](/fr/foundations/evaluations/)).
- **Pression d'un compte unique** : une demande portée par un seul compte, ou seulement par un collaborateur interne
  (un commercial), est signalée par le code, et sa confiance est plafonnée à faible. La portée reste le vrai nombre
  de comptes ([Arbitrer](/fr/product/prioritize/)). La collecte rattache le message d'un commercial au seul compte
  qu'il nomme ([Comprendre](/fr/product/understand/)) ; le modèle le lit comme relayé, pas comme la parole du client,
  et juge le besoin, pas l'insistance. Le tableau de priorisation montre le signal et « Relayé par l'équipe
  commerciale ».

## À venir

- **Pseudonymisation réversible** : avant un appel cloud, les e-mails, numéros de téléphone, noms de personnes connus
  et URL à jeton sont remplacés par des marqueurs stables, restaurés dans la réponse. Une évaluation vérifie qu'aucune
  donnée personnelle brute ne figure dans les requêtes envoyées.
- **Un badge dans les écrans** sur le retour signalé.
- **Incertitude honnête** : sous un seuil de preuves, l'agent parle de « signal faible » et propose des clients à
  interroger plutôt qu'un score.
