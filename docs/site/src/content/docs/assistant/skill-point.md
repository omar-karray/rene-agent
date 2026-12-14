---
title: "/point: catch up"
description: "How the /point skill gives a three-paragraph catch-up since your last visit."
sidebar:
  order: 90
---

The `/point` skill (« Point du jour », Today's catch-up) gives the Product Owner (PO) a one-minute summary: what happened since the last visit and what needs a decision. This page says what the three paragraphs contain and where each fact comes from.

## What /point does

Typing `/point` starts the skill. René only reads and summarises. He proposes a change only when the PO asks for one, and writes no story on his own. Every figure in the summary comes from a tool's result in that same message; René counts, sorts and computes nothing himself.

When nothing is new since the last visit, René says so in one sentence, then moves on to what waits for the PO.

## The three paragraphs

The summary has exactly three short paragraphs, in this order, with no long bullet list.

| Paragraph | What it holds |
|---|---|
| « Depuis votre dernière visite » (Since your last visit) | What changed: feedback that arrived, analyses and prioritizations that finished, changes that were applied. |
| « Ce qui vous attend » (What awaits you) | First the S1 bugs (the most serious), each by its key; none: nothing is said of them. Then the number of story drafts waiting for the PO's approval, as the tool gives it, each draft as a reference you can click, one after the other on one line; then the top of the plan: which requests sit above the next-sprint line. |
| « À surveiller » (To watch) | One thing, the most useful: a rising theme, an S2 bug that touches many accounts, a request just under the next-sprint line. |

S1 bugs come first: a blocking bug waits for the PO more than a story does, and its severity is the one the tool gives, never deduced from the feedback. Every waiting draft is listed, because approving them is the decision that waits for the PO. If the tool shows fewer drafts than the total (it shows at most ten), René says how many remain. Objects are cited by their references, which open in the side panel.

An invented example of the shape: « Depuis votre dernière visite, une analyse s'est terminée et a ajouté des retours sur l'export du planning. Ce qui vous attend : trois stories en brouillon à valider, … ; en tête du plan, deux demandes tiennent dans le prochain sprint. À surveiller : la demande juste sous la ligne de coupe, qui gagnerait sa place avec un effort plus petit. »

## Where the facts come from

The facts come from the activity digest, a feed of what happened in René, written by code and carrying no customer text. René reads it with the tool `get_activity`, asking for the period since the last visit. The last visit is counted from the PO's previous conversation with René: since that conversation last moved. When there is none, the period is the last 7 days, the same window as the dashboard.

Then René reads, with tools:

- the bugs, most serious first (the request list filtered on bugs and sorted by severity, five at most);
- the story drafts waiting for approval (a list of the stories whose status is draft, ten at most);
- the top three requests of the plan, in rank order;
- when it helps, one more figure such as the number of feedback items received in the last 7 days.

All counts, ranks and the next-sprint line are computed by code. René writes only the sentences around them.

## Related

- [Dashboard](/app/dashboard/): the same window since the last visit, as blocks.
- [Skills](/assistant/skills/): starting and leaving a skill.
- [Stories](/app/stories/): where the waiting drafts are reviewed and approved.
- [The plan](/method/plan/): the horizon and the next-sprint line.
