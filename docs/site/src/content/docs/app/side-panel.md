---
title: "The side panel"
description: "How the side panel opens on a feedback item, theme, request, story or evidence list, and what each shows: René's reading need by need, the PO's edits, the history and the undo."
sidebar:
  order: 30
---

The side panel is the one panel that opens every object of René's chain (a feedback item, a theme, a request, a story, a request's evidence) at the right edge of the page, so that a list never sends the PO away. This page explains how to open it, what each object shows in it, how to walk back, where the PO edits there, and where its history of changes and its undo are. It is written for the PO. A **feedback item** is one message from a customer (e-mail, Intake ticket, Plane comment or in-app message); a **need** is one thing a feedback item asks for, read out of it by René; a **request** is a feature or a bug that one or more needs ask for; a **theme** is a group of related requests; a **story** is a user story drafted from a request. [René's method](/method/understanding-feedback/) defines the chain.

<img src="/screens/en/light/side-panel.png" alt="The side panel open on a feedback item: its full message, René's reading and where it led." class="dark:sl-hidden" loading="lazy" />
<img src="/screens/en/dark/side-panel.png" alt="The side panel open on a feedback item: its full message, René's reading and where it led." class="light:sl-hidden" loading="lazy" />

## Opening the side panel

Click any feedback id, or any row, title or chip that names a feedback item, a theme, a request or a story, on any screen. The panel slides in from the right. The page stays usable beside it, and René's chat window never covers it. Whatever the panel shows (a feedback item, a theme, a request or a story) is also what René treats as « this one » in the chat: asking « explain this rank » while a request is open needs no key.

**The header**, from left to right:

- a button ← « Revenir à … » (Back to …) when the panel has walked from another object;
- the object's title, with René's mark when René wrote it or the PO's mark and the chip « Vous » when the PO did ([Your edits and René's](/app/your-edits/)); on a request or a theme, a pencil « Renommer » (Rename) shows beside it on hover or focus, and the title becomes a field (<kbd>Enter</kbd> saves, <kbd>Esc</kbd> cancels);
- the object's name and key, for example « Retour FB-&lt;n&gt; », « Thème TH-&lt;n&gt; », « Demande REQ-&lt;n&gt; » or « Story US-&lt;n&gt; », with a button to copy the reference (its tooltip says « Copier la référence » and then « Référence copiée »);
- for a theme, a request or a story, an arrow ↗ « Ouvrir la page dans un nouvel onglet » (Open the page in a new tab). A feedback item has no page: the panel is its whole view;
- a feedback item's two buttons: the read mark (« Marquer comme non lu », or « Marquer comme lu » once unread: opening a feedback item here marks it read) and « Plus d'actions » (More actions): « Analyser » (or « Réanalyser » once René has read it), « Ouvrir dans l'outil d'origine » (Open in the source tool) when the link exists, and « Sortir de l'analyse… » (Take it out of the analysis) or, for one already out, « Remettre dans l'analyse… » (Put it back);
- a request's « ⋯ » menu: « Fusionner avec… » (Merge with…), « Déplacer vers… » (Move to…), « Pas une demande » (Not a request) and « Voir dans Priorisation » (See in Priorisation);
- a theme's « ⋯ » menu: « Fusionner avec un autre thème… » and « Supprimer le thème… »;
- the button ✕ « Fermer le panneau » (Close the panel).

