---
title: "Connecteurs"
description: "Les clients typés pour Mailpit, Plane et le stockage, et la façon d'accéder au wiki Cadenza."
sidebar:
  order: 160
---

René lit les retours clients là où la PO les reçoit et écrit les stories approuvées là où l'équipe travaille. Cette page décrit les clients qui parlent à ces systèmes extérieurs. Elle s'adresse aux développeurs. Chaque système extérieur a un client mince et typé, et ce client est le seul endroit du code qui connaisse ses URL.

| Client | Sert à | Où |
|---|---|---|
| `PlaneClient` | Projets, work items, Intake, commentaires : ingestion, amorçage, envoi des stories approuvées et des fiches de bug, réinitialisation par l'opérateur | `api/app/connectors/plane.py` |
| `MailpitClient` | La boîte de support : lire les e-mails des clients, la vider lors d'une réinitialisation de démo | `api/app/connectors/mailpit.py` |
| Expéditeur SMTP | Envoyer le digest hebdomadaire par le SMTP de Mailpit | `api/app/connectors/smtp.py` |
| `Storage` | Dépôts, archive brute, exports de stories : un backend `s3` ou `local` | `api/app/core/storage.py` |

Tous sont construits de la même façon :

- **Minces et typés.** Un client renvoie des objets validés qui ne contiennent que les champs que René utilise, et lève ses propres erreurs. La bibliothèque HTTP ne déborde jamais dans les graphes.
- **Délais courts.** 3 secondes pour se connecter et 10 pour lire, si bien qu'une panne se voit aussitôt au lieu de bloquer une exécution.
- **Testés hors ligne.** Les tests rejouent, via `respx`, des réponses enregistrées sur les instances en marche (données fictives uniquement), donc `make test` ne touche jamais le réseau.

## Mailpit

Mailpit est la boîte de support : le serveur de messagerie que la stack exécute à la place d'une vraie boîte de helpdesk. `MailpitClient` parcourt par pages son point d'accès de recherche et lit chaque message.

- Le langage de requête accepte `to:`, `tag:` et `-tag:`, donc « la boîte de support sans les e-mails propres à Plane » tient en une seule requête.
- Mailpit garde l'en-tête `Date` propre à l'e-mail séparément de l'heure de réception. Un e-mail « reçu il y a trois semaines » garde cette date, et son Message-ID est l'identifiant source du retour, stable d'une réinitialisation de démo à l'autre.
- Le client lit seulement, et vide la boîte lors d'une réinitialisation de démo. L'envoi est séparé : l'expéditeur SMTP remet un message construit au port SMTP de Mailpit, dans un thread de travail parce que `smtplib` bloque. Mailpit accepte n'importe quel expéditeur et destinataire sans authentification et ne livre rien en dehors de lui-même.

## Plane

Plane est le backlog de la PO. `PlaneClient` tient en un seul fichier, avec une seule URL de base et un seul paginateur pour tous les appels. Plane a renommé des parties de son API d'une version à l'autre (« issues » est devenu « work items », « inbox » est devenu « intake »), donc chaque fait ci-dessous a été vérifié sur l'instance en marche plutôt que lu dans une documentation.

| Constat | Conséquence |
|---|---|
| L'API vit sous `/api/v1/workspaces/{slug}/`, avec un en-tête `X-API-Key` ; les listes sont paginées par curseur | Une seule URL de base et un seul paginateur dans le client |
| Une recherche par source externe et identifiant renvoie cet item, ou 404 | Cette paire est la clé d'idempotence des stories |
| Créer un doublon répond 409 avec l'identifiant existant | Le client lève une erreur de conflit qui porte l'identifiant |
| L'Intake ignore les identifiants externes à la création | Le client les écrit sur le work item de l'Intake juste après |
| `created_at` ne peut pas être fixé, et l'auteur d'un commentaire est toujours l'utilisateur de la clé d'API | Le texte relayé porte son expéditeur et sa date sur sa première ligne, un paragraphe « De : » comme le ferait un transfert de helpdesk ; les dates du jeu de données vivent dans la base de René |
| Une clé d'API est limitée en débit | Sur un 429, le client attend la fin de la limite (60 secondes au plus) et réessaie, deux fois au plus |

