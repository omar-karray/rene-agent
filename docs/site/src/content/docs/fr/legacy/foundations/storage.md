---
banner:
  content: 'Page historique, gardée le temps de reconstruire la documentation en trois sections : <a href="/fr/core/">Core</a>, <a href="/fr/console/">Console</a> et <a href="/fr/app/">René App</a>.'
pagefind: false
title: Stockage
description: Un stockage S3 auto-hébergé, une alternative locale, une bascule à chaud et des écritures qui ne cassent jamais l'agent.
---

René archive les retours bruts, lit les commentaires in-app déposés sous forme de fichiers et exportera les
stories validées. Il lui faut un stockage d'objets.

## Le choix : S3 auto-hébergé, partagé avec Plane

Le stockage est **silo**, un fork de MinIO maintenu par Pigsty, et le stockage que Plane utilise par défaut. Un seul
conteneur (environ 100 Mo de mémoire) sert deux compartiments :

| Compartiment | Usage |
|---|---|
| `po-copilot` | `raw/` (archive brute des retours), `drops/` (commentaires in-app), `exports/` (stories validées en Markdown) |
| `uploads` | Les pièces jointes et images de Plane |

**Pourquoi pas un stockage cloud ?** Le premier choix était Cloudflare R2. Il a été abandonné le jour même : Plane
envoie ses fichiers avec des *presigned POST*, que R2 ne propose pas ; un stockage cloud ajoutait une dépendance
réseau à la démo ; et avec silo, « les données clients restent dans votre infrastructure » est vrai. Passer sur R2 ou
tout autre S3 reste possible : c'est une adresse et des clés dans la configuration.

## Comment c'est construit

- **Une façade, deux implémentations** : `s3` (silo aujourd'hui) et `local` (un dossier, pour les tests et en dernier
  recours). On passe de l'une à l'autre **à chaud**, sans redémarrer.
- **Écritures « au mieux »** pour l'archivage : un échec est journalisé et renvoie « non écrit », il ne casse jamais
  un graphe de l'agent.
- **Clés contrôlées** : pas de chemin absolu, pas de `..`, pas de segment vide. Rien ne peut sortir du compartiment
  ou du dossier.
- **Écritures atomiques** pour la version locale : un fichier n'est jamais lu à moitié écrit.
- **Erreurs typées** : la bibliothèque AWS ne fuit jamais vers le reste du code.
- **Délais courts** : 3 s pour se connecter, 10 s pour lire, une seule nouvelle tentative. Les appels réseau ne
  bloquent pas la boucle asynchrone de l'API.

## Mesures

| Cas (depuis le conteneur de l'API) | Résultat |
|---|---|
| Écriture, lecture, liste et suppression sur silo | 0,02 s |
| Même aller-retour sur le dossier local | ok |
| Service arrêté (nom introuvable) | échec propre en 0,30 s |
| Adresse qui ne répond pas | échec propre en 6,06 s |

La première configuration comptait mal les tentatives (quatre au lieu de deux) : 12,3 s pour constater une panne.
Corrigé, et un test vérifie désormais qu'il y a exactement une tentative initiale et une nouvelle tentative.

25 tests hors ligne couvrent les règles de clés, la version locale et la version S3 sur des échanges enregistrés.
