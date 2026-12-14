---
title: "The demo world"
description: "The fictional company Cadenza, the seed data, the demo clock and how the demo state is baked and reset."
sidebar:
  order: 190
---

This page describes the data René works on in the demo and the machinery that keeps it identical from one run to the next. It is written for developers and reviewers. Everything the demo shows is fiction: a software company, its customers and its feedback were invented for this project, and the same inputs always produce the same starting state.

## Cadenza and its customers

Cadenza is a fictional SaaS company that sells project management software (Kanban boards, lists, a Gantt view, sprints, comments and integrations) to teams of 5 to 2,000 people. René is its Product Owner's copilot. The world is described in plain files under `seed/world/`:

| File | What it holds |
|---|---|
| `company.yaml` | The company, its team, its plans and segments, its releases and a glossary |
| `product.yaml` | The product's modules, their features and their known limits |
| `accounts.yaml` | 43 customer accounts, each with a plan, a segment, an industry and named contacts |
| `personas.yaml` | The kinds of people who write to support, such as an administrator, a security officer or an end user |
| `strategy.yaml` | The objectives and the strategic lenses the PO prioritises against |
| `backlog.yaml` | The 35 items of the team's backlog, as they exist in Plane |

Every person, company and address is invented. E-mail addresses use the reserved `.test` domain, so none of them can reach a real mailbox, and the docs lint refuses a real address. The product wiki that the fictional team keeps is also fiction (see [Knowledge](/core/knowledge/)).

## The seed

The seed is a frozen dataset of 486 customer messages written in French, in four channels:

| Channel | Where it lands | Messages |
|---|---|---|
| E-mail | The support inbox, in Mailpit | 164 |
| Intake | Plane's intake, as tickets | 157 |
| In-app | JSON files dropped in storage | 98 |
| Comment | Plane comments on backlog items | 67 |

The dataset is built in two steps, and the split follows the rule that code computes and the model writes. A scenario file (`seed/scenario.yaml`) is a specification, not data: themes, signals, counts, accounts, channels and dates. Code expands it deterministically from a fixed seed into one slot per message (`seed/data/slots.json`) and its gold label (`seed/labels.json`): the kind, the expected outcome, the sentiment, the urgency, the backlog item it should match and whether it is an injection attempt. Writers then wrote only the French text of each slot. Planted in the data are the situations the product must handle: recurring themes, a spike in recent weeks, requests that match a backlog item, bugs, noise, pressure from a single account and a message that tries to instruct the model.

The feedback a tester adds from Flux (« Recevoir un retour client ») is available to administrators and reviewers alike, and is generated data like the console's: it is not part of the frozen dataset.

`make seed` loads the dataset into the accounts table, storage, Mailpit and Plane. It is idempotent: running it again creates nothing twice, because every item carries a stable external id.

Feedback generated later by the console's generator is kept apart in `seed/generated/`. The frozen dataset never reads that folder; generated items reach René only when the operator loads them, and then they follow the same four channels.

## The demo clock

Time-relative logic never reads the system clock directly. Code asks `now()`, which returns the value of `DEMO_NOW` when it is set and the real time otherwise. `DEMO_NOW` must carry a UTC offset. The scenario states every date as a number of days before `DEMO_NOW`, over a window of 56 days, so "the last two weeks" and the spike detection mean the same thing on the day the data is baked and on the day of the demo. The assistant's prompts receive the same date as today.

## Bake and reset

Two targets make the demo state reproducible.

```bash
make demo-bake    # snapshot the running stack as the golden state
make demo-reset   # restore it in under three minutes
```

A bake writes one folder holding:

- a dump of René's database (feedback, themes, runs and their work log, scores, stories and bug sheets, the call log, the chat threads, the knowledge index, the graph checkpoints and the sign-in accounts, but never the sessions nor the attempts);
- a dump of Plane's database (projects, work items, intake, comments);
- the Mailpit mailbox and the storage volumes, so Plane's attachments always match its database;
- a manifest with the time, the value of `DEMO_NOW`, the image versions, file checksums and the counts a reset must bring back.

The folder stays on the machine: the dumps hold credentials, so they are never committed. A new bake is written aside and replaces the previous one only when complete, and the earlier bake is kept.

A reset checks everything it can before it stops anything. It refuses if no bake exists, if the images or `DEMO_NOW` differ from the bake's, or if a graph run is in progress. Then it keeps today's sign-in accounts aside (a password changed since the bake stays changed), stops the services that write the data, replaces both databases and the volumes (a restore, never a merge), puts the accounts back, signs everyone out, flushes Plane's cache and its task queue so that no stale webhook fires into the restored state, starts the services again and compares the counts with the manifest. It prints the time and a health summary and never prints a secret.

Anything stateful added to the product must be covered by the bake and the reset.

## Related

- [Data and runs](/core/data/): the tables the dump holds.
- [Ingest](/core/ingest/): how the four channels become feedback rows.
- [Quality and evals](/core/quality/): the evaluations that score against the gold labels.
- [Commands](/core/commands/): the `make` targets for the demo state.
