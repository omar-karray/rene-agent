---
title: "Changes and undo"
description: "How the changes graph applies, previews and undoes operations on the analysis, and how they survive a reset."
sidebar:
  order: 100
---

This page describes how the PO changes the analysis René derived: the operations, their preview, how a change is applied, logged and undone, and which changes survive a reset of the analysis. It is written for developers. Every change goes through one service, `api/app/changes/service.py`, with one set of rules and one log, whether the PO makes it on a page, accepts it on a card René wrote in the chat, or decides it in the guided analysis. No model applies a change.

A **change** is one operation applied to the analysis: it has an actor (`po`, `rene` or `pipeline`), a way in (`screen`, `chat` or `run`), the rows it touched before and after, and the inverse that undoes it. A **proposal** is a change René suggests in the chat; it waits for the PO.

## Operations

Each operation is one pure module under `api/app/changes/ops/`, holding its checks, its diff and its inverse; `ops/__init__.py` lists them all, and adding one is a module and a line there.

| Operation | What it does | Refused when |
|---|---|---|
| `rename` | Sets the PO's own title on a request or label on a theme, shown instead of the generated one | The title is empty, too long, or the one shown now |
| `merge` | Moves the needs of an absorbed request into the kept one and deletes the absorbed request | The two are the same request, or the absorbed one holds a story or a PO priority |
| `move` | Moves a request to another theme | The theme is the one the request is in |
| `delete` (« Pas une demande ») | Deletes a request and sets its needs aside, so grouping never reads them again | The request holds a story or a PO priority |
| `place` | Moves one need into a request, from another request, from the open needs or from those set aside | The need is already there, or it is its request's last need |
| `reprioritize` | Overrides a request's Impact level, Effort, MoSCoW ceiling or next-sprint pin, with a note | The request is a bug, or the new state is the current one |
| `create` | Creates a request René wrote in the guided analysis from open needs | A need is not open. Proposed only: no page applies it directly |

A request's or a theme's text is two columns, the generated one and the PO's own (`po_title`, `po_label`, null when the PO has set none). Every screen, the assistant and the story draft show the PO's text when it exists, through one function in Python and its SQL twin. No run writes the PO's text.

Targets are named by typed key (`REQ-<n>` for a request, `TH-<n>` for a theme); a need has no key and appears as `need:<n>` inside a log entry.

## Preview

`POST /changes/preview` takes one operation's arguments and returns what it would do now, as a diff, or why it cannot (`same_request`, `same_theme`, `last_need`, `has_story`, `has_po_priority`). Nothing is written. The screens show the preview before the PO confirms.

## Apply

Each service method is one transaction. The rows an operation reads are loaded under a row lock with each need's request and each request's theme, so two changes to one row run one after the other. The writes run in a closed vocabulary (set the PO's text, keep mark, theme, needs, delete or insert a request, set a priority), then what is derived from the needs follows: the requests' centroids and evidence, the themes' members and centroids. The service writes the change-log entry and an activity event (`change.applied`) in the same transaction.

Ways in, with the same rules:

- **On a page.** `POST /changes` applies at once after the PO's confirmation (actor `po`, via `screen`); `POST /requests/{id}/rename` and `POST /themes/{id}/rename` are the rename shortcuts.
- **In the chat.** René's tool writes a proposal; the `changes` graph (`load_proposal`, `await_decision`, `apply_decision`) pauses at `interrupt()`. `POST /proposals/{id}/decision` with `apply`, `edit` or `reject`, or a typed « oui » or « non » that code reads, resumes it (actor `rene`, via `chat`). A decided proposal answers its outcome again and writes nothing, so a double click applies once. A target that changed since the proposal makes it `stale`, not applied. One thread per proposal, `proposal-<id>`, checkpointed in Postgres.
- **In the guided analysis.** Each placement is a proposal decided on the Flux panel (actor `rene`, via `screen`).

## Undo

An undo applies the entry's inverse with no model call, once, while the rows are as the change left them. It is an entry of its own (`undoes_id` names the entry it reverses), and an undo is not undone in turn.

<figure class="diagram">

```mermaid
sequenceDiagram
  accTitle: Applying and undoing a change
  accDescr: The PO previews a change and confirms it. The service locks the rows, checks the operation's rules, writes the change, refreshes what is derived from the needs, and logs an entry with its inverse in one transaction. Later the PO asks to undo; the service checks the rows still hold what the change left, applies the inverse and logs an entry of its own.
  participant PO
  participant API as Changes service
  participant DB as Postgres
  PO->>API: preview the operation
  API-->>PO: the diff, or why it cannot apply
  PO->>API: confirm
  API->>DB: lock rows, check, write, refresh derived data
  API->>DB: log the entry with its inverse
  API-->>PO: the entry
  PO->>API: undo the entry
  API->>DB: check the rows are as the change left them
  API->>DB: apply the inverse, log an entry that undoes it
  API-->>PO: the undo entry, or the reason it is refused
```

<figcaption>One transaction per step; the inverse is stored with the change, so an undo needs no model.</figcaption>
</figure>

`POST /changes/{id}/undo` answers 409 with a reason when it cannot: `not_undoable`, `already_undone`, `target_gone` or `changed_since`. A later override on the same request, for example, makes an earlier one `changed_since`: the PO undoes the newest first. `GET /changes?target=REQ-<n>` lists a target's history, newest first, each entry saying whether it can be undone now.

## Fate

`GET /changes/fate?target=REQ-<n>` says what became of a request that has disappeared, read from the log, since no row keeps a « merged into » column:

| Fate | Meaning |
|---|---|
| `merge` | The request was merged into another; the answer names the request that holds its needs now |
| `delete` | The request was set aside as « Pas une demande » |

The answer also says by which change and whether it can still be undone. It is 404 when the request exists or the log says nothing of it. A link to a request that is gone follows it to the request that holds its needs.

## Survival across resets

The feedback is fixed input; everything derived from it can be cleared and rebuilt. A reset of the analysis clears what René grouped and built, and keeps what the PO shaped. The PO's changes write four facts, one timestamp each, and nothing else writes them (a test holds every other module to it):

| Fact | Set when |
|---|---|
| `theme.po_kept_at`, `request.po_kept_at` | The PO renamed, merged into, moved or placed into the row, or accepted a request René created |
| `feedback_need.excluded_at` | The PO set a need aside with « Pas une demande » |
| `feedback.reading_frozen_at` | A need of the feedback is kept, so its reading is the PO's |

The kept rows are one cascade, derived and never stored: a kept theme keeps its requests; a kept request keeps its needs (and a need set aside stays set aside); a kept need freezes its feedback's reading, so a reset of the readings never empties a kept request. The reading stage never replaces a frozen reading. The PO's overrides are kept with the requests she prioritised.

The mark is sticky: an undo restores the rows, never the mark, since another of the PO's changes may rest on it. The console's reset has a choice to forget the PO's decisions, which clears the four facts first so the same statements clear everything. A reset also deletes René's own Plane work items (those with `external_source = po-copilot`), never the seed backlog, Intake or comments, and refuses to run while any run is alive.

## Related

- [The assistant graph](/core/assistant/): how proposals are written in the chat.
- [The analysis graph](/core/analysis/): what a new run does with kept rows.
- [The prioritize graph and the plan](/core/prioritization/): overrides and pins as `reprioritize` changes.
- [Data](/core/data/): the `change_proposal` and `change_log` tables.
