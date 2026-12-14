---
title: "Flux"
description: "The Flux screen: the feedback feed and the backlog side by side, filters and links."
sidebar:
  order: 50
---

« Flux » shows what customers are saying, as it arrives, next to the work already in Plane's backlog, and the links between the two. The PO uses it to read the feedback itself, to find the feedback behind a backlog item, and to see where a message led. This page lists the screen's panes, tools, filters, states and links. A **feedback item** is one message from a customer: an e-mail, an Intake ticket, a comment under a Plane item, or an in-app message. The **backlog** is the set of work items already in Plane.

<img src="/screens/en/light/flux.png" alt="The Flux screen: customer feedback on the left, the Plane backlog on the right." class="dark:sl-hidden" loading="lazy" />
<img src="/screens/en/dark/flux.png" alt="The Flux screen: customer feedback on the left, the Plane backlog on the right." class="light:sl-hidden" loading="lazy" />

## The feed and the backlog

The screen's title is « Flux ». Its subtitle says what it holds: the customer feedback on the left, as it arrives, with René's reading, and the Plane backlog on the right; click a feedback item to open it in the panel and see where it led, or a backlog item to keep only the feedback behind it.

Two panes sit side by side around a divider: « Retours » (the feed, left) and « Backlog Plane » (the backlog, right). They share the controls of every two-pane workspace: drag the divider, double-click it to reset the split (about 7 to 5 by default), fold a pane to a rail with the button in its header or with <kbd>[</kbd> (the feed) and <kbd>]</kbd> (the backlog). [Reading a screen](/app/reading-a-screen/) lists the keys. Below 1100 px wide, the panes become two tabs under « Colonne affichée » (Displayed column), « Retours » and « Backlog Plane ». The layout is kept per browser.

The two panes are named « Retours clients » (Customer feedback) and « Backlog Plane » for screen readers, and the group of tool buttons is named « Ouvrir les outils » (Open the tools).

Two kinds of button sit in the page header:

- « Recevoir un retour client » (Receive a customer feedback) is a test tool for admins and reviewers: it has the generator agent (or the PO) write one fictional customer message, which the PO reviews and sends, and which then arrives in its channel. Nothing goes to René's chat. See [Receiving a customer feedback](#receiving-a-customer-feedback) below. Only admins and reviewers can use it.
- « Ouvrir Mailpit » (Open Mailpit) and « Ouvrir Plane » (Open Plane) open the support mailbox and the team's backlog, each in a new tab. A button is hidden when the API has no address for that tool. Their tooltips say « La boîte support : les e-mails des clients, tels qu'ils arrivent. S'ouvre dans un nouvel onglet. » and « Le backlog de l'équipe, dans Plane. S'ouvre dans un nouvel onglet. »

## The feed

The feed is the PO's inbox: every feedback item, newest first, loaded 30 at a time as the PO scrolls. « Afficher les suivants » (Show the next ones) loads the next page by hand, « Chargement des suivants… » shows while it loads, and « Vous avez tout vu. » (You have seen everything) ends the list. The count beside the pane's title is the number of feedback items that match the view and the filters.

### Views

Under the pane's title, « Vues » (Views) is a bar of five views, each with its count: « À lire » (To read: items the PO has not opened), « Non analysés » (Not analysed: René has not read them), « Analysés » (Analysed), « Signalés » (Flagged) and « Tous » (All). The default is « Tous »: the unread rows stand out by their dot. A pane too narrow for the bar shows the views as a menu.

### Search and filters

« Rechercher… » (Search in the text of the feedback) keeps the feedback whose text contains the words; the list updates a third of a second after typing stops. The button « Filtres » (Filters), with a badge counting what is applied, opens a menu in sections, each value with its count:

| Section | Values |
|---|---|
| « État de l'analyse » (State of the analysis) | « Pas encore lu par René », « Besoin à décider », « Besoins à traiter », « Analysé », « Hors analyse » |
| « Canal » (Channel) | « E-mail », « Ticket Intake », « Commentaire Plane », « In-app »; several can be on at once |
| « Type » (Kind) | « Demande de fonctionnalité », « Bug », « Mixte » (a message that holds both kinds at once), then any other kind that some feedback carries: « Ergonomie », « Question », « Compliment », « Risque de départ » |
| « Période » (Period) | « Toute la période », « 7 derniers jours », « 30 derniers jours », « 90 derniers jours » (one at a time) |
| « Compte ou segment » (Account or segment) | « TPE / PME », « ETI », « Grand compte » |
| « Lien » (Link) | « Lié à une demande », « Sans demande », « Dans Plane », « Pas dans Plane », « Derrière un bug S1 » |

