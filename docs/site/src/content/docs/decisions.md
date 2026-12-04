---
title: Architecture decisions
description: Every structural choice, its reasons, the alternatives rejected and the trade-off accepted.
---

Every structural choice is recorded as a short decision (ADR): the decision, why, the alternatives rejected, and when
to revisit it. Superseded decisions stay visible: they are part of the story.

## The agent

**ADR-001 · FastAPI and LangGraph for the agent.**
Explicit graphs give inspectable steps, a persisted human pause and streaming.
*Rejected:* plain LangChain chains (no persisted human pause), CrewAI or a multi-agent system (opaque,
disproportionate). *Revisit if* the graphs stay linear, with no pause.

**ADR-002 · Workflows rather than autonomous agents for the three core functions.**
Predictable, testable and robust on small local models. Free-form tool calling is reserved for the conversation.
*Rejected:* a single agent that does everything (unstable JSON, a demo that is hard to make reliable).
*Trade-off:* less flexibility; a comparative measurement against a free-form agent is planned
([spikes](/foundations/spikes/)).

**ADR-003 · The LLM reads, the code computes.**
RICE, reach, confidence and trends are pure Python: reproducible, explainable, tested. The model only makes the
judgments (impact, wording), with a rubric and citations.

**ADR-008 · Human approval before any write to the backlog.**
The PO remains the decision-maker; the agent proposes and justifies.

**ADR-039 · The model judges once; code re-ranks; the PO corrects the model's inputs.**
A prioritize run saves each judgment of the model; the ranking is then rebuilt by code, instantly, for any
strategic lens and any correction. The PO corrects Impact, effort and the MoSCoW ceiling; Reach and Confidence
are counted from the feedback and change only with it. An explanation written for another ranking is flagged.
*Rejected:* calling the model again on every change (slow, and the ranking would move by chance).

