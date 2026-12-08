---
title: Architecture decisions
description: Every structural choice, its reasons, the alternatives rejected and the trade-off accepted.
sidebar:
  order: 90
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
*Trade-off:* less flexibility. *Measured (2026-12-04, an anecdote, not a statistic: 3 runs on 10 fixed items):* one
free agent with three read tools answered in 2 model calls and about 40 s, all 10 items valid, no invented id, the
injection flagged and not obeyed, every run; but in every run 3 of its 5 RICE scores disagreed with its own factors,
and its answer came wrapped in a Markdown fence rather than as data. The workflow does the same 10 items in 10 calls
and 25 s, with the arithmetic in code. The failure observed is the one ADR-003 exists for
([the baseline](/legacy/foundations/evaluations/#a-free-agent-measured-the-baseline)).

**ADR-003 · The LLM reads, the code computes.**
RICE, reach, confidence and trends are pure Python: reproducible, explainable, tested. The model only makes the
judgments (impact, wording), with a rubric and citations.

**ADR-008 · Human approval before any write to the backlog.**
The PO remains the decision-maker; the agent proposes and justifies.

**ADR-031 · The scoring values, confirmed by the owner.**
The values the scoring code reads from the strategy file. MoSCoW by cumulative share of the sprint's capacity (the
DSDM rule): Must ≤ 60%, Must + Should ≤ 80%, all three ≤ 100%, the rest Won't. Effort in story points from a T-shirt
size: XS 1, S 2, M 5, L 8, XL 13. Impact on the classic RICE scale 0.25 / 0.5 / 1 / 2 / 3, each level described
against the semester's objectives. Confidence from three countable checks (at least 5 feedback items, at least 2
channels, 70% agreement on polarity): all three → 100%, two → 80%, fewer → 50%. A MoSCoW proposal, the model's or the
PO's, is a ceiling: code may lower it when the budget is spent, never raise it. *Rejected:* WSJF or value/effort
alone (kept as a second view); a confidence given by the model (not countable, not explainable). *Revisit if* the
real capacity rule differs, or a reviewer expects another framework.

**ADR-034 · Prioritization's model steps: one item at a time, evidence chosen by code, figures checked.**
The prioritize graph alternates code and model. Code picks the evidence; one call per request gives an Impact level
from the strategy's rubric, with citations, and a T-shirt effort anchored on reference stories; code scores; one call
per item proposes a MoSCoW category from code's facts, with no customer text; code applies the capacity rule; one call
per item explains the score, including the thresholds, computed by code, that would make it overtake the item above.
The model sees at most 8 evidence items, one per account in turn. On the single retry, code refuses a citation outside
what was shown and any figure absent from the model's input. A flagged item is shown to no call, and a proposal can
only lower a category: tested with a fake model that obeys injections. *Rejected:* one MoSCoW call for the whole set
(the model would compare and sort, and one item's text would sway another's category); raw feedback ids as citations
(easier to invent); an explanation computing its own "what would change" (arithmetic in a prompt). *Trade-off:*
numbers written in words escape the check; the T-shirt effort is the most fragile factor. First live ranking: 30 of 30
calls valid, 103 s.

**ADR-035 · MoSCoW capacity: Musts first.**
An owner decision on the first live ranking. Applied in RICE order, the capacity rule let three Coulds ranked above
SSO take 33 of the 40 points, and SSO, proposed Must (13 points), ended Won't. DSDM commits the Musts first: code now
places items by ceiling (proposed Musts, then Shoulds, then Coulds), in rank order within a ceiling, each in the
highest category from its ceiling down that still fits; the decisions are still shown in rank order. *Rejected:* one
pass per category (a smaller, lower-ranked Must took the budget and pushed a bigger, higher-ranked Must to Won't,
caught by an existing test); keeping rank order (a nice-to-have never outranks a must-have for capacity). The scoring
code stays at 100% line and branch coverage.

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
[Understand](/legacy/product/understand/#bug-triage-built).

**ADR-047 · Strategy lenses explain, they do not distort; the news and the digest are written by code.**
Owner decisions. A lens changes one thing, the Reach weight per segment, read from the strategy file with the
objectives it serves; the Demandes (*Requests*) page (TU.7: now Priorisation) shows those weights and key results next to the ranking (`GET
/strategy`), and the wiki's lens page states the same numbers. No lens touches Impact, Confidence or Effort, and no
ranking is tuned to a story: under « Croissance enterprise » SSO goes from 7th to 6th, not higher, and the screen says
why. Home's « Depuis votre dernière visite » (TU.7: now the Tableau de bord, *Dashboard*) (`GET /home/since`) and the weekly digest (`POST /digest/send`, through
Mailpit, to a fictional `.test` address) are computed and written by code from the same news: counts, rising themes,
S1/S2 bugs, the agent's last runs; no model call, no customer text in the mail, every value escaped. No time-saved
figure: we cannot measure it. *Rejected:* a digest written by the model (nothing in it needs judgment, and code cannot
invent a number). *Revisit if* the PO wants the digest on a schedule. See [Prioritize](/legacy/product/prioritize/) and the
[product overview](/legacy/product/overview/).

