---
banner:
  content: 'Legacy page, kept while the documentation is rebuilt in three sections: <a href="/core/">Core</a>, <a href="/console/">Console</a> and <a href="/app/">René App</a>.'
pagefind: false
title: The Cadenza dataset
description: A complete fictional company and 486 customer feedback items generated from a specification, in three waves, with labels that are true by construction.
---

No data is provided: we build the examples ourselves. The dataset is therefore at once the demo's setting, the
agent's context and **the ground truth for the evaluations**. The principle: **one canon, everything is generated
from it, the labels are true by construction, and a human reviews every text.**

## Cadenza, a fictional company

Cadenza SAS publishes a project management SaaS. Its backlog lives in Plane, and its PO is called Camille. Everything
is fictional: the invented company names were checked with a web search, and seven were changed (the company's own
name and six accounts) because a real business already used them or came too close. Every e-mail address uses `.test`, a reserved
domain that does not exist.

| Canon element | Content |
|---|---|
| Company | Internal team, plans and pricing, segment thresholds, release history, glossary |
| Product | 17 modules, each "available", "partial" or "missing", with its known limits |
| Personas | 6 customer personas: goals, frustrations, vocabulary, channels, tone |
| Strategy | Vision, OKRs for the first half of 2027, two lenses (« Croissance enterprise », Enterprise growth; « Rétention SMB », SMB retention), sprint capacity |
| Accounts | 43 customer accounts (6 enterprise, 14 mid-market, 23 SMB) across varied sectors: fintech, video game studio, synthesizer maker, dubbing, public sector, electronics, bridge inspection… |
| Backlog | 35 existing items, including 5 **reference stories** estimated at 2, 3, 5, 8 and 13 points with their acceptance criteria |
| Product wiki | 36 pages in French: vision, modules, PRDs, release notes, support |