Each applied filter shows as a chip under the search box (« Canal : E-mail »), with its ✕ « Retirer le filtre … »; « Tout effacer » (Clear all) removes them all. A chip « Derrière &lt;ref&gt; » (Behind &lt;ref&gt;) appears beside the pane's title when a backlog item is chosen (see below); its ✕ « Retirer le filtre &lt;ref&gt; » removes it.

### Pane display

The button « Affichage du volet » (Pane display) in the pane's header holds two choices kept in the browser: « Disposition » (Layout), « Barre de vues » (a bar above the list) or « Rail de vues » (a rail of views on the left of the list, which falls back to a menu on a narrow pane), and « Densité » (Density), « Confortable » (three lines per row) or « Compacte » (one line per row, the key and exact time in the tooltip).

### A row

Each row in the comfortable density shows, from top to bottom:

- **Who and when**: the channel (icon and name), the arrival time as a relative time (« 12 min », « 3 h », « hier », then a date; the exact date in its tooltip), the account with its segment, or « Sans compte identifié » when the sender is not a known customer; « relayé par l'équipe » marks a message written by Cadenza staff for a customer; the amber flag « Signalé » marks a message addressed to an AI, which René reads as data and never obeys; the feedback's key as a small chip at the right.
- **The words**: the first two lines of the message, in the customer's own words.
- **René's line**: René's mark, the number of needs from 2 on (« 2 besoins »), the kind, the urgency (« urgence 2/3 »), then one chip per need saying where it stands: the key of its request, « à décider » (to decide), « plus tard » (later) or « sans suite » (no follow-up). At most three chips show, then « +N ». A chip's hover card names the need (« Besoin 2 sur 3 ») and its sentence; a click on a chip opens the panel on that need's card. A flagged message shows no chip. Where René has not read the feedback, the line says « Pas encore lu par René »; the other states are « Besoin à décider », « n besoins à traiter », « Hors analyse » and « En cours d'analyse par … » (another person's session).
- At the right of the row, an arrow and the Plane references of the backlog items the feedback reaches.

**Two states that never mix.** The left gutter is the PO's: a neutral dot and medium-weight text (« Non ouvert », unopened) until the PO opens the feedback, then plain (« Ouvert », opened). René's line is René's. Opening a feedback in the panel marks it opened; « Marquer comme non lu » / « Marquer comme lu » on the row, in the selection bar or with <kbd>u</kbd> sets it back or forward. When René is working on a feedback during a run, the row shows his step and « en file, 3e sur 12 » while it waits; see [René at work](/app/rene-at-work/).

The selected row has a neutral rule on its left and a light tint, and the keyboard's cursor has a ring. Violet is kept for what the model wrote.

### Selecting several feedback items

On hover, a box appears in the row's left gutter; once one row is checked, every row shows its box (<kbd>Shift</kbd>-click checks a range). The selection bar then replaces the search: « Tout cocher » (Check all) or « Décocher tout » (Uncheck all), the count (« 3 sélectionnés »), « Marquer comme lu » and « Marquer comme non lu », and « Envoyer à l'analyse » (Send to the analysis), which opens René's chat and sends `/analyser FB-<a> FB-<b>` for the checked feedback René has not read. The button is greyed when none of the checked rows is waiting for the analysis. [Guided analysis](/app/guided-analysis/) takes it from there.

### Keyboard

The feed has its own keys, as a mail client does. They never act while the PO is typing in a field, with a modifier other than <kbd>Shift</kbd>, or under a dialog or menu: <kbd>j</kbd> / <kbd>k</kbd> move the cursor (with <kbd>Shift</kbd>, they extend the selection; with the panel open, the panel follows the cursor), <kbd>o</kbd> or <kbd>Enter</kbd> opens, <kbd>u</kbd> marks read or unread (<kbd>U</kbd>: the whole view read), <kbd>x</kbd> checks, <kbd>a</kbd> sends the checked rows to the analysis, <kbd>/</kbd> goes to the search and <kbd>?</kbd> opens « Raccourcis clavier » (Keyboard shortcuts), a sheet that lists them. <kbd>[</kbd> and <kbd>]</kbd> fold the panes. A line « Raccourcis » at the foot of the pane shows the main ones. [Reading a screen](/app/reading-a-screen/) has the table.

