---
title: "Settings and system status"
description: "The Réglages screen and the system status page: choosing the chat model, language and theme, and reading the health checks."
sidebar:
  order: 130
---

« Réglages » (Settings) is the screen where the PO chooses which model answers in René's chat window and checks that the services René depends on are running. It is reached by the gear in the header. The system status, « État du système », is its last section. This page describes both sections and the three menus of the header (language, theme, account). The screen is French by default; labels are quoted as they appear.

## Réglages

The gear in the header opens « Réglages ». The screen's subtitle says what it is for: « Le modèle qui vous répond dans la conversation avec René, et l'état des services dont il dépend. » (The model that answers you in the conversation with René, and the state of the services it depends on.)

The first section is **« Modèle de la conversation »** (Chat model): « Le modèle qui vous répond dans la conversation avec René, sur ce navigateur. » It sets which model answers in the chat window, for this browser only. The choice is the same as the model chip in the chat's message box; changing it in one place changes it in the other. It never changes the analysis, the prioritization or the story drafting, which use the models chosen in the developer console.

The section is a group of radio buttons, each with a name, a one-line promise, and its live state on the right.

| Option | Promise | Notes |
|---|---|---|
| « Par défaut · &lt;modèle&gt; » (Default) | « Le modèle choisi dans la console pour la conversation. » | Follows the console's choice for the chat; names the model that choice resolves to |
| « &lt;hôte&gt; · auto-hébergé » (self-hosted) | « Sur notre serveur : aucune donnée ne sort. » (On our server: no data leaves.) | The self-hosted model server; the host's name is the one the configuration gives it |
| « Mistral (cloud) » | « API Mistral : les données personnelles sont masquées avant l'envoi, puis rétablies. » (Mistral API: personal data is masked before sending, then restored.) | Shows one option per allowed model, then named « Mistral (cloud) · medium » or « Mistral (cloud) · small » |

Each option shows a state pill, refreshed every 30 seconds:

| Pill | Meaning |
|---|---|
| « Répond » (Responding), green | The provider answers |
| « Injoignable » (Unreachable), red | The provider does not answer |
| « Mal configuré » (Misconfigured), red | The provider is set up wrongly |
| « Modèle absent » (Model missing), red | The provider answers but the model is not loaded |
| « Verrouillé » (Locked), amber | A provider the configuration holds back; no provider is locked in the demo |

An option the PO cannot pick is greyed out, with the reason under it. Without an API key on the server, Mistral says « Indisponible : aucune clé d'API n'est configurée sur le serveur. » (Unavailable: no API key is configured on the server.) While the section loads, a grey placeholder holds its place; if the model status cannot be read, a red note appears with the technical detail.

Model ids and response times are not shown here; they belong to the developer console ([Model assignments](/console/assignments/)).

## System status

« État du système » (System status) is the last section of « Réglages », and has its own link: the old address `/etat` opens it. Its subtitle says: « Les services dont René dépend, vérifiés toutes les 15 secondes. Si un écran ne répond plus, voyez ici quel service est en cause. » (The services René depends on, checked every 15 seconds. If a screen stops answering, see here which service is at fault.)

The first card gives the overall state in one line, with a description, then the time of the last check and a button « Vérifier maintenant » (Check now), which fetches the state again at once.

| Overall state | Description |
|---|---|
| « Tout fonctionne » (Everything works) | « Tous les services répondent normalement. » |
| « Fonctionnement dégradé » (Degraded) | « Un service répond mal ou un service optionnel est arrêté ; l'essentiel reste utilisable. » |
| « Service indisponible » (Service unavailable) | « Un service indispensable ne répond pas : René ne peut pas fonctionner normalement. » |
| « État inconnu » (Unknown) | « L'API répond, mais sans le détail des vérifications. » |

Under it, one row per service, each with a coloured pill:

| Service | What it is |
|---|---|
| « Base de données » (Database) | The database that holds the feedback, the analysis and the plan |
| « Stockage » (Storage) | The file storage |
| « Messagerie (Mailpit) » | The support mailbox |
| « Backlog (Plane) » | Plane, the team's backlog |
| « Modèle auto-hébergé » (Self-hosted model) | The self-hosted model server |
| « Modèle cloud (Mistral) » | The Mistral API |

The pill says one of « Opérationnel » (Operational, green), « Dégradé » (Degraded, amber), « En panne » (Down, red), « Désactivé » (Disabled, grey: the service is switched off by the configuration) or « Inconnu » (Unknown, grey). A service's detail appears under its name only when it is not answering normally.

When the status itself cannot be fetched, a red card says « Impossible de joindre l'API de René » with « Les vérifications s'afficheront dès qu'elle répondra. » and the technical detail. When a re-check fails but an earlier result exists, a note says « La dernière vérification a échoué ; les résultats ci-dessous sont ceux de la vérification précédente. » When the API answers without the per-service detail, the card says « Détails indisponibles : l'API ne fournit pas encore le détail des vérifications service par service. »

**What to do when a row is red.** The database or the storage down stops every screen: tell whoever runs the stack. A model down only stops what the model does (the chat, the analysis, the drafts): switch the chat model in « Réglages » to the other provider, if it answers. Plane or the mailbox down leaves the screens usable; « Flux » says so and shows the feedback it can ([Flux](/app/flux/)). In the demo data, all six checks are operational.

## The header menus

Three controls sit in the header, beside the gear.

- **Language**, a menu named « Langue » that shows « Langue : Français » (or « English »). Its two items are « Français » and « English », each named in its own language. The choice switches every label of the product. What René writes (themes, titles, stories, explanations, answers) stays in French; so does the customers' text. The choice is kept in the browser.
- **Theme**, a menu named « Thème » that shows « Thème : Sombre » (or the current choice). Its items are « Clair » (light), « Sombre » (dark) and « Système » (follow the computer). René opens in dark until another choice is made; the choice is kept in the browser.
- **Account**, an avatar that shows the signed-in person's initials. Its menu opens on who is signed in: the display name, the e-mail address and the role, « Administrateur » (Administrator, every part of the stack) or « Relecteur » (Reviewer, René, Plane and the mailbox); a person in no known group reads « Membre » (Member). Two items follow:
  - « Réglages » (Settings) opens this screen, like the gear.
  - « Se déconnecter » (Sign out) ends the session for René, Plane and the mailbox at once (one sign-in covers them all) and comes back to the sign-in page.

  On a machine without the sign-in (a developer's stack) the avatar shows a person icon and the menu reads « Session locale » (Local session), « Pas de connexion sur cette machine » (No sign-in on this machine). Its « Se déconnecter » opens René's own sign-in page in its « Vous êtes déconnecté. » (You are signed out) view: a preview of that page, which ends nothing, since there is no session to end. If the account cannot be read, the menu says « Compte indisponible » (Account unavailable).

  Administrators also see **Activity panel** in the account menu. It turns on a floating window, bottom right, with the live activity feed. It is a developer tool: its words are English, it is off by default, and the choice is kept per browser ([Activity](/console/activity/)).

Signing in, the session's length, signing out and the roles have their own page: [Signing in](/app/signing-in/).

[René App](/app/) describes the rest of the header.

## Related

- [René App](/app/): the six screens and the header.
- [Model assignments](/console/assignments/): the model chosen for each graph, and the console's default for the chat.
- [Models and providers](/core/models/): the two providers and how a model call is made.
- [What René can and cannot do](/assistant/limits/): which model answers, and what is masked for the cloud provider.
