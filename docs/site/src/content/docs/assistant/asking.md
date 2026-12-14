---
title: "Asking René"
description: "How to ask René about the data and the method, what he reads, and how an answer is built and checked."
sidebar:
  order: 30
---

René answers questions about Cadenza's feedback, requests, themes, plan, stories and backlog, and about how his own method and the app work. This page is for the PO and for anyone who wants to know where an answer comes from: how to say what the question is about, what René reads before he answers, how a reply is checked before it is shown, and what he does when a question is ambiguous. A **thread** is one conversation; the window is described on [The chat window](/assistant/window/).

## The subject bar

Above the composer, the **subject bar** (« Sujet ») names the one object the conversation is about: a feedback (« Retour »), a request (« Demande »), a theme (« Thème »), a story (« Story »), a backlog item (« Backlog »), an account (« Compte »), a run (« Traitement »), a wiki section (« Wiki »), a documentation section (« Doc ») or a product module (« Module »). René reads the subject first, so a short question such as « pourquoi est-elle à ce rang ? » is understood.

The subject follows the screen and the PO's own choices; René never changes it. It changes when the PO opens an object in the side panel while the conversation runs, writes a key in a message, mentions an object with `@`, chooses the object on screen, or removes it. No skill holds or locks it.

- A chip with the object's key and title shows the subject. « Ne plus parler de « … » » (its ✕) removes it, also while René is answering: the removal is written when the answer ends.
- When an object is open on screen (in the side panel or on its own page) and is not the subject, a second, dashed chip marks it « À l'écran » (On screen). Clicking it makes that object the subject (« Parler de « … », ouvert à l'écran »). Its ✕, « Ne plus envoyer « … » avec vos messages, jusqu'au prochain objet ouvert », stops René from receiving it with the messages, until another object is opened. Closing the panel clears « À l'écran »; the subject stays until its ✕.
- Under a message of the PO, « depuis » (from) names the object that was open on screen when the message was sent.
- When the subject cannot be changed, the bar says « Le sujet n'a pas pu être changé. »

The rules of the subject and of the other turn-by-turn behaviours are summarized on [René and you, on the same objects](/assistant/working-together/).

## Mentioning an object

Typing `@` in the composer opens the **picker** of objects to cite. Type a few letters of a title or a number after the `@` and the list narrows: each row shows the object's key and title, its kind (« Fonctionnalité » or « Bug » for a request) and its counts (feedback, requests). Code finds the objects, not the model.

| Key | What it does |
|---|---|
| <kbd>↑</kbd> <kbd>↓</kbd> | Move through the rows. |
| <kbd>Enter</kbd> or <kbd>Tab</kbd> | Insert the object's key in place of the `@…` and make it the subject (in a conversation already started at once; in a new one when the message is sent). |
| <kbd>Esc</kbd> | Close the list until that `@` is gone. |

The list is named « Objets à citer ». While it searches it says « Recherche… », with no match « Aucun objet ne correspond. », and if the search fails « La recherche ne répond pas. » Its footer reads « ↑ ↓ pour choisir · Entrée ou Tab pour citer · Échap pour fermer ».

A key typed by hand works the same way: `REQ-<n>` for a request, `FB-<n>` a feedback, `TH-<n>` a theme, `US-<n>` a story, `CAD-<n>` a backlog item, `ACC-<n>` an account. A bare number such as « #<n> » is looked up by code in each kind; when it names several objects René asks which one (see [When a number is ambiguous](#when-a-number-is-ambiguous)).

## Starters

An empty thread shows « Pour commencer » (To start) with ready-made questions for the screen the PO is on, four at most, those of the selected object first. A click sends the question.

| Screen | Starters |
|---|---|
| « Tableau de bord » | « Quels sujets ressortent le plus des retours ? », « Quelles demandes sont en tête du classement ? », « Y a-t-il des bugs critiques ? » |
| « Analyse » | « Quels thèmes sont en forte hausse ? », « Que disent les grands comptes ? », « Quels retours ont été signalés comme suspects ? » |
| « Priorisation » | « Pourquoi la première demande est-elle en tête ? », « Quelles sont les cinq premières demandes en RICE ? », « Quels bugs sont classés à part ? » |
| « Stories » | « Rédige une story pour la demande en tête du classement », « Quels retours justifient la demande en tête ? » |
| « Flux » | « Quels sujets ressortent le plus des retours ? », « Y a-t-il des bugs critiques ? » |
| « Réglages » | « Quels sujets ressortent le plus des retours ? », « Quelles demandes sont en tête du classement ? » |
| « État du système » | « Quels sujets ressortent le plus des retours ? », « Y a-t-il des bugs critiques ? » |

When an object is selected, its starters come first. A feedback: « Quels autres retours disent la même chose que … ? ». A request: « Pourquoi la demande … est-elle à ce rang ? » and « Rédige une story pour la demande … ». A theme: « Résume le thème … et ses citations » and « Quels comptes parlent du thème … ? ». A story: « Où en est la story … ? ». The `…` stands for the object's key.

## What René reads

