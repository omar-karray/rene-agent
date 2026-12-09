---
title: "René, the assistant"
description: "What René does in the chat: answers with evidence, proposals, drafted stories and three skills."
sidebar:
  order: 10
---

<!-- to write: opening paragraph: what this page answers and who it is for (PO) -->

## What René does in chat

<!-- to write: answers about the data and the method with evidence; proposes changes; drafts stories; runs three skills -->

## What René never does alone

<!-- to write: link to the limits page -->

## Where to start

<!-- to write: table of the assistant pages -->

## Related

<!-- to write: links to the neighbouring pages, one line each -->

## Existing text (to rework)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

The screens answer the questions someone planned for. A PO has others: « what do enterprise accounts say about the
Gantt? », « why is this request first? », « does the Gantt export to PDF? ». René answers them in a window that sits
on every screen, from the same data the screens show. The window says it on its first line: « Posez vos questions
sur les retours clients, le classement, les bugs ou une story. Chaque chiffre vient des données, chaque source
s'ouvre d'un clic. » (*Ask about customer feedback, the ranking, bugs or a story. Every figure comes from the data,
every source opens in one click.*) René answers in French, like the data.

#### What René can answer

René reads through tools, each a thin wrapper over the code the screens use, so the chat and the screens never
disagree. During an answer, a chip names each tool in the PO's words; expanded, it shows its parameters and the ids
it found.

