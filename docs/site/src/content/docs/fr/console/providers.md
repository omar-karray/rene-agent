---
title: Fournisseurs
description: Ce qu'est un fournisseur de modèles dans la console, comment en ajouter, modifier, tester et supprimer un, comment sa clé est scellée et jamais réaffichée, et comment la confidentialité décide si ses appels sont masqués.
sidebar:
  order: 165
---

La page Providers de la console (`/console/settings/providers`) montre où tourne chaque modèle, sa clé et s'il répond maintenant. Un fournisseur est un endroit où tournent des modèles : un serveur auto-hébergé compatible OpenAI (LM Studio, `llama-server --jinja` de llama.cpp, Ollama, vLLM) ou une API cloud comme Mistral. Les fournisseurs sont des données : ceux de l'environnement sont déclarés dans `.env`, les autres sont ajoutés et conservés dans la console. Le catalogue des modèles est sur [Modèles](/fr/console/models/) ; le modèle que chaque graphe appelle se choisit sur [Affectations](/fr/console/assignments/).

La page a deux sections : "Inference" ("The servers and APIs that answer the graphs' calls") et "Embeddings" ("Text turned into vectors for search: in process or self-hosted, never a cloud API"). Le bouton "Add a provider" est en haut à droite. La page lit `GET /console/llm/providers` et, pour chaque fournisseur activé, `GET /console/llm/providers/{id}/connection` à l'ouverture.

## Les cartes de fournisseurs

Chaque fournisseur est une carte, repliée sur une ligne : son nom et son identifiant, son état, son modèle par défaut ("default model <modèle>" ou "no default model") et ses actions. Un clic sur la carte déplie ses faits.

L'état lit "connected", "checking…", "not tested", "failing" ou "disabled", avec la latence ("120 ms") et la marque "key set" ou "no key".

