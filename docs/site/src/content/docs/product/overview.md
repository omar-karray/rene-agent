---
title: Product overview
description: What the Product Owner sees and does in PO Copilot, from the inbox to the backlog.
---

PO Copilot is built for **Camille**, Cadenza's fictional PO. On Monday morning, she opens PO Copilot instead of three
inboxes.

<figure class="diagram">
  <img src="/diagrams/pipeline.svg" alt="Three channels feed Understand, then Prioritize, then Formalize; the PO approves before anything is written to Plane." />
  <figcaption>The journey of a customer feedback item.</figcaption>
</figure>

## The channels

| Channel | In the demo | How the agent reads it |
|---|---|---|
| E-mails | Mailpit, a fake mail server (a test SMTP server with an API) | Mailpit's REST API |
| Tickets | Plane's *Intake* triage queue | Plane's REST API |
| Comments | Comments on backlog items in Plane, and in-app comments dropped into storage | Plane's API and S3 storage |

## The planned screens

The interface text is in French by default, with an English version. Six screens: the five below and the
[system status](#system-status), already built; plus the assistant, a panel on every screen, and a panel that shows
the agent's work live.

| Screen | What the PO does there |
|---|---|
| **Home** | See what changed since the last visit, and send it as the weekly digest ([below](#home-what-changed-since-your-last-visit)). |
| **Insights** | See the themes: volume, trend, spike, sentiment, quotes; click through to read the original feedback. |
| **Prioritization** | A ranked table (RICE, MoSCoW or value/effort), every factor editable, a « Pourquoi ? » (*Why?* in the English UI) drawer with the rationale and the evidence. |
| **User stories** | Review the proposed story, edit it, then *Valider et envoyer dans Plane* (*approve and send to Plane*), *Régénérer* (*regenerate*) or *Rejeter* (*reject*). |
| **Assistant** (a panel on every screen) | Ask in plain French about the feedback, the ranking, the bugs or a story; every figure checked by code; draft a story on request, never push one ([the assistant](/product/assistant/)). |
| **Settings** | Switch between the local model, the cloud model and replay, without a restart; see the state of every service. |

The header always shows **which model answered**, with the time and cost of each run.

### The first three screens (simple version)

Insights, Prioritization and User stories already work in a simple version, so the whole journey can be clicked
through. Charts, the « Pourquoi ? » drawer and the INVEST badges come later.

- **Insights** lists the themes, largest first: the user problem, the number of feedback items, distinct accounts and
  channels, the linked request (with its backlog ref when it matches an existing item) and up to three quotes, the closest to the theme's centre first. A rising theme carries a « En hausse »
  (*Rising*) badge with its count for the last 14 days against the 14 before. A feedback item flagged as an attempt to
  instruct the AI is never quoted: it is listed apart in a « Retour signalé » (*Flagged feedback*) block, whole
  message behind « Voir le message » (*Show the message*). A bug theme's request carries its severity, for example
  « Bug · S1 », with the facts behind it: the two criteria and their account counts, the first and last report, the
  reports of the last 14 days, and the ids of the reports read, collapsed ([bug triage](/product/understand/#bug-triage-built)).
  No author name or e-mail is shown.
- **Prioritization** shows the ranking table (Reach, Impact, Confidence, Effort, RICE, quadrant, MoSCoW with its
  reason, flags). Each row opens onto the model's explanation (greyed out when the ranking has moved since), the detail
  of each factor, and the PO's correction: Impact level, Effort in points and MoSCoW ceiling. A correction re-ranks at
  once and is marked « PO »; it can be cleared. A strategy lens re-weights Reach. Below the table, the bugs are listed
  apart, « Bugs : en triage par gravité, jamais classés » (*Bugs: triaged by severity, never ranked*), most severe
  first, with the same badge and facts; requests that cannot be ranked follow, with the reason. *Relancer l'analyse des priorités* (*Re-run the priority
  analysis*) shows the run live, step by step, and reloads the ranking when it ends; a page reloaded mid-run picks
  the run up again ([how to run it](/product/prioritize/#how-to-run-it)).
- **User stories**: pick a request (bugs are listed but cannot be drafted), *Rédiger la story* (*Draft the story*:
  the draft, its INVEST critique and its estimate, 3 to 7 model calls, about a minute on the local model), edit the words (title, the three-part sentence, 2 to 6 acceptance criteria, out of
  scope, dependencies, open questions), then *Valider et envoyer dans Plane*, *Régénérer* or *Rejeter*. The persona
  and the evidence are shown but cannot be edited. After approval the page shows the Plane ref (e.g. CAD-185). A story
  can be reopened by its number.

## Home: what changed since your last visit

The first thing Camille reads on Monday is not a dashboard of totals but what is **new**. Home opens on « Depuis
votre dernière visite » (*Since your last visit*), the week before the demo clock (the last visit is fixed, there is
no visit table):

- **New feedback**, by channel and by account, the most active accounts first, each count one click from the
  feedback behind it; the ones flagged as instructions addressed to an AI are counted apart;
- **New themes** and **rising themes**, with their two-fortnight counts;
- **S1 and S2 bugs**, with their first report and the reports since the visit;
- **where the agent stands**: the last analysis and prioritization runs, and the stories by status.

Measured on the golden state, with no model call: 27 Nov → 4 Dec, 46 new feedback items (e-mail 19, Intake 13,
comments 7, in-app 7) from 31 accounts, none flagged, no new theme, one rising theme (the Gantt PDF export, 23
against 9), the Android bug S1 (6 accounts, first reported 12 Nov) and the webhooks bug S2 (3 accounts, 24 Oct).

**The weekly digest.** « Envoyer le digest » (*Send the digest*) sends the same news as a French e-mail, through
Mailpit, to a fictional `.test` address, never the support inbox, so it is never read back as feedback. Subject, for
example: « PO Copilot · depuis le 27 nov. 2026 : 46 retours, 0 nouveau thème, 2 bugs S1/S2 ».

- **Written by code, not by the model**: counts, titles and links, from the same computation as Home (`GET
  /home/since`, `POST /digest/send`), so the mail never disagrees with the screen. Nothing in it needs judgment, and
  code cannot invent a number.
- **No customer text**: a flagged item appears as a count, never as words; no author, no customer e-mail; every
  value is escaped.
- **No "time saved" figure and no ranking change on Home**: we cannot measure time saved, so we do not show one.

## The application shell

Every screen is displayed in the same shell, **in French by default, or in English**:

- **the header** carries the product name, the navigation, the **model badge** and a **FR | EN** switch. The language
  choice is remembered in the browser from one visit to the next. It only affects the interface: content generated
  from customer feedback (themes, stories, rationales) stays in French, like the feedback itself;
- **the model badge** says which model is answering, for example
  « Modèle : Local · gemma-4-26b-a4b-qat » (*Model: …* in English). The badge refreshes itself every 30 seconds. It
  turns red if the active model does not respond (« injoignable », « mal configuré », « modèle absent »: unreachable,
  misconfigured, model missing), and purple in **Replay** mode (the answers come from recordings, no model is called).
  A click opens the system status;
- **the navigation** lists Insights, Prioritization, User stories, Settings and System status. A screen that is not
  built yet stays clickable: it opens a « À venir » (*Coming soon*) page that says what it will do, and is marked
  « bientôt » (*soon*) in the menu. The URLs are therefore fixed from now on;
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

- **The foundations**: the [stack](/foundations/stack/), the [LLM layer](/foundations/llm/),
  [storage](/foundations/storage/), the [data layer](/foundations/data/) and the
  [dataset](/foundations/dataset/).
- **[Understand](/product/understand/)**: collection from the four channels, extraction by the model and grouping
  into themes (new feedback joins the existing themes, rising themes are flagged), then one request per need,
  matched against the Plane backlog; bug requests get a severity (S1 to S3), computed when read (`GET /triage`).
- **[Prioritize](/product/prioritize/)**: the RICE, value/effort and MoSCoW computation in code, and the model steps
  (Impact, MoSCoW proposal, explanation).
- **[Formalize](/product/formalize/)**: the story draft, its INVEST critique and revisions, its relative estimate,
  the PO's approval and the push to Plane, checked on the running stack (exactly one work item created in Plane).
- **The interface**: the application shell, the model badge, the system status and the first three screens in
  their simple version.

Today these blocks are run from the screens, the API or the command line. A first complete end-to-end run, from
collection to the work item in Plane, passed on the local model ([the first gate](/approach/path/#the-first-gate-local-only-for-now)).
Still to come: the full working screens and Settings, then the same run on the cloud model.
