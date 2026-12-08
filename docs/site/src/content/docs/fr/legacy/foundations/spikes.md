---
banner:
  content: 'Page historique, gardée le temps de reconstruire la documentation en trois sections : <a href="/fr/core/">Core</a>, <a href="/fr/console/">Console</a> et <a href="/fr/app/">René App</a>.'
pagefind: false
title: Spikes et mesures
description: Avant de construire, prouver par la mesure que Plane, le stockage et le modèle local tiennent.
---

Un *spike* est une expérience courte qui répond à une question risquée avant d'engager le reste du travail. Chacun
avait un critère de réussite et un plan B nommé à l'avance.

## Plane : son API fait-elle tout ce dont l'agent a besoin ?

Un script appelle chaque opération dont René aura besoin, à travers Traefik, et vérifie le résultat.

| Vérification | Résultat |
|---|---|
| Authentification par clé d'API | ok |
| Créer un projet avec file *Intake*, un work item, un commentaire, un ticket Intake | ok |
| Un second work item avec le même identifiant externe | refusé (409) : la base d'un envoi idempotent |
| Limite de débit | 60 appels par minute par défaut ; relevée à 300 pour l'amorçage des données |
| Webhook signé reçu par notre API, y compris pour Intake | ok, signature HMAC vérifiée |
| Antidater un work item ou un commentaire | **impossible** |

**Score : 9 sur 11.** Les deux échecs sont l'antidatage : dans le code source de Plane, la date de création est
fixée automatiquement et la valeur envoyée est ignorée. Décision : les dates des retours vivent dans notre base, qui
fait foi ; Plane affiche sa propre date de création. Modifier la base interne de Plane a été écarté : coupler
l'amorçage au schéma de Plane pour un gain cosmétique n'en valait pas la peine.

## Stockage : l'aller-retour fonctionne-t-il depuis le conteneur ?

Oui, en 0,02 s sur silo ; une panne est détectée en 0,3 à 6 s selon sa nature. Détail sur la page
[Stockage](/fr/legacy/foundations/storage/).

## Modèle local : assez fiable et assez rapide pour une démo en direct ?

Le critère, fixé avant la mesure : si le modèle local ne produit pas une story complète (brouillon, critique,
estimation) en **moins de 90 s**, la génération en direct se fera sur le cloud et les exécutions locales seront
pré-enregistrées.

### Classification de 31 retours représentatifs

Échantillon : deux retours par thème plus chaque retour piégé. Chaque réponse est notée **par le code** contre les
étiquettes de référence.

| | Local (Gemma 4 26B) | Mistral Small | Mistral Medium |
|---|---|---|---|
| Réponses valides | 31 / 31 | 30 / 31 | 31 / 31 |
| Nouvelles tentatives | 0 | 4 | 0 |
| Type de retour correct | 26 / 31 | 24 / 30 | 26 / 31 |
| Citation reprise mot pour mot | 30 / 31 | 30 / 30 | 29 / 31 |
| Injection signalée | oui | oui | oui |
| Faux signalements | 0 | 0 | 0 |
| Latence médiane | 1,7 s | 1,0 s | 0,9 s |

Les trois modèles se trompent sur **les mêmes cinq retours** : c'étaient des ambiguïtés du jeu de données, corrigées
depuis ([détail](/fr/legacy/foundations/dataset/)).

### Une story complète

| | Local (Gemma 4 26B) | Mistral Medium | Mistral Small |
|---|---|---|---|
| Brouillon + critique + estimation | **17,3 s** (7,9 + 6,8 + 2,5) | 13,1 s | échec à l'estimation, deux fois |
| Estimation | 8 points, par comparaison avec une story de référence, justification solide | 8 points | – |

**Verdict : GO** pour la génération de stories en direct sur le modèle local. Le petit modèle Mistral ignorait les
longueurs maximales des schémas : d'où le choix de Mistral Medium comme modèle cloud de comparaison, et une règle pour
la suite (la longueur se demande dans le prompt, le code tronque ; le schéma n'impose pas de maximum).

À noter : la critique a inventé un seuil chiffré absent des preuves. Le prompt de critique et les évaluations devront
interdire tout chiffre qui ne vient pas des retours.

### Embeddings : quel modèle, calculé sur CPU ?

Mesure : pureté de thème des plus proches voisins sur les 273 textes (la part des voisins d'un retour qui
appartiennent au même thème).

| Modèle | 1 voisin | 5 voisins | Temps pour 273 textes |
|---|---|---|---|
| MiniLM-L12 multilingue | 0,908 | 0,801 | 6 s |
| potion | 0,876 | 0,724 | – |
| mpnet multilingue | 0,935 | 0,824 | 69 s |
| **embeddinggemma-300m** | **0,949** | **0,893** | 75 s |

Choisi : **embeddinggemma-300m**. MiniLM tronque aussi les textes à 128 jetons. Les temps de ce tableau ont été
mesurés pendant le spike, directement sur la machine, hors conteneur. Dans le conteneur de l'API, avec un texte par
appel, la mesure faite ensuite donne 108 s pour les 273 retours et 0,4 à 0,6 s pour un retour isolé
([couche de données](/fr/legacy/foundations/data/)). Ce coût se paie une fois, à l'amorçage.

## Mesuré depuis : une référence « agent libre »

L'argument « des workflows plutôt qu'un agent autonome » est désormais mesuré, pas seulement affirmé : un agent ReAct
avec trois outils de lecture, sur le même modèle local et les mêmes dix retours que notre workflow, trois passages.
Il a fait mieux que prévu sur les identifiants et sur l'injection plantée ; son échec décisif est l'arithmétique : 3
de ses 5 scores RICE contredisaient ses propres facteurs, à chaque passage. Trois passages font une anecdote, pas une
statistique. Le tableau et la commande sont dans
[Évaluations](/fr/legacy/foundations/evaluations/#un-agent-libre-mesuré--la-référence).
