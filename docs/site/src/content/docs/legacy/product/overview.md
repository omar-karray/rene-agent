---
banner:
  content: 'Legacy page, kept while the documentation is rebuilt in three sections: <a href="/core/">Core</a>, <a href="/console/">Console</a> and <a href="/app/">René App</a>.'
pagefind: false
title: Product overview
description: What the Product Owner sees and does in René, from the inbox to the backlog.
---

René is built for **Camille**, Cadenza's fictional PO. On Monday morning, she opens René instead of three
inboxes.

<figure class="diagram">

```mermaid
flowchart TD
  accTitle: The path of a customer feedback item
  accDescr: Three channels feed the three blocks: e-mails from Mailpit, tickets from Plane Intake, comments from Plane and the app. Understand finds themes, trends and cited evidence; Prioritize ranks with RICE and MoSCoW, computed by the code; Formalize writes user stories with Gherkin criteria. The PO edits, approves or rejects; only then is a backlog item created in Plane, linked to its evidence.
  subgraph channels [Channels]
    mail[E-mails<br/>Mailpit]
    tickets[Tickets<br/>Plane Intake]
    comments[Comments<br/>Plane and in-app]
  end
  subgraph blocks [The three blocks]
    direction LR
    understand[Understand<br/>themes, trends, cited evidence]
    prioritize[Prioritize<br/>RICE, MoSCoW, computed by the code]
    formalize[Formalize<br/>user stories, Gherkin criteria]
    understand --> prioritize --> formalize
  end
  subgraph human [Nothing in Plane without the PO]
    direction LR
    po[The PO reviews<br/>edits, approves or rejects]
    plane[Plane backlog<br/>backlog item created, linked to its evidence]
    po --> plane
  end
  channels --> blocks --> human
  class mail,tickets,comments src
  class understand,prioritize,formalize step
  class po po
  class plane ext
```

<figcaption>The journey of a customer feedback item. The LLM reads and writes (structured output, citations), the code computes (scores, dates), nothing reaches Plane without the PO.</figcaption>
</figure>


## The channels

| Channel | In the demo | How the agent reads it |
|---|---|---|
| E-mails | Mailpit, a fake mail server (a test SMTP server with an API) | Mailpit's REST API |
| Tickets | Plane's *Intake* triage queue | Plane's REST API |
| Comments | Comments on backlog items in Plane, and in-app comments dropped into storage | Plane's API and S3 storage |

## The chain: from a feedback item to the backlog

René follows one chain of objects, and its screens follow it in the same order. A customer's message joins a
**theme**; the theme gives one **request**; the request is ranked, then becomes a **story**; the PO approves the
story, and only then does it become an item in the Plane backlog. Every request keeps its **evidence**: the feedback
behind it, each with the customer's exact words.

<figure class="diagram">

```mermaid
flowchart TD
  accTitle: The chain of objects in René
  accDescr: A feedback item joins a theme when at least 4 items are alike; each theme gives one request, and a precise need that fits no theme gives a request of its own. Each request keeps its evidence, one verbatim quote per feedback item. René drafts a story from a request; the PO approves it, and only then is a backlog item created in Plane.
  feedback[Feedback item<br/>a customer's message]
  theme[Theme<br/>grouped by code]
  request[Request<br/>matched to the backlog]
  evidence[Evidence<br/>a verbatim quote each]
  subgraph toplane [Nothing in Plane without the PO]
    direction LR
    story[Story<br/>drafted by René]
    approve[The PO approves]
    plane[Backlog item<br/>in Plane]
    story --> approve --> plane
  end
  feedback -- 4 alike or more --> theme
  theme -- one each --> request
  feedback -. isolated need .-> request
  feedback --- evidence
  evidence --- request
  request --> toplane
  class feedback,evidence src
  class theme,request,story step
  class approve po
  class plane ext
```

<figcaption>The chain the screens follow: feedback, theme, request, story, Plane, with the evidence kept on every request.</figcaption>
</figure>

## The building blocks

The words a PO meets in René, in plain terms. The interface names are in French, with the English interface's name
in italics.

- **Feedback** (« Retour », *Feedback*): one message from one of the four channels: an e-mail to support, an
  Intake ticket, a comment on a backlog item, an in-app comment. The customer's words are kept as they are. On the
  same row, René stores its **reading** of the message: its kind (bug, feature request, usability, question,
  praise, churn risk), its urgency from 1 to 3, its sentiment, its language, the needs it expresses and one key quote,
  copied word for word from the text and checked by code. A message that tries to give instructions to an AI is
  flagged ([Trust and security](/legacy/product/trust/)).