**ADR-042 · Bug triage: three severities from two criteria counted in accounts; recency shown, never a level.**
A bug request is never ranked by RICE; code gives it a severity from its bug reports, counted in accounts, never in
messages. Blocking: at least 2 accounts sent a report at urgency 3, the top of extraction's scale. Wide: at least 5
accounts report it, or one of them is an enterprise account. S1 = both, S2 = one, S3 = neither; the thresholds are the
PO's policy in the strategy file. A report flagged as instructions to an AI is set aside and listed; a report with no
account counts as a report, not an account. The first and last report and the last 14 days are shown beside the
level, never folded into it: a bug nobody mentioned lately is not less broken. Computed when read (`GET /triage`), at
the demo clock, with no model call and nothing stored; both screens read it. Measured at the demo date: Android push
S1 (5 blocking accounts, 6 accounts), webhooks S2, iPad photos and invitations S3, the same a day either side, after
`make demo-reset` and on the dataset's labels. *Rejected:* a severity given by the model (counting is code's), an
average urgency (one loud account moves it), a fourth level for bugs quiet for 14 days (it flipped the invitations
bug within a day of the demo date). *Trade-off:* "wide" rests on one account for Android; 11 bug reports belong to no
request and are not triaged, among them the MCP-server bug's 6; the PO cannot override a severity. See
[Understand](/product/understand/#bug-triage-built).

**ADR-038 · One pause for the PO, and Plane's external id against duplicates.**
The stories graph stops once, on the drafted story; the PO approves it (edited or not), rejects it or asks for
another. The work item created in Plane carries an external id that belongs to the story: the agent looks it up
before creating, and Plane refuses a duplicate. A resume after a crash therefore finds the work item instead of
creating a second one. The PO edits the words, never the list of evidence. *Rejected:* trusting only our own database
(it cannot see a work item whose answer was lost). *Trade-off:* the INVEST critique and the estimation will slot in
before the pause.

## The language models

**ADR-004 · Local or cloud model, as you choose.** *(Supplemented by ADR-019, 020 and 024.)*
Data sovereignty and cost (the feedback is customer data), plus a fallback for the demo. The comparison is
*measured*, not asserted. The cloud model is a dated, pinned identifier (`mistral-medium-2604`, chosen after the
spike).

**ADR-019 · The local model runs on a dedicated Mac mini.**
The demo laptop keeps its memory for Plane; the Mac mini serves the model over the local network, with no sleep and
no unloading. *Risk:* a network dependency at the demo venue, covered by the fallback ladder (cloud, tethering,
replay). *Revisit if* the measured throughput does not clear the set threshold (it did).

**ADR-020 · Embeddings computed inside the API process.**
Independent of the chat model: no dimension conflicts, no recomputation when switching models, no customer text sent
to a cloud API, no dependency on the Mac mini for ingestion. *Amendment after measurement:* `embeddinggemma-300m`
rather than MiniLM (better theme purity, longer texts). *Trade-off:* 75 s of computation for the full set, paid
once.

**ADR-024 · One LLM layer: a self-hosted OpenAI-compatible provider, the cloud behind pseudonymization, replay, no
LlamaIndex.**
"Local" means any OpenAI-compatible server we host: an unreachable Mac mini becomes an ordinary server outage (3 s
timeout, health check, fallback to replay). The cloud requires a pseudonymization component, enforced by code.
*Rejected:* one class per local tool (same API); LlamaIndex (a duplicate of LangChain/LangGraph for a few hundred
documents).

**ADR-030 · Extraction's urgency is deliberately not tuned further.**
Every disagreement with the dataset's labels is one level off, never 1 against 3: the model leans to "2". Tuning the
rubric further would fit the prompt to our own grid rather than improve the product, and the evaluation reports both
exact agreement and agreement within one level. *Rejected for now:* recalibrating the rubric on the misses
(overfitting). *Note, with ADR-042:* urgency now drives bug triage's "blocking" criterion, and the lean shows live:
one account's Android reports peak at 2 where the labels say 3, so 5 blocking accounts instead of 6. The criterion
needs only 2, so no level changes; urgency stays untuned and measured.

## The data

**ADR-007 · Postgres and pgvector, no separate vector database.**
A single database for the data, the embeddings and the graph state. The volume is small.

**ADR-009 · A purpose-built dataset with planted signals.**
No data is provided; the planted signals turn the demo set into an evaluation set.
See [the dataset](/foundations/dataset/).

**ADR-014 · Targeted retrieval on Postgres.**
Four specific uses (feedback search, backlog matching, strategic context, examples for estimation), each measured.
*Rejected:* LlamaIndex, a dedicated vector database, GraphRAG (disproportionate).

**ADR-022 · Demo clock and stable themes.** *(Implemented by ADR-041.)*
A frozen "now" date drives every time-relative computation; themes have a stable identity and new feedback joins the
existing themes. Without this, a live injection reshuffles the themes and the ranking, and the planted spike fades
between preparation and demo day.

**ADR-041 · New feedback joins a theme by the grouping's own rule; trends computed on read.**
Before the remainder is grouped, a new item joins an existing theme when it is, on average, within the grouping's
own distance (0.41) of the theme's members. New items are grouped first: a group of 4 or more joins a theme whole or
becomes a new theme whole. A theme's name never changes. Trends compare the last 14 days with the 14 before, on the
demo clock, computed when the themes are read and never stored; a theme is rising with at least 8 recent items and
more than +50%. Measured on the live data: 4 items joined, all 4 to the right theme, 0 wrong, no model call; the
Gantt PDF export is the only rising theme for every demo date from December 2 to 6. *Rejected:* a second similarity
threshold (one more number to explain), weekly windows (they miss the planted spike), a minimum of 5 (small themes
spike by chance), trends stored by the graph (stale as soon as the clock or the data move). See
[Understand](/product/understand/).

## The simulated environment

**ADR-005 · Plane as Cadenza's project management tool.**
A real open-source tool with an API, an *Intake* queue and webhooks: the stories land in a real backlog. It keeps its
own Postgres 15 database. *Trade-off:* Plane is memory-hungry, and its API recently changed vocabulary ("issues"
became "work items"): every URL is kept in a single place.

**ADR-006 · Mailpit for the e-mail channel.** *(The storage part is superseded, see ADR-023.)*
A real protocol (SMTP), no external account; moving to a real mail service only changes the connector.

**ADR-010 · A single docker stack, no profiles.**
One command starts the product and the entire simulated company. The product / simulation split is conceptual, not
technical.

**ADR-011 · Prefect for automation.** *(Scope reduced: "Full" horizon.)*
Prefect decides *when* (scheduling, retries), LangGraph decides *how* the agent reasons. Live injection during the
demo goes through a simple API endpoint.

**ADR-012 · BookStack as the product wiki.** *("Full" horizon.)*
A solid REST API, a light install; it gives the agent the strategic context (OKRs, personas) to judge impact.

**ADR-013 · Traefik as the single entry point.**
Readable `*.localhost` addresses, no port juggling, UI and API on the same origin.

## Storage

**ADR-018 · Cloudflare R2 for object storage.** *(Superseded the same day by ADR-023; R2 remains a configuration
option.)*
A managed S3, no container. *Trade-off at the time:* the raw feedback in a cloud bucket.

**ADR-023 · Self-hosted S3 with silo, shared by Plane and PO Copilot.**
No network dependency for storage during the demo, no cloud credentials, Plane's file uploads work, and "customer
data stays in your infrastructure" is true again. Switching to R2 is an address and keys. *Revisit if* the demo must
run without the stack, or if managed storage is wanted.

## Trust and the demo

**ADR-040 · A message from the Cadenza team that names one customer account is attached to it, marked as relayed.**
A salesperson writes from Cadenza's own domain, which matches no account. Code looks in the text for the full names
of the accounts, from the closed list: exactly one named, the message is attached to it; none or several, it stays
unattached, never guessed. Every team message is marked as such, and that mark caps the confidence of a request
backed only by one account or only by the team. *Rejected:* asking the model which customer a message is about (code
can decide from a closed list). *Trade-off:* a short name or an abbreviation links nothing. See
[Trust and security](/product/trust/).

**ADR-015 · An MCP server that exposes PO Copilot.** *("Full" horizon.)*
It reuses the same service layer, makes the agent usable from any MCP client and keeps human approval (it only
proposes). *Rejected:* one MCP server per internal tool.

**ADR-016 · A trust layer.**
Pseudonymization toward the cloud, a guard against prompt injection, pressure detection, honest handling of weak
signals. Customer feedback is untrusted input and personal data. See
[Trust and security](/product/trust/).

**ADR-017 · A deterministic demo.**
A reference state restorable in one command, a frozen simulation, replay mode and a backup video: the demo must not
depend on luck.

**ADR-021 · This site: Astro Starlight, served by Cloudflare.**
GitBook-style navigation and search in a static site, deployed on every push by Cloudflare's Git integration. An
automated check blocks secrets, private addresses and real e-mail addresses. *Rejected:* GitBook as a SaaS (hosted
outside Cloudflare). *Amendment:* a Worker serving static files rather than a Pages project (Cloudflare's current
path for static sites), protected by Cloudflare Access from the start; the build fails if the check finds a problem.
See [This site](/this-site/).

**ADR-036 · A bilingual site, English is the reference.**
The site exists in English and French, with a language picker; English is at the root and is the reference, French
is its translation under `/fr/` (decided the same day: French first, then switched to English, since this is a
technical documentation). Real product artifacts (prompts, model outputs, customer quotes) stay in French in the English
version, with a short gloss. *Rejected:* machine translation at build time (unreviewed text on a public site).
*Trade-off:* every change is written twice.