**ADR-038 · One pause for the PO, and Plane's external id against duplicates.**
The stories graph stops once, on the drafted story; the PO approves it (edited or not), rejects it or asks for
another. The work item created in Plane carries an external id that belongs to the story: the agent looks it up
before creating, and Plane refuses a duplicate. A resume after a crash therefore finds the work item instead of
creating a second one. The PO edits the words, never the list of evidence. *Rejected:* trusting only our own database
(it cannot see a work item whose answer was lost). *Since then:* the INVEST critique and the estimate slot in before
the pause, as planned (ADR-044); the pause itself is unchanged.

**ADR-044 · An INVEST critic, one revise loop, and a relative estimate held to its comparisons.**
Between the draft and the PO's review, the stories graph adds `invest_critic ⇄ revise` (two revisions at most, then
the story goes to review as it is, its verdict shown) and `estimate`. The critic gives each INVEST letter `ok`,
`fragile` or `ko` with a reason; code decides that a story passes (no `ko`) and where it goes. The estimate is
relative: the model compares the story with every reference story of the canon (five delivered stories at 2, 3, 5,
8 and 13 points, ordered by in-process similarity), gives per reference a reason then « plus petite », « comparable »
or « plus grosse », then Fibonacci points. Code refuses, on the single retry, a missing, repeated or unknown
reference, a figure the model did not read, and a relation that contradicts the points. The scale rounds: « plus
grosse » needs at least the reference's points, « plus petite » at most, « comparable » one step either way. Above 13
points code asks for 2 or 3 sub-stories. A step that fails after the retry stores why, and the story still reaches
the PO. An approved story's points replace the T-shirt Effort in RICE. *Measured* (local): critic, 6 broken letters
of 6 caught, one false `ko` in 5 good stories; estimate, leave-one-out, 15 of 15 answered, 9 exact, 12 within one
step, stable over 3 rounds. *Why the rounding:* with a bare « plus grosse » the model sometimes described the
reference, not the story; naming the subject fixed it, but a strict order left no value for a story between two
neighbouring references (8 and 13), and a live draft was refused twice; a prompt rule for that case made the model
worse (6 refusals in 15). *Rejected:* code computing the points from the relations (the bracket between neighbours is
empty or ambiguous; the model's number is the judgment); absolute estimates in days (points mean something only
against work the team has sized). *Revisit if* the leave-one-out falls below 10 of 15 within one step, or the PO
overrides most estimates. See [Formalize](/legacy/product/formalize/).

**ADR-045 · The chat assistant: a hand-written loop, native tools, a separate checked answer, turns followed over SSE.**
Owner go on the chat plan, after an independent review (6 defects fixed). The graph is `prepare → agent ⇄ tools →
answer`, written by hand rather than with LangGraph's prebuilt agent (deprecated; its successor needs a package we do
not have). The agent calls tools natively; its own text is never shown; if its first try of a turn calls no tool,
code reminds it once. The answer is a separate streamed structured call that code checks: every ref typed and
returned by a tool, every figure (inside link labels too) in the tools' data, the question or the screen notes; one
retry with the reason, then a code-written fallback, so no unverifiable number reaches the PO. Six tools, read-only
but `draft_story`, which runs the stories graph and stops at its pause; there is no Plane tool. A draft starts only
on the PO's explicit ask, for a request the PO named, selected, or saw before any customer text that turn, which
closes the injection path. Each turn runs in the background, followed over SSE with a per-conversation sequence
number: it survives a page change, a reload and a reconnect; Stop is idempotent; a second message while one runs
gets 409. *Trade-off:* the live view is in memory (an API restart ends a running turn; the saved conversation
survives), the search is cosine only, one conversation per browser, 10 to 20 s to the first token on the local
model. *Rejected:* the prebuilt agent (above); free-text answers (nothing for code to check). *Revisit if* the
fallback rate passes one answer in five, or a cloud provider is unlocked. See [The assistant](/legacy/product/assistant/).

