---
title: The pipeline, step by step
description: The whole chain in order, from customer messages to a story in Plane, with the command or button that runs each step.
---

## The post-it picture

The simplest way to explain PO Copilot is a wall of post-its.

- **Ingest: collect the post-its.** Each customer message is one post-it: an e-mail, an Intake ticket, a comment on a
  backlog item, an in-app comment. They all end up on the same wall, once each.
- **Analyze: group them into piles.** This is an affinity map. The model reads each post-it and notes its type, its
  sentiment, its urgency and the feature it asks for. Code then clusters the post-its into themes. Each pile that
  asks for something becomes a **feature request**, matched against the backlog in Plane.
- **Prioritize: order the piles.** This is the dot vote of a PO workshop, except that every number can be taken
  apart:
  - **Reach**: the number of customer accounts behind the pile, counted by code;
  - **Impact**: judged by the model, which must cite the feedback that justifies it;
  - **Confidence**: computed by code from the volume, the number of channels, the agreement between messages, and
    pressure from a single account;
  - **Effort**: the story points from the backlog, or the model's T-shirt size.

  Code computes `RICE = Reach × Impact × Confidence ÷ Effort` and the MoSCoW categories under the sprint capacity.
  Bugs are kept out of the ranking: they get a severity instead, computed by code when the screen is read
  ([bug triage](/product/understand/#bug-triage-built)).
- **Stories: write up the top pile.** It becomes a user story, which the PO approves before it goes to Plane.

## The steps

| # | Step | Command | Button | What it does | Model call? |
|---|---|---|---|---|---|
| 0 | Stack | `make up`, then `make migrate` | none | Starts every service and brings the database schema up to date. On a new machine, `make setup` does both, plus the embedding model download and the Plane configuration | no |
| 1 | Seed | `make seed` (`make seed T=plane` for one target) | none | Writes the fictional Cadenza data into the channels: the customer accounts, the e-mails in Mailpit, the Intake tickets and comments in Plane, the in-app comments in storage, and the backlog in Plane | no |
| 2 | Ingest | `make ingest` | Developer console → *Graphs & runs* → *Run ingest* (same as `POST /ingest/run`, which runs it in the background) | Reads the four channels into the `feedback` table: removes duplicates, links each message to its customer account, archives the raw message | no |
| 3 | Analyze | `make analyze` | Developer console → *Graphs & runs* → *Run analyze* | One model call per feedback item not read yet; embeddings computed in-process; new feedback joins the existing themes, then the rest is clustered, by code; the model names the new themes; feature requests written and matched to the backlog | yes |
| 4 | Prioritize | `docker compose exec copilot-api python -m app.graphs.prioritize --run` | Prioritization screen → « Relancer l'analyse des priorités » (*Re-run the priority analysis*), or the console's *Run prioritize* | The model judges each request once; code computes everything else and saves the run | yes |
| 5 | Adjust | none | Prioritization screen: change Impact, Effort or MoSCoW, with a note | Code re-ranks at once. An explanation that no longer matches the ranking is marked as out of date | no |
| 6 | Story | none | User stories screen → pick a request → « Rédiger la story » (*Draft the story*) | The model drafts the story; the PO edits the words if needed | yes |
| 7 | Push to Plane | none | User stories screen → « Valider et envoyer dans Plane » (*Approve and send to Plane*) | Creates the work item in Plane, on the PO's approval only. A second approval is refused | no |

**Seeding exists only because the data is fictional.** Cadenza and its customers are invented, so someone has to
put their messages into the channels. With a real client, the customers fill the channels themselves, by writing
e-mails, opening tickets and leaving comments; the pipeline starts at step 2.

The developer console is an internal page for whoever runs the stack; the PO works in the product screens.

### Every button shows the run as it happens

Ingest, analyze and prioritize all start in the background: the button gets the run's number at once and then
follows the run live, step by step, until it ends. Each step is shown in order: waiting (grey), running (pulsing),
done (✓ and its duration) or failed (red). Under the steps: a progress bar when the number of items is known (« 12/24 »
requests assessed), the number of model calls, the elapsed time, and the error if the run fails.

- **Developer console → *Graphs & runs* → *Live run***: *Run ingest*, *Run analyze* and *Run prioritize*, with the
  graph's own node names. Only one run at a time from the card; a run the API refuses (one is already going) shows
  its reason. When an ingest ends, one line gives what each channel added.
- **Prioritization screen**: the same progress in the PO's words: « Collecte des demandes ✓ → Évaluation de l'impact
  12/24 → Proposition MoSCoW → Calcul du classement → Explications → Enregistrement » (*Collecting the requests →
  Assessing the impact → …* in English). The ranking reloads by itself when the run ends. A page reloaded, or opened
  in the middle of a run, finds the run and keeps following it.

The live view shows names and numbers only, never a customer's words. It is kept in the API's memory: a run started
from the command line (`make ingest`, `make analyze`) has no live view and appears in the runs table when it ends.

### Step 4: the command and its options

| Option | Effect |
|---|---|
| `--run` | Ranks the feature requests and saves the model's judgments: this is what the Prioritization screen shows |
| `--dry-run` | Ranks without saving anything but the run log |
| `--list` | Lists the candidates: no model call, no write |
| `--lens <id>` | Weights the segments with a strategy lens: `croissance_enterprise` (Enterprise growth) or `retention_smb` (SMB retention). Used with `--run` or `--dry-run` |

There is no `make` target for this step: the command above, or the button.

## Good to know

- **Every step is safe to run twice.** A second seed creates nothing, a second ingest adds nothing, a second analyze
  with nothing new reads nothing and calls no model. A second prioritize run judges again and saves a new run.
- **Run analyze and prioritize one after the other, never at the same time.** Both use the one local model, and an
  analysis changes the requests being judged. The API refuses to start either one while the other runs; the
  command line does not check, so wait for the analysis to finish.
- **One run of each kind at a time.** The API refuses a second ingest, analyze or prioritize run while the first
  one goes on (HTTP 409), and the screens say why.
- **Seed fills the channels, only ingest fills the feedback table.** Running analyze right after seed reads 0 items:
  run ingest in between.
- **Steps 1 and 2 only matter when the data changes**: a new dataset, or new messages in the channels. The everyday
  loop is 3 → 4 → 5, then 6 → 7 for the request the PO picks.
- The PO is the one who writes to the backlog. Step 7 happens only when the PO approves: the story graph pauses (a
  LangGraph `interrupt()`) and waits for that decision. See [Trust and security](/product/trust/).

:::note[Demo state]
`make demo-reset` restores a known state of the whole stack in one command: see [Demo state](/foundations/demo-state/).
:::

## Each step in detail

| Step | Page |
|---|---|
| 0. Stack | [Stack and infrastructure](/foundations/stack/) |
| 1. Seed | [The Cadenza dataset](/foundations/dataset/) |
| 2. Ingest | [Understand the feedback](/product/understand/), and the [connectors](/foundations/connectors/) it reads through |
| 3. Analyze | [Understand the feedback](/product/understand/) |
| 4–5. Prioritize and adjust | [Prioritize the requests](/product/prioritize/) |
| 6–7. Story and push | [Formalize the stories](/product/formalize/) |