Chaque item que René crée dans Plane porte `external_source` et `external_id`, donc relancer un amorçage ou un envoi ne crée jamais un second item : celle d'une story est `story-<id>`, celle d'une fiche de bug est `bug-<id>`. Une fiche de bug est créée dans le **backlog** avec `create_work_item`, jamais dans l'intake, où arrivent les retours clients. La même paire permet à la réinitialisation de l'opérateur de ne supprimer que ce que René a créé.

**Le miroir du backlog.** `api/app/backlog/snapshot.py` garde un instantané en lecture seule des work items du projet (référence, titre, état et son groupe, `completed_at`, auteur) et de son intake, mis en cache dans le processus pendant environ une minute (10 secondes après un échec, pour ne pas harceler un Plane en panne). Les pages le lisent, et la vie d'un bug envoyé aussi : un bug est `fixed` quand son item est dans le groupe « terminé » de Plane, et `reopened` quand un signalement compté arrive après (voir [Fiches de bug](/fr/core/bugs/)). Quand Plane est illisible, rien ne quitte la réserve de bugs. Quand l'instantané change entre deux lectures, l'API enregistre les comptes comme un évènement d'activité.

Les webhooks de Plane arrivent sur `POST /webhooks/plane`. Quand un secret est configuré, le récepteur vérifie la signature HMAC-SHA256 du corps brut et refuse une livraison non signée ou mal signée. Il garde en mémoire les 50 dernières livraisons pour la console et ne fait rien d'autre avec elles.

## Stockage

`Storage` est une petite interface asynchrone au-dessus de deux backends. C'est là que René garde les fichiers, par opposition aux lignes.

| Backend | Ce que c'est |
|---|---|
| `s3` | N'importe quelle API S3. Dans la stack, c'est le silo auto-hébergé, partagé avec Plane (qui garde son propre bucket) ; un autre point d'accès S3 et ses clés relèvent de la configuration |
| `local` | Un répertoire. Utilisé par les tests hors ligne et comme repli de démo |

Un bucket contient trois préfixes : `drops/` (les retours dans l'application déposés en fichiers JSON et lus par le graphe d'ingestion), `raw/` (une copie de chaque charge utile ingérée, gardée comme preuve et au mieux, si bien qu'elle ne bloque jamais l'ingestion) et `exports/` (la copie Markdown de chaque story approuvée). Les points de contrôle des graphes et les lignes de retours sont dans Postgres, les embeddings dans pgvector.

Le backend actif change à l'exécution avec `PUT /storage/active`, que seul un administrateur peut appeler, et `GET /health/storage` indique l'accessibilité des deux. `boto3` est synchrone, donc chaque appel s'exécute dans un thread de travail et la boucle d'événements n'attend jamais le réseau.

## Le wiki Cadenza

Le wiki Cadenza est la documentation interne de l'entreprise fictive, rédigée en français et publiée comme un site statique à part. René ne l'appelle pas en HTTP. Le source Markdown du wiki est monté dans le conteneur de l'API et lu dans l'index de connaissance, que les outils de recherche de l'assistant et l'étape d'ancrage de l'analyse interrogent tous deux (voir [Connaissance](/fr/core/knowledge/)). L'adresse publique du wiki est un réglage, utilisé uniquement pour construire le lien de la pastille de citation que la PO ouvre dans un nouvel onglet.

## Vérifier les connecteurs

```bash
make connectors-check   # from the API container: a read-only round of the Plane and Mailpit clients
make storage-check      # both storage backends: health and a put/get/list/delete round trip
```

## À lire aussi

- [Ingestion](/fr/core/ingest/) : comment les retours lus par ces clients sont normalisés et stockés.
- [Le graphe des stories](/fr/core/stories/) : la story approuvée envoyée à Plane.
- [Connaissance](/fr/core/knowledge/) : comment le wiki est indexé et interrogé.
- [Stack](/fr/core/stack/) : les services derrière ces clients.
