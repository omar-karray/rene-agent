---
title: "Skills"
description: "What a skill is, how to start, change and leave one, and the four skills René offers."
sidebar:
  order: 60
---

A skill is a guided mode of René's chat. This page explains what a skill is, how it starts (by a command, from the chip under the composer, or by René's code when the PO clearly asks for what it does), how it ends, and lists the four skills: `/analyser`, `/organiser`, `/point` and `/story`.

## What a skill is

A skill is a method René follows, step by step, with tools **added** to his base actions. Each skill has a command, a French title, a one-line description and a list of tools. The base actions are always there, in a skill or not: a rename, a priority, placing a need, a new request, taking a feedback out of the analysis or back in. A skill adds its own: a merge, a story edit, a bug's severity.

**No skill refuses an ask.** When the PO asks for something another skill does, René proposes it, and code loads the right skill. For example, in « Point du jour » the PO asks to merge two requests: René proposes the merge and « Organiser les demandes » loads.

## Starting a skill

- **Type the command** at the start of a message, optionally followed by an object: `/organiser REQ-<n>`. A bare command with only keys after it makes René say what he sees and which change he would propose, and ask; nothing is proposed before the PO answers.
- **Pick it from the `/` menu.** When the message box holds only a slash and the start of a command (`/` or `/o`), the menu « Compétences » (Skills) opens above the box. Each row shows the command, the skill's French title and its description. The keys are <kbd>↑</kbd> <kbd>↓</kbd> to choose, <kbd>Enter</kbd> or <kbd>Tab</kbd> to insert the command, <kbd>Esc</kbd> to close. The menu says « Aucune compétence ne correspond. » when the typed letters match no command, and « La liste des compétences ne répond pas. » when it cannot be loaded.
- **Use the chip.** Under the composer, the **skill chip** reads « Compétence ▾ » when none is active, else the active skill's title. Its menu, « Compétence de René », lists the skills and « Quitter » (Leave).
- **Let code load it.** On a clear ask, code loads the right skill: a merge, a move or a deletion of a request, a theme operation, or « fais le ménage » loads « Organiser les demandes »; a story to write, edit, set aside or delete loads « Rédiger les stories »; « analyse FB-<n> » opens the guided analysis. The chip shows the change; no line is written in the thread.

Only the PO's own message starts a skill. A customer's text, even one that contains « /organiser », never does. A word that begins with a slash but names no skill is plain text.

## The skill chip

The chip shows the thread's skill. Its tooltip says: with a skill, René follows its method, with its tools on top of the base actions; he changes skill on a clear ask; « Quitter » leaves it. Without a skill, he answers with his base actions.

« Quitter » ends the skill and René goes back to his base actions. The chip waits while René is answering (« Une réponse est en cours : vous changerez de compétence une fois qu'elle sera finie. »). If a change fails, the chip says why: « La compétence n'a pas changé : une réponse était en cours. Réessayez quand elle sera finie. », « La compétence n'a pas changé : elle n'est plus proposée. » or « La compétence n'a pas changé. Réessayez dans un instant. »

A skill also **ends by itself** on its own end event: « Analyser les retours » when the analysis is done or stopped, « Rédiger les stories » when the story or the sheet is sent, set aside or deleted. Leaving `/analyser` does not discard the guided analysis session: it stays where it is and `/analyser` resumes it.

## The four skills

| Command | Title | What it does | What it can propose on top of the base actions |
|---|---|---|---|
| `/analyser` | « Analyser les retours » | Walks through feedback not yet read, one at a time, in two steps: the needs, then where each goes. The PO decides on the cards. See [/analyser](/assistant/skill-analyser/). | A need corrected; a feedback taken out of the analysis or back in. |
| `/organiser` | « Organiser les demandes » | Looks at a request or a theme and proposes one change at a time, or leads the backlog cleanup. See [/organiser](/assistant/skill-organiser/). | Merge, move, « Pas une demande », create, merge or delete a theme, correct a need, a bug's status, severity or type. |
| `/point` | « Point du jour » | Three short paragraphs: what changed since the PO's last visit, what waits for a decision, what to watch. See [/point](/assistant/skill-point/). | Nothing, unless the PO asks. |
| `/story` | « Rédiger les stories » | Drafts the story of a feature or the sheet of a bug. See [/story](/assistant/skill-story/). | Edit a story, set it aside, delete it; a bug sheet. |

While René works, each call shows in the thread as a chip under its label ([What René reads](/assistant/asking/)). Which tool belongs to which skill, by name, is on the console's [Assistant](/console/assistant/) page.

## Related

- [/analyser](/assistant/skill-analyser/): the guided analysis in chat.
- [/organiser](/assistant/skill-organiser/): tidying requests and themes, and the backlog cleanup.
- [/point](/assistant/skill-point/): the catch-up.
- [/story](/assistant/skill-story/): stories and bug sheets.
- [Proposals](/assistant/proposals/): the card René shows.
- [What René can and cannot do](/assistant/limits/): the limits that hold inside and outside a skill.
