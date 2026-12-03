---
title: Évaluations
description: "Le banc d'évaluation et ses premières mesures : l'extraction sur le modèle local, contre les étiquettes de référence."
---

:::note[Premières mesures]
Le banc existe (`make eval`) et mesure l'extraction. Le modèle cloud reste verrouillé tant que la
pseudonymisation n'existe pas : sa colonne viendra avec elle. Les mesures des thèmes, du rapprochement avec le
backlog et des scores arrivent avec leurs blocs.
:::

## Premières mesures : l'extraction, modèle local

Les 273 retours du jeu de données, lus un par un par `google/gemma-4-26b-a4b-qat` sur le Mac mini, avec le prompt
d'extraction en version 2. Chaque chiffre est calculé par le code, en comparant la réponse structurée du modèle
aux étiquettes de référence ; aucune note n'est donnée par un modèle.

| Mesure | Résultat |
|---|---|
| Type de retour correct | **96,3 %** (263 sur 273) |
| Réponses valides du premier coup / après la nouvelle tentative | 98,9 % / **100 %** (3 citations à reprendre) |
| Injection de prompt signalée | 1 sur 1, aucun faux signalement |
| Urgence identique à la référence | 72,2 % |
| Sentiment : écart moyen / même polarité | 0,14 / 77,3 % |
| Latence par retour, médiane / 95e centile | 2,0 s / 2,6 s |
| Durée totale / coût | 9 min 31 s / 0 € (modèle local) |

**Ce qui reste faux, et pourquoi.** Six des dix erreurs de type sont des questions pratiques (« comment joindre un
fichier depuis Google Drive ? ») lues comme des demandes : le modèle ne sait pas que Cadenza le fait déjà. Le
remède est de lui donner la liste des fonctions du produit, pas de durcir la grille. Trois autres sont des
demandes formulées comme une gêne (« je dois tout redécaler à la main dans le Gantt… pénible »), cas limites
assumés. L'urgence est le champ le plus incertain : le modèle surestime les demandes sans enjeu (43 urgences 1
lues 2) et sous-estime une partie des urgences 3.

**Comment on y est arrivé.** Deux versions du prompt, mesurées sur les mêmes 40 retours : la version 2 précise
qu'une exaspération n'est pas une menace de départ et réserve l'urgence 3 à un enjeu immédiat ou daté (urgence
de 70 % à 80 % sur ces 40 retours). Le regroupement par lots de cinq retours a été mesuré puis écarté (voir
[Comprendre](/produit/comprendre/)).

```
make eval PROVIDER=local              # 40 retours, toujours les mêmes, environ 1 min 30
make eval PROVIDER=local LIMIT=all    # les 273
make eval PROVIDER=mistral            # refusé tant que la pseudonymisation n'existe pas
```

## Ce qui sera mesuré, sur le modèle local et sur le modèle cloud

| Mesure | Cible |
|---|---|
| Thèmes plantés retrouvés | 5 sur 5 |
| Type de retour correct, contre les étiquettes de référence | 96,3 % en local (ci-dessus) |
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