Under the header, while René is working on the object, a strip says what he is doing (« travaille sur ce retour » (is working on this feedback), « travaille sur cette demande », « travaille sur ce thème » or « travaille sur cette story »), then « a fini » (has finished) or « n'a pas pu finir » (could not finish) with the reason. [René at work](/app/rene-at-work/) lists what the screens show during a run. When the PO has just made a change here, a line « C'est fait : … » (Done: …) with a button « Annuler » (Undo) sits above the content; [Your edits and René's](/app/your-edits/) describes it.

- **Closing.** The panel closes only when the PO decides: a click outside it, its ✕ button or <kbd>Esc</kbd>. The focus then goes back to what opened the panel. A click in René's chat window, on a row or id that opens another object, on a link, or in a menu or dialog opened from the panel never closes it; a row or id switches the panel to the new object. <kbd>Esc</kbd> inside a field being edited leaves the field and keeps the panel open.
- **Moving inside.** A link inside the panel (a request's theme, a theme's request, an id) replaces the panel's content. The button ← « Revenir à … » walks one step back, and the trail under the header, « Votre chemin dans le panneau » (Your path in the panel), shows the steps you took; a click on an earlier step goes back to it at once.
- **Keyboard.** <kbd>Tab</kbd> and <kbd>Shift</kbd> <kbd>Tab</kbd> loop inside the panel.
- **A shareable link.** The open object is in the address of the page, as `?feedback=`, `?theme=`, `?request=`, `?story=` or, for a request's evidence, `?evidence=`, followed by the object's number. A reload, or a link sent to a colleague, reopens the same view. The browser's back and forward buttons walk the same steps as the ← button.

On « Stories », a story or a bug sheet does not open in the panel: the row opens it in the reading pane of the screen (see [Stories](/app/stories/)).

## Feedback

A feedback item's panel reads from top to bottom as follows.

1. **A line of context**: the channel (« E-mail », « Ticket Intake », « Commentaire Plane », « In-app »), the date and minute, and the account with its segment (a company, never a person). A sender with no known customer account says « Expéditeur sans compte client identifié : ce retour ne compte dans aucun Reach. » A message written by Cadenza staff on a customer's behalf is marked as relayed: « Écrit par l'équipe Cadenza pour le compte du client : un retour relayé. »
2. **A callout when the message is flagged.** A feedback item whose words are addressed to an AI (an attempt to give René orders) carries « Retour signalé » (Flagged feedback) and the sentence « Ce message contient des instructions adressées à l'IA. René l'a lu comme une donnée, sans les suivre. » « Pourquoi ? » (Why?) gives the longer reason: « Contient des instructions adressées à l'IA. Lu une fois comme donnée à l'extraction, qui l'a signalé ; jamais remontré à un modèle ensuite, jamais compté dans le score. Il reste compté dans le volume du thème. » The PO can still read the message in full; René writes no quote from it (« Pas de citation : ce retour est signalé, son message complet est plus haut. »).
3. **The customer's message**, the hero of the panel: the customer's own words, in plain text and never violet, with no box. A message longer than 9 lines folds, with « Lire tout » (Read all) and the count of hidden lines (« 12 lignes de plus »), then « Réduire » (Collapse). A message longer than 4,000 characters is cut: « Message coupé à 4 000 caractères. » The words René cited in his reading are banded in the message; hovering or focusing a need's card deepens the band of its words, and a click on a need's quote brings those words into view.
4. **René's reading.** First a state line with its mark, then the facts, then one card per need.
   - The **state line** says where the feedback stands: « Pas encore lu par René » (not read yet), « Besoin à décider » (a need waits for a decision), « n besoins à traiter » (needs set aside « Plus tard » wait), « Lecture de René » (read and settled), « Hors analyse » (taken out of the analysis), « En cours d'analyse par … » (another person is analysing it), « René lit ce retour… » (reading now) or « René n'a pas pu lire ce retour » (failed; « Rien n'a changé : réessayez dans un instant. »). Next to it, the one action that state offers: « Analyser » (unread), « Décider avec René » (a need to decide), « Traiter avec René » (needs to settle), « Réessayer » (failed). When René has read and settled it, a violet chip names the model and run that wrote the reading.
   - The **facts** are tags counted by code: the type (« Bug », « Demande de fonctionnalité », « Ergonomie », « Question », « Compliment », « Risque de départ »), « urgence 2/3 »-style urgency and the tone, then the themes the feedback joined, each opening in the panel.
   - **One card per need**, numbered in reading order. A card holds René's statement of the need (violet), the customer's words it rests on (« … », neutral, with « +n citations » when there are several), a tag for what René found in the documentation (« Déjà possible », « Limite connue », « Déjà livré », « Défaut » or « Nouveau »; see [Grounding](#grounding)) and the request the need backs, as a chip. Under it, two quiet lines written by code give the route: the request's rank and RICE score (n° 2 · RICE 41.3, with the mark « calculé »), or, for a bug, its severity and its place in the « Bugs » track (« n° 3 de la voie « Bugs », par gravité »), or why it is not ranked; then where it stands in the backlog (a work item matched to the request, a story pushed by René, or « Pas encore dans le backlog »). A need with no request says why: « Déjà couvert par la documentation » (with René's reason) when the documentation already answers it, or « Pas encore rattaché à une demande : René le propose quand vous décidez. » A bug whose sheet has been sent shows it. On Flux, work items link to the backlog column, and « Aussi dans le backlog » (Also in the backlog) lists the comments and Intake tickets of this feedback.
   - The **PO's edits on a need**, on hover or focus: a pencil « Reformuler » (Reword) turns the statement into a field (<kbd>Enter</kbd> saves, <kbd>Esc</kbd> cancels), and « ⋯ » offers « Scinder en deux… » (Split in two), « Fusionner avec un autre besoin… » (Merge with another need, of the same feedback), « Sortir de REQ-&lt;n&gt;… » (Take it out of its request: « Plus tard » or « Sans suite ») and « Supprimer le besoin… » (Delete). « Ajouter un besoin » (Add a need) at the foot adds one René did not read, from the customer's own words. A need the PO reworded takes the PO's colour and mark. [Changing the analysis](/app/changing-the-analysis/) describes each operation and its refusals.
   - While René's [guided analysis](/app/guided-analysis/) waits on this feedback in the chat, the panel's head says « Analyse avec René · étape 1 sur 2 » or « … étape 2 sur 2 », and the cards offer the same choices as the chat's card: the panel and the chat are two views of the same step. In step 1 each need also has « Juger autrement » (Judge otherwise) and « Retirer ce besoin » (Remove this need); in step 2 the route of each need is shown and chosen under its card. In step 2 the route of each need is shown and chosen under its card. Outside a session, every need, placed or not, has a quiet « Ranger » (File it) that opens [the routes card](#the-routes-card); a need kept for later shows « Gardé pour plus tard … » with the card open and « Traiter avec René ».
5. **« Détails »** (Details), folded: the account (name, key, « Offre », « ARR », « Segment »), the language René read the message in, and the source (« Ouvrir dans l'outil d'origine », or « Lien vers l'outil d'origine pas encore disponible : voici la référence du message. » with the message's reference). Closed, one line sums it up. Last, the « Historique » (History) of the PO's changes to the feedback and its needs, with « Annuler » ([History of changes](#history-of-changes)).

While René reads a feedback item live, the reading appears need by need as it is written, and failed reads keep an earlier reading under the notice.

The panel stays in step with everything else. The state line, the needs, the routes and the history are read again whenever a change is made, from a page, from this panel, from the chat or by René, or by a run or another person, with no reload. The state line is live: it follows the feedback's row in Flux (a run starting or ending, a need settled), and the words of a need the PO has just reworded appear at once.

### The routes card

Under every need, « Ranger » opens the **routes card**: where this need goes, at any time, whether or not René's guided analysis is running. The card opens with code's route, with no model call:

- for a need already in a request, « reste dans » that request, with the nearest other request beside it;
- for a free need, the request the automated analysis would join it to (« peut rejoindre »), or a new request of its own kind in the need's own words, which the PO edits;
- for a need the documentation answers, « Déjà possible » or « Déjà livré » (« Sans demande : la documentation y répond déjà. Rien n'est écrit. »).

The PO keeps that route or chooses another, as in step 2 of the [guided analysis](/app/guided-analysis/#step-2-where-they-go): « Une autre demande… » (search by key or words, « @clé ou mots »), « Une nouvelle demande » (a type, an optional theme, a title) or « Nulle part pour l'instant » (« Plus tard » or « Sans suite »). A route the PO changed carries « votre choix », and « Reprendre la proposition de René » is not offered: the default here is code's. The line under the choice previews what « Ranger » will change; « Ranger » applies it as one change in the PO's history, so « C'est fait : … » and « Annuler » follow ([Your edits and René's](/app/your-edits/)). « Fermer » closes the card without changing anything.

A request's last need cannot leave it. When the need is the only one of its request, the card says so and offers no route: « C'est le seul besoin de REQ-<n> : il ne peut pas en sortir sans la vider. Fusionnez plutôt les demandes. » The change is refused, never applied.

When a feedback item does not exist, the panel says « Ce retour est introuvable : il a peut-être été supprimé lors d'une réinitialisation. »

## Theme

A theme's panel shows, in order:

- **one line of figures**, all counted by code: an eight-week sparkline, « n retours de m comptes » (feedback and accounts), the channels, and the tone of the feedback (negative, neutral, positive: René reads each feedback's tone from -1 to +1; code sorts them around a fixed neutral band and counts them). A rising theme carries « En hausse » and explains itself: « 34 retours ces 14 derniers jours, contre 18 les 14 jours d'avant »;
- a callout « Retour signalé » or « Retours signalés » when some feedback of the theme is addressed to an AI, with its keys, each opening the message as data;
- « Synthèse de René » (René's summary), violet, with a provenance chip naming the run, and under it « Problème utilisateur » / « Problèmes utilisateur » (User problem): what customers struggle with, in the model's words;
- « Sa demande » / « Ses demandes » (Its request, Its requests): one row per request the theme led to, with its kind (a bug by its severity), and under it the same route lines as a need's (rank and RICE, or the bug track; backlog); each opens in the panel. A theme without any request says « Aucune demande liée pour l'instant. »;
- « Les plus représentatifs » (The most representative): the feedback items closest to the centre of the theme, flagged ones excluded, each with its key sentence;
- « Tous les retours (n), du plus récent au plus ancien » (All the feedback, newest first);
- « Détails », folded: « aucune modification » or « n modifications », and the theme's [history of changes](#history-of-changes).

On the PO's side, the pencil renames the theme, and « ⋯ » merges it with another theme (its requests join the one the PO keeps) or deletes it (only an empty theme can be deleted). A new analysis keeps these choices.

A theme that is gone, replaced by a new analysis, says « Ce thème est introuvable : il a peut-être été remplacé lors d'une nouvelle analyse. »

## Request

A request's panel shows, in order:

- **one line**: its kind (a feature, or a bug with its severity badge) with « Changer le type » (Change the type: a feature becomes a bug, or the other way round; a bug is then ranked by RICE, see [Bugs and bug sheets](/app/bugs/)), « n retours de m comptes », and its theme as a chip or the tag « signal isolé » (isolated signal) when no theme holds it;
- a callout when some of its feedback is addressed to an AI;
- « Synthèse de René »: the request's description, written by René, violet, with a provenance chip;
- **where the request stands**: for a ranked feature, its position (« n° 2 sur 55 ») and the RICE factors with « Pourquoi ce rang ? » (see [Prioritization](/app/prioritization/)), stating the lens it was computed under (« Classement sous la lentille « &lt;nom&gt; ». », or « Classement par défaut : sans lentille, à la capacité du sprint. »). A request that is not ranked says why: « Pas encore dans le plan : le modèle ne l'a pas encore évaluée. », « Pas dans le plan : son évaluation a échoué au dernier passage, elle sera reprise au suivant. », « Pas classée : aucun de ses retours ne vient d'un compte client identifié, Reach ne peut rien compter. » or « Pas classée : aucune preuve analysée ne la soutient pour l'instant. » A bug never enters the ranking: it is sorted by severity, and the panel gives its place in the « Bugs » track and the facts behind its severity;
- **the backlog**: « Pas encore au backlog » (Not in the backlog yet), or the Plane reference, with how it got there: « demande rapprochée de cet élément » (the backlog check matched an existing item) or « story poussée par René » (Plane created the item from a story after the PO's approval);
- **the stories**: each story with its state and its Plane work item once pushed, each opening in the panel. With no story, « Aucune story pour cette demande. » and a button « Rédiger la story » (Draft the story): it writes `/story REQ-<n>` in René's message box and sends nothing, so the PO sends it from where they are; the draft starts only when the PO sends it. A bug has no story: « Un bug part en triage, pas en user story. » (René can draft its bug sheet, see [Bugs and bug sheets](/app/bugs/));
- **the evidence**: one card per feedback that justifies the request, newest first, ten a page, with « Précédents » and « Suivants ». A card gives the feedback key (opening it in the panel), the channel, the date and the account, then what René read in it for this request (his statement of each need, with « Reformuler » on hover and « Placer dans… » to move the need to another request) and the customer's words kept as the quote. A flagged feedback shows neither its quote nor its needs' words. « n retours à l'appui » heads the list;
- « Détails », folded: the request's [history of changes](#history-of-changes).

The pencil beside the title renames the request, and « ⋯ » merges it, moves it to another theme or marks it « Pas une demande »; [Changing the analysis](/app/changing-the-analysis/) describes these.

A request that cannot be found says « Cette demande est introuvable : elle a peut-être été remplacée lors d'une nouvelle analyse. » A request that has been merged or set aside shows what became of it instead of a plain error, with « Annuler » (Undo) while the change can be undone.

## Story

A story opens in the panel as its full workspace, with its fields stacked to the panel's width: the story, the checks, the evidence behind it and the Plane preview. The PO reads, edits and decides there exactly as on the story's page; each part of the story has its own pencil. [Stories](/app/stories/) describes the fields, the checks and the decision. Once the story is pushed, its Plane reference is a link that opens the work item in Plane in a new tab.

## Evidence

A request's evidence is the list of feedback items that justify it, newest first. It opens in the panel from any count of evidence (« 7 retours à l'appui », on a theme's requests and in the story draft panel), under the title « Preuves de REQ-&lt;n&gt; », and has its own address, `?evidence=`. It is shown 20 rows at a time with the position (« 1–20 sur 53 ») and the buttons « Précédents » and « Suivants » (Previous, Next).

Each row holds the quote kept when the feedback became evidence (the customer's own words, in plain text), the channel, the date, the account (« Sans compte identifié » when the sender is not a known account, and « relayé par l'équipe » for a relayed message) and the feedback's key, which opens the message in the panel. A flagged item shows no quote: « Adressé à l'IA : sa citation n'est pas reprise ici. » An empty list says « Aucune preuve pour cette demande. » The panel's hint states the rule: « Les retours qui justifient cette demande, du plus récent au plus ancien, avec la citation retenue pour chacun. »

## The chain

Every object of René's work keeps the objects it comes from. A feedback item holds needs; the needs are placed in a request; requests are grouped into a theme; a request becomes a story; an approved story becomes a work item in Plane. A bug follows the same road up to the request and then goes to triage and a bug sheet instead of a story.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: The chain from feedback to Plane
  accDescr: A feedback item holds needs, which are placed in a request. Requests are grouped into a theme. A request is drafted as a story; once the PO approves it, the story becomes a work item in Plane.
  feedback[Feedback]
  need[Need]
  request[Request]
  theme[Theme]
  story[Story]
  approval[The PO approves]
  plane[Work item in Plane]
  feedback --> need --> request
  request --> theme
  request --> story --> approval --> plane
  class feedback src
  class need,request,theme,story step
  class approval po
  class plane ext
```

<figcaption>Each arrow is a link you can click: every object in the chain opens in the side panel.</figcaption>
</figure>

On a theme's, a request's or a story's own page, a trail of chips under the title (« Ce dont il fait partie », what it belongs to) names the parents of the object: a request shows « theme › request », a story « theme › request › story ». Each step opens in the panel; the current one is filled and is not a link. Inside the panel the trail is instead the path you took, as described above.

## History of changes

A feedback item's, a theme's and a request's panel end with « Détails », which holds « Historique » (History): every change made by hand or accepted in the chat, newest first, each line with:

- its number (« #12 ») and the operation: « Renommage » (Rename), « Fusion » (Merge), « Déplacement » (Move), « Pas une demande » (Not a request), « Rattachement » (Placing a need), « Nouvelle lecture » (Re-reading), « Priorité » (Priority), « Nouvelle demande » (New request), « Besoin détaché » (Need taken out of its request), « Hors analyse » (Taken out of the analysis), « Remis dans l'analyse » (Put back), « Nouveau thème », « Fusion de thèmes », « Thème supprimé », « Besoin reformulé », « Besoin scindé », « Besoins fusionnés », « Besoin ajouté », « Besoin supprimé », « Besoin jugé autrement », « Statut du bug », « Gravité du bug » and « Type changé »;
- who and how: « La PO », « René, accepté par la PO » or « Une analyse », then « à l'écran » (on screen), « dans la conversation » (in the chat) or « par un traitement » (by a run), and the date;
- what changed: a rename reads « before → after »; the other operations read as one sentence.

A button « Annuler » (Undo) reverses the change, without any model call. A change that cannot be undone says why: « ne s'annule pas » (cannot be undone), « déjà annulée » (already undone), « l'objet n'existe plus » (the object is gone), or « modifiée depuis : annulez d'abord les plus récentes » (changed since: undo the newer ones first). An undo is itself logged: « annule la modification #12 » on the undo and « annulée (#14) » on the original. An empty history says « Aucune modification pour l'instant. » The PO and René use the same operations, the same history and the same undo, and René notices a change the PO made in his next turn.

## Grounding

Grounding is René's check of a need against Cadenza's documentation: does the thing asked for already exist, is it shipped, is it a known limit, is it a defect, or is it new? Each need card carries the result as a tag, « Déjà possible », « Déjà livré », « Limite connue », « Défaut » or « Nouveau ». Only a known limit, a defect or a new need becomes a request; a need the documentation already answers reads « Déjà couvert par la documentation » with René's reason. The PO can judge a need otherwise during the guided analysis (« Juger autrement »). The check also shows in the plan:

- in « Pourquoi ce rang ? », the Confidence check « Besoin confirmé par la documentation » (Need confirmed by the documentation) says whether the documentation backs the need;
- in the chat, the filter « verdict de la doc » (the documentation's verdict) lets René count needs by resolution.

[From feedback to themes](/method/understanding-feedback/) defines the five resolutions.

## Related

- [Your edits and René's](/app/your-edits/): the PO's colour, the marked edit and the undo.
- [René at work](/app/rene-at-work/): what the screens show while René works.
- [Changing the analysis](/app/changing-the-analysis/): the operations whose history this panel shows.
- [The guided analysis](/app/guided-analysis/): the two steps the panel mirrors.
- [Prioritization](/app/prioritization/): « Pourquoi ce rang ? » and the plan a request sits in.
- [Stories](/app/stories/): the story workspace the panel reuses.
- [Bugs and bug sheets](/app/bugs/): a bug's severity, status and sheet.
- [Reading a screen](/app/reading-a-screen/): the evidence ids, the colours and the keyboard shortcuts.
- [From feedback to themes](/method/understanding-feedback/): how needs, requests and themes are made.
