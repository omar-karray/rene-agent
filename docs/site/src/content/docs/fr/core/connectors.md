---
title: "Connecteurs"
description: "Les clients typés pour Mailpit, Plane et le stockage, et la façon d'accéder au wiki Cadenza."
sidebar:
  order: 160
---

<!-- to write: opening paragraph: what this page answers and who it is for (developer) -->

## Mailpit

<!-- to write: client -->

## Plane

<!-- to write: work items, intake; URLs in one place -->

## Stockage

<!-- to write: backends -->

## Le wiki Cadenza

<!-- to write: access -->

## À lire aussi

<!-- to write: links to the neighbouring pages, one line each -->

## Texte existant (à retravailler)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

René lit les retours là où le PO les reçoit et écrit les stories validées là où l'équipe travaille. Chaque système
extérieur a **un seul client**, le seul endroit du code qui connaît ses URL (règle stricte 8).

| Client | Sert à | Où |
|---|---|---|
| `PlaneClient` | Projets, work items, Intake, commentaires : collecte, chargement du jeu de données, envoi des stories validées, remise à zéro de l'opérateur | `api/app/connectors/plane.py` |
| `MailpitClient` | La boîte du support : lire les e-mails des clients ; la vider lors d'une restauration de la démo | `api/app/connectors/mailpit.py` |
| Envoi SMTP | Envoyer le résumé hebdomadaire par le SMTP de Mailpit | `api/app/connectors/smtp.py` |
| `Storage` | Dépôts, archive brute, exports de stories : moteur `s3` ou `local` | `api/app/core/storage.py` |

Les webhooks de Plane arrivent dans `app/backlog/webhooks.py`, qui vérifie leur signature HMAC.

#### Comment ils sont construits

- **Minces et typés.** Chaque client rend des objets validés, avec seulement les champs dont René se sert, et lève ses
  propres erreurs. La bibliothèque HTTP ne fuit jamais dans les graphes.
- **Des écritures idempotentes.** Chaque élément que René crée dans Plane porte `external_source` et `external_id`. Une
  recherche par ce couple rend l'élément ou un 404 ; une création en double répond 409 avec l'identifiant existant.
  Relancer un chargement ou un envoi ne crée jamais un second élément.
- **Polis avec les limites.** Sur un 429, le client Plane attend la fin de la fenêtre de limitation (60 s au plus) puis
  réessaie, deux fois au plus.
- **Des délais courts.** 3 s pour se connecter, 10 s pour lire : une panne se voit tout de suite au lieu de bloquer un
  passage.
- **Testés hors ligne.** Les tests rejouent des réponses enregistrées sur les instances en marche
  (`api/tests/fixtures/plane`, `api/tests/fixtures/mailpit`, uniquement des données fictives en `.test`) avec `respx` ;
  `make test` ne touche jamais le réseau.

#### Ce que le Plane en marche nous a appris

Plane a renommé des parties de son API d'une version à l'autre (« issues » est devenu « work items », « inbox » est
devenu « intake ») : chaque fait ci-dessous a donc été vérifié sur la v1.5.1 en marche, pas lu dans une documentation.

| Constat | Conséquence |
|---|---|
| L'API vit sous `/api/v1/workspaces/{slug}/`, avec un en-tête `X-API-Key` ; les listes sont paginées par curseur | Une seule URL de base et un seul paginateur dans le client |
| Une recherche par source et identifiant externes rend cet élément, ou un 404 | Ce couple est la clé d'idempotence des stories ([ADR-038](/fr/core/#lagent)) |
| L'Intake ignore les identifiants externes à la création | Le client les écrit sur le work item de l'Intake juste après |
| `created_at` ne peut pas être fixé, et l'auteur d'un commentaire est toujours l'utilisateur de la clé d'API | Un texte relayé porte son expéditeur et sa date en première ligne, un paragraphe « De : » comme le ferait le transfert d'un outil de support, et les dates du jeu de données vivent dans la base de René |
| Mailpit garde l'en-tête `Date` de l'e-mail à part de son heure de réception | Un e-mail « reçu il y a trois semaines » garde cette date ; son Message-ID est l'identifiant de source du retour |

#### Vérifier

```bash
make connectors-check   # depuis le conteneur de l'API : un tour en lecture seule des clients Plane et Mailpit
make storage-check      # les deux moteurs de stockage : santé et un aller-retour put/get/list/delete
```