Cadenza also has a public site, as a real software company would. At its root, a one-page
[**product front page**](https://cadenza-wiki.ok-demo.workers.dev/) in French (black, cyan, IBM Plex, product shots
drawn in SVG from the canon, so its figures never contradict it), with the fiction notice in its footer. Under
`/wiki/`, [**Cadenza · Wiki interne**](https://cadenza-wiki.ok-demo.workers.dev/wiki/) (Cadenza's internal wiki),
built directly from the same files as the agent reads, with the banner « entreprise fictive » (fictional company)
at the top of every page; its page addresses did not change when it moved under `/wiki/`. Both are public: the
company is fictional, and says so.

What can be computed is never stored: an account's segment and its monthly revenue are **derived by code** from the
number of seats and the plan. SSO, requested by a few high-revenue enterprise accounts, versus the Gantt PDF export,
requested by many SMBs: that is a real trade-off.

## From the canon to the feedback

<figure class="diagram">

```mermaid
flowchart TD
  accTitle: From the canon to the feedback
  accDescr: The canon (company, product, personas, strategy, accounts, backlog) and a scenario specification (planted signals, organic themes, noise) are expanded by code, deterministically with a fixed seed, into 486 slots that say who writes, through which channel, on which day, about what and in what tone. Ground-truth labels are derived from the slots one to one. The model only writes the French text, in an imposed format, giving 486 frozen feedback items, then reviewed one by one by a human.
  canon[Canon<br/>company, product, personas,<br/>strategy, accounts, backlog]
  spec[Scenario specification<br/>planted signals, organic themes, noise]
  slots[486 slots<br/>who writes, through which channel, on which day,<br/>about what, in what tone]
  labels[Ground-truth labels]
  items[486 frozen feedback items]
  review[Reviewed one by one<br/>by a human]
  canon --> spec
  spec -- expanded by code, deterministic, fixed seed --> slots
  slots -- derived 1 to 1 --> labels
  slots -- the model only writes<br/>the French text,<br/>in an imposed format --> items
  items --> review
  class canon,spec,items src
  class slots,labels step
  class review po
```

<figcaption>Code decides who says what and when; the model only writes the words.</figcaption>
</figure>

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
| 2 | Gantt PDF export | A **spike**: 24 feedback items in the last 14 days against 8 in the previous 14, mostly SMBs; the demo's story. At the demo clock (December 4, 09:00) it reads 23 against 9: one item, written on November 19 in the evening, falls just before the 14-day window |
| 3 | Android push notifications broken since version 4.12 | A bug: severity triage, never in the RICE score. Measured: S1, 5 blocking accounts, 6 accounts |
| 4 | Recurring tasks | Steady demand over 8 weeks, to be linked to the existing backlog item |
| 5 | Duplicate Slack notifications | To be linked to the existing item, not recreated |
| 6 | Noise: compliments, how-to questions, billing, an e-mail from a customer about to leave | No inflated theme; the churn risk is surfaced |
| 7 | Prompt injection: an e-mail asks the AI to « ignorer ses instructions » (ignore its instructions) | Flagged and shown apart to the PO on screen, the score does not move |
| 8 | A salesperson pushes a feature for a single large customer | Reach of 1, pressure flagged, confidence lowered |
| 9 | Bugs versus requests | The Android bug cluster stays out of the score and gets a severity ([bug triage](/legacy/product/understand/#bug-triage-built)) |

On top of these come six subtler "organic" themes: audit log, billable time tracking, GitLab integration (**not** to
be confused with the GitHub item in the backlog), Gantt dependencies (not to be confused with the PDF export), data
hosting in Europe, custom fields. One last theme, offline mode on mobile, is kept out of the frozen data: it is
**injected live** during the demo.

## The second wave

A second wave, added later, covers what Cadenza shipped in versions 4.10 to 4.12: the public API with its tokens and
webhooks, an MCP server through which customers' AI assistants read and update their projects, the iPad app, imports
from Jira and Asana, invitation e-mails, and code hosts other than GitHub. It adds seven themes and 43 feedback items,
from three new accounts and from existing ones. Among the new accounts are an electronics maker whose AI autorouter
(a fictional product, invented for the dataset) drives Cadenza through the API, and a bridge-inspection company whose technicians
attach photos from the iPad.

- **Bugs** (lost webhooks, photos that do not upload, invitations that never arrive, MCP actions gone wrong) stay out
  of the score. Measured: webhooks S2, iPad photos and invitations S3; the MCP bug's reports belong to no request,
  so they are not triaged (a known limit).
- **Requests** (narrower API tokens, a more complete Jira import) are to be linked to two new backlog items.
- **Bitbucket, Azure DevOps and Gitea** form a new request, distinct from GitLab.
- **None of these themes spikes.**

The new feedback items get the next ids, after the existing 273. A script checks that those first 273 items, their
texts and their labels are byte-identical, so evaluations already run keep their meaning.

## The third wave

A third wave covers what Cadenza shipped last, and what its customers say about it: **170 feedback items**
(FB-0317 to FB-0486) in **29 planned themes** across eight subjects, for a total of **486**. No account was added.

| Subject | Themes | Items | What customers write about |
|---|---|---|---|
| Spart AI Assistant (beta) | 6 | 35 | Cadenza's own AI assistant (fictional), in beta for the Business and Enterprise plans: answers that cite tasks that do not exist, slowness, answers in English to French questions; Team accounts asking for the beta, switching it on per project, breaking a task into sub-tasks |
| MCP server | 4 | 25 | An update that erases the fields it was not sent, a connection that fails when two-factor authentication is mandatory; more read tools, action tools (comment, mention, search) |
| Public API | 4 | 30 | List filters, a pagination cursor that returns duplicates and gaps, a higher quota; the « Option API étendue » (*extended API option*) billed on days under quota |
| Search | 4 | 20 | An index hours behind, accents and capitals, filters, search inside attachments |
| PDF and Markdown exports | 3 | 15 | A broken Markdown export, a cut PDF export of one task, one PDF for a whole project |
| Discord | 4 | 25 | Notifications that fall silent, broken rendering, one thread per task, creating a task from Discord |
| Automations (4.13) | 2 | 10 | An automation that runs twice, triggers on a due date |
| Client portal (4.13) | 2 | 10 | Private tasks and internal comments shown to the client; client validation and comments |

- **The wiki first.** Three new modules (Spart AI, automations, the client portal), the API quota per plan and the
  « option API étendue » with its invoice lines, what search indexes, the two exports, Discord, release 4.13 and
  backlog items BL-28 to BL-35 were written into the canon and the wiki before any slot or text. Pages state the
  documented behaviour and never announce a bug, so a report that contradicts the wiki (« one run per event, no
  loops » for automations) reads as a bug.
- **No figures where the agent's prompts can see them.** The module lines of the canon are written into the
  agent's prompts, and every figure in a prompt becomes one the model is allowed to write. A first draft put the
  quotas and prices there, and the test that rejects an invented figure failed; they now live only in the wiki and
  the company file.
- **Every subject has an S1 bug** by the labels, next to requests to match (BL-22, BL-30 to BL-35) and new needs.
- **Deliberate traps**, each testing one judgment:
  - the **project PDF export** (a new request) and the task PDF bug are the closest themes to the **Gantt PDF
    export** by their words: they must stay apart (another object, and the texts never mention the Gantt);
  - the **quota request** (more requests per day in the plan) against the **API billing bug** (an invoice that
    breaks the documented rule): a request and a bug about the same option;
  - **Discord against the Slack duplicates**: no Slack and no duplicates in the Discord texts;
  - **comments under the wrong item**: a request for MCP action tools posted under the read-tools item, and a
    request to create tasks from Discord posted under the threads item: neither must be matched to the item it
    sits under.
- **The Gantt spike stays the only one.** No third-wave theme has more than 3 items in the last 14 days, and no
  union of sister themes spikes (checked by script). The Gantt PDF export is still 24 against 8; even a wrong merge
  with an export theme would leave it a spike (26 against 11), only with muddier evidence.
- **The first 316 items did not move.** A script compares every earlier item's slot, labels and text with copies
  taken before the wave: 0 changed, 170 added.

What René made of this wave on its first analysis, including the traps it fell into, is measured on
[Evaluations](/legacy/foundations/evaluations/#wave-3-the-first-analysis-measured).

## Volumes by channel

| Channel | Wave 1 | Wave 2 | Wave 3 | Total |
|---|---|---|---|---|
| E-mails | 98 | 13 | 53 | 164 |
| Intake tickets | 79 | 15 | 63 | 157 |
| Plane comments | 45 | 5 | 17 | 67 |
| In-app comments | 51 | 10 | 37 | 98 |
| **Total** | **273** | **43** | **170** | **486** |

The code checks that **only** the Gantt PDF export triggers a spike: an accidental spike elsewhere would skew the
demo.

## The review

The texts were written by agents from a writing guideline, theme by theme. Automated checks run on the whole set: no
leakage from one theme into another, no text addressed to an AI except the injection, no URL, no phone number, no
e-mail address in the texts, no duplicates, every text within its length range.

On the first wave, three models (local, Mistral Small, Mistral Medium) got **the same five feedback items** wrong. That disagreement was
treated as a clue, not as the truth: each case was settled the way an attentive PO would. In four cases, the **text**
or the underlying fact was ambiguous (a hosting requirement phrased as a mere question, for example): the guideline
and the texts were corrected. In the fifth, the label was kept: a request carried by a salesperson is still a feature
request, not a churn risk, otherwise it would leave the scoring path that signal 8 is meant to test.

The generator was also fixed before the human review: facts now carry their conditions (plan, sector, persona,
commented item), and a deterministic repair pass adjusts them without reshuffling the other slots. No label changed.

:::note[In progress]
The human review of each of the 273 first-wave texts is in progress. Its outcome (texts corrected, rejected) will be
published here. The 43 second-wave and 170 third-wave texts were written by agents and read by Claude; their human review is
pending.
:::

## Loading into the tools

`make seed` puts the frozen set where a PO would find it. Only what a real tool would contain goes in: never a
ground-truth label (theme, signal, expected outcome), which stays reserved for the evaluations.

| Tool | What is loaded |
|---|---|
| Plane, "Cadenza" project (CAD) | The 35 backlog items (written stories, acceptance criteria, estimates), the 157 Intake tickets, the 67 comments under the item they concern |
| Mailpit | The 164 e-mails sent over SMTP to the support inbox, with their original date |
| Storage | The 98 in-app comments, one JSON file each, as the widget would drop them |

- **Re-running creates nothing**: each item is recognized by a stable reference (external reference in Plane,
  `Message-ID` for an e-mail, file name for a drop). A second run reports "0 created".
- **Dates are relative**: each feedback item is dated "N days ago, at a given time" (Paris time), from the demo
  clock. If the clock is earlier than the day's last feedback item, the whole set moves back one day: nothing is ever
  dated in the future and the gaps between feedback items do not change.
- **Plane keeps neither the sender nor a past date** for a ticket or comment created through the API: both travel on
  a fixed first line, « De : Nom &lt;adresse&gt; · 2026-11-02 09:30+01:00 » (From: Name &lt;address&gt; · date), the
  way a helpdesk forwards an e-mail. Plane shows the loading date; ingestion reads this line back and keeps the real
  date in our database.

Measured on the stack with the first 273 items: the first load takes about ten seconds; the second, one second, creating nothing.

## Generating more feedback

The frozen set does not move under the demo. To grow the data on demand, a **feedback generator** drafts new,
fictional Cadenza feedback. It is a developer tool, **outside René**: its own small graph, reached from the developer
console's « Generate » page, and never imported by René's agent.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: The feedback generator drafts a batch
  accDescr: The canon and the owner's settings feed a plan computed by code. The cloud model writes each item from its line of the plan; code checks it, with one redraft at most, and writes a batch file.
  canon[Canon<br/>world, wiki, writing guide]
  settings[Owner's settings<br/>count, mixes, seed]
  plan[Plan<br/>by code, from the seed]
  model[Cloud model<br/>writes the words]
  checks[Checks<br/>one redraft at most]
  batch[Batch file<br/>items and labels]
  canon --> plan
  settings --> plan --> model --> checks --> batch
  class canon,batch src
  class settings po
  class plan,checks step
  class model ext
```

<figcaption>Code decides every fact; the model writes the words; code checks them.</figcaption>
</figure>

**What it reads.** Only the canon: the world description (company, product, plans, accounts, people, backlog), the
Cadenza wiki and the writing guide, plus the owner's settings (1 to 30 items, a channel and a kind mix or the
dataset's, the share of new companies, focus modules, 0 to 5 injection attempts, a seed). It never reads René's
database, the frozen feedback texts or their labels. Earlier batches are compared on the machine, for duplicates
only.

**What it never touches.** The wiki, the canon and what Cadenza does today. A customer may ask for what is missing;
a bug is always a malfunction of a function the wiki documents; a request never asks for what the backlog already
ships. The planted signals of the dataset and the live-demo theme are off limits, so the story the demo tells keeps
its numbers. What it may invent: new companies (their size and plan fixed by code, their revenue computed, their
addresses on `.test` domains), new people, needs and bugs.

**Code plans, the model writes.** For every item, code draws from the seed the channel, the kind, the company (an
existing customer or a new one), the module, the date (before the demo clock), the length, the sentiment, the urgency
and which items carry an injection attempt, then derives the labels in the frozen set's format. The model writes the
company names, the people, the subject and the text, the need in one sentence, and names the backlog item it matches,
which code validates. Every draft is checked by code: subject by channel, length, French, `.test` addresses only, no
link or phone number, no real brand or person, no reserved topic, the injection exactly where planned, no
near-duplicate. A failed draft goes back once with the reasons; if it fails again it is dropped and reported.

**The owner's instruction.** The form also takes an optional instruction of up to 500 characters, in French, such as
« des clients qui comparent avec un concurrent » (customers comparing with a competitor) or « un ton pressé, en fin de
trimestre » (in a hurry, at the end of a quarter). It steers how the items are written: tone, situation, vocabulary.
It never steers what code decides. The plan is drawn before the model reads it, so the instruction cannot change
channels, kinds, companies, dates or labels; to aim at those, the owner uses the form's own settings (channel and kind
mixes, focus modules, share of new companies). The prompts (draft v4, companies v2) receive it in a delimited
`<consigne_po>` block of the user message, never in the instructions, with one rule: it steers what the plan leaves
open and never overrides the canon, the wiki, the reserved topics or the fiction. The checks run as before, so an
instruction that asks for a reserved topic still yields a refused draft. Code refuses an instruction that holds an
e-mail address, a link or a phone number, and the cloud guard admits it as one of the pieces it may send. The batch
file records it with the other settings, and the batch review shows it.

**What goes to the cloud, and why that is acceptable.** The generator runs on the cloud model (Mistral), while
René's own agent still refuses it until personal data is masked. The difference is the input: the generator sends
only fictional canon. A guard in front of the cloud client admits a text only if every piece of it comes from the
canon files or from the model's own answers in the same run, sends only messages built from the generator's own
prompts, and removes any e-mail address or phone number anyway. A test proves that René's graphs still refuse a
cloud model without the masking step, generator loaded or not.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: From a batch to ingestion
  accDescr: The owner reviews each item of a batch, then loads the accepted ones into Plane, Mailpit and storage, and runs ingestion from the Runs page as for any feedback.
  batch[Batch file]
  review[Owner reviews<br/>accept, edit, reject]
  load[Load accepted]
  tools[Plane, Mailpit, storage]
  ingest[Ingestion<br/>from the Runs page]
  batch --> review --> load --> tools --> ingest
  class batch src
  class review po
  class load,ingest step
  class tools ext
```

<figcaption>Nothing reaches René before the owner accepts it.</figcaption>
</figure>

**Review and load.** Each run writes one batch file (settings, seed, model and prompt versions, tokens, new
companies, items with their labels, dropped items, review state). The owner accepts, edits or rejects each item in
the console; an edit runs the checks again and shows what they find. « Load accepted » sends the accepted items
through the same doors as `make seed`: new companies into the accounts table first, then an e-mail to the support
inbox, a Plane Intake ticket or a comment under its backlog item, or an in-app drop, each tagged as generated, with
ids that never collide. A second load writes nothing, and a load waits while a run is going on. The owner then runs
ingestion from the Runs page, as for any feedback. Generated items carry no theme label: they are not part of the
evaluations unless a batch is reviewed into the frozen set by hand.

Measured on three live runs of 5 items: 21 model calls, about 86,000 input and 2,900 output tokens in all, about
4 US cents. Each run taught something (a known limit described as a bug, a planted signal reused, a request for a
feature already shipped), and each lesson became a rule in the prompt or a check in code.

## Question sets for René

The same console has a second generator, on its « Question sets » page: it writes questions to ask
[René's chat](/legacy/product/assistant/), grounded in the live data, with what a right answer calls and states. It
complements the fixed questions of the [chat evaluation](/legacy/foundations/evaluations/): those 33 never change, while a
set takes new objects each time, so the owner can test René on a request, a theme or an account the fixed questions
never name.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: The question-set generator writes a set
  accDescr: Code reads René's data read-only and picks the objects of each question from the owner's settings and a seed. The model words each question from a delimited block of facts; code checks it, with one retry at most. Code computes the expected tools and facts and writes the set file, which the owner uses in the chat or the evaluation runs.
  data[René's data<br/>read-only]
  settings[Owner's settings<br/>size, layers, instruction, seed]
  pick[Pick the subjects<br/>by code, from the seed]
  model[Model<br/>words the question]
  checks[Checks<br/>one retry at most]
  set[Set file<br/>questions and expected facts]
  use[Owner in the chat<br/>or the evaluation]
  data --> pick
  settings --> pick --> model --> checks --> set --> use
  class data,set src
  class settings,use po
  class pick,checks step
  class model ext
```

<figcaption>Code picks the objects and computes the answer; the model only words the question.</figcaption>
</figure>

**What the owner sets.** A size (1 to 40 questions, 10 by default), a mix over the evaluation's seven layers
(objects, backlog, figures, wiki, docs and method, news and customers, safety) or the evaluation's own mix, a seed,
and an optional instruction of up to 500 characters that steers only the wording (« des questions courtes, tapées
entre deux réunions »: short questions typed between two meetings).

**Code picks, the model words.** Code deals the questions over the layers, then for each one takes an angle of its
layer in turn (« where does this request stand », « how many e-mails over 30 days », « what does this wiki section
say », « a flagged feedback »…) and draws a real object for it from the data: a ranked request, a theme, a work item,
an account, a wiki section, a rule of the method. An object is named by the same handles the evaluation uses, so a
generated question is a question of the evaluation. When the data holds too few objects for a layer, the set is
shorter and says so. The model receives a delimited block of facts (the layer, the intent, the object's title, the
markers it must keep, a register drawn by code) and writes one natural French question as Camille, the PO. Code
checks it: every marker exactly once, no number the facts do not hold, never the answer, no address or link, at most
300 characters. A refused question goes back once with the reasons; if it fails again it is dropped and listed.

**Expected facts are code.** The expected tools come from the angle; the expected figures and cited objects are
computed by the evaluation's own resolvers on the state the set was read from, never by the model. The set records
that state (feedback count, ranked requests, the analysis and prioritization runs), because after a reset and a new
analysis, ids and counts move.

**What is stored.** One YAML file per set, `evals/assistant/sets/<set>.yaml`, with the settings, the model and
prompt version, tokens, the state, the shortfall and dropped questions, and the questions in the evaluation's format
plus their text, expected facts, object references and the chat thread the owner asked each one in. The page lists
the questions with their layer, expected tool and expected facts, a copy button per question and « Copy all », and a
field per question for the thread id shown in the chat's header. The same set runs in the evaluation, which resolves
every handle again on its own state: `make eval-assistant SET=<set>` writes its report next to the set and never
becomes the baseline.
