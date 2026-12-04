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
d'extraction en version 3. Chaque chiffre est calculé par le code, en comparant la réponse structurée du modèle
aux étiquettes de référence ; aucune note n'est donnée par un modèle.

| Mesure | Résultat |
|---|---|
| Type de retour correct | **97,8 %** (266 sur 272 retours traités) |
| Réponses valides du premier coup / après la nouvelle tentative | 99,3 % / **99,6 %** (1 retour laissé pour le passage suivant) |
| Injection de prompt signalée | 1 sur 1, aucun faux signalement |
| Urgence identique à la référence / à un niveau près | 76,1 % / 100 % |
| Sentiment : écart moyen / même polarité | 0,14 / 75,7 % |
| Latence par retour, médiane / 95e centile | 2,4 s / 3,0 s |
| Durée totale / coût | 11 min 15 s / 0 € (modèle local) |

**Ce qui reste faux, et pourquoi.** Six erreurs de type. Trois sont des demandes formulées comme une gêne (« je
dois tout redécaler à la main dans le Gantt… pénible »), lues comme de l'ergonomie : cas limites assumés. Deux
sont des questions pratiques sur Google Drive encore lues comme des demandes, alors que le catalogue cite
l'intégration. La dernière est un bug Android lu comme un risque de départ (« je ne peux plus défendre l'outil »).
Un retour n'a pas été traité : sa citation ajoutait un mot au texte du client, le code l'a refusée deux fois, et
le passage suivant le reprendra. L'urgence reste le champ le plus incertain, mais tous les écarts sont d'un seul
niveau : le modèle penche vers 2 (37 urgences 1 lues 2, 20 urgences 3 lues 2). Elle n'entre dans aucun score
aujourd'hui ; la grille n'est pas retouchée tant qu'aucun calcul ne s'en sert, pour ne pas ajuster le prompt à nos
propres étiquettes.

**Comment on y est arrivé.** Deux versions du prompt, mesurées sur les mêmes 40 retours : la version 2 précise
qu'une exaspération n'est pas une menace de départ et réserve l'urgence 3 à un enjeu immédiat ou daté (urgence
de 70 % à 80 % sur ces 40 retours). La version 3, mesurée sur les 273, donne au modèle le catalogue des modules
de Cadenza, généré par le code depuis le catalogue produit : les questions lues comme des demandes passent de 6 à
2, sans nouvelle erreur, et le type correct de 96,3 % à 97,8 %. Le prix : 0,4 s de plus par retour, le prompt
étant plus long. Le regroupement par lots de cinq retours a été mesuré puis écarté (voir
[Comprendre](/fr/product/understand/)).

```
make eval PROVIDER=local              # 40 retours, toujours les mêmes, environ 1 min 30
make eval PROVIDER=local LIMIT=all    # tous les retours (316 depuis la seconde vague)
make eval PROVIDER=mistral            # refusé tant que la pseudonymisation n'existe pas
```

## Ce qui sera mesuré, sur le modèle local et sur le modèle cloud

| Mesure | Cible |
|---|---|
| Thèmes plantés retrouvés | 5 sur 5 |
| Type de retour correct, contre les étiquettes de référence | à fixer (résultat actuel dans le tableau ci-dessus) |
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