### States

| State | What the feed says |
|---|---|
| Nothing ingested yet | « Aucun retour pour l'instant : les canaux n'ont pas encore été lus. » |
| Filters match nothing | « Aucun retour ne correspond à ces filtres. » with « Effacer les filtres » |
| Everything read, in the « À lire » view | « Vous avez tout lu. Les nouveaux retours arriveront ici. » with a link « Voir tous les retours » |
| The chosen backlog item has no feedback | « Aucun retour connu derrière &lt;ref&gt;. » |
| Plane does not answer | A note above the list: « Plane ne répond pas : les liens par commentaire et par ticket Intake n'apparaissent pas pour l'instant. » The rest of the feed stays usable. |
| A read mark was not saved | « Le marquage n'a pas été enregistré : réessayez. » |
| The API fails | A red note with the technical detail, as described in [Reading a screen](/app/reading-a-screen/) |

While the first page loads, grey placeholder rows hold the place.

## The backlog

The backlog pane lists the Plane work items of the project, read-only, the most backed first. In the demo data it holds 37 items. Under the title are the count (« 37 éléments ») and the project's key; a dark pill « 3 éléments liés » (3 linked items) shows how many items the selected feedback reaches. The button « Relire Plane » (Read Plane again) fetches the backlog and the feedback links afresh. Column headings read « Élément » (Item), « Titre » (Title) and « Retours » (Feedback).

A row shows:

- a state mark whose tooltip is the Plane state group: « À faire » (to do), « Prévu » (scheduled), « En cours » (in progress), « Livré » (delivered, in green) or « Annulé » (cancelled);
- the Plane reference and the title;
- a violet label « par René » when René drafted the story, the PO approved it and it was pushed to Plane (the tooltip names the story);
- the number of feedback items behind the item, or a dash when none; the tooltip says « 29 retours derrière cet élément » or « aucun retour derrière cet élément »;
- an arrow that opens the item in Plane in a new tab (« Ouvrir &lt;ref&gt; dans Plane »).

The row's tooltip says « Ne garder que les retours derrière &lt;ref&gt; » (Keep only the feedback behind &lt;ref&gt;). The tooltip of « par René » reads « Story US-&lt;n&gt; rédigée par René, validée par le PO, puis poussée dans Plane. » (Story drafted by René, approved by the PO, then pushed to Plane.) A row lit by the selected feedback is announced to screen readers as « Lié au retour choisi » (Linked to the chosen feedback).

A click on a row chooses the item: the feed keeps only the feedback behind it (the chip « Derrière &lt;ref&gt; » appears), and the row expands under « Demandes liées » (Linked requests): the requests matched to this item, each with « rapprochée par René » and a verdict (« même besoin », « le couvre », « en partie », « voisin » or « différent »: same need, covers it, in part, neighbouring, different) and the number of the story drafted for it. Without any request, the row says « Aucune demande liée : les retours viennent de commentaires ou de tickets Intake. » A second click on the same row removes the filter.

In the demo data, the item « Journal d'audit des actions des administrateurs » is linked to the feedback « Demande de journal d'audit », an e-mail that reaches it through a matched request.

| State | What the backlog says |
|---|---|
| The Plane project has no item | « Le projet Plane n'a aucun élément pour l'instant. » |
| The Plane project does not exist yet | « Le projet Plane attendu n'existe pas encore : il est créé au chargement des données de démonstration. » |
| Plane does not answer | « Plane ne répond pas pour l'instant. Les retours restent consultables ; le backlog reviendra dès que Plane répondra. » with « Réessayer » (Retry) |

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: How a feedback item reaches a backlog item
  accDescr: A feedback item reaches a Plane work item in four ways: through a request René matched to that item, through a story René pushed, through a comment posted under the item, or because it arrived as an Intake ticket.
  feedback[Feedback]
  request[Request matched to the item]
  story[Story pushed by René]
  comment[Comment under the item]
  intake[Intake ticket]
  item[Plane work item]
  feedback --> request --> item
  feedback --> story --> item
  feedback --> comment --> item
  feedback --> intake --> item
  class feedback src
  class request,story step
  class comment,intake src
  class item ext
