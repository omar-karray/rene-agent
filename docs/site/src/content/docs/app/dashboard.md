---
title: "Dashboard"
description: "The dashboard (Accueil): what happened since your last visit, block by block."
sidebar:
  order: 40
---

The dashboard, « Tableau de bord » in the menu and at the root address of the app, answers one question: what changed since my last visit, and what needs me? It is the first screen of the PO's week. Every number on it is counted by code from René's analysis; no model is called to draw the page. This page lists each block, what it counts, how its lines are chosen and ordered, and what a click opens.

<img src="/screens/en/light/dashboard.png" alt="The dashboard: the four counts, the bugs to handle, the rising themes and the stories to review." class="dark:sl-hidden" loading="lazy" />
<img src="/screens/en/dark/dashboard.png" alt="The dashboard: the four counts, the bugs to handle, the rising themes and the stories to review." class="light:sl-hidden" loading="lazy" />

## What the dashboard shows

The page opens with the product's line, « René, le copilote des Product Owners de Cadenza », then the title « Tableau de bord » and its subtitle: what changed since your last visit and what waits for your decision. Under it, the window is stated: « Depuis votre dernière visite · du 27 nov. 2026 au 4 déc. 2026 » (Since your last visit, from 27 November to 4 December 2026 in the demo).

The window is the period since the PO's last visit. In the demo, the last visit is fixed at 7 days before the demo clock's date, so the window is the same on every run; the tooltip says « Votre dernière visite est fixée à 7 jours avant la date du jour de la démo. » In the demo data, 123 new feedback items arrived in the window, from 52 accounts.

Below the window come four figures in one strip, then the blocks: « Bugs à traiter » on the left, « Thèmes en hausse » and « Stories à relire » on the right, and « Qui parle » across the bottom. A number shown in a block is not repeated in the figures. If the figures cannot load, one red note replaces the page's content.

## The blocks

Each block names one kind of object, says how many there are and how they are ordered, and has a link « Voir tout » (See all) to the screen that holds them all. Code picks and orders the lines; René wrote the titles, which are violet. Each line opens its object in [the side panel](/app/side-panel/).

