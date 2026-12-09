---
title: Fournisseurs
description: Ce que sont les deux fournisseurs de modèles, comment la console montre leur configuration et l'état du masquage des données personnelles, et comment fonctionne le test de connexion.
sidebar:
  order: 180
---

La page Providers de la console (`/console/settings/providers`) montre où tourne chaque modèle et ce qui le configure. Elle est en lecture seule : les clés et les adresses vivent dans le fichier `.env` et ne sont jamais saisies, affichées ni modifiées dans une page web. Un fournisseur est un endroit où tournent des modèles. René en a deux : un serveur de modèles auto-hébergé compatible OpenAI (LM Studio sur un Mac mini dans la démo) et l'API Mistral. Le modèle que chaque graphe appelle se choisit sur [Modèles](/fr/console/models/).

Le titre de la page est "Providers". Son texte indique "Where each model runs and what configures it, read-only. Which model each graph calls is chosen on Models." La page appelle `GET /console/providers` une fois au chargement ; elle ne fait aucun appel réseau vers les fournisseurs. Le test de connexion est la seule action : `POST /console/providers/{id}/check`.

## Les deux fournisseurs

La page montre une carte par fournisseur et une carte pour les embeddings. Une carte de fournisseur a un titre avec son libellé, son identifiant (`local` pour le serveur auto-hébergé, `mistral` pour l'API Mistral) et son genre ("self-hosted" ou "cloud"). L'étiquette "not configured" apparaît en ambre quand la configuration du fournisseur est incomplète.

| Ligne d'une carte de fournisseur | Signification |
|---|---|
| "Base URL" | L'adresse sur laquelle le fournisseur est appelé, sans identifiants, requête ni fragment. "not set" quand elle est vide. |
| "Default model" | Le modèle utilisé quand un graphe n'en nomme aucun. "not set" quand il est vide. |
| "Product models" | Les modèles qu'un graphe ou la PO peut choisir pour le chat de René, l'analyse, la priorisation et les stories. "none" quand il n'y en a pas. |
| "Lab models" | Des modèles supplémentaires réservés aux outils de développement (les générateurs et l'atelier de l'assistant). La ligne apparaît quand le fournisseur en a. |
| "Concurrency" | Combien de requêtes tournent en même temps, écrit "`<n>` at a time". Chaque fournisseur a une seule porte. |
| "PII masking" | "every call (rule 12)" pour le fournisseur cloud ; "not needed: the text stays on our server" pour l'auto-hébergé. |

Sous les lignes, la liste ".env keys" nomme chaque clé de configuration du fournisseur et indique "set" ou "not set". La valeur n'est jamais affichée, pas même en partie. Une clé qui porte un secret est étiquetée "· secret". Les clés du fournisseur auto-hébergé sont `LOCAL_LLM_URL`, `LOCAL_LLM_API_KEY`, `LOCAL_LLM_MODEL`, `LOCAL_LLM_LABEL` et `LLM_LOCAL_CONCURRENCY` ; celles du fournisseur Mistral sont `MISTRAL_API_KEY`, `MISTRAL_MODEL`, `MISTRAL_MODELS`, `MISTRAL_LAB_MODELS`, `MISTRAL_BASE_URL` et `LLM_CLOUD_CONCURRENCY`. Quand un fournisseur ne peut pas être choisi maintenant, la carte indique "Cannot be chosen now:" suivi de la raison, par exemple une clé Mistral absente.

Le fournisseur auto-hébergé est n'importe quel serveur compatible OpenAI. Il doit offrir `/chat/completions` avec appels d'outils et sortie `json_schema`, `/models` et `/embeddings`. Un serveur qui ne tient qu'un modèle par processus sert les embeddings depuis une seconde instance, réglée par `EMBEDDINGS_URL`. Changer de serveur ne modifie que `.env`.

### Comment on change de fournisseur

Un changement de configuration est une modification de `.env`, puis la commande `docker compose up -d copilot-api` (un simple redémarrage ne la recharge pas), puis "Test connection". La page le dit dans une carte en pointillés en bas, sous le texte "Keys and URLs live in .env, never in this page: a secret typed into a browser would end up in places it should not."

### La carte des embeddings

La carte "Embeddings" porte l'en-tête "always self-hosted or in process, never a cloud API". Ses lignes :

| Ligne | Signification |
|---|---|
| "Backend" | "model server" ou "in process". |
| "Model" | Le nom du modèle d'embeddings. |
| "Runs on" | "in process (fastembed), no server", "its own server (EMBEDDINGS_URL)", ou "the self-hosted LLM's server (EMBEDDINGS_URL not set)". |
| "Base URL" | Affichée seulement quand un serveur répond aux embeddings. |

La carte liste ses clés `.env` de la même façon (`EMBEDDINGS_BACKEND`, `EMBEDDINGS_MODEL`, `EMBEDDINGS_URL`, `EMBEDDINGS_API_KEY`). Quand un serveur répond, elle ajoute "Its connection test runs with the self-hosted provider's « Test connection »."

## L'état du masquage des données personnelles

La ligne "PII masking" indique si les appels d'un fournisseur sont pseudonymisés avant de quitter la pile. Chaque appel au fournisseur Mistral est masqué, quel que soit le modèle Mistral qui répond : les noms de personnes et d'organisations clientes connus de René, les adresses e-mail, les numéros de téléphone et les URL deviennent des marqueurs comme `[PERSONNE_1]` ou `[EMAIL_1]`, et la réponse est restaurée au retour. Le fournisseur auto-hébergé n'a pas besoin de masquage, puisque le texte reste sur le serveur auto-hébergé. Le masquage est du code, dans `app/core/redaction.py` ; ce n'est pas un réglage et la console ne peut pas le désactiver.

Un nom absent des données propres de René n'est pas détecté : le masquage reconnaît des noms connus au lieu de deviner. Pour vérifier le résultat, `make pii-check` parcourt chaque appel Mistral du journal d'appels à la recherche de noms, d'adresses e-mail, de numéros de téléphone et d'URL et attend zéro résultat ; la page Utilities de la console lance la même vérification.

## Le test de connexion

Chaque carte de fournisseur a un bouton "Test connection" (il indique "Testing…" pendant l'exécution). Writes: rien. Il demande au fournisseur sa liste de modèles (`GET {base}/models`, sans aucun texte client et avec un délai de connexion de 3 secondes) et n'enregistre rien dans l'état de René.

"Test connection" est ouvert à toute personne connectée, relecteurs compris : il demande au serveur quels modèles il sert et n'écrit rien.

Le résultat apparaît sous le bouton avec un point d'état :

| État | Signification |
|---|---|
| "ok" | Le fournisseur a répondu et sert ses modèles. |
| "model missing" | Le fournisseur a répondu mais ne sert pas l'un des modèles dont René a besoin. |
| "misconfigured" | La configuration du fournisseur est incomplète, par exemple une clé ou une adresse. |
| "unreachable" | Le fournisseur n'a pas répondu. |

Le résultat montre aussi la latence en millisecondes et une ligne de détail. Une liste donne chaque modèle autorisé, les modèles du labo après ceux du produit, avec les marques "default", "lab only", et "served" ou "not served". Pour le fournisseur auto-hébergé, une ligne "Embeddings" montre le modèle d'embeddings, s'il est "served", et s'il est "on its own server" ou "on the same server". Un pli "`<n>` models served" liste chaque identifiant de modèle que le fournisseur annonce. Une requête en échec affiche son message d'erreur sous le bouton. L'API répond 404 pour un identifiant de fournisseur inconnu.

Source: `web/app/console/settings/providers/page.tsx`, `web/app/console/settings/providers/providers-settings.tsx`, `api/app/console/providers.py`, `api/app/console/privacy.py`, `api/app/core/redaction.py`
