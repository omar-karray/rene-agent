---
title: "Settings and system status"
description: "The Réglages screen and the system status page: choosing the chat model, language and theme, and reading the health checks."
sidebar:
  order: 130
---

<!-- to write: opening paragraph: what this page answers and who it is for (PO) -->

## Réglages

<!-- to write: the chat model per browser, language, theme -->

## System status

<!-- to write: overall, each check, what to do when red -->

## The header menus

<!-- to write: language, theme, account -->

## Related

<!-- to write: links to the neighbouring pages, one line each -->

## Existing text (to rework)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

Two pages sit outside the chain of screens, in the top bar: the model chip opens « État du système » (*System
status*), and the gear opens « Réglages » (*Settings*). Beside them, two menus: « Langue » (*Language*), Français or
English, and « Thème » (*Theme*), « Clair », « Sombre » or « Système » (*Light, Dark, System*).

#### The model chip

The chip in the top bar says which model answers right now, with a health dot: « Local · gemma-4… » on a wide screen,
the dot alone on a narrow one. A problem turns its words red (« injoignable », *unreachable*; « modèle absent »,
*model missing*), and when René's own API does not answer it reads « API injoignable ». The demo depends on the model,
so the PO can see at a glance whether it is there. A click opens the system status.

#### État du système

« Les services dont René dépend, vérifiés toutes les 15 secondes. Si un écran ne répond plus, voyez ici quel service
est en cause. » (*The services René depends on, checked every 15 seconds. When a screen stops answering, see here
which service is at fault.*)

At the top, one overall state:

| State | Meaning, as the page says it |
|---|---|
| « Tout fonctionne » (*All systems working*) | Every service is responding normally. |
| « Fonctionnement dégradé » (*Degraded*) | A service is responding poorly or an optional service is stopped; the essentials still work. |
| « Service indisponible » (*Unavailable*) | A required service is not responding: René cannot work normally. |

Then one row per service, with its state (« Opérationnel », « Dégradé », « En panne », « Désactivé »), its response
time and a detail, and whether it is « Indispensable » (*Required*) or « Optionnel » (*Optional*):

| Service | What depends on it |
|---|---|
| « Base de données » (*Database*) | Everything René knows: feedback, requests, scores, stories, conversations |
| « Stockage » (*Storage*) | The raw feedback archive and the exports |
| « Messagerie (Mailpit) » | The e-mail channel and the digest |
| « Backlog (Plane) » | The backlog column of « Flux », matching, and sending approved stories |
| « Modèle local (LM Studio) » | Every reading, judgment, story and answer, while it is the active model |
| « Modèle cloud (Mistral) » | Nothing today: locked |
| « Rejeu des réponses » (*Answer replay*) | Nothing today: no answer recorded |

In the demo stack today, the database, the storage and the active model are required; Plane and the mail server are
optional, which is why « Flux » still shows the feedback when Plane is down. « Vérifier maintenant » (*Check now*)
runs the checks at once, and the page shows the active model, the API's version and the time of the last check. If a
check fails, the previous results stay on screen with a note; if René's API cannot be reached at all, the page says
« Impossible de joindre l'API de René » and fills in as soon as it answers.

#### Réglages

« Le modèle qui répond et le stockage utilisé. Un changement s'applique tout de suite, sans redémarrage, jusqu'au
prochain redémarrage de l'API. » (*The model that answers and the storage in use. A change applies at once, without a
restart, until the API restarts.*) Each option shows its live state on the right.

##### Modèle

« Le modèle qui lit les retours, juge l'impact et rédige les stories. » (*The model that reads the feedback, judges
impact and drafts the stories.*) One choice for all of René: analysis, prioritization, stories and the chat.

| Option | What it is | State today |
|---|---|---|
| « Local · LM Studio » | « Sur notre machine : aucune donnée ne sort. » (*On our own machine: no data leaves it.*) An open-weight model on a self-hosted model server | Active, « Répond » (*Answers*), with its response time |
| « Mistral (cloud) » | « API Mistral : utilisable une fois le masquage des données personnelles en place. » (*Mistral's API: usable once personal-data masking is in place.*) | « Verrouillé » (*Locked*) |
| « Rejeu » (*Replay*) | « Réponses enregistrées : aucun modèle n'est appelé (repli de démo). » (*Recorded answers: no model is called; demo fallback.*) | Shows how many answers are recorded |

Choosing the cloud model is refused, and the page says why: « Mistral est verrouillé : il le restera tant que le
masquage des données personnelles n'est pas en place. Le modèle actif n'a pas changé. » Customer feedback holds
names and contacts; none of it goes to a cloud model before it is pseudonymized. Replay serves answers recorded
beforehand: it cannot hold a conversation, and the chat says so.

The same switch is in René's window, in the menu under the input: it changes the model for all of René, not only for
the chat.

##### Stockage

« Où René archive les retours bruts et les exports. » (*Where René archives the raw feedback and the exports.*)

| Option | What it is |
|---|---|
| « S3 (silo) » | « Le stockage objet partagé avec Plane. » (*The object storage shared with Plane.*) |
| « Local » | « Un dossier du serveur de l'API : le repli si S3 ne répond plus. » (*A folder on the API server: the fallback when S3 stops answering.*) |

##### Santé

At the bottom, the overall health from the system status, with « Voir le détail de chaque service » (*See every
service in detail*).

#### Language

The product speaks French by default; « Langue » in the top bar switches every screen to English, and the choice is
remembered. What René writes, the readings, explanations, stories and answers, stays in French in both languages,
like the customers' feedback it comes from. The developer console is in English only ([Console](/console/)).
