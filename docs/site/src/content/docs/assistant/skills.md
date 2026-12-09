---
title: "Skills"
description: "What a skill is, how to start and leave one, and the three skills René offers."
sidebar:
  order: 60
---

A skill is a guided mode of René's chat that the Product Owner (PO) starts with a command. This page explains what a skill is, how to start it from the `/` menu or by typing, how to leave it, and lists the three skills: `/analyser`, `/organiser` and `/point`.

## What a skill is

A skill is a method René follows, step by step, with a narrower set of tools than in a free conversation. Each skill has a command, a French title, a one-line description and a short list of the tools it may use. While a skill is active, René uses only those tools and follows its method until the PO leaves it.

Only the PO starts a skill. The command must be at the start of the PO's own message: René never starts a skill himself, and a customer's text, even one that contains « /organiser », cannot start one. A word that begins with a slash but names no skill is plain text.

## Starting a skill

There are two ways to start a skill.

- **Type the command** at the start of a message, optionally followed by an object: `/organiser` followed by a request, then send the message as usual.
- **Pick it from the `/` menu.** When the message box holds only a slash and the start of a command (`/` or `/o`), the menu « Compétences » (Skills) opens above the box. Each row shows the command, the skill's French title and its description. The keys are <kbd>↑</kbd> <kbd>↓</kbd> to choose, <kbd>Enter</kbd> or <kbd>Tab</kbd> to insert the command, <kbd>Esc</kbd> to close; the menu says it as « ↑ ↓ pour choisir · Entrée ou Tab pour insérer · Échap pour fermer ». Choosing a skill writes its command and a space into the message box; the PO may add an object, then sends.

The menu says « Aucune compétence ne correspond. » (No skill matches.) when the typed letters match no command, and « La liste des compétences ne répond pas. » (The list of skills is not responding.) when it cannot be loaded.

## The skill bar

While a skill is active, a bar above the message box shows the skill's title and command, for example « Organiser les demandes · /organiser », with a « Quitter » (Leave) button. Hovering the bar says: René follows this skill's method, with its tools only, until the PO leaves it. The screen-reader label of the bar is « Compétence en cours » (Skill in progress).

« Quitter » ends the skill and René returns to his usual tools. The button waits while René is answering; if the skill cannot be left, the window says « La compétence n'a pas pu être quittée : réessayez une fois la réponse terminée. » (The skill could not be left: try again once the answer is finished.) Leaving `/analyser` does not discard the guided analysis session: it stays where it is and `/analyser` (or « Reprendre l'analyse » on Flux) resumes it.

## The three skills

| Command | Title | What it does | Tools it may use |
|---|---|---|---|
| `/analyser` | « Analyser les retours » | Walks through feedback not yet read, one at a time, and proposes where each need goes; the PO decides each proposal. See [/analyser](/assistant/skill-analyser/). | Read tools only: get_items, list_items, search |
| `/organiser` | « Organiser les demandes » | Looks at a request or a theme's requests and proposes one change at a time: merge, move, rename or « Pas une demande ». See [/organiser](/assistant/skill-organiser/). | get_items, list_items, search, and the proposal tools: propose_rename, propose_merge, propose_move, propose_delete |
| `/point` | « Point du jour » | Three short paragraphs: what changed since the PO's last visit, what waits for a decision, what to watch. See [/point](/assistant/skill-point/). | get_activity, list_items, count_items, get_items |

While René works, each call shows in the thread as a chip under its label ([What René reads](/assistant/asking/)). The proposal tools appear only when proposals are enabled on the deployment; without them `/organiser` can read but cannot propose.

## Related

- [/analyser](/assistant/skill-analyser/): the guided analysis in chat.
- [/organiser](/assistant/skill-organiser/): tidying requests and themes.
- [/point](/assistant/skill-point/): the catch-up.
- [Proposals](/assistant/proposals/): the card René shows and how « oui » and « non » work.
- [What René can and cannot do](/assistant/limits/): the limits that hold inside and outside a skill.