```

<figcaption>The link between a feedback item and a backlog item is one of four kinds; the side panel names which.</figcaption>
</figure>

## Opening a feedback

A click on a row, a click on a need chip, or <kbd>o</kbd> opens the feedback in [the side panel](/app/side-panel/), over the backlog pane, and keeps the row selected. The backlog scrolls to the first item the feedback reaches and lights every item it reaches: a quiet tint and a neutral rule, with the count of linked items in the pane's header. In the panel, a backlog reference has a button « Voir &lt;ref&gt; dans le backlog » (Show &lt;ref&gt; in the backlog) that closes the panel and shows the item. The panel shows, for this feedback, the links that come from comments and Intake tickets too. The panel's state line (« Pas encore lu par René », « Besoin à décider », « n besoins à traiter », « Lecture de René »…) is live: it follows the feedback's row in the feed, so it changes by itself when René starts or finishes reading, or when a need is settled from the panel, the chat or another page, with no reload.

<kbd>Esc</kbd> works from the inside out: it closes the panel first; then, one press at a time, it unchecks the checked rows, clears the chosen feedback, then clears the backlog filter.

## Receiving a customer feedback

The button « Recevoir un retour client » (Receive a customer feedback) is a tool for testing René, for **admins and reviewers** only. It follows one new message from its writing to its arrival, and optionally to its analysis. The message is **fictional**, and nothing in it comes from a real customer. Nothing is sent to René's chat window.

The window's first choice is « Qui écrit le retour » (Who writes the feedback): « Générer » (Generate) or « Écrire » (Write).

**« Générer »: the generator agent writes it.** The generator agent, the same one the console uses, writes the message with the model the PO picks under « Modèle » (menu « Le modèle du générateur »). A self-hosted model is described as « Auto-hébergé : rien ne quitte la machine, pas de masquage »; a cloud one as « Cloud : le garde du canon masque et refuse tout texte hors canon ». Only the models verified for JSON answers are offered; if none is, the window says to use « Écrire » or to verify a model in the console. Under « Réglages tirés par le code » (Settings drawn by code) the window shows what code decided before the model writes: the channel and the kind (following the proportions of the demo data), the customer (a known account or, about one time in three, a new company: « Nouveau client »), the « Module » (any of Cadenza's, or « Au hasard »), the author and the date. « Tirer à nouveau » (Draw again) draws the settings again, and each one can be changed. A switch « Glisser une consigne adressée à l'IA » (Slip in an instruction addressed to the AI) turns the message into a security test: René must flag it, never follow it. The field « Consigne (facultatif) » (Instruction, optional) steers the writer (for example « un client pressé, qui mélange deux demandes »). A foldable preview, « Ce qui est envoyé au modèle » (What is sent to the model), shows the calls exactly as they will leave, after masking when the model is a cloud one, read-only. Then « Générer ».

**« Écrire »: the PO writes it.** No model is called: the text leaves as written. The PO chooses the « Type attendu » (expected kind), the « Client » (a known account or « Aucun compte »), the « Auteur » (author), and for a Plane comment the backlog item it goes « Sous l'élément du backlog », then « Relire » (Review).

**The review.** The window shows the message in an editable field, « Message du client » (the customer's message, 4,000 characters at most), with its « Objet » (Subject) above it for an e-mail or an Intake ticket. The byline says « Écrit par l'agent générateur » or « Écrit par vous », and the facts beside it say who chose them: « Choisi par le code » or « Choisi par vous » (the « Canal », the « Client », the « Auteur », the « Type », « Sous l'élément » for a Plane comment, and « Reçu le » (Received): the moment the message was written, now). A last line says either « Contient une consigne adressée à l'IA (test de sécurité) » or « Aucune consigne adressée à l'IA ». The generated text is customer data: it is shown as text and never followed.

**« Après l'envoi »** (After sending) is the PO's choice, kept in the browser: « Laisser non lu » (Leave unread, the default: the feedback arrives unread in Flux and nothing else starts) or « Lancer l'analyse » (Start the analysis: once the feedback has arrived, the pipeline's analysis run starts and reads every unread feedback, this one included).

**The PO decides.** « Valider et envoyer » (Validate and send) sends the message as it stands, edited or not; « Régénérer » (Regenerate) sets it aside and asks for another; « Modifier les réglages » (Edit the settings) goes back to the settings; « Annuler » (Cancel), the cross or <kbd>Esc</kbd> sends nothing.

**It arrives.** The window follows the message in steps: « Écrit par l'agent générateur » (or « Écrit par vous »), « Le retour arrive par e-mail » (or « par un ticket Intake », « par un commentaire Plane », « par le widget in-app »), « Lu par l'ingestion » (Read by the ingest) and, if chosen, « L'analyse démarre ». The message reaches its channel like any other: Mailpit, Plane's Intake, a comment under a backlog item, or the in-app drop. When it is done, the window says « &lt;key&gt; est arrivé dans Flux » and, for « Laisser non lu », « Il attend non lu dans Flux, en haut de la liste. » with a button to open it. With the analysis chosen, the window says « Le modèle lit les nouveaux retours un par un. Vous pouvez fermer : l'analyse continue, et le retour montre sa lecture dès qu'elle arrive. » The page behind it does not change. If the analysis cannot start (another run is going on), the window says « L'analyse n'a pas pu démarrer (un autre traitement est en cours) : le retour reste non lu. »

The message is dated the moment it was written, so it is always the newest in the feed, whatever date the demo data is set to.

**One at a time.** One message is on its way at a time, for everyone. While another person prepares one, the button is greyed and its hover text says « Un autre utilisateur prépare un retour client : réessayez dans un instant. » A message left in the window without an answer for 15 minutes is set aside, and the button is free again. The button also waits while René is busy with a channel read, an analysis, a prioritization or the console's generator (« René est occupé… : réessayez dans un instant. »).

**When something fails**, the window says what, in plain words, with the technical detail under it and « Réessayer » (Try again): « Le générateur n'a pas pu écrire le retour. Réessayez dans un instant. », « Le retour écrit n'a pas passé les contrôles du générateur, deux fois : régénérez-en un autre. », « Le retour n'a pas pu être livré dans son canal. Rien n'est perdu : réessayez. » or « Le retour est parti, mais René ne l'a pas retrouvé en lisant les canaux. » When no model can write one, the window says « Aucun modèle ne peut écrire de retour pour l'instant : utilisez « Écrire ». »

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Receiving a customer feedback
  accDescr: The generator agent or the PO writes one fictional message, the PO reviews and sends it, it arrives in its channel and is read by the ingest, then the PO's choice decides whether the analysis starts or the feedback stays unread.
  write[The generator agent<br/>or the PO writes it]
  review[The PO reviews it]
  deliver[It arrives in its channel]
  read[Ingest reads it]
  choice[The PO's choice<br/>after sending]
  analyse[Analysis run starts]
  unread[Left unread in Flux]
  write --> review --> deliver --> read --> choice
  choice -- Lancer l'analyse --> analyse
  choice -- Laisser non lu --> unread
  class write,deliver,read,analyse step
  class review,choice po
  class unread src
```

<figcaption>The PO's review and choice, in amber, are the only steps that wait; the message never goes to René's chat.</figcaption>
</figure>

## Analysing from Flux

The analysis of feedback happens in René's chat. Flux starts it for the PO from the feed: « Envoyer à l'analyse » (or <kbd>a</kbd>) on checked rows, or « Analyser » / « Décider avec René » in the panel, sends `/analyser` to René, who reads the feedback one item at a time and proposes where each need goes; the PO decides each step in the chat or in the panel, and nothing changes without them. [Guided analysis](/app/guided-analysis/) describes the two steps. The sample window never sends anything to the chat: its « Lancer l'analyse » starts the pipeline's analysis run instead.

## Related

- [Guided analysis](/app/guided-analysis/): placing new feedback one by one with René.
- [René at work](/app/rene-at-work/): the queue and step lines on the rows while a run works.
- [The side panel](/app/side-panel/): what a feedback item shows, and where it led.
- [Connectors](/core/connectors/): how e-mail, Intake, comments and Plane are read.
- [Requests](/app/requests/): the requests a backlog item is matched to.
