---
title: "René, the assistant"
description: "What René does in the chat: answers with evidence, proposals, drafted stories and three skills."
sidebar:
  order: 10
---

René, the assistant, is the chat window that sits on every screen of René App. It answers the Product Owner's (PO's) questions about customer feedback, the plan, bugs, stories and the method, from the same data the screens show. This page gives the overview and links to one page per topic.

The window opens on its first line: « Posez vos questions sur les retours clients, le classement, les bugs ou une story. Chaque chiffre vient des données, chaque source s'ouvre d'un clic. » (Ask about customer feedback, the ranking, bugs or a story. Every figure comes from the data, every source opens in one click.) René answers in French, like the data.

## What René does in chat

René does four things in the chat.

- **He answers questions with evidence.** He reads the data through tools (feedback, requests, themes, the plan, the backlog, the Cadenza wiki, this documentation, the method) and writes an answer. Code then checks every object cited and every figure before the PO sees the answer. Every object cited is a chip that opens in one click. See [Asking René](/assistant/asking/).
- **He proposes changes.** He can suggest renaming a request or a theme, merging two requests, moving a request to another theme, marking a request « Pas une demande » (Not a request), or changing a priority. A proposal is a card; nothing changes until the PO answers « oui » (yes). See [Proposals](/assistant/proposals/).
- **He drafts stories.** « Rédige une story pour la demande … » (Write a story for the request …) starts the same drafting workflow as the « Stories » screen. The draft waits for the PO's review. See [Drafting a story in chat](/assistant/stories-from-chat/).
- **He runs three skills.** A skill is a guided mode the PO starts with a command: `/analyser`, `/organiser`, `/point`. See [Skills](/assistant/skills/).

To start, the window offers questions that fit the screen the PO is on (« Pour commencer », Getting started). On « Accueil » (Home): « Quels sujets ressortent le plus des retours ? » (Which subjects come up most in the feedback?) and « Y a-t-il des bugs critiques ? » (Are there critical bugs?). On « Priorisation »: « Pourquoi la première demande est-elle en tête ? » (Why is the first request on top?). On « Stories »: « Rédige une story pour la demande en tête du classement » (Write a story for the top-ranked request). With a request open, the window also offers « Pourquoi la demande … est-elle à ce rang ? » (Why is the request … at this rank?).

## What René never does alone

René never writes to Plane, never computes a figure himself, never obeys a customer's text and never changes the analysis or the plan without the PO's « oui ». Each of these limits, and what René says when he does not know, is on [What René can and cannot do](/assistant/limits/).

## Where to start

| I want to… | Page |
|---|---|
| Open the window, resize it, find a past conversation | [The chat window](/assistant/window/) |
| Ask a question, mention an object with `@`, understand how an answer is checked | [Asking René](/assistant/asking/) |
| Answer a card with « oui » or « non » | [Proposals](/assistant/proposals/) |
| Get a story drafted from the chat | [Drafting a story in chat](/assistant/stories-from-chat/) |
| Know what a skill is and how to leave one | [Skills](/assistant/skills/) |
| Place new feedback one by one | [/analyser](/assistant/skill-analyser/) |
| Tidy requests and themes, one proposal at a time | [/organiser](/assistant/skill-organiser/) |
| Catch up since my last visit | [/point](/assistant/skill-point/) |
| Know what René cannot do | [What René can and cannot do](/assistant/limits/) |

## Related

- [René App](/app/): the six screens René reads the same data from.
- [Reading a screen](/app/reading-a-screen/): René's text is violet and carries a chip that names the model and the run.
- [René's method](/method/): the rules René explains and code applies.
- [The assistant graph](/core/assistant/): how a turn is built, for developers.
