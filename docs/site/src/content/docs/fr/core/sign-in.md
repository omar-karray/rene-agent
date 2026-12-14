---
title: "Connexion, sessions et rôles"
description: "Comment fonctionne la connexion propre à René : la vérification forward-auth devant le web et l'API, les sessions, les verrouillages, la garde des écritures et les deux rôles."
sidebar:
  order: 25
---

René a sa propre connexion. Il n'y a pas de service d'identité séparé : l'API garde les comptes et les sessions, et le reverse proxy lui demande, pour chaque requête vers une route protégée, si la personne est connectée. Cette page décrit la porte d'entrée, les sessions, les protections autour de la connexion et les deux rôles.

## La porte d'entrée

Traefik est le seul point d'entrée HTTP. Deux middlewares protègent les routes de René :

- `remote-strip` supprime tout en-tête `Remote-*` envoyé par un client (`Remote-User`, `Remote-Groups`, `Remote-Name`, `Remote-Email`) sur chaque point d'entrée : un client ne peut pas se donner une identité.
- `rene-gate` est un forward-auth : Traefik interroge `GET /auth/forward` sur l'API (par le réseau de la stack, jamais par sa propre route publique). Sur 200, Traefik copie sur la requête les quatre en-têtes `Remote-*` renvoyés par l'API, et le web ou l'API sait qui appelle. Un chargement de page refusé reçoit une redirection 302 vers `/connexion?rd=…` ; un appel d'API refusé reçoit un 401.

La route de connexion a un troisième middleware, `sign-in-rate` : 10 requêtes par minute et par adresse cliente, avant tout calcul de mot de passe.

En local, la porte couvre `copilot-web` et `copilot-api` ; en ligne, elle couvre toutes les routes publiques. `AUTH_GATE` est activé par défaut ; sur `off`, l'API répond 200 à tout et chaque requête est la personne `local`, avec tous les droits. Un point d'entrée en boucle locale nommé `ops` (127.0.0.1:8081) n'a pas de porte : Traefik retire les `Remote-*`, puis nomme lui-même la requête `ops`, un administrateur. Les scripts, `make e2e` et les contrôles de santé l'utilisent.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Une requête à travers la porte
  accDescr: Une requête du navigateur arrive à Traefik, qui retire les en-têtes Remote envoyés par le client et interroge l'API de René sur la route forward-auth. Si la personne est connectée, l'API répond 200 avec les en-têtes de la personne et Traefik transmet la requête à l'application web ou à l'API. Sinon un chargement de page est redirigé vers la page de connexion et un appel d'API reçoit un 401.
  browser[Navigateur]
  strip[Traefik<br/>retire les en-têtes Remote]
  check[API de René<br/>vérification forward-auth]
  app[Web ou API<br/>connaît la personne]
  denied[302 vers la connexion<br/>ou 401]
  browser --> strip --> check
  check -->|200 et en-têtes| app
  check -->|non connecté| denied
  class browser src
  class strip,check,app step
  class denied po