René does not know the data by heart: before each answer he calls tools that read it. In the thread the calls are folded into one line, « René consulte les données… · 2 outils » while they run and « René a utilisé 2 outils » afterwards (with the number refused, if any). Opening the line lists each call, with « en cours… » while it runs, its « Paramètres » (arguments), its number of results (« 3 résultats ») with the objects it found as chips (or « Aucun élément. »), and the « Filtres » it ran with, so a period or a theme carried over from the previous question is visible (for example « derniers 30 jours » or « poussés par René »). A refused call says « refusé ».

René reads through these tools. Each chip shows the call's label, never the tool's own name; the labels of the general tools say what they read, from their parameters.

| Chip | What René reads |
|---|---|
| « Lecture de fiches » | Objects by their keys, up to 8, kinds mixed: a request with its totals and accounts, a feedback with its needs, a theme with its requests, a story, a backlog item, an account, a wiki or documentation section, a module. |
| « Classement », « Triage des bugs », « Liste des demandes », « Liste des thèmes », « Liste des retours », « Besoins d'une demande », « Liste des stories », « Liste du backlog », « Liste des comptes clients », « Modules du produit » | A list of one kind, filtered and sorted by code with its true total: the ranking (RICE and MoSCoW), the bug triage by severity, rising themes, stories waiting for the PO, backlog items René pushed, accounts, modules. |
| « Comptage des retours », « Comptage des demandes », « Comptage des thèmes »… | A count by code, with the same filters, optionally split by a field. Every number in an answer comes from here or from a total. |
| « Recherche dans les retours », « Recherche dans les demandes », « Recherche dans les thèmes », « Recherche dans le backlog », « Recherche dans le wiki Cadenza », « Recherche dans la documentation de René » | A subject in one corpus: customer feedback (by meaning), requests and themes (by title words), the Plane backlog, Cadenza's wiki, or René's own documentation (this site). |
| « Lecture de la méthode » | René's method as the code applies it: a rule, a formula, thresholds, with a computed example. |
| « Activité de René » | What happened in René over a period: runs (when, how long, how they ended, what they produced) and actions (batches, plan adjustments, changes, stories, settings). |
| « Simulation du classement » | A what-if on the plan: a request with another Impact, Effort or MoSCoW, another lens or horizon. The code returns the cut line before and after and the requests that move; nothing is saved. |
| « Brouillon de story » | The story of a request ([Drafting a story in chat](/assistant/stories-from-chat/)). |
| « Fiche du bug » | The bug sheet of a bug request ([/story](/assistant/skill-story/)). |
| « Proposition de renommage », « Proposition de priorité », « Proposition de fusion », « Proposition de déplacement », « Proposition « Pas une demande » » and the other proposals | A change to decide on a card, in any turn that asks for a change ([Proposals](/assistant/proposals/)). |

In English the same chips read « Reading items », « Ranking », « Bug triage », « Request list », « Counting feedback », « Feedback search », « Reading the method », « René's activity », « Ranking simulation », « Story draft », « Priority proposal » and so on. A call without a label shows « Lecture des données » (Reading the data).

Two more labels can appear under a message. « trouvé par René » marks an object René read before thinking, because the PO named it: the model starts from that card. « Objets possibles » (Possible objects) heads the chips of a question code asked.

## How an answer is built and checked

Every message goes through the same steps. Code prepares and routes, the model reads and writes, code checks.

1. **Prepare.** Code reads the objects the PO named (keys, `@` mentions, the subject, the selection on screen), notes where the thread's proposals and stories stand, and adds a short digest of what happened since the last visit. It does so before any model call.
2. **Route.** A first, short call, the **router** (« read_intent »), reads what the PO wants and picks one of five intents. Code reads the message alone when a rule is enough, and calls the model only otherwise. The router sees only what the PO typed and what code wrote, never customer text.

   | Intent | What happens |
   |---|---|
   | `what_if` | The PO supposes a change to the plan (« et si cette demande passait en Must ? »). Code runs the ranking simulation with the arguments read here; nothing is saved. |
   | `docs` | The PO asks how René or the console works. Code searches the documentation with the message. |
   | `change` | The PO asks for a real change. The agent works with its proposal tools; code loads the skill that does it (a merge, a move or a deletion loads « Organiser les demandes »; a story to write, edit, set aside or delete loads « Rédiger les stories »), or opens the guided analysis for « analyse FB-<n> ». |
   | `question` | Anything else. René reads with tools. A question whose answer is the ranking itself or the bug triage makes code read that list first. |
   | `acknowledge` | The PO only says « ok » or « merci » after a card was decided. Code answers « C'est noté : … » from the change log, with no model. |

   An unsure read goes to the agent, never to an error.