A title the PO wrote or renamed carries the PO's mark and the chip « Vous » instead of René's violet ([Your edits and René's](/app/your-edits/)). A title René is rewriting plays live as he writes it ([René at work](/app/rene-at-work/)).

### Figures

« En chiffres » (In figures) is a strip of four tiles. Each tile is a link to its screen.

| Tile | Counts | Beside the figure | Opens |
|---|---|---|---|
| « Nouveaux retours » (New feedback) | Feedback received in the window | « de 52 comptes » (from 52 accounts) | « Flux » |
| « Thèmes » (Themes) | All themes | « aucun nouveau » or « 2 nouveaux » (themes born in the window) | « Analyse » |
| « Demandes » (Requests) | All requests | « aucune classée » or « 55 classées » (requests ranked by the last prioritization) | « Demandes » |
| « Stories » | All stories | « aucune dans Plane » or « 2 dans Plane » (stories pushed to Plane) | « Stories » |

In the demo data, there are 25 themes and 55 requests ranked, and 12 stories of which 2 are in Plane. Bugs have no tile: their block says it.

### Bugs

« Bugs à traiter » (Bugs to handle) lists the bugs of severity S1 and S2, which are the ones that block customers; S3 bugs do not appear here. The hint under the title gives the split, for example « 11 en S1, 1 en S2. À gravité égale, le plus de comptes touchés en tête. » (11 in S1, 1 in S2. At equal severity, the most accounts first.) The count beside the title is S1 plus S2.

S1 bugs come first, then S2; inside a severity, the bug reported by the most accounts comes first. Code decides the severity from how many accounts are blocked and how many accounts, or whether a large account, report the bug ([Bug triage](/method/bug-triage/) states the rule). A line shows:

- the severity badge, « S1 » or « S2 », whose tooltip gives the level (« Bloquant et large », « Bloquant ou large »);
- René's title for the bug request, with its key under it (`REQ-<n>`);
- « Nouveau » (New), with the tooltip « Premier signalement depuis votre dernière visite », on a bug first reported since the last visit;
- « +6 signalements depuis votre visite » (+6 reports since your visit), when reports arrived in the window;
- the number of accounts that reported it, with the tooltip « Comptes qui ont signalé ce bug ».

At most 12 lines show; the rest is one click away: « 3 autres bugs dans la priorisation ». « Voir tout » opens the bugs of « Priorisation ». In the demo data, the S1 bugs include « Rétablir les notifications push sur Android et iOS », reported by 11 accounts.

### Rising themes

« Thèmes en hausse » (Rising themes) lists the themes whose feedback is rising: the feedback of the last 14 days against the 14 days before. The hint says so: « Retours des 14 derniers jours contre les 14 d'avant, la plus forte hausse en tête. » Code flags a theme as rising (« En hausse ») when its recent volume jumps ([From feedback to themes](/method/understanding-feedback/) gives the rule); the block shows those themes, the largest rise first, then the most recent feedback, so that the order never moves between two loads.

A line shows René's name for the theme, a small bar chart of its last eight weeks, and the rise as « 34 contre 18 » (34 against 18; tooltip « Retours des 14 derniers jours, contre les 14 jours d'avant »). In the demo data, six themes are rising, led by « Exportation des vues et tâches » (34 against 18) and « Notifications et alertes » (30 against 15). Up to 6 lines show; « 2 autres thèmes en hausse dans l'analyse » opens the rest. « Voir tout » opens « Analyse ».

### Stories

« Stories à relire » (Stories to review) lists the stories René drafted that wait for the PO's approval before they can go to Plane: « Rédigées par René, elles attendent votre validation avant d'aller dans Plane. » They appear in the API's order, up to 6, and the rest is one click away: « 4 autres stories à relire ». A line shows René's title, the story's key, the INVEST verdict (« INVEST validée » (passed) in neutral ink, « INVEST à revoir » (to review) in amber, nothing when there is no verdict) and its estimate in points. In the demo data, 10 stories wait for review. « Voir tout » opens « Stories ».

### Who speaks

« Qui parle » (Who is speaking) shows who wrote the new feedback: « Les nouveaux retours par canal et les comptes les plus actifs, depuis votre dernière visite. »

- « Par canal » (By channel): one stacked bar and a list with the count of each channel, « E-mail », « Ticket Intake », « Commentaire Plane » and « In-app ». In the demo data: 47, 38, 17 and 21.
- « Les plus actifs » (The most active): the accounts that wrote the most, with their segment (« TPE / PME », « ETI », « Grand compte »).
- Below, « n sans compte identifié » (without an identified account) and, in amber, « 4 retours signalés : instructions adressées à l'IA » (feedback flagged as instructions addressed to the AI).
- A button « Voir les 50 plus récents » (when more than 50 feedback items arrived) or « Voir les n retours » opens the newest of them in the side panel (« Voir le retour » when there is only one), under the title « Nouveaux retours depuis votre dernière visite ». « Voir tout » opens « Flux ».

## Empty and quiet days

Each block says something calm when it has nothing to show.

| Block | When empty |
|---|---|
| « Bugs à traiter » | « Aucun bug S1 ou S2 : rien ne bloque vos clients aujourd'hui. » |
| « Thèmes en hausse » | « Aucun thème en hausse sur les 14 derniers jours. » |
| « Stories à relire » | « Aucune story n'attend votre relecture. » |
| « En chiffres » | The tiles read « aucun nouveau », « aucune classée » and « aucune dans Plane ». |

While a block loads, grey placeholders hold its place. When the rising themes or the stories cannot load, that block shows its error note and the others stay.

## Related

- [Analysis: themes](/app/analysis/): the screen « Thèmes en hausse » and the figures lead to.
- [Bug triage](/method/bug-triage/): how a bug becomes S1 or S2.
- [From feedback to themes](/method/understanding-feedback/): how a trend is computed and what a flag is.
- [Flux](/app/flux/): the feedback behind « Qui parle ».