- **Theme** (« Thème », *Theme*): feedback items that say the same thing. **Code** groups them, not the model: two
  groups join while the average cosine distance between their items stays at most 0.395, and a group becomes a
  theme only with at least 4 items. Smaller groups stay outside the themes. The **model** then names each theme and
  writes its summary and its user problem. New feedback joins an existing theme by the same rule
  ([Understand](/legacy/product/understand/#themes-built)).
- **Request** (« Demande », *Request*): one need the team could build or fix, and the object everything else hangs
  on. There is one per theme. A precise need that fits no theme gets a request of its own, so a single loud voice is
  not lost; the screens tag it « signal isolé » (*single signal*). Each request is matched against the Plane backlog:
  it either points to an existing backlog item or is not in the backlog yet. Its kind is **feature** or **bug**: a
  theme made mostly of bug reports gives a bug.
- **Evidence** (« Preuves », *Evidence*): the link between a request and each feedback item that backs it, with the
  quote kept for that item: the customer's own words. A feedback item backs one request at most, so Reach never
  counts it twice. A flagged item stays in the evidence but its quote is never shown.
- **Score**: a request's place in the ranking, computed by **code**: RICE, MoSCoW and value/effort. The model only
  judges the Impact level and proposes a MoSCoW ceiling; code checks every number and applies the sprint's capacity
  ([Prioritize](/legacy/product/prioritize/)). **A bug is never ranked**: code gives it a severity from S1 to S3 from its
  reports, and it goes to triage.
- **Story** (« Story », *Story*): a user story René drafts from a feature request and its evidence: a persona taken
  from the evidence, the three-part sentence, Gherkin acceptance criteria. It goes through an INVEST critique and up
  to two revisions, and gets an estimate in points against stories already estimated. It stays a draft until the PO
  approves it; only then is it sent to Plane, as a backlog item ([Formalize](/legacy/product/formalize/)).
- **Run** (« run »): one pass of the agent, numbered: an analysis, a prioritization, a story. Everything the model
  wrote carries the run that wrote it, in a chip such as « René · gemma-4 · run #n ».

## The screens

The interface is in French by default, with an English version. The main navigation has six pages and follows the
chain, in the order the pipeline runs it: **Tableau de bord · Flux · Analyse · Demandes · Priorisation · Stories**
(in the English interface: *Dashboard · Flux · Analysis · Requests · Prioritization · Stories*). Settings and the
system status are not part of the chain: they sit in the header, the gear for **Réglages** (*Settings*), the model
badge for **État du système** (*System status*). René, the assistant, is a window on every screen
([the assistant](/legacy/product/assistant/)).

**One question per page.** Each page of the navigation answers one question the PO asks, and holds only what
answers it:

| Page | Question | What it holds |
|---|---|---|
| **Tableau de bord** (*Dashboard*), `/` | « Qu'est-ce qui m'attend aujourd'hui ? » (*What needs me today?*) | Five count tiles, « À traiter » (*To handle*), « Ce qui monte » (*What is rising*), « Qui parle » (*Who is speaking*), René's status on one line |
| **Flux**, `/flux` | Where did this feedback go, and who is behind this backlog item? | Every feedback item beside the Plane backlog, the links between them |
| **Analyse** (*Analysis*), `/analyse` | « Qu'est-ce que René a compris ? » (*What did René understand?*) | The themes, one card each; what formed no theme, in « Hors thème » (*No theme*) |
| **Demandes** (*Requests*), `/demandes` | « Quels besoins existent ? » (*What needs exist?*) | Every request, features and bugs, in one table |
| **Priorisation** (*Prioritization*), `/priorisation` | « Dans quel ordre ? » (*In what order?*) | The ranking of the features; the bug triage, apart |
| **Stories**, `/stories` | Which story goes to Plane? | The drafts to review, edit and approve, and the stories sent or rejected |

Every page opens with a title that names what it shows and one or two sentences that say who does what (René, the
code, the PO) and what to do there.

| Page | Address | What it says at the top |
|---|---|---|
| **Tableau de bord** (*Dashboard*) | `/` | « Ce qui vous attend aujourd'hui. Le code compte les retours, trie les bugs et repère ce qui monte ; René lit chaque retour et rédige les thèmes, les demandes et les stories. Ouvrez une ligne pour l'aperçu. » (*What needs you today. Code counts the feedback, triages the bugs and spots what is rising; René reads every feedback item and writes the themes, the requests and the stories. Open a line for a preview.*) |
| **Flux** | `/flux` | « Les retours clients à gauche, à mesure qu'ils arrivent, avec la lecture de René ; le backlog Plane à droite. Cliquez un retour pour l'ouvrir dans le panneau et voir où il a mené, ou un élément du backlog pour ne garder que les retours derrière lui. » (*Customer feedback on the left as it arrives, with René's reading; the Plane backlog on the right. Click a feedback item to open it in the panel and see where it led, or a backlog item to keep only the feedback behind it.*) |
| **Analyse** (*Analysis*) | `/analyse` | « Ce que René a compris des retours. René lit chaque retour, le code regroupe ceux qui disent la même chose, René nomme chaque groupe ; ce qui ne forme aucun thème est dans « Hors thème ». Cliquez un thème pour l'aperçu, ↗ pour sa page. » (*What René understood of the feedback. René reads every feedback item, code groups the ones that say the same thing, René names each group; what forms no theme is under "No theme". Click a theme for a preview, ↗ for its page.*) |
| **Demandes** (*Requests*) | `/demandes` | « Toutes les demandes rédigées par René : jusqu'à deux par thème, une fonctionnalité et un bug (quand ses signalements viennent d'assez de comptes, règle du code), ou une par besoin isolé. Leur ordre se décide dans Priorisation. Cliquez une demande pour l'aperçu, ↗ pour sa page. » (*Every request René wrote: up to two per theme, a feature and a bug (when its reports come from enough accounts, a code rule), or one per isolated need. Their order is decided in Prioritization. Click a request for a preview, ↗ for its page.*) |
| **Priorisation** (*Prioritization*) | `/priorisation` | « Dans quel ordre construire. Le code classe les fonctionnalités (RICE, MoSCoW, valeur/effort) ; René juge l'Impact, et la taille quand le backlog n'en donne pas. Les bugs ne sont jamais classés : le code les trie par gravité. Cliquez une demande pour l'aperçu, ↗ pour sa page. » (*In what order to build. Code ranks the features (RICE, MoSCoW, value/effort); René judges Impact, and size when the backlog gives none. Bugs are never ranked: code triages them by severity. Click a request for a preview, ↗ for its page.*) |
| **Stories** (title « User stories ») | `/stories` | « Rédigées par René à partir d'une demande, vérifiées INVEST et estimées. Relisez, corrigez les mots, validez : rien ne part dans Plane sans votre validation. » (*Drafted by René from a request, checked against INVEST and estimated. Review, fix the words, approve: nothing goes to Plane without your approval.*) |
| **Réglages** (*Settings*), the gear | `/reglages` | « Le modèle qui répond et le stockage utilisé. Un changement s'applique tout de suite, sans redémarrage, jusqu'au prochain redémarrage de l'API. » (*The model that answers and the storage in use. A change applies at once, without a restart, until the API restarts.*) |
| **État du système** (*System status*), the model badge | `/etat` | « Les services dont René dépend, vérifiés toutes les 15 secondes. Si un écran ne répond plus, voyez ici quel service est en cause. » (*The services René depends on, checked every 15 seconds. When a screen stops answering, see here which service is at fault.*) |

The older addresses still work, moved for good (HTTP 308), each straight to its page, the rest of the address kept:
`/insights` and `/themes` lead to `/analyse` (`/themes?theme=3` opens `/analyse?theme=3`), `/themes/3` to
`/analyse/themes/3`, and the old ranking tabs of Demandes to Priorisation (`/demandes?tab=bugs` opens
`/priorisation?tab=bugs`). `/demandes?request=12` stays on Demandes, the request's panel open.

### Tableau de bord (*Dashboard*)

What needs the PO today, from top to bottom ([below](#the-dashboard-what-needs-the-po-today)):

- the window « Depuis votre dernière visite » (*Since your last visit*) and the « Envoyer le digest » (*Send the
  digest*) button;
- **five small tiles**, one count and one line each, each a link to its page: new feedback and from how many
  accounts (to Flux), themes and how many are rising (to Analyse), bugs and how many are blocking (to Priorisation's
  bug triage), requests and how many are ranked (to Demandes), stories and how many wait for review (to Stories);
- **« À traiter »** (*To handle*): one line per item, in an order fixed by code: the S1 bugs, the rising themes, the
  stories waiting for the PO's review, then the S2 bugs, which fill the list up to six lines (the first three groups
  are always shown whole). Each line opens the side panel: a bug opens its request, a theme the theme, a story the
  story. Links to see all the bugs, themes and stories follow;
- **« Ce qui monte »** (*What is rising*): at most five themes with more feedback in the last 14 days than in the 14
  before, the largest rise first (ties: the most recent feedback first, then the lower id, so the order never moves
  between two loads of the same data), each with its bars over 8 weeks; a click opens the theme's panel;
- **« Qui parle »** (*Who is speaking*): the window's feedback by channel as one stacked bar, and the five most
  active accounts;
- **René's status**, one quiet line at the bottom: the last analysis run, the last prioritization run, the active
  model.

The global view that used to open the Thèmes page (its summary line and « À regarder », *Look at first*) lives
here now.

### Flux

Every feedback item on the left, the Plane backlog on the right: pick one side to see what it leads to, or what is
behind it ([Flux](/legacy/product/flux/)). A feedback item opens in the side panel, over the backlog column; its row stays
highlighted.

### Analyse (*Analysis*)

What René understood of the feedback. Two tabs, the choice kept in the address (`?tab=hors-theme`):

- **« Thèmes »** (*Themes*, the default): one compact card per theme, largest first: its name and user problem (the
  model's), its number of feedback items, accounts and channels, an 8-week sparkline, its sentiment and its badges:
  « En hausse » (*Rising*), the state of its request (« Déjà au backlog : CAD-7 », *Already in the backlog: CAD-7*;
  « Pas encore au backlog », *Not in the backlog yet*; or a bug's severity, « Bug · S1 »), and the count of flagged
  feedback. The theme's name opens it in the side panel, its request's title opens the request; « Voir les n
  retours » (*See the n feedback items*) opens the theme's panel at its feedback. Below the cards, « 9 demandes hors
  thème → » (*9 requests outside any theme*) opens the other tab.
- **« Hors thème »** (*No theme*): what the grouping left alone, stated plainly. First the feedback in no theme, as
  the API counts it (today « 88 retours sur 486 ne sont dans aucun thème », *88 of 486 feedback items are in no
  theme*): too isolated, or too different from the others; they stay in the Flux. Then the requests no theme carries,
  tagged « signal isolé » (*single signal*), 9 today: written by René like the others, and ranked with them in
  Priorisation.

The page holds the themes only: the global view and what to look at first are on the dashboard. The « Injecter un
signal » button for the live demo sits in its header ([Understand](/legacy/product/understand/#-injecter-un-signal--customers-writing-live-built)).

### Demandes (*Requests*)

What needs exist: the catalogue of **every** request, both kinds, one compact table row each (41 today: 30 features,
11 bugs). A theme gives up to two requests, one **feature** and one **bug**, and an isolated need one feature
request; René writes their titles, code decides which feedback backs which: a theme's bug reports make a bug request
of their own from two distinct accounts, or when the theme holds nothing else
([Two requests per theme](/legacy/product/prioritize/#two-requests-per-theme)).

- **Filter and search.** « Toutes · Fonctionnalités · Bugs » (*All · Features · Bugs*), kept in the address
  (`?kind=feature`, `?kind=bug`), and a search over the request titles and theme names (every word must match,
  accents ignored).
- **Order, by code.** The most accounts behind the request first, then the most evidence, then the lower id, so two
  loads of the same data always list it the same way. No rank here: the order of work is decided in Priorisation.
- **One row.** The kind (« Bug · S1 », *S2* or *S3* from the triage, or « Fonctionnalité », *Feature*); the title,
  written by René (violet), with its theme (a click opens the theme's panel) or « signal isolé » (*single signal*);
  the accounts behind it (distinct accounts in its evidence, counted in SQL, returned by `GET /requests` as
  `accounts`); its evidence count; where it stands in the backlog (« Au backlog : CAD-7 », *In the backlog: CAD-7*,
  including the item a story sent to Plane created, or « Pas encore au backlog », *Not in the backlog yet*); its
  stories; and its rank, « n° 3 » (*No. 3*), when it is ranked, which leads to Priorisation. A bug shows no rank:
  it is triaged, never ranked.
- A click on the title opens the request in the side panel (`?request=12`); ↗ opens its full page,
  `/demandes/[id]`.

### Priorisation (*Prioritization*)

In what order to build. Code ranks the features (René judges Impact, and size when the backlog gives none); code
triages the bugs by severity. Two tabs, the choice kept in the address (`?tab=bugs`):

- **« Classement »** (*Ranking*, the default): the ranked feature requests under a strategy lens and the sprint's
  capacity, in three frameworks (RICE, MoSCoW, value/effort). Impact and Effort are corrected inline; « Pourquoi ? »
  (*Why?*) opens the request's panel at the model's explanation, the detail of each factor and the PO's corrections.
  A correction re-ranks at once and is marked « PO »; it can be cleared. « Relancer l'analyse des priorités »
  (*Re-run the priority analysis*) shows the run live and reloads the ranking when it ends. Below the ranking, the
  requests not ranked yet, each with its reason. A request no theme carries is tagged « signal isolé » (*single
  signal*). Each title opens the request in the side panel.
- **« Bugs · triage »**: the bugs, which the ranking never takes, most severe first, each with its severity badge
  (« Bug · S1 ») and the facts behind it ([bug triage](/legacy/product/understand/#bug-triage-built)).

Both tabs stay loaded, so a lens or a trial capacity survives a look at the bugs. The ranking used to be a tab of
the Demandes page, and `/priorisation` led there; the old ranking addresses now lead here.

### Stories

The stories in tabs, what waits for the PO first: « En attente » (*Waiting*), « Envoyées » (*Sent*), « Rejetées »
(*Rejected*), « Toutes » (*All*). Pick a request and « Rédiger la story » (*Draft the story*): the draft, its INVEST
critique and its estimate, 3 to 7 model calls, about a minute on the local model. Edit the words (title, the
three-part sentence, 2 to 6 acceptance criteria, out of scope, dependencies, open questions), then « Valider et
envoyer dans Plane » (*Approve and send to Plane*), « Régénérer » (*Regenerate*) or « Rejeter » (*Reject*). Bugs are
listed but cannot be drafted. The persona and the evidence are shown but cannot be edited. A sent story shows
« Envoyée dans Plane : CAD-185 » (*Sent to Plane: CAD-185*). `/stories?story=1` opens a story in the editor,
`/stories?draft=1` picks a request for a new draft.

### One side panel, one page per object

A click on an object in a list opens it in **the side panel**, on the right, without leaving the page: a feedback
item, a theme, a request or a story; on Analyse the whole theme card opens it. The panel is a condensed view of the
object, with its chain on top. Its header gives the object's name as René wrote it, and under it its reference
(« Thème #1 », *Theme #1*) with a button that copies it, to paste into René's chat; « ↗ » opens the full page in a
new browser tab (a feedback item has none), and « ✕ » or Esc closes the panel; focus returns to the row that opened it. A link inside the panel (a step of the chain, a request, a
story) replaces its content, and « ← » walks back through what the panel showed. The open object is in the address,
one at a time: `?feedback=397`, `?theme=1`, `?request=1`, `?story=1`. Reload, back and forward and a shared link
reopen it. On Stories, `?story=` belongs to the page: it opens the story in the editor.

A theme and a request also have their own page, where the links to other objects open the panel:

- **`/analyse/themes/[id]`, a theme**: its name and summary (the model's, with the run that named it), the user problem,
  its figures as on its card, the request it led to (with a link to that request's evidence), its quotes, a
  « Retours signalés » (*Flagged feedback*) block for the messages addressed to an AI (never quoted: « Voir le
  message », *See the message*, opens the whole message in the panel), then all its feedback.
- **`/demandes/[id]`, a request**: its title and description (the model's), its kind, a bug's severity, « signal
  isolé » when no theme carries it; its **priority**: its rank and RICE factors as the ranking shows them, with
  « Pourquoi ? », or why it is not ranked yet, or, for a bug, its severity and its facts, never a rank; where it
  stands in the backlog (the matched item, or the item its approved story created); its stories with their Plane
  refs; then all its evidence. Its panel shows the same, with « Pourquoi ce rang ? » inline and its five newest
  pieces of evidence.

**The chain breadcrumb.** At the top of every object view, a line shows where the object sits: « Retour #397 ›
Thème … › Demande #1 › Story #1 › CAD-185 » (*Feedback #397 › Theme … › Request #1 › Story #1 › CAD-185*). Each step
is a link: the feedback item, the theme, the request and the story open in the side panel, the backlog item in
Plane. A step the object does not have is left out. With several stories, the line goes
through the newest one sent to Plane; the request's page lists them all.

**The evidence panel.** On a request's page, « Preuves » (*Evidence*) lists **every** feedback item behind the
request, newest first, 20 at a time with the total (« 1–20 sur 53 », *1–20 of 53*). Each row shows the quote kept
for it (the customer's words, never violet), its channel, its date, its account (a company and its segment, never
a person) and « #id », which opens the feedback. A flagged row shows « Retour signalé » (*Flagged feedback*) and no
text: its words were addressed to an AI. Elsewhere, a count such as « 53 retours à l'appui » (*53 supporting
feedback*) links to this panel.

**One feedback view.** A feedback item looks the same wherever it opens, in the side panel on every page. From top
to bottom: the chain, the customer's whole message, « Lecture de René » (*René's reading*), « Où il a mené » (*Where
it led*: its theme and its request, each opening in the panel, with the request's rank or severity), the account
and the source ([what it shows](/legacy/product/understand/#one-feedback-item-opened-what-rené-read-where-it-led-built)).
The reading is « ce que le modèle a compris de ce retour » (*what the model understood from this feedback*): one
summary line composed by code from its fields (« Demande de fonctionnalité · urgence 2/3 · ton négatif — demande :
Export PDF du Gantt complet »), then three groups, « Ce que c'est » (*What it is*: kind, urgency, sentiment,
language), « Ce qui est demandé » (*What is asked*: the needs it read) and « La phrase clé » (*The key sentence*),
and a muted line: « Sert au regroupement en thèmes et au rapprochement avec le backlog. » (*Used to group feedback
into themes and to match it with the backlog.*). A flagged message keeps its warning and is never quoted.

### How to read the screens

One colour tells the PO who did what. **Violet is the model**: a theme's name, a request's title, an explanation, an
Impact level, a story draft, René's answers and René's reading of a feedback item carry a violet accent and a chip
« René · gemma-4 · run #n » that opens the provider, the model, the prompts, the run and its date. **Neutral is code**:
counts, Reach, RICE, ranks and dates, sometimes tagged « calculé » (*computed*). **Customer text is never violet**:
it is data. Why, and what the API returns behind the chip: [Trust and security](/legacy/product/trust/#what-the-model-wrote-shown-in-violet).

A request's rank reads « n° 3 » (*No. 3*), never « #3 »: « #n » is kept for ids, as in « Retour #397 » or
« Demande #1 ».

## The dashboard: what needs the PO today

The first thing Camille reads on Monday is not a page of totals but what is **new** and what **needs her**. The
Tableau de bord (*Dashboard*) opens on « Depuis votre dernière visite » (*Since your last visit*), the week before
the demo clock (the last visit is fixed at 7 days before it, there is no visit table), then answers one question,
« Qu'est-ce qui m'attend aujourd'hui ? » (*What needs me today?*).

Its blocks are listed [above](#tableau-de-bord-dashboard): the tiles, « À traiter » (*To handle*), « Ce qui
monte » (*What is rising*), « Qui parle » (*Who is speaking*), where the feedback flagged as instructions addressed
to an AI is counted apart, and René's status. Each count is one click from the objects behind it.

Every number is the API's (`GET /home/since`, `/insights/summary`, `/requests`, `/stories`, `/themes`), shown as
given; code orders the lists; no model is called to draw the page.

Measured on the golden state, with no model call: 27 Nov → 4 Dec, 46 new feedback items (e-mail 19, Intake 13,
comments 7, in-app 7) from 31 accounts, none flagged, no new theme, one rising theme (the Gantt PDF export, 23
against 9), the Android bug S1 (6 accounts, first reported 12 Nov) and the webhooks bug S2 (3 accounts, 24 Oct).

**The weekly digest.** « Envoyer le digest » (*Send the digest*) sends the same news as a French e-mail, through
Mailpit, to a fictional `.test` address, never the support inbox, so it is never read back as feedback. Subject, for
example: « René · depuis le 27 nov. 2026 : 46 retours, 0 nouveau thème, 2 bugs S1/S2 ».

- **Written by code, not by the model**: counts, titles and links, from the same computation as the dashboard
  (`GET /home/since`, `POST /digest/send`), so the mail never disagrees with the screen. Nothing in it needs judgment,
  and code cannot invent a number. Its footer links follow the navigation: Analyse (`/analyse`), Demandes,
  Priorisation, « Bugs S1 et S2 » (`/priorisation?tab=bugs`) and User stories.
- **No customer text**: a flagged item appears as a count, never as words; no author, no customer e-mail; every
  value is escaped.
- **No "time saved" figure and no ranking change on the dashboard**: we cannot measure time saved, so we do not
  show one.


## The application shell

Every screen is displayed in the same shell, **in French by default, or in English**:

- **the header** carries the product name, the navigation (Tableau de bord · Flux · Analyse · Demandes ·
  Priorisation · Stories), the **model badge**, the **gear** that opens Settings, a **language menu** (Français,
  English) and a **theme menu** (light, dark, or the system's, the default). Below 1024 px wide, the navigation folds into a menu. Both choices
  are remembered in the browser from one visit to the next, and the page opens in the right theme with no flash.
  The language only affects the interface: content generated from customer feedback (themes, stories, rationales)
  stays in French, like the feedback itself. In both themes the screen stays black, white and grey; the one colour
  of its own is the violet of what the model wrote ([provenance](/legacy/product/trust/#what-the-model-wrote-shown-in-violet));
- **the model badge** says which model is answering, for example
  « Modèle : Local · gemma-4-26b-a4b-qat » (*Model: …* in English). The badge refreshes itself every 30 seconds. It
  turns red if the active model does not respond (« injoignable », « mal configuré », « modèle absent »: unreachable,
  misconfigured, model missing), and purple in **Replay** mode (the answers come from recordings, no model is called).
  A click opens the system status; the model itself is switched in Settings;
- **Settings** (`/reglages`) switches the active model (local, cloud, replay; the cloud stays locked until
  pseudonymization exists) and the storage (S3 or a local folder), at once and without a restart, and sums up the
  health of the services;
- the developer console stays reachable through a discreet link at the bottom of the page.

## System status

The **System status** page (`/etat`) answers the question "is everything working?" without jargon:

- an overall status: *Tout fonctionne* (*All systems working* in the English UI), *Fonctionnement dégradé*
  (*Degraded*: a service responds poorly or an optional service is stopped) or *Service indisponible* (*Unavailable*:
  a required service does not respond);
- one row per checked service (database, storage, mail, Plane, models), with its status, whether it is required or
  optional, its response time and a plain-language detail;
- the time of the **last check**, an automatic refresh every 15 seconds and a *Vérifier maintenant* (*Check now*)
  button.

When the system is unavailable, the API still answers with the full detail: the page then shows that detail rather
than an error. If the API itself does not respond, the page says so plainly and retries on its own. Each service's
name follows the chosen language; the detail returned by the API stays in French.
## What is built today

- **The foundations**: the [stack](/legacy/foundations/stack/), the [LLM layer](/legacy/foundations/llm/),
  [storage](/legacy/foundations/storage/), the [data layer](/legacy/foundations/data/) and the
  [dataset](/legacy/foundations/dataset/).
- **[Understand](/legacy/product/understand/)**: collection from the four channels, extraction by the model and grouping
  into themes (new feedback joins the existing themes, rising themes are flagged), then one request per need,
  matched against the Plane backlog; bug requests get a severity (S1 to S3), computed when read (`GET /triage`).
- **[Prioritize](/legacy/product/prioritize/)**: the RICE, value/effort and MoSCoW computation in code, and the model steps
  (Impact, MoSCoW proposal, explanation).
- **[Formalize](/legacy/product/formalize/)**: the story draft, its INVEST critique and revisions, its relative estimate,
  the PO's approval and the push to Plane, checked on the running stack (exactly one backlog item created in Plane).
- **The interface**: the application shell, the model badge, Settings, the system status, the six pages of the
  navigation (the dashboard, the [Flux](/legacy/product/flux/) page with every feedback item beside the Plane backlog,
  Analyse, Demandes, Priorisation and Stories), a page per theme and per request with the chain breadcrumb and the
  evidence panel, and the [assistant](/legacy/product/assistant/) window.

Today these blocks are run from the screens, the API or the command line. A first complete end-to-end run, from
collection to the backlog item in Plane, passed on the local model ([the first gate](/legacy/approach/path/#the-first-gate-local-only-for-now)).
Still to come: the same run on the cloud model.