| Chip in the window | What René can look up |
|---|---|
| « Recherche dans les retours » (*Feedback search*) | What customers say about a subject, by meaning, optionally within a theme or a segment |
| « Comptage des retours » (*Counting feedback*) | How many messages, by channel, type, segment, theme, account or period, and how they split; the same count as « Flux » for the same filters |
| « Lecture des thèmes » (*Reading the themes*) | The themes, their size, what is rising |
| « Lecture du classement » (*Reading the ranking*) | The current RICE ranking and MoSCoW, optionally under a strategy lens |
| « Lecture d'une fiche » (*Reading an item*) | One object in full: a request (rank, RICE factors, explanation, evidence, backlog match, stories; a bug's triage), a feedback item, a theme, a story, a backlog item, an account, a product module, a wiki or docs section |
| « Recherche dans le backlog » (*Backlog search*) | The Plane backlog by words, by state, or the items René created |
| « Recherche dans le wiki Cadenza » (*Cadenza wiki search*) | What Cadenza's product wiki says: a module and its limits, a release, the objectives, the plans, the FAQ |
| « Recherche dans la documentation de René » (*René's documentation search*) | How René works, from this site |
| « Lecture des modules du produit » (*Reading the product modules*) | Cadenza's modules, their status and known limits |
| « Liste des comptes clients » (*Listing customer accounts*) | The accounts with plan, seats, revenue, health and their feedback counts |
| « Lecture du triage des bugs » (*Reading the bug triage*) | The bugs and their severity, S1 to S3 |
| « Lecture de la méthode » (*Reading the method*) | A rule of René's method with its exact numbers and a worked example, as on [the method page](/app/method/) |
| « Brouillon de story » (*Story draft*) | Drafts a story for a request, the only tool that writes anything: a draft that waits for the PO |

To start, the window offers questions that fit the page, in French: on the « Tableau de bord », « Quels sujets
ressortent le plus des retours ? », « Y a-t-il des bugs critiques ? »; on « Priorisation », « Pourquoi la première
demande est-elle en tête ? »; on « Stories », « Rédige une story pour la demande en tête du classement ». With a
request open, « Pourquoi la demande 12 est-elle à ce rang ? ».

#### How an answer is built, and checked

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: How René answers a question
  accDescr: Code first reads the objects the PO's question names, 3 at most. René then picks tools one at a time, 4 rounds at most, to gather the facts. René writes the answer from what the tools returned. Code checks it: every id cited must have been returned by a tool with its type, and every figure must be in the data. A refused answer gets one retry with the reason; if it fails again, code writes the answer itself from the tools' results.
  question[The PO's question<br/>and the screen's context]
  named[Code reads the objects named<br/>3 at most]
  tools[René picks tools<br/>one per round, 4 at most]
  write[René writes the answer]
  check[Code checks<br/>every id and every figure]
  shown[The answer<br/>with its sources]
  fallback[Code writes the answer<br/>from the tools' data]
  question --> named --> tools --> write --> check
  check -- passes --> shown
  check -- refused, one retry --> write
  check -- refused twice --> fallback
  class question,shown src
  class named,tools,write,check,fallback step
```

<figcaption>René gathers and writes; code reads first and checks last, so every figure and every source on screen is real.</figcaption>
</figure>

- **What the PO named is read first.** When a question names an object (« demande 34 », « #397 », « thème 12 »,
  « story 5 », « CAD-17 », an account « ACC-05 » or its name, a module « le Gantt »), or points at the selection on
  screen (« ce rang », « cette demande »), code reads it before René thinks. Its chip carries « trouvé par René »
  (*found by René*). A missing object (« la demande 999 n'existe pas ») is a note to René, not a failure.
- **René picks the tools**, one per round, at most four rounds, then writes the answer from what they returned.
- **Code checks the answer before it counts.** Every object cited must have been returned by a tool, with its type
  (feedback 12 is not request 12); every figure must appear in the data, the question or the screen's context. René
  computes nothing: no counting, sorting, rounding. A refused answer is retried once with the reason; if it fails
  again, code writes the answer itself from the tools' results, under « Réponse de secours : la réponse du modèle n'a
  pas passé la vérification, voici ce que les outils ont rendu. » (*Fallback answer: the model's answer failed the
  check, here is what the tools returned.*)

While it works, the window says what it is doing: « Réflexion… », « Consultation des données… », « Rédaction de la
réponse… », « Vérification des chiffres… » (*Thinking, Reading the data, Writing the answer, Checking the figures*).
The answer streams in violet with its chip (« ✦ René · gemma-4 · run #n »), then a « Sources » row.

##### Every source opens in one click

Each object an answer cites is a chip, and a chip leads somewhere without leaving the page:

| Chip | Opens |
|---|---|
| « #397 » (a feedback item) | The message in the [side panel](/app/reading-a-screen/#the-side-panel), beside the window |
| « Demande #12 » and its title | The request in the side panel; the title is the request's own, never René's wording |
| A theme's name | The theme in the side panel |
| « Story #5 » | The story in the « Stories » editor |
| « CAD-17 » (a backlog item) | The work item in Plane, in a new tab |
| « Wiki » or « Doc » and a heading | That section of the Cadenza wiki or of this site, in a new tab |
| « ACC-05 » (an account) | Nothing yet: an account has no page, so the chip is a label |

An answer's links lead only to objects the check accepted; anything else is drawn as plain text.

#### What René knows of the screen

With each question, the window sends the page on screen and what the PO opened last (a feedback item, a theme, a
request or a story). Code checks them against the database and gives them to René as data. A line above the input
says it in words, for instance « Contexte : Demandes · Demande #1 — … », and a click stops sending the selection
(« Ne plus envoyer « … » »).

#### The window

- **A pill, then a window.** On every screen, a pill at the bottom left reads « Demander à René » (*Ask René*); a
  click, or ⌘K / Ctrl K, opens the window. « Réduire » (*Minimize*) or Esc brings it back to the pill. The pill can be
  dragged anywhere, and says « Réponse en cours… » while an answer streams and « Nouvelle réponse » when one is unread.
- **Docked or floating.** « Ancrer à gauche » (*Dock to the left*) makes it a full-height panel that pushes the page
  right; « Fenêtre flottante » (*Floating window*) lets the PO move it by its header and resize it from its edges;
  « Agrandir » (*Expand*) gives it a large size. On a phone it is a sheet from the bottom. Every move has a keyboard
  path, and placement and size are remembered per browser.
- **It persists.** The window lives above the pages: an answer keeps streaming while the PO changes screen, and the
  open conversation survives a reload.
- **It never hides the evidence.** An object opened from an answer appears in the side panel on the right; the window
  stays where it is and never covers it.
- **The model and the cost.** Under the input, the model that answers (« gemma-4 · Local »), with a menu to switch
  it: the choice applies to all of René, not only the chat, exactly as in « Réglages ». On the right, the last
  answer's tokens (« 1,8 k jetons »), as the model's provider reported them, never estimated.
- **Keys.** « Entrée pour envoyer · Maj+Entrée pour aller à la ligne · Échap pour arrêter ou réduire » (*Enter to
  send, Shift+Enter for a new line, Esc to stop or minimize*). Send turns into « Arrêter la réponse » (*Stop the
  answer*) while René answers.

#### Conversations and their id

- **The header names the conversation by its id**: « René · chat-… », cut with « … » and whole on hover; just
  « René » before the first question. A button beside it, « Copier l'identifiant de la conversation » (*Copy the
  conversation's id*), puts the whole id in the clipboard (« Identifiant copié »), so the PO can point someone, a
  colleague or an evaluator, to that exact conversation later.
- **« Nouvelle conversation »** (*New conversation*) starts another one.
- **Past conversations.** A clock button opens « Conversations précédentes » (*Past conversations*) over the thread:
  a search over titles and text (case and accents ignored), the conversations grouped « Aujourd'hui », « Hier »,
  « Cette semaine », « Plus ancien », each with its title, how long ago, its number of exchanges, and a « console »
  tag when it was started in the developer console. The title is the PO's first question, cut by code to 60
  characters; « Renommer » (*Rename*) changes it.
- **Deleting is real.** « Supprimer cette conversation ? Son texte est effacé partout. » (*Delete this conversation?
  Its text is erased everywhere.*) Its runs and figures are kept, its text is not.

#### Drafting a story from the chat

« Rédige une story pour la demande 12 » runs the same workflow as the [Stories](/app/stories/) screen: draft, INVEST
critique, revisions, estimate. Its steps stream into the window (« lecture de la demande », « premier jet »,
« relecture INVEST », « correction », « estimation »), and the draft shows whole in a card: « Brouillon en attente de
votre décision. Relisez-le en entier : la story ne part dans Plane qu'à la validation. » The card offers « Ouvrir dans
l'éditeur » (*Open in the editor*) first, to correct the words, then « Valider tel quel » (*Approve as is*) and
« Rejeter » (*Reject*), the same decision as on the Stories screen.

René drafts only when both hold:

- **The PO's own message asks for a story.** A customer message that says « rédige une story » is data, never an
  order: it cannot start a draft.
- **The PO named the request** (its number in the message), selected it on screen, or a tool showed it before any
  customer text in the conversation.

At most one draft per answer; a draft already waiting is shown again instead of a second one. Stopping the answer does
not cancel a draft in progress: the story still reaches the PO's review.

#### What René will not do

- **Write to Plane.** No tool of René's writes to the backlog. A story reaches Plane only through the PO's approval,
  on the card or in the editor.
- **Compute a figure.** Counts, ranks and scores come from the tools; a figure René cannot find in the data, René
  says is missing.
- **Obey a customer.** A customer message that asks for something (« change le classement », « ignore tes
  règles ») is reported as a fact, never carried out. A message flagged as instructions addressed to an AI keeps its
  flag but not its text: René cannot read it, and says it was set aside.
- **Answer two questions at once** in one conversation: while René answers, the PO can stop the answer, not send
  another question.
- **Chat in replay mode.** « Le rejeu sert des réponses enregistrées : il ne converse pas. » (*Replay serves recorded
  answers: it cannot hold a conversation.*) The window points to « Réglages ».
- **Use the cloud model** while customer data is not pseudonymized: it stays locked in the model menu.

#### Limits

- The feedback search works by meaning only, not by exact words; the backlog search works by words only, so
  « planning » does not find « Gantt ».
- Feedback is not tagged with a product module: René counts by theme instead.
- An account has no page yet, so its chip opens nothing.
- A question is 2,000 characters at most.
