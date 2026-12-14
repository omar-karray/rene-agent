---
title: "Requests"
description: "The Demandes screen: the catalogue of feature requests and bugs, René's live draft cards, its filters, the request page, writing a story and a bug's severity."
sidebar:
  order: 80
---

« Demandes » (Requests) answers the question: what needs exist? It lists every request René extracted from the feedback, features and bugs together, and leads to each request's page. This page is for the PO. The screen is at `/demandes`; the order in which to build is decided in [Prioritization](/app/prioritization/), not here.

A **request** (« demande ») is a feature or a bug that one or more **needs** ask for. A **need** (« besoin ») is one thing a feedback asks for, as René read it; one feedback may hold several. A **theme** is a group of related requests ([Analysis](/app/analysis/)).

<!-- screen: app-requests.png -->

While an analysis runs, René writes the requests live: a request he is writing shows first in the list as a draft card with its step (« rattache 2 besoins » on the line of its needs, « rapproche du backlog » on the backlog line), then takes its place in the sort. [René at work](/app/rene-at-work/) describes it. A title the PO wrote carries the PO's mark and colour ([Your edits and René's](/app/your-edits/)).

## Features and bugs

The screen has three tabs named « Type de demande »: « Toutes » (all), « Fonctionnalités » (features) and « Bugs ». Each shows its count; in the demo data 73 requests split into 55 features and 18 bugs. The tab is kept in the address as `?kind=feature` or `?kind=bug` (no parameter: all), so a link opens the same tab. Old links of the form `/demandes?tab=…` open this screen.

A **feature** is something customers ask to have. A **bug** is something already sold that does not work: a theme's bug reports become a bug request when they come from at least 2 accounts, or when the theme holds nothing else. A bug is never ranked with the features; it is triaged by severity ([Bugs and severity](#bugs-and-severity)). A search box, « Rechercher une demande… », filters by the words of the request titles and the theme names; a cross, « Effacer la recherche », empties it. The accessible name of the box is « Rechercher dans les titres des demandes et les noms des thèmes ».

A line above the list gives the count and the sort, for example « 12 sur 73 demandes · les plus de comptes d'abord, puis les plus de retours » (the first number is what the filters keep). Before any analysis, the screen says « Aucune demande pour l'instant : les retours n'ont pas encore été analysés. »; when the filters keep nothing it says « Aucune demande ne correspond. ».

## Cards and table

Two views show the same requests; a switch beside the filters chooses between « Cartes » (Cards, the default) and « Liste » (List). The browser remembers the choice for this screen.

- **Cards** show for each request: its kind (« Fonctionnalité » or « Bug », a bug with its severity), its title and description written by René (violet), the theme (« Thème : »), the backlog state, the number of stories (« 1 story », « 2 stories ») and its rank.
- **The table** is one compact row per request, with these columns: « Type », « Demande », « Comptes » (accounts), « Retours » (feedback), « Backlog », « Stories » and « Rang » (rank). The headers sort the table.

A request's title opens it in the [side panel](/app/side-panel/) (`?request=`). The rank reads « n° 3 » for a feature in the plan; a click on it opens the panel at « Pourquoi ce rang ? » (the label of that button is « Rang n° 3 : pourquoi « … » est à ce rang »). Its hover text says « Son rang dans le classement, sans lentille : voir pourquoi, dans le panneau ». A feature the plan cannot place says « Pas encore classée ». A bug shows no rank; its hover text says « Un bug n'est jamais classé : il est trié par gravité, dans Priorisation › Bugs ». The backlog cell reads « Au backlog : CAD-<n> » for a request matched to a work item or created by an approved story, and « Pas encore au backlog » otherwise.

## Sorting and filters

**Sort.** In the table, a click on the header « Demande », « Comptes », « Retours » or « Rang » sorts by it; a second click reverses the direction. In the cards, a menu labelled « Trier les demandes » offers « Les plus de comptes », « Les plus de retours », « Par rang » and « Par titre (A → Z) ». The default is the most accounts first, then the most feedback. The line above the list names the active sort: « par titre », « les plus de comptes d'abord, puis les plus de retours », « par nombre de retours » or « par rang ».