| Action | Ce qu'elle fait |
|---|---|
| "Test" ("Testing…" pendant qu'il tourne) | Lit les modèles que le fournisseur sert (`GET {base}/models`) et n'envoie aucun texte. Il met aussi à jour les fenêtres des modèles du catalogue d'après ce que le fournisseur annonce (jamais celle posée par la PO). Ouvert à toute personne connectée, relecteurs compris. Désactivé pour un fournisseur désactivé. |
| "Add models…" | Ouvre la boîte de [Modèles](/fr/console/models/#add-models) sur ce fournisseur. Désactivé tant que le fournisseur est désactivé ("Enable the provider to add its models"). |
| "⋯" | Fournisseur de la console seulement : "Edit", "Set key" (ou "Replace key" quand une clé existe), "Enable" ou "Disable", et "Delete". |

Un fournisseur déclaré dans `.env` affiche "Set in .env" au lieu de "⋯" et reste en lecture seule dans la console ("From .env: edited there, then restart the API"). La page dit aussi comment appliquer un tel changement : modifier `.env`, recréer `copilot-api` (un simple redémarrage ne le recharge pas), puis "Test".

### Les faits d'une carte

Dépliée, une carte liste :

| Fait | Signification |
|---|---|
| "Protocol" | "Mistral API" ou "OpenAI-compatible". |
| "Privacy" | "Cloud: every call masked (rule 12)" ou "Self-hosted: its calls are not masked". |
| "Base URL" | L'adresse où le fournisseur est appelé, sans identifiants, requête ni fragment ; "not set" quand vide. |
| "Key" | Jamais la valeur : "set" avec l'endroit où elle est gardée ("sealed in the console", ou "in .env (<NOM>)"), ou "no key". Un administrateur voit aussi qui l'a posée et quand. |
| "Reads from .env" | Pour un fournisseur d'`.env` : chaque nom de configuration avec "set" ou "not set", jamais une valeur. |
| "Concurrency" | Combien d'appels tournent en même temps, "<n> at a time". |
| "Last read" | Le dernier "Test" : son état ("ok", "not OpenAI-compatible", "refused", "unreachable"), la latence, et les comptes "<n> served · <n> in the catalog · <n> new". |
| "Catalog" | "<n> models in the catalog", un lien vers la page Models filtrée sur ce fournisseur. |

Quand le fournisseur ne peut pas tourner maintenant, la carte dit "Cannot run now: <raison>", par exemple un fournisseur cloud dont la clé manque. La ligne de test lit "Answers", "Answers slowly", "Refused" (vérifier la clé), "Unreachable" (vérifier l'URL de base) ou "Not OpenAI-compatible" (vérifier l'URL de base).

## Confidentialité : quels appels sont masqués

La classe de confidentialité d'un fournisseur décide si le texte qu'il reçoit est d'abord pseudonymisé. Le masquage suit la classe, jamais le nom du fournisseur.

- "Cloud" (tiers) : chaque appel est masqué à la sortie. Les noms de personnes et d'organisations clientes connus de René, les adresses e-mail, les numéros de téléphone et les URL deviennent des marqueurs comme `[PERSONNE_1]` ou `[EMAIL_1]`, et la réponse est rétablie au retour. C'est du code dans `app/core/redaction.py`, pas un réglage.
- "Self-hosted" : le texte reste sur un serveur que vous faites tourner, ses appels ne sont donc pas masqués.

Un fournisseur ajouté dans la console est "Cloud", masqué, sauf si un administrateur confirme qu'il est auto-hébergé en cochant "This server is ours." (l'API refuse `self-hosted` sans cette confirmation). Un nom qui n'apparaît pas dans les données de René n'est pas détecté, puisque le masquage reconnaît des noms connus au lieu de deviner. `make pii-check` scanne les appels consignés sur Mistral à la recherche de noms, d'adresses e-mail, de numéros de téléphone et d'URL et attend zéro résultat ; la page Utilities lance le même contrôle.

## Add a provider

"Add a provider" ouvre une seule boîte : "Pick a starting point, then check that it answers."

| Champ | Signification |
|---|---|
| "Start from" | "Your own server" ("Any OpenAI-compatible server") ou un préréglage (un protocole et une classe de confidentialité). |
| "Id" | 1 à 16 lettres minuscules, chiffres ou tirets intérieurs ; il préfixe ses modèles (`<id>/…`) et ne change plus ensuite. |
| "Name" | Le libellé affiché sur les cartes. |
| "Protocol" | "Mistral API" ou "OpenAI-compatible". |
| "Base URL" | Sans clé dedans : la clé a son propre champ. |
| "Privacy" | "Cloud" ("every call is pseudonymised on the way out") ou "Self-hosted" ("the text stays on your server, so calls are not masked") ; l'auto-hébergé demande la case "This server is ours." |
| "Key" | "Paste" : scellée aussitôt avec `SECRETS_KEY` et jamais réaffichée, même à un administrateur. ".env" : le nom d'une variable d'environnement que l'API lit (la poser là, puis redémarrer). "None" : un serveur qui ne demande aucune clé. |
| "Concurrency" | Appels en même temps, de 1 à 32. |

"Add provider" l'enregistre ; les champs à remplir sont listés sous le bouton ("To fill: …"). Une fois ajouté, "Test" sur sa carte lit `/models`. "Edit" change le nom, l'URL de base, la concurrence et la confidentialité ; seul ce qui a changé est envoyé. Une clé se remplace depuis sa carte ("Set key" / "Replace key", "New key", "Save key") : "Sealed with SECRETS_KEY at once; never shown again, not even to an admin." Écrit : `POST /console/llm/providers`, `PATCH /console/llm/providers/{id}`, `PUT /console/llm/providers/{id}/key`.

## Delete a provider

"Delete" demande "Delete <id>?" : la clé du fournisseur et ses modèles partent avec lui. La suppression est refusée (409, avec les graphes nommés) tant qu'un graphe a un de ses modèles affecté : le réaffecter d'abord sur Assignments. Les fournisseurs d'`.env` ne peuvent pas être supprimés.

## La carte Embeddings

La carte "Embeddings" est en lecture seule ("Set in .env"). Ses faits : "Backend" ("in process (fastembed), no server" ou "a model server"), "Runs on" ("its own server (EMBEDDINGS_URL)" ou "the self-hosted LLM's server (EMBEDDINGS_URL not set)"), "Base URL" quand un serveur répond, "Reads from .env" (`EMBEDDINGS_BACKEND`, `EMBEDDINGS_MODEL`, `EMBEDDINGS_URL`, `EMBEDDINGS_API_KEY` : set ou not set) et, pour un serveur, "Last read" ("served" ou "not served", avec la latence). Son "Test" lit le `/models` du même serveur.

## Les clés

Une clé n'apparaît jamais dans une réponse, une erreur, une ligne de journal ni le fil d'activité : elle est scellée avec `SECRETS_KEY` au moment où elle est soumise. `make secrets-rotate` crée une nouvelle `SECRETS_KEY`, re-scelle la clé de chaque fournisseur de la console, écrit `.env` et redémarre l'API. Chaque écriture de cette page est celle d'un administrateur ; un relecteur peut utiliser "Test" et voit les autres actions grisées ("Read-only: an admin changes this"). Voir [Comptes en lecture seule](/fr/console/#comptes-en-lecture-seule).

Source : `web/app/console/settings/providers/providers-settings.tsx`, `web/components/kit/console/providers.tsx`, `web/components/kit/console/provider-form.tsx`, `web/components/kit/console/words.ts` (`PROVIDERS`, `PROVIDER_FORM`, `KEY_MODAL`, `TEST_LINE`), `api/app/kit/console/routes.py`, `api/app/kit/llm/catalog.py`, `api/app/core/redaction.py`, `Makefile` (`secrets-rotate`, `pii-check`)