3. **Read.** René calls tools, one per round, **up to 4 rounds** per message. An invalid call is retried once. When the rounds are used he writes the answer with what he found.
4. **Answer.** A separate call writes the answer in French, in a fixed structure, and cites the objects it used by key. When tools made a proposal card, code writes the first sentence (« Je vous propose de … »); the model only says why, and a text that denies the card or offers it again is refused. The text streams as a draft marked « Vérification… ».
5. **Check.** Code checks the answer before the PO reads it: every object it cites was actually read, every figure comes from a tool result or a total (René never counts or computes in his head), a key is not linked to another object, a drafted story is not rewritten, and René does not say he changed what no tool changed. A link to an object that was not read is removed (« 1 lien retiré (objet non lu) »).
6. **One retry.** If the check fails, the reasons are fed back to the model for one new attempt: « La première version n'a pas passé la vérification : René la corrige. »
7. **The code's fallback.** If the second attempt fails too, the PO gets a fallback written by code: « René n'a pas pu vérifier sa réponse : ses chiffres ou ses références ne venaient pas des données. Voici ce que les outils ont rendu. » followed by what the tools returned (« Ce que l'outil a rendu », « Ce que les 3 outils ont rendu »). When the problem is the question itself, code asks what the PO is looking for instead: « René n'a pas pu vérifier sa réponse : il vous demande plutôt ce que vous cherchez. »

<figure class="diagram">

```mermaid
sequenceDiagram
  accTitle: One turn of the chat
  accDescr: The PO sends a message. Code prepares the context. The router reads the intent and sends the turn to a simulation, a documentation search, a confirmation, the guided analysis or the agent. The agent reads with tools, at most 4 rounds, then writes the answer, after code's sentence that opens a proposal. Code checks it; if it fails, René retries once, and if it still fails code shows the tools' results.
  participant PO
  participant Code
  participant Router as Router (read_intent)
  participant Rene as René (model)
  participant Tools
  PO->>Code: message
  Code->>Code: prepare: named objects, screen, digest
  Code->>Router: what does the PO want
  Router-->>Code: what_if, docs, change, question or acknowledge
  alt what_if, docs or acknowledge
    Code->>Tools: simulation, docs search or change log
  else change or question
    loop up to 4 rounds
      Code->>Rene: context and tools
      Rene->>Tools: read
      Tools-->>Rene: results computed by code
    end
  end
  Code->>PO: Je vous propose de ... when a card was made
  Rene->>Code: answer with its references
  Code->>Code: check figures and references
  alt check fails
    Code->>Rene: reasons, one retry
    Rene->>Code: second answer
  end
  Code->>PO: checked answer, or the fallback
```

<figcaption>The model reads and writes; code prepares the context, routes the turn and decides whether the answer may be shown.</figcaption>
</figure>

**Evidence.** Each answer ends with « Sources (n) »: one chip per object it cites, grouped by kind, each opening the object (a feedback, a request, a theme or a story in the side panel, a backlog item in Plane, a run in the console, a wiki or documentation section in a new tab). A reference to an account has no page of its own and says so. A chip's tooltip names the action, for example « Ouvrir la demande REQ-<n> : ce que le classement range ».

## Method questions

René answers questions about how he works from two places: the method catalogue (`get_method`), which holds the rules as the code applies them with a computed example, and this documentation (`search` on the documentation corpus), which holds the screens, the buttons and the reasons. For a threshold or a formula he reads the catalogue first. He searches French first and English only when French finds nothing, so a question in French finds the page the PO reads. A question about how the app or the console works (a button, an action) goes to the documentation, never to the method catalogue. The generated catalogue is on [Method reference](/method/reference/).

## When a number is ambiguous

A bare number can name several objects: « #<n> » can be a feedback and a request. René does not guess. Code looks the number up in each kind and, when the thread, the subject and the screen do not settle it, asks without calling the model: « Le numéro <n> désigne plusieurs objets : [FB-<n>] (le retour) ou [REQ-<n>] (la demande) ? Écrivez la clé pour que je lise le bon. » The candidates are chips the PO can open. When the PO says « l'autre » (the other one) and no single object is meant, René asks the same way, or, with nothing to point at, « De quel autre objet parlez-vous ? Rien dans notre conversation ne le désigne encore : écrivez sa clé ou sélectionnez-le à l'écran. » A number that names nothing is told as such.

## The conversation budget

Each model call holds a bounded amount of text, so a long conversation stays fast and reliable: about 1,200 tokens of history (the oldest exchanges are left out, the newest kept), 400 for the subject's working set, 4,000 for this turn's tool results (the newest whole, older ones abridged to their figures, then to their keys) and 8,000 in total. The meter under the composer (« 1,8 k jetons ») shows the tokens of the last reply, with a ring that fills as the model's context window fills; its tooltip gives the window used and its size with a percentage. When the ring is nearly full, start a new conversation (« Nouvelle conversation ») to begin with an empty context. The tokens are counted by the model's provider, never estimated.

## Related

- [The chat window](/assistant/window/): sizes, history, notices and keyboard.
- [Proposals](/assistant/proposals/): changes René suggests.
- [Drafting a story in chat](/assistant/stories-from-chat/): asking for a story.
- [What René can and cannot do](/assistant/limits/): reads and writes, rounds, untrusted text.
- [Method reference](/method/reference/): the rules René reads with `get_method`.
- [The assistant graph](/core/assistant/): how a turn is built.