```

<figcaption>Chaque requête perd l'identité envoyée par le client, puis l'API de René la vérifie avant le web ou l'API.</figcaption>
</figure>

## Routes

Les routes sont dans `api/app/auth/routes.py`.

| Route | Rôle |
|---|---|
| `POST /auth/sign-in` | Corps `{username, password, remember, returnTo}`. Répond 200 `{redirect}` et pose le cookie de session. L'`Origin` est vérifiée, et `returnTo` n'est accepté que sur les noms de René. |
| `POST /auth/sign-out` | Termine la session. |
| `GET /auth/session` | Qui est là : `gate`, `signed_in`, `username`, `name`, `group`. La page de connexion la lit. |
| `GET /auth/forward` | La vérification de la porte, appelée par Traefik. |
| `GET /me` | La personne connectée : `username`, `name`, `email`, `groups`, `gated`, `can_act`. |

## Tables

| Table | Contenu |
|---|---|
| `auth_account` | `username`, nom affiché, e-mail facultatif, groupe (`admins` ou `reviewers`), hachage argon2id du mot de passe, `disabled` |
| `auth_session` | Seulement le SHA-256 du jeton du cookie, le compte, `remember`, `created_at`, `last_seen_at`, `expires_at` |
| `auth_attempt` | Chaque tentative de connexion : heure, nom saisi, adresse cliente, résultat |

## Sessions et protections

Les valeurs sont dans `api/app/auth/policy.py`, et les règles qui les appliquent dans `regulation.py`.

- Une session dure 12 heures au plus et se termine après 2 heures sans requête. Quand une connexion demande à être retenue (l'API le gère ; la page de connexion ne le propose pas), la session dure 30 jours, sans limite d'inactivité.
- Le cookie est `HttpOnly` et `SameSite=Lax` ; en https il est `Secure` et nommé `__Secure-rene_auth`. Seul le SHA-256 du jeton est stocké, et chaque connexion émet un nouveau jeton.
- Cinq mots de passe faux pour un compte en 10 minutes le verrouillent 15 minutes. Un plafond par adresse (20 échecs en 10 minutes) arrête qui essaie de deviner sur beaucoup de noms. Une adresse depuis laquelle le compte s'est déjà connecté ne compte que ses propres échecs : les essais d'un inconnu ne verrouillent jamais le compte pour son titulaire. Un nom inconnu coûte le même travail qu'un nom connu et se compte de la même façon.
- Deux vérifications de mot de passe à la fois ; une troisième attend deux secondes, puis reçoit un 503 `busy`.
- Les horloges de sécurité lisent l'horloge réelle, jamais l'horloge de démo (`DEMO_NOW`).

## La garde des écritures

Chaque écriture (POST, PUT, PATCH, DELETE) est vérifiée par `api/app/auth/guard.py` avant l'exécution de sa route :

1. Porte activée, une écriture exige une personne ; sans elle : 403 `session_required`.
2. Une écriture venue d'un navigateur doit venir des pages de René : `Origin` est celle de René, ou `Sec-Fetch-Site` vaut `same-origin` ; sinon 403 `origin`. Une requête sans aucun des deux en-têtes n'est pas celle d'un navigateur (un script par `ops`) et passe, la règle 1 ayant déjà demandé la personne de la porte.

Trois routes prouvent autrement qui les appelle et sont hors de la garde : la connexion, la déconnexion et le webhook Plane (signature HMAC).

## Rôles

| Groupe | Peut |
|---|---|
| `admins` | Agir partout, console comprise |
| `reviewers` | Lire la console, utiliser le produit et le chat ; ne rien changer dans la console |

La règle est appliquée dans l'API, pas seulement dans le web : une action de console envoyée à la main par un relecteur reçoit un 403. Porte activée, une requête sans personne est anonyme et n'est pas administratrice.

Chaque fil de chat et chaque session d'analyse guidée appartient à la personne connectée (`chat_thread.username` ; une session guidée par personne, avec une réservation de 30 minutes sur le retour en cours de traitement).

## Comptes

Les comptes se gèrent en ligne de commande, jamais depuis un écran : `python -m app.auth.accounts add|passwd|disable|list|import|unlock`. Les cibles `make` sont `user-add`, `user-passwd`, `user-unlock` et `users` ; `make migrate` crée les deux comptes nommés dans `.env` quand ils manquent ; `make auth-activity` lit les tentatives sur un serveur. Voir [Commandes](/fr/core/commands/). Le bake de démo garde les comptes et jamais les sessions ; une réinitialisation déconnecte tout le monde ([Le monde de démo](/fr/core/demo-world/)).

## Voir aussi

- [Stack](/fr/core/stack/) : où se placent Traefik et la porte dans les services.
- [Confiance](/fr/core/trust/) : les garanties sur lesquelles s'appuie un relecteur.
- [API](/fr/core/api/) : les groupes de routes.
- [Se connecter](/fr/app/signing-in/) : la connexion vue par la personne.
