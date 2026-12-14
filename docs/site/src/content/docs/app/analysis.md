---
title: "Analysis: themes"
description: "The Analyse screen: themes, rising themes, requests outside any theme, and the theme page."
sidebar:
  order: 70
---

« Analyse » (Analysis) answers one question: what did René understand from the customers' feedback? René reads each feedback, extracts the needs it expresses, turns the needs into requests and gathers the requests into themes. This page is for the PO: it lists what the screen shows, how each figure is computed and where each click leads. The screen is at `/analyse`.

A **feedback** (« retour ») is one message from a customer. A **theme** (« thème ») is a group of related requests. A **request** (« demande ») is a feature or a bug that one or more needs ask for. [René's method](/method/understanding-feedback/) explains how themes are formed; the neighbouring pages cover [Requests](/app/requests/) and [Changing the analysis](/app/changing-the-analysis/).

<img src="/screens/en/light/analysis.png" alt="The Analyse screen: the Themes tab, a grid of theme cards with their trend and requests." class="dark:sl-hidden" loading="lazy" />
<img src="/screens/en/dark/analysis.png" alt="The Analyse screen: the Themes tab, a grid of theme cards with their trend and requests." class="light:sl-hidden" loading="lazy" />

## Themes

Two tabs, grouped under the label « Vue de l'analyse », sit under the page header: « Thèmes » (Themes) and « Hors thème » (Outside the themes). Each shows its count. The tab is kept in the address (`?tab=hors-theme` for the second one), so a link opens the same view. The header reads « Analyse »; its subtitle says that René read every feedback, extracted the needs, turned them into requests matched to the backlog and gathered them by theme.

The « Thèmes » tab starts with a count (« 25 thèmes » in the demo data), then one card per theme, largest first, in a grid. A card shows, from top to bottom:

| Element | What it is | Who writes it |
|---|---|---|
| The theme's name | Opens the theme in the [side panel](/app/side-panel/) | René (violet, with René's mark), or the PO if the theme was renamed or created by them (the PO's colour, with the person mark and the chip « Vous ») |
| The first user problem, then « + n autres problèmes » | The pain the customers describe | René (violet) |
| A provenance chip | The model and the run that named the theme | Shown by the screen |
| A sparkline, captioned « 8 sem. » | Feedback per week over the last 8 weeks, oldest first | Computed by code |
| Badges | « En hausse » (rising), a bug's severity or « Bug : part en triage », the backlog state of its feature request, « Retour signalé » | Computed by code |
| The counts | Feedback, accounts, channels with their icons | Computed by code |
| « Créé à partir de n retours, de n comptes » | Opens the theme's feedback in the side panel | Computed by code |
| « Sa demande » / « Ses demandes » | One chip per request of the theme; a chip opens the request | René (titles) |

A click anywhere on a card opens the theme in the side panel; the buttons inside the card keep their own action. A theme with no request says « Aucune demande liée pour l'instant. ».

The backlog badge of the feature request reads « Déjà au backlog : CAD-<n> » when the request was matched to an existing work item, « Au backlog : CAD-<n> » when a story the PO approved created it, and « Pas encore au backlog » otherwise. The « Retour signalé » badge counts the feedback that contained instructions addressed to an AI. Such a feedback is read once as data, never shown to a model again and never counted in a score; it still counts in the theme's volume. The badge's hover text says so: « Contient des instructions adressées à l'IA. Lu une fois comme donnée à l'extraction, qui l'a signalé ; jamais remontré à un modèle ensuite, jamais compté dans le score. Il reste compté dans le volume du thème. »

Before any analysis ran, the tab says « Aucun thème pour l'instant : les retours n'ont pas encore été analysés. ». At the end of the list, a link such as « 21 demandes hors thème → » opens the second tab; its hover text says « Des demandes nées de retours trop isolés pour former un thème : l'onglet « Hors thème » les liste. »

### New theme

The header of « Analyse » carries « Nouveau thème ». It opens a dialog with « Libellé » (the name), « Ses demandes » (the requests the theme holds, filtered with « Filtrer les demandes »; each request shows the key of its theme, or « hors thème ») and « Résumé, en une phrase (facultatif) ». At least one request is required (« Choisissez au moins une demande. »). « Créer le thème » writes it, and the page shows « C'est fait : … » with « Annuler ». The new theme appears in the list with the PO's colour and mark, and a new analysis keeps it with its requests. [Changing the analysis](/app/changing-the-analysis/) lists the other operations on themes (rename, merge, delete when empty).

## While René works

When an analysis runs, the cards of « Analyse » change live ([René at work](/app/rene-at-work/)): a draft theme card appears while René gathers requests (« regroupe les demandes »), then names it (« nomme le thème »), with the count of requests gathered (« n réunies »); an existing theme that receives requests shows « range n demandes ici »; a theme merged or deleted fades out at its place. René's mark also sits beside « Analyse » in the navigation while a run works on the page (« travaille sur cette page »).

## Rising themes

A theme is **rising** (« En hausse ») when its recent feedback clearly outgrows the previous period. Code computes the rule from the feedback's dates, on the demo clock:

- The **recent window** is the last 14 days; the **previous window** is the 14 days before it.
- A theme is rising when it has at least 8 feedback in the recent window and more than 1.5 times as many as in the previous window (growth above 50 %).

The badge's detail, shown in the side panel and on the theme page, reads for example « 34 retours ces 14 derniers jours, contre 18 les 14 jours d'avant ». In the demo data, « Exportation des vues et tâches » has 34 feedback against 18 and « Notifications et alertes » has 30 against 15: both are rising. « Gestion des tâches et du planning » has 18 against 16, so it is not.

The sparkline tells the same story in bars: the last eight weeks, oldest first, one bar per week. When the theme is rising, the last two bars (the 14 days of the recent window) are amber; otherwise they are neutral. The exact counts are in the hover text, « Retours par semaine sur les 8 dernières semaines, de la plus ancienne à la plus récente : … ». The dashboard's block of rising themes uses the same rule ([Dashboard](/app/dashboard/#the-blocks)).

## Outside the themes

« Hors thème » lists the requests that no theme holds. They come from feedback too isolated to form a theme: a need expressed by few customers, or too different from the others. René still extracted these requests, and they are ranked with the others in « Priorisation ».

The tab opens with a headline (« 21 demandes hors thème », « 1 demande hors thème » or « Demandes hors thème ») and a sentence stating the figures of the whole feedback set: how many feedback out of the total join no theme. In the demo data, 89 feedback out of 557 join no theme. The sentence ends by saying that these feedback stay readable in « Flux ».

Two views show the same requests, chosen with a switch labelled « Affichage »: « Cartes » (Cards, the default) and « Liste » (List, a compact table). The browser remembers the choice. The requests are sorted by reach, the most accounts first. Each carries the tag « signal isolé » (isolated signal); its hover text says that the request comes from no theme and rests on a few feedback, too few or too different to form one. When nothing is outside the themes, the tab says « Aucune demande hors thème. ». The cards and the table are those of [Requests](/app/requests/#cards-and-table).

## The theme page

A theme has a full page, `/analyse/themes/<id>`, reached with the arrow beside its name in the side panel (« Ouvrir la page dans un nouvel onglet »). From top to bottom:

- **The name and the summary**, written by René (violet) with the run that wrote them. A « Renommer » button sets the PO's own label: the generated one stays visible as « libellé généré » and the mark « fixé par la PO » says whose label is shown ([Changing the analysis](/app/changing-the-analysis/)).
- **« Problème utilisateur » / « Problèmes utilisateur »**: the pains the customers describe.
- **« En chiffres »**: the sparkline, the badges and the numbers. The rows are « Retours » (feedback and accounts), « Canaux » (feedback per channel: « E-mail », « Ticket Intake », « Commentaire Plane », « In-app ») and « Ton des retours ». René reads each feedback's tone from -1 (exasperated) to +1 (enthusiastic); the hover text of the row says « René lit le ton de chaque retour, de -1 (exaspéré) à +1 (enthousiaste) : sa température, pas la gravité du sujet. Le code les classe en négatifs, neutres et positifs autour d'une bande neutre fixée dans la stratégie, et les compte. » Code sorts the tones into « négatifs », « neutres », « positifs » or « non analysés » around a neutral band fixed in the strategy, and counts them. The tone is a temperature, not the seriousness of the subject.
- **« Sa demande » / « Ses demandes »**: one request, or two when the theme holds both feature asks and bug reports. Each opens in the side panel and carries the « Modifier » menu of [Changing the analysis](/app/changing-the-analysis/).
- **« Historique »**: the changes made to the theme, each with « Annuler ».
- **« Les plus représentatifs »** (the most representative): the feedback closest to the theme's centre, flagged ones excluded, each with its key sentence; the hint says « Les 3 retours les plus proches du centre du thème, hors retours signalés, chacun avec sa citation clé : ceux qui le résument le mieux. » (with one feedback: « Le retour le plus proche du centre du thème … »). A button « Voir les n retours » (« Voir le retour » for one) opens them in the side panel. A feedback flagged as addressed to an AI is listed apart under « Retours signalés », with « Voir le message »; its words are never quoted on the page.
- **« Tous les retours (n), du plus récent au plus ancien »**: every feedback of the theme. A click opens it in the side panel.

A theme that cannot be found, for example because a re-analysis replaced it, says « Ce thème est introuvable : il a peut-être été remplacé lors d'une nouvelle analyse. »

## Running the analysis

The « Analyse » screen starts no run itself: it follows the analysis that is running when the page opens. A run is started from the developer console ([Analysis in the console](/console/analysis/)) or, in the PO's app, from the dialog « Recevoir un retour client » of « Flux » with « Lancer l'analyse » ([Flux](/app/flux/)); the page finds it again after a reload. While it runs, a panel under the header, titled « Analyse des retours · RUN-<n> », follows five steps, each with a state:

1. « Lecture des retours » (reading the feedback)
2. « Vérification dans la documentation » (checking the needs against the documentation)
3. « Regroupement en thèmes » (grouping into themes)
4. « Rapprochement avec le backlog » (matching with the backlog)
5. « Rédaction des demandes » (writing the requests)

The states are « en attente », « en cours », « terminé », « en échec » and « non exécuté ». The panel also shows the number of model calls (with those that failed) and « Temps écoulé : … »; a failed step shows « Erreur : » with the technical detail. While the run goes on it says « Le modèle lit les nouveaux retours un par un. Vous pouvez quitter la page : l'analyse continue, et la page la retrouve à votre retour. »

When the run ends, the theme cards reload and mark what changed: a new theme carries « Nouveau thème », and an existing theme that received feedback carries « +n au dernier run ». The panel then says one of:

- « Terminé : n retours lus, n nouveaux thèmes. »; a run that adds no theme says that the feedback joined existing themes or waits for enough companions; « Terminé : aucun nouveau retour à analyser. » when nothing was unread;
- « L'analyse a échoué : les thèmes ci-dessous sont ceux d'avant. »;
- « Le modèle ne répond plus : l'analyse s'est arrêtée avant la fin. Ce qui est lu est gardé ; relancez pour finir. »;
- « Le suivi en direct de ce run n'est plus disponible. Rechargez la page dans quelques minutes. ».

To place new feedback one at a time instead of running the whole analysis, use [Guided analysis](/app/guided-analysis/).

## Related

- [René at work](/app/rene-at-work/): what the screens show while a run works.
- [Requests](/app/requests/): the catalogue of every request, features and bugs.
- [Changing the analysis](/app/changing-the-analysis/): rename, merge, move, set aside, undo.
- [The side panel](/app/side-panel/): the theme and request views opened from a card.
- [From feedback to themes](/method/understanding-feedback/): how needs, requests and themes are made.
