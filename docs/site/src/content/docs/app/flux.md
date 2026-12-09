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

Two buttons sit in the page header:

- « Recevoir un retour client » (Receive a customer feedback) has the generator agent write one fictional customer message, which the PO reviews, sends and then analyses with René in the chat. See [Receiving a customer feedback](#receiving-a-customer-feedback) below. While a guided-analysis session waits for the PO, the button reads « Reprendre l'analyse » (Resume the analysis) and opens René's chat with `/analyser`.
- « Ouvrir Mailpit » (Open Mailpit) and « Ouvrir Plane » (Open Plane) open the support mailbox and the team's backlog, each in a new tab. A button is hidden when the API has no address for that tool. Their tooltips say « La boîte support : les e-mails des clients, tels qu'ils arrivent. S'ouvre dans un nouvel onglet. » and « Le backlog de l'équipe, dans Plane. S'ouvre dans un nouvel onglet. »

## The feed

The feed lists every feedback item, newest first. In the demo data it holds 557 items. It loads 30 at a time as you scroll: « Afficher les suivants » (Show the next ones) loads the next page by hand, « Chargement des suivants… » shows while it loads, and « Vous avez tout vu. » (You have seen everything.) ends the list. The count beside the pane's title is the total that matches the filters.

### Filters

The toolbar under the pane's title narrows the feed:

| Control | What it does |
|---|---|
| Search box « Rechercher… » (« Rechercher dans le texte des retours ») | Keeps the feedback whose text contains the words; the list updates a third of a second after you stop typing |
| « Période » (Period) | « Toute la période » (the whole period), « 7 derniers jours », « 30 derniers jours » or « 90 derniers jours » |
| « Type » | « Tous les types », or one kind: « Bug », « Demande de fonctionnalité », « Ergonomie », « Question », « Compliment », « Risque de départ » |
| « Canaux » (Channels) | Four toggle buttons: « E-mail », « Ticket Intake », « Commentaire Plane » and « In-app »; several can be on at once |

A chip « Derrière &lt;ref&gt; » (Behind &lt;ref&gt;) appears beside the pane's title when you have chosen a backlog item (see below); its ✕ « Retirer le filtre &lt;ref&gt; » removes it. « Effacer les filtres » (Clear the filters) resets everything.

### A row

Each row shows, from left to right and top to bottom:

- the channel (icon and name), the date and time of arrival, and the account with its segment (« TPE / PME », « ETI », « Grand compte »), or « Sans compte identifié » (No identified account) when the sender is not a known customer; « relayé par l'équipe » (relayed by the team) marks a message written by Cadenza staff for a customer; the amber flag « Signalé » (Flagged) marks a message addressed to an AI, which René reads as data and never obeys;
- the feedback's key (`FB-<n>`), a small chip, at the right;
- the first two lines of the message, in the customer's own words;
- René's reading on one violet line: the kind, « urgence 2/3 » and the themes the feedback belongs to; a message René has not read yet is marked like an unread e-mail: a blue dot in the margin, its text in medium weight, and « Pas encore lu par René » (Not yet read by René) in blue on this line;
- at the right, an arrow and the Plane references of the backlog items it reaches.

The selected row has a neutral rule on its left and a light tint. Violet is kept for what the model wrote.

### States

| State | What the feed says |
|---|---|
| Nothing ingested yet | « Aucun retour pour l'instant : les canaux n'ont pas encore été lus. » |
| Filters match nothing | « Aucun retour ne correspond à ces filtres. » with « Effacer les filtres » |
| The chosen backlog item has no feedback | « Aucun retour connu derrière &lt;ref&gt;. » |
| Plane does not answer | A note above the list: « Plane ne répond pas : les liens par commentaire et par ticket Intake n'apparaissent pas pour l'instant. » The rest of the feed stays usable. |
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

A click on a row opens the feedback in [the side panel](/app/side-panel/), over the backlog pane, and keeps the row selected. The backlog scrolls to the first item the feedback reaches and lights every item it reaches: a quiet tint and a neutral rule, with the count of linked items in the pane's header. In the panel, a backlog reference has a button « Voir &lt;ref&gt; dans le backlog » (Show &lt;ref&gt; in the backlog) that closes the panel and shows the item. The panel shows, for this feedback, the links that come from comments and Intake tickets too.

<kbd>Esc</kbd> clears the selection; pressed again, it clears the backlog filter.

## Receiving a customer feedback

The button « Recevoir un retour client » (Receive a customer feedback) follows one new message from its arrival to its analysis. The message is **fictional**: the generator agent, the same one the console uses, writes it, not René, and nothing in it comes from a real customer. Anyone signed in can use it, reviewers included.

1. **The generator agent writes it.** A window opens, titled « Un retour client arrive » (A customer feedback arrives), and says « L'agent générateur écrit un retour client… » (The generator agent is writing a customer feedback) while the generator writes one message. Code draws everything but the words: the channel and the kind follow the proportions of the demo data, the customer is a known account or, about one time in three, a new company, and the module is any of Cadenza's. About **one time in five**, the message carries an instruction addressed to an AI: a security test of the « Signalé » (Flagged) path.
2. **The PO reviews it.** The window carries the generators' amber mark, the line « Écrit par l'agent générateur » (Written by the generator agent) and an amber chip with the model that wrote the message (for example « mistral · mistral-medium »). Its description says « Un retour fictif, écrit par l'agent générateur, pas par René. Relisez-le, modifiez-le si vous le souhaitez, puis envoyez-le : il arrivera dans son canal comme un vrai retour, et René l'analysera avec vous dans le chat. » (A fictional feedback, written by the generator agent, not by René. Review it, edit it if you wish, then send it: it will arrive in its channel like a real feedback, and René will analyse it with you in the chat.) The window shows the message in an editable field, « Message du client » (The customer's message, 4,000 characters at most), with its « Objet » (Subject) above it for an e-mail or an Intake ticket. Beside it, under « Choisi par le code » (Chosen by code), it shows the « Canal » (Channel), the « Client » (Customer, marked « nouveau client » when new), the « Auteur » (Author) and their role, the « Type » (Kind), « Sous l'élément » (Under the item) for a Plane comment, and « Reçu le » (Received): the moment the message was written, now. A last line says either « Contient une consigne adressée à l'IA (test de sécurité) » (Contains an instruction addressed to the AI, a security test) or « Aucune consigne adressée à l'IA ».
3. **The PO decides.** « Valider et envoyer » (Validate and send) sends the message as it stands, edited or not; « Régénérer » (Regenerate) sets it aside and asks for another one; « Annuler » (Cancel), the cross or <kbd>Esc</kbd> sends nothing.
4. **It arrives.** The window closes and the right-hand pane, titled « Retour client » (Customer feedback), follows the message: « René prépare un retour client », « Le retour arrive par e-mail » (or « par un ticket Intake », « par un commentaire Plane », « par le widget in-app »), then « René le lit » while the channels are read. The message reaches its channel like any other: Mailpit, Plane's Intake, a comment under a backlog item, or the in-app drop.
5. **René analyses it with you.** Once it is read, the backlog comes back, the new row is at the top of the feed with its blue unread dot, and René's chat window opens and sends `/analyser FB-<n>` by itself (`n` is the new feedback's key). The guided session starts in the chat on that feedback first, then goes on with the other unread feedback, oldest first. If an answer is still streaming in the chat at that moment, the command is put in the composer for the PO to send. See [Guided analysis](/app/guided-analysis/).

The message is dated the moment it was written, so it is always the newest in the feed, whatever date the demo data is set to.

**One at a time.** One message is on its way at a time, for everyone. While another person prepares one, the button is greyed and its hover text says « Un autre utilisateur prépare un retour client : réessayez dans un instant. » A message left in the window without an answer for 15 minutes is set aside, and the button is free again. The button also waits while René is busy with a channel read, an analysis, a prioritization or the console's generator (« René est occupé… : réessayez dans un instant. »).

**When a guided analysis waits.** While a guided-analysis session waits for the PO (a proposal on screen, or paused), the button reads « Reprendre l'analyse » (Resume the analysis), opens René's chat and sends `/analyser`: the session is taken up in the chat. Its hover text says « Une analyse guidée attend votre décision : reprenez-la avec René dans le chat (ou passez ses retours) avant d'en recevoir un nouveau. » Once the session is done, the button reads « Recevoir un retour client » again.

**When something fails**, the window or the pane says what, in plain words, with the technical detail under it and « Réessayer » (Try again): « Le générateur n'a pas pu écrire le retour. », « Le retour écrit n'a pas passé les contrôles du générateur, deux fois : régénérez-en un autre. », « Le retour n'a pas pu être livré dans son canal. Rien n'est perdu : réessayez. » or « Le retour est parti, mais René ne l'a pas retrouvé en lisant les canaux. » Without the cloud model, the window says « Le modèle cloud n'est pas configuré : René ne peut pas écrire de retour client. »

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Receiving a customer feedback
  accDescr: The generator agent writes one fictional message, the PO reviews and sends it, it arrives in its channel and is read, then the guided analysis starts on it in René's chat.
  prepare[The generator agent writes the message]
  review[The PO reviews it]
  deliver[It arrives in its channel]
  read[René reads the channels]
  guided[Guided analysis on it in the chat]
  prepare --> review --> deliver --> read --> guided
  class prepare,deliver,read,guided step
  class review po
```

<figcaption>The PO's review, in amber, is the only step that waits; the rest runs by itself.</figcaption>
</figure>

## Guided analysis from Flux

Flux no longer holds a panel for the guided analysis: the analysis happens in René's chat. Flux starts it for the PO with « Recevoir un retour client » (on the new feedback) and « Reprendre l'analyse » (on the session that waits). René reads the unread feedback one item at a time and proposes where each need goes; the PO decides each proposal in the chat, and nothing changes without her. See [Guided analysis](/app/guided-analysis/) and [/analyser: analyse new feedback](/assistant/skill-analyser/).

## Related

- [Guided analysis](/app/guided-analysis/): placing new feedback one by one with René.
- [The side panel](/app/side-panel/): what a feedback item shows, and where it led.
- [Connectors](/core/connectors/): how e-mail, Intake, comments and Plane are read.
- [Requests](/app/requests/): the requests a backlog item is matched to.
