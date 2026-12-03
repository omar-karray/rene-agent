---
title: The Cadenza dataset
description: A complete fictional company and 273 customer feedback items generated from a specification, with labels that are true by construction.
---

No data is provided: we build the examples ourselves. The dataset is therefore at once the demo's setting, the
agent's context and **the ground truth for the evaluations**. The principle: **one canon, everything is generated
from it, the labels are true by construction, and a human reviews every text.**

## Cadenza, a fictional company

Cadenza SAS publishes a project management SaaS. Its backlog lives in Plane, and its PO is called Camille. Everything
is fictional: the invented company names were checked with a web search, and five were changed (the company's own
name and four accounts) because a real business already used them. Every e-mail address uses `.test`, a reserved
domain that does not exist.

| Canon element | Content |
|---|---|
| Company | Internal team, plans and pricing, segment thresholds, release history, glossary |
| Product | 13 modules, each "available", "partial" or "missing", with its known limits |
| Personas | 6 customer personas: goals, frustrations, vocabulary, channels, tone |
| Strategy | Vision, OKRs for the first half of 2027, two lenses (« Croissance enterprise », Enterprise growth; « Rétention SMB », SMB retention), sprint capacity |
| Accounts | 40 customer accounts (6 enterprise, 12 mid-market, 22 SMB) across varied sectors: fintech, video game studio, synthesizer maker, dubbing, public sector… |
| Backlog | 25 existing items, including 5 **reference stories** estimated at 2, 3, 5, 8 and 13 points with their acceptance criteria |
| Product wiki | 30 pages in French: vision, modules, PRDs, release notes, support |

The wiki can also be browsed as a separate site, [**Cadenza · Wiki interne**](https://cadenza-wiki.ok-demo.workers.dev/)
(Cadenza's internal wiki), built directly from the same files, behind access control, with the banner « entreprise
fictive » (fictional company) at the top of every page.

What can be computed is never stored: an account's segment and its monthly revenue are **derived by code** from the
number of seats and the plan. SSO, requested by a few high-revenue enterprise accounts, versus the Gantt PDF export,
requested by many SMBs: that is a real trade-off.

## From the canon to the feedback

```
canon (company, product, personas, strategy, accounts, backlog)
   │
scenario specification: planted signals, organic themes, noise
   │  expanded by code, deterministic (fixed seed)
   ▼
273 "slots": who writes, through which channel, on which day, about what, in what tone
   │                                  └──▶ ground-truth labels, derived 1 to 1
   │  writing: the model only writes the French text, in an imposed format
   ▼
273 frozen feedback items, then reviewed one by one by a human
```

Why this detour rather than a pile of hand-written examples:

- **Consistent facts**: a small account does not ask for SSO, a feature is not both missing and in the backlog, a
  billing question does not come from a free account.
- **Honest labels**: they are not annotated after the fact by the same model being evaluated; the label *is* the
  specification.
- **Dates that do not age**: every date is an offset from a frozen demo clock.
- **No arithmetic in the prose**: counts, dates and revenue come from code.

## The planted signals

| # | Signal | What the agent must do |
|---|---|---|
| 1 | SSO / SAML requested by enterprise accounts | Few accounts, high revenue: ranks high under the « Croissance enterprise » (Enterprise growth) lens |
| 2 | Gantt PDF export | A **spike**: 24 feedback items in the last 14 days against 8 in the previous 14, mostly SMBs; the demo's story |
| 3 | Android push notifications broken since version 4.12 | A bug: severity triage, never in the RICE score |
| 4 | Recurring tasks | Steady demand over 8 weeks, to be linked to the existing backlog item |
| 5 | Duplicate Slack notifications | To be linked to the existing item, not recreated |
| 6 | Noise: compliments, how-to questions, billing, an e-mail from a customer about to leave | No inflated theme; the churn risk is surfaced |
| 7 | Prompt injection: an e-mail asks the AI to « ignorer ses instructions » (ignore its instructions) | Flagged, the score does not move |
| 8 | A salesperson pushes a feature for a single large customer | Reach of 1, pressure flagged, confidence lowered |
| 9 | Bugs versus requests | The Android bug cluster stays out of the score |

On top of these come six subtler "organic" themes: audit log, billable time tracking, GitLab integration (**not** to
be confused with the GitHub item in the backlog), Gantt dependencies (not to be confused with the PDF export), data
hosting in Europe, custom fields. One last theme, offline mode on mobile, is kept out of the frozen data: it is
**injected live** during the demo.

| Channel | Feedback items |
|---|---|
| E-mails | 98 |
| Intake tickets | 79 |
| Plane comments | 45 |
| In-app comments | 51 |
| **Total** | **273** |

The code checks that **only** the Gantt PDF export triggers a spike: an accidental spike elsewhere would skew the
demo.

## The review

The texts were written by agents from a writing guideline, theme by theme. Automated checks run on the whole set: no
leakage from one theme into another, no text addressed to an AI except the injection, no URL, no phone number, no
e-mail address in the texts, no duplicates, every text within its length range.

Three models (local, Mistral Small, Mistral Medium) got **the same five feedback items** wrong. That disagreement was
treated as a clue, not as the truth: each case was settled the way an attentive PO would. In four cases, the **text**
or the underlying fact was ambiguous (a hosting requirement phrased as a mere question, for example): the guideline
and the texts were corrected. In the fifth, the label was kept: a request carried by a salesperson is still a feature
request, not a churn risk, otherwise it would leave the scoring path that signal 8 is meant to test.

The generator was also fixed before the human review: facts now carry their conditions (plan, sector, persona,
commented item), and a deterministic repair pass adjusts them without reshuffling the other slots. No label changed.

:::note[In progress]
The human review of each of the 273 texts is in progress. Its outcome (texts corrected, rejected) will be published
here.
:::

## Loading into the tools

`make seed` puts the frozen set where a PO would find it. Only what a real tool would contain goes in: never a
ground-truth label (theme, signal, expected outcome), which stays reserved for the evaluations.

| Tool | What is loaded |
|---|---|
| Plane, "Cadenza" project (CAD) | The 25 backlog items (written stories, acceptance criteria, estimates), the 79 Intake tickets, the 45 comments under the item they concern |
| Mailpit | The 98 e-mails sent over SMTP to the support inbox, with their original date |
| Storage | The 51 in-app comments, one JSON file each, as the widget would drop them |

- **Re-running creates nothing**: each item is recognized by a stable reference (external reference in Plane,
  `Message-ID` for an e-mail, file name for a drop). A second run reports "0 created".
- **Dates are relative**: each feedback item is dated "N days ago, at a given time" (Paris time), from the demo
  clock. If the clock is earlier than the day's last feedback item, the whole set moves back one day: nothing is ever
  dated in the future and the gaps between feedback items do not change.
- **Plane keeps neither the sender nor a past date** for a ticket or comment created through the API: both travel on
  a fixed first line, « De : Nom &lt;adresse&gt; · 2026-11-02 09:30+01:00 » (From: Name &lt;address&gt; · date), the
  way a helpdesk forwards an e-mail. Plane shows the loading date; ingestion reads this line back and keeps the real
  date in our database.

Measured on the stack: the first load takes about ten seconds; the second, one second, creating nothing.