**ADR-054 · One reference grammar for René; code reads the objects the PO named before the model.**
An object has one name everywhere: in the PO's question, in what the model asks a tool for, and in an answer's
links. The model writes `type:id` (`fb:397`, `request:34`, `theme:12`, `story:5`, `backlog:17` for CAD-17, and
`account:`, `wiki:`, `doc:` for the lanes to come); a wrong reference is an invalid call whose one retry shows the
grammar. When the PO names an object (« demande 34 », « #397 », « CAD-17 »), code finds it, never from a bare
number (« 34 comptes » names nothing), reads it with `get_object` before the model's first call, and puts that read
in the conversation as if the model had asked; the window marks it « trouvé par René ». At most three per message;
the screen's selection joins only when the question points at it (« pourquoi ce rang ? »). A missing object is a
note, not a failure. `get_object` replaces `explain_item`: a request reads as its page does (one builder for both),
rank and factors included, so « why this rank? » is one read. The tool count and the story-draft guard are
unchanged. *Rejected:* one getter per type (seven tools to choose from); letting the model guess ids; the read as
text in the PO's message (kept as the fallback if the local model's chat template refuses the synthetic call).
*Revisit if* the objects layer of the [assistant evaluation](/legacy/foundations/evaluations/) falls below its baseline.
See [Naming an object](/legacy/product/assistant/#naming-an-object).

**ADR-033 · LangGraph Studio runs locally on the live graphs, without tracing.**
A developer command starts LangGraph's development server inside the API container, with tracing and analytics off,
reachable only from the machine itself. A Studio run uses the same compiled graphs as the command-line runs, bound to
the live dependencies, with the step recorder and the model-call log attached, and writes its own run row. Studio's
packages are installed into the running container on demand, not baked into the image. *Rejected:* a fork of the
graphs for Studio (two code paths); the packages in the image (+151 MB); LangSmith cloud tracing (no raw personal
data to a cloud service). *Trade-off:* a reinstall after each rebuild; the runtime model switch does not reach the
Studio process.

## The language models

**ADR-004 · Local or cloud model, as you choose.** *(Supplemented by ADR-019, 020, 024 and 055.)*
Data sovereignty and cost (the feedback is customer data), plus a fallback for the demo. The comparison is
*measured*, not asserted. The cloud model is a dated, pinned identifier (`mistral-medium-2604`, chosen after the
spike).

**ADR-019 · The local model runs on a dedicated Mac mini.**
The demo laptop keeps its memory for Plane; the Mac mini serves the model over the local network, with no sleep and
no unloading. *Risk:* a network dependency at the demo venue, covered by the fallback ladder (cloud, tethering,
replay). *Revisit if* the measured throughput does not clear the set threshold (it did).

**ADR-020 · Embeddings computed inside the API process.** *(Superseded in part by ADR-055: the same model now runs on the self-hosted model server; in process is the fallback.)*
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

**ADR-026 · The console playground: the one free-text model call.**
An owner decision. The developer console has a playground to talk to the active model during the build. It is the
only call without structured output, acceptable because a person reads the answer and no code parses it. It goes
through the same LLM layer, the same one-request-at-a-time gate and the same pseudonymization path; replay and a
locked cloud provider are refused before any token; conversations are bounded. The product screens never use it.
Also decided: an early version of the chat assistant comes right after the first gate, with the tools that exist
then, so the agent can be tried along the build. *Trade-off:* one exception to the structured-output rule, kept to a
tool whose answer no code reads.

**ADR-029 · The extraction prompt knows the product: the module catalog, rendered by code.**
An owner decision. Version 3 of the extraction prompt carries "what Cadenza does today": one line per module of the
product catalog, with its features, built by code and placed once in the system message (customer text never goes
there). Known limits and missing modules are left out: the list answers "does this exist?", the backlog answers "what
is missing?". Measured on the 273 items, same model, version 2 → 3: correct type 96.3% → 97.8%, questions read as
requests 6 → 2, no new error, urgency exact 72.2% → 76.1%. *Cost:* median latency per call 2.0 s → 2.4 s, sentiment
polarity 77.3% → 75.7%, and one item left unprocessed after its quote was refused twice. *Rejected:* a hand-written
list in the prompt (two sources drift); retrieving the relevant product pages for each text (later). *Revisit if*
the catalog grows past a few dozen lines. See [Evaluations](/legacy/foundations/evaluations/).

**ADR-030 · Extraction's urgency is deliberately not tuned further.**
Every disagreement with the dataset's labels is one level off, never 1 against 3: the model leans to "2". Tuning the
rubric further would fit the prompt to our own grid rather than improve the product, and the evaluation reports both
exact agreement and agreement within one level. *Rejected for now:* recalibrating the rubric on the misses
(overfitting). *Note, with ADR-042:* urgency now drives bug triage's "blocking" criterion, and the lean shows live:
one account's Android reports peak at 2 where the labels say 3, so 5 blocking accounts instead of 6. The criterion
needs only 2, so no level changes; urgency stays untuned and measured.

**ADR-055 · Embeddings on the self-hosted model server, in process as a deliberate fallback; vectors from two
runtimes never mixed.**
EmbeddingGemma (`google/embeddinggemma-300m`, 768 dimensions, unchanged) now runs by default on the self-hosted model
server that already serves René's `local` chat model, through its OpenAI-compatible `/embeddings` route; the address
is the `local` provider's, the model id a setting. `EMBEDDINGS_BACKEND=server|local` chooses; `local` is ADR-020's
in-process model, kept as the fallback. Never a cloud embedding API, whatever the chat model. The client sends 32
texts per request, adds the model's query and document prompts itself, checks every vector at 768 dimensions and
normalises it; a server that is off, slow or refusing is a typed error whose message never carries its address.
*With the server off:* an analysis keeps the readings, leaves those feedback items without a vector and stops before
grouping; the next analysis embeds them first. Backlog matching saves requests unchecked, as when Plane is
unreachable. René's three searches answer a French note (« la recherche par le sens est indisponible : le serveur de
modèles ne répond pas ») and the turn goes on. A knowledge rebuild fails its run and leaves the index as it was.
*Never mixed:* each feedback vector records the runtime that made it; an analysis refuses to add vectors beside
another runtime's, and `make demo-bake` refuses such a state. There is no silent fallback: switching is
`make embeddings-reembed`, one recorded run that recomputes every feedback vector, every theme centroid and every
knowledge section's vector, all before one transaction (a server that stops midway changes nothing).
`make embeddings-parity` compares the two runtimes on a fixed sample. *Trade-off:* the model server becomes a
dependency of search and analysis, as it already was of the local chat model. *Rejected:* staying in process (17
minutes of laptop CPU for the first knowledge build); a silent fallback (two runtimes' vectors in one table); a cloud
embedding API. *Revisit if* parity shows the server ranks differently enough to move the grouping threshold or the
knowledge recall, or the demo venue makes the server unreliable (then the fallback plus one re-embedding). See
[LLM layer](/legacy/foundations/llm/).

## The data

**ADR-007 · Postgres and pgvector, no separate vector database.**
A single database for the data, the embeddings and the graph state. The volume is small.

**ADR-009 · A purpose-built dataset with planted signals.**
No data is provided; the planted signals turn the demo set into an evaluation set.
See [the dataset](/legacy/foundations/dataset/).

**ADR-014 · Targeted retrieval on Postgres.**
Four specific uses (feedback search, backlog matching, strategic context, examples for estimation), each measured.
*Rejected:* LlamaIndex, a dedicated vector database, GraphRAG (disproportionate).

**ADR-027 · Ingestion links a feedback item to an account by the sender's e-mail domain.** *(Amended by ADR-040.)*
An owner decision. An author belongs to the account whose domain is the domain of their address; the in-app widget's
own account id wins when it is known. Only a domain held by an account matches: a free-mail sender or a Cadenza
employee stays unmatched instead of being guessed (ADR-040 later links a team message that names exactly one
account). A customer's new colleague is recognized with no contact list to maintain. *Rejected:* a contact list per
account (one more list to keep in sync, it misses new colleagues); asking the model which customer wrote a text (a
guess where code can decide). *Revisit if* two accounts share a domain, or a customer writes from a public mail
domain.

**ADR-028 · Deduplication at ingestion: same author, same words, the earliest kept.**
An owner decision. A fingerprint of the sender's address and the normalized text (case and spaces; the subject left
out). A second item with the same fingerprint, in the same run or already stored, across channels, is skipped; the
earliest is kept. Reach counts feedback and accounts: a support agent forwarding a customer's e-mail into Plane must
not count twice. The author is part of the fingerprint, so two customers posting the same "+1" both count.
*Rejected:* deduplication by similarity (near-identical texts from different people are evidence, and similarity
belongs to the grouping into themes); no deduplication (an inflated Reach). *Revisit if* real forwards change the
words (quoted replies, signatures) and slip through.

