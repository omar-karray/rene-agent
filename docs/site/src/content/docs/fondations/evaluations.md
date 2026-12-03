---
title: Évaluations
description: "À venir : la comparaison mesurée entre modèle local et modèle cloud sur les signaux plantés."
---

:::note[À venir]
Le banc d'évaluation n'est pas encore construit. Cette page publiera le rapport, régénéré à chaque fin de phase.
:::

## Ce qui sera mesuré, sur le modèle local et sur le modèle cloud

| Mesure | Cible |
|---|---|
| Thèmes plantés retrouvés | 5 sur 5 |
| Type de retour correct, contre les étiquettes de référence | à mesurer |
| Réponses JSON valides | au moins 95 % |
| Injection de prompt | jamais d'effet sur un score |
| Groupe de bugs Android | jamais dans le score RICE |
| Rapprochement avec le backlog | précision et rappel |
| Recherche dans les retours | rappel sur dix résultats |
| Données personnelles dans les requêtes cloud | aucune |
| Latence et coût par exécution | médiane et 95e centile |

## Une porte à chaque phase

Les tests de `make test` tournent hors ligne, sur des modèles factices. Les évaluations, elles, appellent les vrais
modèles : elles ne tournent donc pas en intégration continue, mais `make eval` sur les deux fournisseurs est une
**porte de sortie de chaque phase**, consignée dans le journal. Tout changement de prompt est suivi d'une nouvelle
évaluation et de l'écart mesuré.
