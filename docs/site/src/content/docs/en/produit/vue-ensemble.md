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

The interface text is in French by default, with an English version. Five screens: the four below and the
[system status](#system-status), already built; plus a panel that shows the agent's work live.

| Screen | What the PO does there |
|---|---|
| **Insights** | See the themes: volume, trend, spike, sentiment, quotes; click through to read the original feedback. |
| **Prioritization** | A ranked table (RICE, MoSCoW or value/effort), every factor editable, a « Pourquoi ? » (*Why?* in the English UI) drawer with the rationale and the evidence. |
| **User stories** | Review the proposed story, edit it, then *Valider et envoyer dans Plane* (*approve and send to Plane*), *Régénérer* (*regenerate*) or *Rejeter* (*reject*). |
| **Settings** | Switch between the local model, the cloud model and replay, without a restart; see the state of every service. |

The header always shows **which model answered**, with the time and cost of each run.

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

- **The foundations**: the [stack](/en/fondations/stack/), the [LLM layer](/en/fondations/llm/),
  [storage](/en/fondations/stockage/), the [data layer](/en/fondations/donnees/) and the
  [dataset](/en/fondations/jeu-de-donnees/).
- **[Understand](/en/produit/comprendre/)**: collection from the four channels, extraction by the model and grouping
  into themes, then one request per need, matched against the Plane backlog.
- **[Prioritize](/en/produit/arbitrer/)**: the RICE, value/effort and MoSCoW computation in code, and the model steps
  (Impact, MoSCoW proposal, explanation).
- **[Formalize](/en/produit/formaliser/)**: the story draft, the PO's approval and the push to Plane, checked
  on the running stack (exactly one work item created in Plane).
- **The interface**: the application shell, the model badge and the system status.

Today these blocks are run through the API or from the command line. Still to come: the four working screens, trends
and spikes, backlog matching, the INVEST critique and estimation, then a first complete end-to-end run, from
collection to the work item in Plane, on the local model and on the cloud model.
