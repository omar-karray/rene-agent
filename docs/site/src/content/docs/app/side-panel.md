---
title: "The side panel"
description: "How the side panel opens on a feedback item, theme, request, story or evidence list, and what each shows."
sidebar:
  order: 30
---

The side panel is the one panel that opens every object of René's chain (a feedback item, a theme, a request, a story, a request's evidence) at the right edge of the page, so that a list never sends the PO away. This page explains how to open it, what each object shows in it, how to walk back, and where its history of changes and its undo are. It is written for the PO. A **feedback item** is one message from a customer (e-mail, Intake ticket, Plane comment or in-app message); a **need** is one thing a feedback item asks for, read out of it by René; a **request** is a feature or a bug that one or more needs ask for; a **theme** is a group of related requests; a **story** is a user story drafted from a request. [René's method](/method/understanding-feedback/) defines the chain.

<img src="/screens/en/light/side-panel.png" alt="The side panel open on a feedback item: its full message, René's reading and where it led." class="dark:sl-hidden" loading="lazy" />
<img src="/screens/en/dark/side-panel.png" alt="The side panel open on a feedback item: its full message, René's reading and where it led." class="light:sl-hidden" loading="lazy" />

## Opening the side panel

Click any feedback id, or any row, title or chip that names a feedback item, a theme, a request or a story, on any screen. The panel slides in from the right. The page stays usable beside it, and René's chat window never covers it.

- **Its header** names the object, for example « Retour FB-&lt;n&gt; », « Thème TH-&lt;n&gt; », « Demande REQ-&lt;n&gt; » or « Story US-&lt;n&gt; », with a button « Copier la référence » (Copy the reference) that copies the key (the tooltip then says « Référence copiée »). For a theme, a request or a story, an arrow ↗ « Ouvrir la page dans un nouvel onglet » (Open the page in a new tab) opens the object's full page. A feedback item has no page: the panel is its whole view.
- **Closing**: the ✕ button « Fermer le panneau » (Close the panel), or <kbd>Esc</kbd>. The focus goes back to what opened the panel. Clicking elsewhere on the page also closes it, except on a row, id or link that opens another object, which switches the panel instead.
- **Moving inside**: a link inside the panel (a request's theme, a theme's request, an id) replaces the panel's content. The button ← « Revenir à … » walks one step back, and the trail under the header, « Votre chemin dans le panneau » (Your path in the panel), shows the steps you took; a click on an earlier step goes back to it at once.
- **Keyboard**: <kbd>Tab</kbd> and <kbd>Shift</kbd> <kbd>Tab</kbd> loop inside the panel.
- **A shareable link**: the open object is in the address of the page, as `?feedback=`, `?theme=`, `?request=`, `?story=` or, for a request's evidence, `?evidence=`, followed by the object's number. A reload, or a link sent to a colleague, reopens the same view. The browser's back and forward buttons walk the same steps as the ← button.

On « Stories », a story does not open in the panel: its row opens the story's own page, which is the same workspace at full width.

## Feedback

A feedback item's panel reads from top to bottom as follows.

1. **« Message complet »** (Full message): the customer's own words, with the channel (« E-mail », « Ticket Intake », « Commentaire Plane », « In-app ») and the date. A message longer than 4,000 characters is cut: « Message coupé à 4 000 caractères. ». A message written by Cadenza staff on a customer's behalf says « Écrit par l'équipe Cadenza pour le compte du client : un retour relayé. »
2. **« Lecture de René »** (René's reading), in violet with a provenance chip: a summary line (type, « urgence 2/3 », tone, what is asked), then « Ce que c'est » (What it is), « Ce qui est demandé » (What is asked) and « La phrase clé » (The key sentence). The facts it summarises are « Reçu le », « Canal », « Type », « Urgence », « Sentiment » and « Langue ». A note says what the reading is for: « Sert au regroupement en thèmes et au rapprochement avec le backlog. » The types are « Bug », « Demande de fonctionnalité », « Ergonomie », « Question », « Compliment » and « Risque de départ ». The block's hint says « Ce que le modèle a compris de ce retour. » (What the model understood of this feedback). When there is nothing to report, the block says « Lu, rien de saillant relevé. », « Aucune demande précise relevée. » or « Aucune phrase retenue. ». An unknown tone or sentiment reads « non analysé » (not analysed). A feedback item that has not been read yet says « Pas encore lu par l'IA : il le sera à la prochaine analyse. » (Not read by the AI yet: the next analysis will.)
3. **« Où il a mené »** (Where it led): its « Thème » (theme), the « Demande » (request) it backs with its « Place dans le plan » (« n° 2 »), « RICE » and « Impact », and a link « Pourquoi ce rang ? » (Why this rank?). For a bug the panel says « Bug : classé à part, au triage » or « Bug : n° 3 de la voie « Bugs », par gravité » (Bug: no. 3 of the « Bugs » track, by severity). Under « Dans le backlog » (In the backlog) come the Plane work items the feedback reaches, each with how: « demande rapprochée de cet élément » (a request matched to that item), « story poussée par René » (a story René pushed), « commentaire sous cet élément » (a comment posted under it) or « arrivé comme ticket Intake » (it arrived as an Intake ticket). When it leads nowhere: « Ne mène encore à aucun élément du backlog. »
4. **« Compte »** (Account): the company, its « Segment » (« TPE / PME », « ETI », « Grand compte »), its « Offre » (plan) and its « ARR », never a person. A sender of no known customer account counts in no Reach: « Expéditeur sans compte client identifié : ce retour ne compte dans aucun Reach. »
5. **« Source »**: « Ouvrir dans l'outil d'origine » (Open in the source tool). When the link is not available, the panel says « Lien vers l'outil d'origine pas encore disponible : voici la référence du message. » and shows the message's reference.

A feedback item whose words are addressed to an AI (an attempt to give René orders) is marked « Retour signalé » (Flagged feedback) with the reason: « Contient des instructions adressées à l'IA. Lu une fois comme donnée à l'extraction, qui l'a signalé ; jamais remontré à un modèle ensuite, jamais compté dans le score. Il reste compté dans le volume du thème. » The PO can still read the message in full. René writes no quote from it: « Pas de citation : ce retour est signalé, son message complet est plus haut. »

When a feedback item does not exist, the panel says « Ce retour est introuvable : il a peut-être été supprimé lors d'une réinitialisation. »

## Theme

A theme's panel shows, in order:

- its **summary**, written by René (violet, with a provenance chip naming the run that named it);
- « Problème utilisateur » / « Problèmes utilisateur » (User problem): what customers struggle with, in the model's words;
- « En chiffres » (In figures), with an eight-week sparkline and the badges (« En hausse », the bug severity when the theme is a bug theme) and three rows of figures counted by code: « Retours » (feedback and accounts), « Canaux » (channels) and « Ton des retours » (tone of the feedback: negative, neutral, positive). René reads each feedback's tone; code sorts them around a fixed neutral band and counts them. A rising theme explains itself: « 34 retours ces 14 derniers jours, contre 18 les 14 jours d'avant »;
- « Sa demande » / « Ses demandes » (Its request, Its requests): one row per request the theme led to, with its kind, where it stands in the backlog, and the number of pieces of evidence behind it; each opens in the panel. A theme without any request says « Aucune demande liée pour l'instant. »;
- « Les plus représentatifs » (The most representative): the feedback items closest to the centre of the theme, flagged ones excluded, each with its key sentence;
- « Retours signalés » (Flagged feedback), with « Voir le message » (See the message), when some feedback of the theme is addressed to an AI;
- « Tous les retours (n), du plus récent au plus ancien » (All the feedback, newest first);
- the theme's [history of changes](#history-of-changes).

A theme that is gone, replaced by a new analysis, says « Ce thème est introuvable : il a peut-être été remplacé lors d'une nouvelle analyse. »

## Request

In the demo data, the request « Mettre en œuvre l'authentification unique via SAML » is a feature backed by 7 pieces of evidence from 6 accounts, in the theme « Authentification et gestion des accès ». It stands at n° 2 of 55 in the plan, and has two stories: one draft and one already pushed to Plane. Its panel shows, in order:

- its **heading**: the kind (a feature, or a bug with its severity), the tag « signal isolé » (isolated signal) when no theme holds it, the menu « Modifier » (Edit: rename, merge, move, « Pas une demande »; see [Changing the analysis](/app/changing-the-analysis/)), and its description, written by René, with a provenance chip;
- « Priorité » (Priority): the position (« n° 2 sur 55 ») and the RICE factors, with « Pourquoi ce rang ? » (see [Prioritization](/app/prioritization/)) and « Voir dans Priorisation ». A request that is not ranked says why: « Pas encore dans le plan : le modèle ne l'a pas encore évaluée. », « Pas dans le plan : son évaluation a échoué au dernier passage, elle sera reprise au suivant. », « Pas classée : aucun de ses retours ne vient d'un compte client identifié, Reach ne peut rien compter. » or « Pas classée : aucune preuve analysée ne la soutient pour l'instant. ». A bug never enters the ranking (« Un bug n'entre jamais dans le classement : il est trié par gravité. »). The ranking states the lens it was computed under (« Classement sous la lentille « &lt;nom&gt; ». », or « Classement par défaut : sans lentille, à la capacité du sprint. » when no lens is chosen), and « Pourquoi ? » opens the explanation;
- « Backlog »: « Pas encore au backlog » (Not in the backlog yet), or « Élément du backlog » with the Plane reference. The note says whether the backlog check matched an existing item (« Le contrôle du backlog l'a rapprochée de cet élément existant de Plane. ») or whether Plane created the item from a story after the PO's approval (« Créé dans Plane à partir de la story US-&lt;n&gt;, après votre validation. »);
- « Stories »: each story with its status and its Plane work item once pushed. With no story, « Aucune story pour cette demande. » and a button « Rédiger la story » (Draft the story), which opens « Stories » with this request chosen; the draft starts only when the PO launches it there. A bug has no story: « Un bug part en triage, pas en user story. »;
- « Ses N besoins » / « Son besoin » (Its needs): the needs René read in the feedback and placed in this request, each with its feedback chip and a button « Placer dans… » (Place in…) to move the need to another request. A need from a flagged feedback item says « retour signalé : ses mots ne sont pas montrés »;
- « Preuves » (Evidence), ten at a time, in place;
- the request's [history of changes](#history-of-changes).

A request that cannot be found says « Cette demande est introuvable : elle a peut-être été remplacée lors d'une nouvelle analyse. » A request that has been merged or set aside shows what became of it instead of a plain error, with « Annuler » (Undo) while the change can be undone.

## Story

A story opens in the panel as its full workspace, with its fields stacked to the panel's width: the story, the checks, the evidence behind it and the Plane preview. The PO reads, edits and decides there exactly as on the story's page; [Stories](/app/stories/) describes the fields, the checks and the decision. Once the story is pushed, its Plane reference is a link that opens the work item in Plane in a new tab.

## Evidence

A request's evidence is the list of feedback items that justify it, newest first. It opens in the panel from any count of evidence (« 7 retours à l'appui », on a theme's requests and in the story draft panel), under the title « Preuves de REQ-&lt;n&gt; », and has its own address, `?evidence=`. It is shown 20 rows at a time with the position (« 1–20 sur 53 ») and the buttons « Précédents » and « Suivants » (Previous, Next).

Each row holds the quote kept when the feedback became evidence (the customer's own words, in plain text), the channel, the date, the account (« Sans compte identifié » when the sender is not a known account, and « relayé par l'équipe » for a relayed message) and the feedback's key, which opens the message in the panel. A flagged item shows no quote: « Adressé à l'IA : sa citation n'est pas reprise ici. » An empty list says « Aucune preuve pour cette demande. » The panel's hint states the rule: « Les retours qui justifient cette demande, du plus récent au plus ancien, avec la citation retenue pour chacun. »

## The chain

Every object of René's work keeps the objects it comes from. A feedback item holds needs; the needs are placed in a request; requests are grouped into a theme; a request becomes a story; an approved story becomes a work item in Plane.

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

A theme's panel and a request's panel end with « Historique » (History): every change made by hand or accepted in the chat, newest first, each line with:

- its number (« #12 ») and the operation: « Renommage » (Rename), « Fusion » (Merge), « Déplacement » (Move), « Pas une demande » (Not a request), « Rattachement » (Placing a need), « Nouvelle lecture » (Re-reading), « Priorité » (Priority) or « Nouvelle demande » (New request);
- who and how: « La PO », « René, accepté par la PO » or « Une analyse », then « à l'écran » (on screen), « dans la conversation » (in the chat) or « par un traitement » (by a run), and the date;
- what changed: a rename reads « before → after »; the other operations read as one sentence.

A button « Annuler » (Undo) reverses the change, without any model call. A change that cannot be undone says why: « ne s'annule pas » (cannot be undone), « déjà annulée » (already undone), « l'objet n'existe plus » (the object is gone), or « modifiée depuis : annulez d'abord les plus récentes » (changed since: undo the newer ones first). An undo is itself logged: « annule la modification #12 » on the undo and « annulée (#14) » on the original. An empty history says « Aucune modification pour l'instant. » [Changing the analysis](/app/changing-the-analysis/) describes each operation.

## Grounding

Grounding is René's check of a need against Cadenza's documentation: does the thing asked for already exist, is it shipped, is it a known limit, is it a defect, or is it new? Only a known limit, a defect or a new need becomes a request. The side panel does not print the verdict of each need. It surfaces where it matters for the plan:

- in « Pourquoi ce rang ? », the Confidence check « Besoin confirmé par la documentation » (Need confirmed by the documentation) says whether the documentation backs the need;
- in the chat, the filter « verdict de la doc » (the documentation's verdict) lets René count needs by resolution.

[From feedback to themes](/method/understanding-feedback/) defines the five resolutions.

## Related

- [Changing the analysis](/app/changing-the-analysis/): the operations whose history this panel shows.
- [Prioritization](/app/prioritization/): « Pourquoi ce rang ? » and the plan a request sits in.
- [Stories](/app/stories/): the story workspace the panel reuses.
- [Reading a screen](/app/reading-a-screen/): the evidence ids, the violet and the keyboard shortcuts.
- [From feedback to themes](/method/understanding-feedback/): how needs, requests and themes are made.