**ADR-032 · Themes: average-linkage clustering on text and need vectors, named by the model.**
A feedback item's vector combines two in-process embeddings: its full text, and its need (the requests extraction
found, else its key quote). Only requests, bugs and usability items are grouped. Average-linkage clustering on cosine
distance (deterministic, order-independent) stops at 0.41; groups under 4 items stay in the remainder. The model only
names a group, from up to 8 members closest to its center, never a flagged one, with no figure. Measured on the 273
items, out of 11 themes: text alone 6, key quote 5, need alone 6, quote + need 8, text + quote 7, text + need 11.
Live, on the local model: 11 themes, the 5 planted signals and the 6 organic themes, no noise in a theme.
*Rejected:* HDBSCAN (a library and two density parameters for a few hundred items); Ward or complete linkage
(measured, never better); k-means (needs the number of themes up front); letting the model group the items (not
reproducible). *Trade-off:* the threshold is tuned on the dataset it is scored on.

**ADR-037 · Feature requests: one per theme or remaining need; backlog matching by a code shortlist and a model judge.** *(Amended by ADR-051: up to two requests per theme.)*
A request is one per theme, backed by all its members (a bug when bugs are a strict majority, set aside for triage),
or one per group of remaining items that name a need, so that a single voice, like the sales e-mail about Teams, is
surfaced. Matching: code shortlists the 3 Plane work items closest to the request, above a cosine of 0.60 (none:
new, no call); the model judges "same need: which one, or none", and code refuses an answer it did not offer. The
model writes only the title and the description. Measured: cosine alone cannot separate the pairs that must match
from those that must stay new (Gantt PDF against the already-delivered PNG export 0.829, above Slack duplicates
against their own work item 0.691). Live: 17 requests, the 11 theme requests all right, precision 6/6, recall 6/10
(the 4 misses are remaining requests of 1 or 2 items that the judge kept new). *Amended:* one feedback item backs at
most one request, enforced by the database (found when an e-mail backed two requests and added a false +1 to Reach).
*Rejected:* a similarity threshold alone (measured: none works); letting the model split each theme into requests (not
deterministic). *Revisit if* the judge's precision falls below 0.8, or the backlog grows past a few hundred items. *Amended (matching
version 2):* code now shows the judge the 5 closest work items above 0.60, plus up to 2 tickets the request's comments
sit under, each with a hint counted by code (« n des m retours de cette demande sont des commentaires sous ce
ticket »), a hint and never a match; the model gives every ticket shown one relation (same need, covers, partial,
neighbour, different) with a reason; code decides: the single « same need », else the single « covers », a tie or
none is a new request for the PO. *Measured* (local, our own approved stories left out of the scored backlog): the
right ticket shown for 13 of 13 requests (10 of 13 with the top 3); per request precision 1.0 and recall 8 of 13 for
both versions; per feedback item precision 0.99, recall 0.95; none of 12 off-label comments pulled; 18 calls and 66 s
against 15 and 24 s. Kept for the guarantee that the right ticket is shown and for a reason per ticket the PO can
read. *Revisit if* per-request precision drops below 0.8 or a hint pulls an off-label comment. See
[Evaluations](/legacy/foundations/evaluations/#backlog-matching-version-1-against-version-2).

**ADR-051 · Requests in the standard PM vocabulary; up to two per theme, one feature and one bug.**
The object René derives from feedback is a **request**, as PM tools call it (Linear's customer requests, Plane's work
items, Productboard's features, Jira Product Discovery's ideas): the table `feature_request` became `request`, its
columns `request_id`, the API `/requests` (list, page, evidence, score), the JSON fields `request_id` and a theme's
`requests`. The code class is `CustomerRequest`, because a bare `Request` collides with the web framework's own.
Not renamed: the **reading** kind `feature_request` of a feedback item (« Demande de fonctionnalité »), Plane's
external source and story keys. And a theme may now hold one request per kind: its asks back the feature request; its
bug reports back a bug request of their own when they come from at least 2 distinct accounts (`strategy.yaml`,
`triage.bug_request_min_accounts`), or when the theme holds nothing else; below that line they stay with the feature
request, set aside from RICE, and its page says so. Before, a theme was one request, a bug only when bug reports were a
strict majority: on 2026-12-05, 32 bug reports sat in 7 feature requests, never triaged. *Rejected:* keeping the
majority rule (it hides the defects inside a popular feature theme); one bug report is enough (one customer's
environment becomes a triaged bug); splitting the theme-less groups too (they never hold a bug report). *Revisit if*
the threshold leaves a real defect untriaged, or creates bug requests the PO closes as noise. See
[Two requests per theme](/legacy/product/prioritize/#two-requests-per-theme).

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
[Understand](/legacy/product/understand/).

**ADR-052 · A knowledge index over the two public sites, searched by meaning (hybrid measured and set aside), kept
fresh by hash, one language per search.**
René will search the Cadenza wiki and this docs site. The index reads exactly two folders, both published: the wiki's
pages and this site's (English and French). Never the repository's internal documents, the dataset or the prompts:
the code reads only inside those two folders, and a test proves the internal files cannot be reached. A page is cut
by `##` section (above 350 words, at its `###` headings, then into whole paragraphs), one decision per chunk on this
page; each chunk links to its heading on the public site, with the id the site gives it. One hash per chunk: only what
changed is embedded again, a moved section is rewritten without a new vector, a removed one is deleted, in one
transaction. Embeddings use the same model as the feedback; they ran
inside the API at first, and the direction set here (the same model on the self-hosted model server, one full
re-embedding of feedback and index, since vectors from another runtime are not interchangeable) is done by ADR-055.
Never a cloud embedding API. *Measured live, 2026-12-05:* the first
full build embedded 827 sections in 17 min 31 s on a laptop CPU; after a docs edit, 4 embedded in 10.4 s; with nothing
changed, 0 in 0.1 s; 80 pages, 829 sections. On 19 gold queries, recall at 5 / mean reciprocal rank: by meaning
(cosine) **100 % / 0.84**, full text 68 % / 0.58, hybrid (the two fused by Reciprocal Rank Fusion) 89 % / 0.73.
*Decision, by the rule set before measuring:* hybrid does not beat meaning alone, so search is by cosine; full text
on any of the question's words brings noise that pushes right sections out of the top five. The full-text column and
the two other modes stay, free to keep, and the evaluation measures them again as the sources grow. *Rejected:*
hybrid by default (measured lower), a reranker or a separate vector store (disproportionate for ~830 sections),
indexing the internal documents. See [The knowledge index](/legacy/product/knowledge/).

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

**ADR-046 · The simulator stands in for the customers, never for the agent.**
`POST /simulate/inject` writes only what customers would send: Plane Intake tickets and in-app comments, from
hand-written texts, tagged as a simulation and dated minutes before the demo clock; a test on a recorded Plane
refuses any other write. The agent's own writes to Plane still go only through an approved story's pause. The button
and its dialog say « Simulation », the route can be switched off, a second click writes nothing, `make demo-reset`
erases it, and a bake is never made after an injection. The Thèmes (*Themes*) page (TU.7: now Analyse) chains injection, collection and analysis in one
live panel. *Live:* 12 written (8 Intake, 4 in-app), collection +12, one new theme « Mode hors ligne et
synchronisation automatique » rising at 12 against 0, the Android theme untouched, 14 model calls, 53 s.
*Rejected:* writing straight into our database (it would skip collection, the part the demo shows). *Revisit if* a
signal needs a channel the simulator does not write (e-mail). See [Understand](/legacy/product/understand/).

**ADR-050 · The feedback generator is a developer tool outside René, on the cloud model, fed only the canon.**
To grow the data on demand, a separate small graph drafts fictional feedback from the canon (world, wiki, writing
guide). Code plans every fact from a seed and derives the labels; the model writes only the words; code checks each
draft, with one redraft, and keeps the planted signals and the live-demo theme out. It may use the cloud model
because a guard in front of the client admits only canon text and the run's own answers, and still removes e-mail
addresses and phone numbers; René's agent keeps refusing the cloud model until personal data is masked, which a test
proves. The owner reviews each item, then loads the accepted ones through the same doors as the seed, and runs
collection. *Live:* 3 runs of 5 items, 21 calls, about 4 US cents. *Rejected:* writing into the frozen set (its
evaluations must not move under the demo). *Revisit if* the canon ever holds real customer text. See
[The dataset](/legacy/foundations/dataset/#generating-more-feedback).

**ADR-012 · BookStack as the product wiki.** *("Full" horizon.)*
A solid REST API, a light install; it gives the agent the strategic context (OKRs, personas) to judge impact.

**ADR-013 · Traefik as the single entry point.**
Readable `*.localhost` addresses, no port juggling, UI and API on the same origin.

## Storage

**ADR-018 · Cloudflare R2 for object storage.** *(Superseded the same day by ADR-023; R2 remains a configuration
option.)*
A managed S3, no container. *Trade-off at the time:* the raw feedback in a cloud bucket.

**ADR-023 · Self-hosted S3 with silo, shared by Plane and René.**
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
[Trust and security](/legacy/product/trust/).

**ADR-015 · An MCP server that exposes René.** *("Full" horizon.)*
It reuses the same service layer, makes the agent usable from any MCP client and keeps human approval (it only
proposes). *Rejected:* one MCP server per internal tool.

**ADR-016 · A trust layer.**
Pseudonymization toward the cloud, a guard against prompt injection, pressure detection, honest handling of weak
signals. Customer feedback is untrusted input and personal data. See
[Trust and security](/legacy/product/trust/).

**ADR-043 · The first gate is a local-only logic check while the cloud and replay providers are parked.**
Owner decision. The project's rule asks for the evaluations on both the local and the cloud model at every phase
exit; the owner has parked the cloud provider (its chat calls are refused until a plan is taken) and the replay
provider. The first gate therefore proves the **logic** on the local model only: `make e2e STAGE=prepare|run|check|restore`
restores the golden state, empties the pipeline tables and takes our pushed stories out of Plane, then runs the
whole chain through the API (collection twice, analysis twice, prioritization, a story refused for a bug, a story
drafted and approved into Plane), and judges it against the dataset's labels by dataset id, never by database id.
Hard checks are the dataset's must-holds (every item traced once, the injection flagged and never read by a score,
the 5 planted themes, the Gantt spike, Android a bug at least S2, exactly one new Plane item); a missed model judgment
(Slack against its ticket, the Teams e-mail) reads "investigate", not a failure. The storyboard, the dry run and the
backup video move after an interface pass. *Rejected:* waiting for the cloud provider (the owner's choice, and the
logic gate needs no cloud call); a replay run (parked too). *Revisit when* the cloud provider returns: the gate then
runs on both providers. See [the first gate](/legacy/approach/path/#the-first-gate-local-only-for-now).

**ADR-017 · A deterministic demo.**
A reference state restorable in one command, a frozen simulation, replay mode and a backup video: the demo must not
depend on luck.

**ADR-021 · This site: Astro Starlight, served by Cloudflare.**
GitBook-style navigation and search in a static site, deployed on every push by Cloudflare's Git integration. An
automated check blocks secrets, private addresses and real e-mail addresses. *Rejected:* GitBook as a SaaS (hosted
outside Cloudflare). *Amendment:* a Worker serving static files rather than a Pages project (Cloudflare's current
path for static sites), protected by Cloudflare Access from the start; the build fails if the check finds a problem.
See [This site](/legacy/this-site/).

**ADR-025 · Product screens in French by default, English with a switch; the developer console in English.**
An owner decision. The product screens are in French by default, with an FR | EN switch in the header, remembered by
the browser; no language in the URL and no translation framework: two typed dictionaries, the English one checked
against the French, so a missing key fails the type check. The jury is French, but the work should be readable by an
international reviewer. Generated content stays French (the customers write in French; prompts and evaluations are
French). The developer console is English only: it is the owner's tool. *Rejected:* a translation library with `/en`
routes (routing and middleware for two languages and a handful of screens). *Revisit if* a third language, or search
indexing of the product pages, matters.

**ADR-036 · A bilingual site, English is the reference.**
The site exists in English and French, with a language picker; English is at the root and is the reference, French
is its translation under `/fr/` (decided the same day: French first, then switched to English, since this is a
technical documentation). Real product artifacts (prompts, model outputs, customer quotes) stay in French in the English
version, with a short gloss. *Rejected:* machine translation at build time (unreviewed text on a public site).
*Trade-off:* every change is written twice.

**ADR-048 · The product is named René.**
The brief asks for a "PO copilot"; for the demo, the product gets a name: René, the Product Owners' copilot at
Cadenza. The name appears wherever a person reads it (the interface, the assistant, page titles, this site, the text
written into Plane and the weekly digest) and is written once per codebase, so changing it is a one-line change.
Technical identifiers keep the old name (service names, local addresses, the storage bucket, the key that marks a
story in Plane): nobody reads them, and renaming the Plane key would let a story already sent be sent a second time.
*Rejected:* a logo or a mascot (the interface stays sober).

**ADR-049 · « Reset analysis » clears what René derived, his own Plane items included, as an operator's tool.**
The feedback is the fixed input; what René derives from it (themes, requests, evidence, scores with the PO's
overrides, stories, the stories he pushed to Plane) is rebuilt each time a model or a prompt is tried. The developer
console's Runs page has a « Reset analysis » action and `make reanalyze` runs the same code, with two scopes: from
grouping keeps René's reading of each feedback and its vector, from reading clears them too (a vector is made from the
text and the need the reading found, so it goes with it). The feedback, the accounts, the run history and its model
calls, and the chat threads are always kept. Plane goes first, and only for work items tagged with René's external
source; if Plane cannot be read, the reset stops before the database. It is refused while a run goes on. It writes to
Plane outside the PO's approval because it is not René writing to the backlog: it is reachable only from the console
and `make`, never from René's graphs, his assistant or the product screens, and it is confirmed each time against a
preview with counts. Story numbers keep counting after a reset, so a new story never reuses a deleted one's key in
Plane. *Rejected:* `make demo-reset` (it rolls back the run history a comparison needs); the end-to-end check's wipe
(it also empties the feedback and the run history); deleting the Plane items by hand (one left behind silently skews
backlog matching). *Revisit if* the reset is wanted on a product screen. See
[Starting over](/legacy/product/pipeline/#starting-over).

**ADR-056 · A run is alive while its process holds a database lock; a dead run is closed as interrupted.**
Each run takes a Postgres advisory lock keyed by its id, in the same transaction that creates its row, on a database
connection of its own, and keeps it until it finishes. Whatever stops its process (a restart, a crash, a kill, the
server rebooting), Postgres ends the connection and drops the lock at once, whichever process or machine ran it. So
« is this run still going? » is « is its lock held? ». Before, an unfinished run younger than an hour counted as
running: a run killed by a restart blocked the reset, the re-embed and the demo reset for up to an hour, and a real
run longer than an hour counted as crashed, so a reset could run beside it. Runs whose process is gone are closed as
interrupted when the API starts and whenever a command checks for runs in progress, so the history never shows a dead
run as running; a task that ends without closing its run closes it the same way. *Trade-off:* one more database
connection per run in progress. *Rejected:* a shorter age limit (still wrong both ways); closing every open run when
the API starts (wrong once runs come from other processes or a second server); a heartbeat column (a timeout to tune,
for what the database already knows). *Revisit if* runs move to a job queue with its own liveness, or the database sits
behind a connection pooler that does not keep session locks.

**ADR-053 · Graph steps are named verb + object in the product's words, one name everywhere.**
Each step of René's pipelines is named for what it does and to what: `read_feedback`, `group_new_themes`,
`assess_impact`, `rank_requests`, `save_sections`; never a lone verb (`extract`, `score`) or a technique
(`llm_assess`). A step is registered as its own function, so the name in the code is the name in the call log, the
console, this site and the [film](/legacy/product/pipeline/); the product's French labels map these names, and a step's
prompt file carries its name. Past runs were renamed by a migration, graph by graph, so the console reads one
vocabulary. The story and assistant graphs keep their names: they were clear already, and a paused story or a saved
conversation remembers its steps by name. *Rejected:* display labels over the old names (the code would keep them).
