---
title: Activity
description: What the console's Activity page lists (who did what, newest first) and how to filter it by person, type and day.
sidebar:
  order: 100
---

The Activity page (`/console/activity`) is the feed of what happened and who did it, newest first. An **event** is one fact written by code in the same database transaction as the fact itself: a run that ended, an ingest, a ranking update, a change the PO applied, a story approved or pushed, a provider or a model changed. The page is read-only and is for the person driving the console who wants to answer "what changed, and who did it".

The page title is "Activity". Its blurb reads: "What happened and who did it, newest first: runs, ingests, rankings, the PO's changes, approvals and pushes, providers and models. Written by code in the same transaction as each fact; `local` is the person without a sign-in gate."

## What the activity feed lists

Each event is one row of five columns.

| Column | What it shows |
|---|---|
| Time | The event time, to the second, in the browser's locale. |
| Person | The username of the person behind the event. `local` is the person without a sign-in gate; `system` is what the API saw by itself. |
| Actor | A badge: `po` (the PO acted), `rene` (a proposal of René's that the PO accepted), `pipeline` (a run did it), `system` (nothing human, for instance a backlog change seen in Plane). |
| Type | The event type, in code font (see the table below). |
| Details | The keys the event refers to, as chips, then its recorded numbers as `name: value` pairs. A run key opens that run in the Runs page. |

The details are counts and typed keys written by code. They never hold customer text.

The event types are a closed list of 29 names. Code writes 27 of them; `settings.changed` and `story.rejected` appear on old rows only (a graph's model chosen before the console's catalog, and a story rejected before stories were set aside instead).

| Type | Meaning |
|---|---|
| `feedback.ingested` | An ingest added feedback. |
| `run.started` | A run opened. |
| `run.finished` | A run ended well. |
| `run.failed` | A run ended with an error. |
| `run.interrupted` | A run whose process died was closed as interrupted. |
| `ranking.updated` | A prioritize run saved judgments. |
| `change.applied` | A change to the analysis was applied (a rename, a merge, a move, a priority override). |
| `change.undone` | A change was undone. |
| `proposal.decided` | A proposal card of René's was decided (applied, ignored or stale), whoever decided it. |
| `story.drafted` | A story draft or a bug sheet draft was written. |
| `story.edited` | A story was edited. |
| `story.approved` | The PO approved a story. |
| `story.pushed` | An approved story was pushed to Plane. |
| `story.push_failed` | The send of a story to Plane failed. |
| `story.set_aside` | The PO set a story aside (« Laisser de côté »). |
| `story.taken_back` | A story set aside was taken back (« Reprendre »). |
| `story.deleted` | A story was deleted. |
| `story.restored` | A deleted story was put back (« Annuler »). |
| `story.rejected` | Old rows only: a story rejected before stories were set aside. |
| `backlog.changed` | The backlog in Plane changed between two snapshots (items added, removed, moved). |
| `settings.changed` | Old rows only: a setting changed, such as the model of a graph. |
| `batch.loaded` | A generated batch of feedback was loaded into the channels. |
| `analysis.reset` | A reset cleared the derived data; see [Resetting the analysis](/console/reset-analysis/). |
| `provider.added` | A provider was added in the console. |
| `provider.key_set` | A provider's key was set or replaced. The event never holds the key. |
| `provider.deleted` | A console provider was deleted with its models and its key. |
| `model.verified` | A model's verification ran. |
| `model.assigned` | A graph's model was chosen on "Assignments" (see [Assignments](/console/assignments/)). |
| `model.deleted` | A model was removed from the catalog. |

A chat turn writes no event: one per message would flood the feed, and the conversation is its own record.

## Filters of the Activity page

Four filters sit above the list. Each one goes to the API, not to the browser, so the list always holds the matching events.

| Control | Kind | What it does |
|---|---|---|
| "Person" | Select | Lists the usernames found in the feed. "Everyone" removes the filter. |
| "Type" | Select | Lists the closed vocabulary of types above. "All types" removes the filter. |
| "From" | Date field | The first day to include. |
| "To" | Date field | The last day to include. |
| "Clear" | Button, shown when a filter is set | Removes all four filters. |

Days are inclusive and counted in the PO's time zone (setting `DEMO_TIMEZONE`), on the real clock.

| State | What the page shows |
|---|---|
| Loading | A grey placeholder. |
| No event, no filter | "No activity yet." |
| No event, filter set | "No event matches these filters." |
| A page of events | The list, then a button "Load more" when more exist ("Loading…" while it fetches). |
| The read failed | An error block. If only the next page fails, the loaded rows stay and the error shows under them. |

Each page holds 100 events by default. "Load more" follows a cursor: the API returns the id of the last event as `next_before` while more exist.

Writes: nothing. The page only reads.

Endpoints: `GET /console/activity?username=&type=&since=&until=&before=&limit=` (the page; `type` can repeat; `limit` at most 500). The same table feeds `GET /activity/stream`, a server-sent stream that carries the end of each ingest, analysis or prioritize run (a notice chip in the chat) and René's after-lines, the short lines the chat shows for what the PO did elsewhere. The Activity page does not use that stream.

## The activity window

An admin can turn on a floating window that shows the same feed live, without leaving the product. It is off by default and is switched from the account menu with "Activity panel", per browser. It sits at the bottom right (René keeps the left), can be moved, resized and enlarged, and folds to a strip that counts the events that came since it was last open. It folds by itself when the feedback panel opens, so it never covers it. Its title is "Activity"; the filters "All", "René" (what went through René: a card the PO accepted, his judgments), "Me" (what the signed-in person did by hand) and "Runs" (started and ended runs, and what they wrote) narrow the list. René's after-line sits under the event it tells. A line "Open the full feed in the console" leads to this page. Nothing of it shows for anyone who is not an admin.

## Sign-in attempts

Sign-in attempts are not in the feed. They are kept by the sign-in gate and read on the server over SSH: `make auth-activity HOST=<ssh-alias> [DAYS=7] [WHO=<username>] [LIMIT=50]` lists who signed in, when, and the failures (read-only; `make auth-activity` with no host prints the help). See [Signing in](/core/sign-in/).

Source: `web/app/console/activity/activity-feed.tsx`, `web/app/console/activity/page.tsx`, `web/app/(produit)/_components/activity/activity-window.tsx`, `web/lib/activity-panel.ts`, `web/components/account-menu.tsx`, `api/app/activity/routes.py`, `api/app/domain/vocabulary.py`, `Makefile`