**Filters.** A group labelled « Filtres » holds menus, each narrowing the list:

| Menu | Choices |
|---|---|
| « Thème » | « Tous les thèmes », « Hors thème », then each theme by name |
| « Backlog » | « Backlog : tout », « Au backlog », « Pas encore au backlog » |
| « Stories » | « Stories : toutes », « Avec stories », « Sans story », « Stories à relire » (a story waits for the PO's review) |
| « Gravité » (severity), bugs only | « Toutes gravités », « S1 », « S2 », « S3 », « Non trié » |

The severity menu appears when the « Bugs » tab is chosen; leaving that tab drops it. A button « Réinitialiser » clears the filters when any is set; the tab keeps its choice.

## The request page

A request has a full page, `/demandes/<id>`, reached with the arrow in the side panel (« Ouvrir la page dans un nouvel onglet »). From top to bottom:

- **The chain** the request sits in: feedback, theme, request, story, work item ([The side panel](/app/side-panel/#the-chain)).
- **The header**: the tag « Demande », the kind, « signal isolé » when no theme holds it, the « Modifier » menu ([Changing the analysis](/app/changing-the-analysis/)) and, in the panel, the switch « Changer le type » beside the kind tag: a feature becomes a bug and the other way round (a feature the PO prioritised cannot, and the dialog says why). Then the title, with « Renommer », and the description, written by René (violet) with its provenance chip.
- **« Priorité »** (priority). For a feature in the plan: its place (« n° 2 sur 55 »), its RICE rank, its MoSCoW category, the « Prochain sprint » badge when it fits the next sprint, its movement since the previous run, the factor chips, the RICE score marked « calculé » (computed), the sentence that says how it was placed and under which lens (« Classement par défaut : sans lentille, à la capacité du sprint. » or « Classement sous la lentille « … ». »), its flags and the pin on the next sprint ([Adjusting the plan](/app/adjusting-the-plan/#pins)). The button « Pourquoi ? » opens the explanation; the link « Voir dans Priorisation » opens the plan. For a feature the plan cannot place, the card says why, for example « Pas encore dans le plan : le modèle ne l'a pas encore évaluée. », « Pas classée : aucune preuve analysée ne la soutient pour l'instant. », or « Pas dans le plan : son évaluation a échoué au dernier passage, elle sera reprise au suivant. » or « Pas classée : aucun de ses retours ne vient d'un compte client identifié, Reach ne peut rien compter. ». For a bug it shows the severity and its facts, and the panel says « Un bug n'entre jamais dans le classement : il est trié par gravité. »
- **« Son besoin » / « Ses n besoins »** (its needs): the needs René read in the feedback and put in this request, one per line, with the feedback each comes from. A need from a flagged feedback shows « retour signalé : ses mots ne sont pas montrés ». « Placer dans… » moves one need to another request. When a request has no need (an older analysis), the list says « Aucun besoin lu pour cette demande (analyse antérieure). »
- **« Backlog »**: « Élément du backlog » with the work item when René's check matched the request to an existing item (hover: « Le contrôle du backlog l'a rapprochée de cet élément existant de Plane. »), the created work item with « Créé dans Plane à partir de la story …, après votre validation. » when an approved story created it, or « Pas encore au backlog ».
- **« Stories »**: each story with its state, or « Aucune story pour cette demande. » and the button « Rédiger la story ». The button sends nothing: it writes the command `/story REQ-<n>` in René's composer, without leaving the page (hint: « Prépare la commande dans le chat, sans quitter la page ; la rédaction démarre quand vous l'envoyez. »), and the draft starts when the PO sends it ([Stories](/app/stories/)). While René writes the story, the panel shows his step on this line (« rédige la story », then his critique and estimate steps), with his mark, and the hint under the button is hidden; the same step replaces the story count on the request's row in « Demandes », and the story then appears with no reload. A bug says « Un bug part en triage, pas en user story. »
- **« Historique »**: the changes made to the request, each with « Annuler ».
- **« Preuves »** (evidence), with the hint « Les retours qui justifient cette demande, du plus récent au plus ancien, avec la citation retenue pour chacun. »: every feedback that justifies the request, newest first, each with the quote kept for it, its channel, date and account, and a link that opens it in the side panel. The list shows a page at a time (« 1–20 sur 53 »), with « Précédents » and « Suivants ». A feedback of no known account says « Sans compte identifié »; one written by Cadenza staff for a customer says « relayé par l'équipe »; a flagged feedback shows no quote, « Adressé à l'IA : sa citation n'est pas reprise ici. ». When there is none, the list says « Aucune preuve pour cette demande. »

A request merged into another or set aside by the PO has no page of its own: opening its link says what became of it, with « Annuler » while the change can still be undone. A request that cannot be found at all says « Cette demande est introuvable : elle a peut-être été remplacée lors d'une nouvelle analyse. »

In the demo data, « Mettre en œuvre l'authentification unique via SAML » is requested by 6 accounts in 7 feedback and ranks n° 2 in the plan, with the effort taken from its story.

## Bugs and severity

A bug request carries a severity badge, « Bug · S1 », « Bug · S2 » or « Bug · S3 », with a hover text naming the level. Code computes the severity from the bug's reports, counted in accounts, never in messages:

| Severity | Label | Rule |
|---|---|---|
| S1 | « Bloquant et large » | Blocking and wide |
| S2 | « Bloquant ou large » | One of the two |
| S3 | « Ni bloquant ni large » | Neither |

**Blocking** means at least 2 accounts reported it at urgency 3 (something is broken). **Wide** means at least 5 accounts, or one enterprise account. The age of the reports is shown but does not change the severity. The page states the rule with the numbers in use (« Bloquant : au moins 2 comptes en urgence 3 (quelque chose est cassé). Large : au moins 5 comptes, ou un grand compte. L'ancienneté s'affiche, elle ne change pas la gravité. ») and lists the facts: the accounts blocked (« aucun compte bloqué », « 1 compte bloqué », « 9 comptes bloqués »), the accounts touched with the enterprise ones among them, when the bug was reported (« signalé du … au … »), the reports of the last 14 days, and « Voir les n signalements lus » (see the reports read). A feedback addressed to an AI is set aside and named: « Retour … écarté : il contient des instructions adressées à l'IA. »

In the demo data, 18 bugs are triaged: 11 are S1, one is S2 and 6 are S3. The most severe, « Rétablir la fiabilité des réponses de l'assistant Spart AI », is S1 with 18 accounts. [Bug triage](/method/bug-triage/) explains the rule; the bugs are listed by severity in the « Bugs » block of « Priorisation », under the features ([Prioritization](/app/prioritization/#features-and-bugs)).

### The PO's severity and the bug sheet

The PO can set a severity of their own and a status on a bug (« à trier », « à corriger », « ne sera pas corrigé »). The badge then shows the PO's level with a person mark, and its hover text gives both: « Gravité du code : S2 · La vôtre : S1 ». The calculated severity stays visible and « Celle du calcul (Sx) » removes the PO's. A bug becomes a bug sheet with « Rédiger la fiche »: [Bugs and bug sheets](/app/bugs/) covers the severity and status choices, the sheet and its journey to Plane. In « Priorisation », the bugs are the « Bugs » view of the plan.

## Related

- [Prioritization](/app/prioritization/): where the order of the features is decided.
- [The side panel](/app/side-panel/): the request view opened from a title.
- [Stories](/app/stories/): from a request to a story ready for Plane.
- [Changing the analysis](/app/changing-the-analysis/): rename, merge, move, set aside.
- [Bugs and bug sheets](/app/bugs/): severity, status, the sheet and Plane.
- [René at work](/app/rene-at-work/): the live draft cards.
