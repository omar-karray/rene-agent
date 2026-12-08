---
banner:
  content: 'Page historique, gardée le temps de reconstruire la documentation en trois sections : <a href="/fr/core/">Core</a>, <a href="/fr/console/">Console</a> et <a href="/fr/app/">René App</a>.'
pagefind: false
title: Connecteurs
description: Deux clients typés et minces pour Plane et Mailpit, testés hors ligne sur des réponses enregistrées.
---

L'agent lit les retours là où le PO les reçoit (la boîte support, l'Intake et les commentaires de Plane) et écrit
les stories validées dans le backlog. Chaque outil a **un seul client**, le seul endroit du code qui connaît ses
adresses.

| Client | Sert à | Où |
|---|---|---|
| `PlaneClient` | Projets, work items, Intake, commentaires : ingestion, jeu de données, envoi des stories | `api/app/connectors/plane.py` |
| `MailpitClient` | La boîte `support@` : lecture des e-mails clients, vidage avant une remise à zéro | `api/app/connectors/mailpit.py` |
| `Storage` | Archive brute, dépôts in-app, exports | voir [Stockage](/fr/legacy/foundations/storage/) |

## Les principes

- **Minces et typés** : chaque client renvoie des objets validés (Pydantic) avec les seuls champs utilisés, et ses
  propres erreurs. La bibliothèque HTTP ne fuit jamais vers l'agent.
- **Idempotents** : chaque élément créé dans Plane porte une référence externe (`external_source` +
  `external_id`). Relancer le jeu de données ou un envoi ne crée jamais de doublon : on retrouve l'élément au lieu
  de le recréer.
- **Polis avec les limites** : quand Plane répond « trop de requêtes », le client attend la fin de la fenêtre
  (entre 1 et 60 s) puis réessaie, deux fois au plus.
- **Délais courts** : 3 s pour se connecter, 10 s pour lire.
- **Testés hors ligne** : les tests rejouent des réponses **enregistrées sur l'instance qui tourne** (aucune
  donnée réelle, uniquement des adresses `.test`). `make test` ne touche pas le réseau.

## Ce que l'instance nous a appris

Plane a changé ses noms d'API au fil des versions (« issues » devenu « work items », « inbox » devenu « intake »).
Les faits ci-dessous ont donc été vérifiés sur la version qui tourne (v1.5.1), pas lus dans une documentation :

| Constat | Conséquence |
|---|---|
| Une recherche par référence externe renvoie l'élément lui-même, ou 404 | C'est la clé d'idempotence |
| Créer un doublon de référence renvoie 409 avec l'identifiant existant | Le client le remonte tel quel |
| L'Intake ignore la référence externe à la création | Le client l'ajoute juste après sur l'élément créé |
| La date de création ne peut pas être fixée | Les dates du jeu de données vivent dans notre base |
| Pas d'API pour les pages | Le wiki Cadenza reste un dossier de fichiers lu par l'agent |
| Mailpit garde la date d'envoi de l'e-mail (`Date`) à part de sa date de réception | Un e-mail « reçu il y a trois semaines » reste daté ainsi |

## Vérifier

```
make connectors-check   # depuis le conteneur de l'API : un tour en lecture seule de Plane et Mailpit
```
