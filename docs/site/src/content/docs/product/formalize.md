---
title: Formalize the stories
description: "Block 3: drafting, INVEST critique and revision, relative estimate, PO approval, sending to Plane."
---

:::note[Built, screen still simple]
The **draft**, the **INVEST critique** with its revisions, the **relative estimate**, the **PO's approval** and
**sending to Plane** are built and checked on the running stack: a story drafted, critiqued and estimated in 58 to
74 s on the local model, approved, exactly one work item created in Plane with its estimate. The « User stories »
screen shows them all before the PO decides.
:::

## The draft (built)

From a need and the feedback that justifies it, the model writes **one** user story in Cadenza's backlog format:
title, « En tant que… je veux… afin que… » (As a… I want… so that…), 2 to 6 Gherkin acceptance criteria
(« Étant donné / Quand / Alors »: Given / When / Then), out of scope, dependencies, open questions.

- **What the model reads**: the need and at most 8 of its feedback items, the most representative ones, with their
  channel and the customer's segment. Never the author's name, never a feedback item flagged as an instruction
  addressed to an AI.
- **What code provides**: the product modules, the six personas and an already-shipped story as a format example,
  taken from Cadenza's canon.
- **What code checks**: the persona is one of the six, every cited feedback item was actually shown, no two criteria
  say the same thing. A rejected answer is sent back to the model once with the reason.
- **What code sets**: the persona and the list of feedback items the story rests on (the evidence), from the numbers
  the model cited. The model counts nothing: the figures are displayed next to the story.

**Measurement** (local model, one story per theme until feature requests exist): 11 stories valid on the first try
out of 11, 8 to 11 s each; the persona chosen is the one the dataset expects for all 11 themes. Worth noting: for
data residency, customers ask for a contractual commitment, and the story faithfully reflects that. Whether to make
it a story, a legal task or a hosting option remains the PO's decision.

## The INVEST critique and the revisions (built)

A second call grades the draft against INVEST (Independent, Negotiable, Valuable, Estimable, Small, Testable).

- **What the model reads**: the story, delimited as data (it was written by a model from customer words), a rubric
  with an anchor for each level, and Cadenza's modules, so "independent" and "valuable" are judged against what the
  product already does.
- **What it returns**: for each of the six letters, a level (`ok`, `fragile` or `ko`), a reason and, unless `ok`, a
  concrete fix. Six fixed fields, so a letter cannot be skipped or named twice.
- **What code decides**: the story **passes** when no letter is `ko`. A story that does not pass is rewritten on the
  critic's fixes, same evidence, same checks, then critiqued again: **at most two revisions**, then it goes on with
  its last verdict, shown to the PO. A `fragile` letter is shown with its fix but never revised by the agent: a
  revision costs two calls and can make the text worse, so it is spent only on what would block a sprint.
- **The cost is bounded**: 3 model calls per story when the first critique passes, 7 at worst.

**Measured** (local model, 11 cases: the 5 reference stories the team delivered, and 6 copies broken by hand on one
letter each): the 6 broken letters all read `ko`; one false `ko` among the 5 good stories (the 13-point Trello
import, judged not « small »). Live, the critic rightly said `estimable: ko` on the EU hosting story: a contract
commitment, not software to size.

## The relative estimate (built)

Story points mean something only against work the team has already sized. So the agent never estimates in days: it
compares the story with the team's **five reference stories**, delivered and estimated, at 2, 3, 5, 8 and 13 points
(a CSV export, the Gantt PNG export, mentions with notification, a calendar view, the Trello import).

- **What the model reads**: the story and **every** reference with its points, ordered by code from the most
  similar to the least (similarity computed in-process). Showing all five, not the nearest few, lets the comparisons
  bracket the points from below and above.
- **What it returns**: for each reference, a reason, then « la story est plus petite », « comparable » or « la
  story est plus grosse » (*the story is smaller / comparable / bigger*); then the points on the Fibonacci scale, a
  short rationale and what drives the cost (interface, server, data, integration, unknowns). The reason comes before
  the relation, and the relation names the story as its subject.
- **What code checks**, on the single retry with the reason fed back: every reference compared exactly once and no
  other; no figure the model did not read; and **every relation consistent with the points**.
- **The rounding rule.** « Plus grosse » than a reference needs **at least** its points, « plus petite » **at
  most**, « comparable » the same Fibonacci step or the next one either way. A story a little bigger than the 8 and
  far from the 13 is an 8.
- **Above 13 points**, code asks the model for 2 or 3 sub-stories that can ship alone; the PO sees them as a
  suggested split.
- **A failed step still reaches the PO.** A critique, a revision or an estimate that fails after the retry (an
  invalid answer, the model lost) stores why, and the story goes on to the PO without that aid. The draft was saved
  before: nothing is lost.

**Why this rule.** On the first gate, the model wrote « plus petite » than the 2-point reference while giving 3
points: it was describing the reference, not the story. Code refused it twice, and the story reached the PO without
points, as designed. Naming the subject fixed that, but exposed a gap in our own check: with a strict order, a story
between two neighbouring references (8 and 13) had no point left, and a live draft was refused twice. A prompt rule
for that case (version 4) made the model worse (6 refusals in 15), so it was dropped for the rounding rule, checked
in code. The figures per prompt version are on [Evaluations](/foundations/evaluations/#stories-the-critique-and-the-estimate).

## Approval and sending to Plane (built)

<figure class="diagram">

```mermaid
flowchart TD
  accTitle: From a request to Plane, through the PO
  accDescr: A request becomes a draft. An INVEST critique reviews it; a revision goes back to the critique, 2 at most. The story is then estimated and the graph pauses for the PO. The PO approves it, edited or not, and it becomes a work item in Plane, then a Markdown export; or rejects it, and nothing leaves René; or regenerates it, which makes a new draft and a new pause.
  request[Request]
  draft[Draft]
  critique[INVEST critique]
  revise[Revise<br/>2 at most]
  estimate[Estimate]
  review[The PO reviews<br/>the graph pauses]
  plane[Work item in Plane]
  export[.md export]
  rejected[Nothing leaves René]
  request --> draft --> critique
  critique --> revise --> critique
  critique --> estimate --> review
  review -- approves, edited or not --> plane --> export
  review -- rejects --> rejected
  review -- regenerates:<br/>a new draft, a new pause --> draft
  class request,export,rejected src
  class draft,critique,revise,estimate step
  class review po
  class plane ext
```

<figcaption>Nothing is written to Plane until the PO resumes the paused graph.</figcaption>
</figure>

- **No story for a bug**: a request made mostly of bugs is refused before any model call; a bug goes to severity
  triage ([bug triage](/product/understand/#bug-triage-built)).
- **Pause for the PO**: the graph stops (LangGraph's `interrupt()`) and its state is saved in Postgres. The pause
  survives an API restart. No write to Plane without the PO's decision.
- **The PO edits the words, not the evidence**: they can rewrite the title, the sentence, the criteria; the list of
  feedback items behind the story stays the one code set. A persona outside the six is refused, and the story keeps
  waiting.
- **The estimate travels with the story.** The Plane work item's description carries one line written by code, for
  example « Estimation : 8 points, relative aux stories de référence (plus grosse que BL-01, BL-02, BL-03, BL-04 ;
  plus petite que BL-05) » (*Estimate: 8 points, relative to the reference stories: bigger than…, smaller than…*).
  If the PO edited the text, the verdict and the estimate are marked as describing the drafted text.
- **Approved points become the Effort.** Once a story is approved, its points replace the T-shirt size in RICE
  ([prioritize](/product/prioritize/#the-principle-the-model-reads-code-computes)). Live: the recurring-tasks request
  went from a size M to 8 points and from 3rd to 4th.
- **One story, one work item**: the work item carries an external identifier (`po-copilot`, `story-<id>`). The agent
  looks it up before creating, and Plane refuses a second work item with the same identifier: a resume after a crash
  never creates a duplicate. A story is decided only once.
- **Export**: the story in Markdown, with its evidence and its Plane reference (`CAD-…`), is copied to storage
  (`exports/stories/`).
- **Traceability**: each pass (the draft, each decision) is a run in the developer console, with its steps and model
  calls.

The API: `POST /stories/draft` (drafts and stops), `GET /stories/{id}`, `POST /stories/{id}/resume` with `approve`,
`reject` or `regenerate`.

## The review screen

« User stories » lists the stories by tab (« En attente », « Envoyées », « Rejetées », « Toutes ») with their points
and INVEST badge, and opens the newest waiting one. Next to the editable words, a « Contrôles » column shows each INVEST
letter with its level and reason, the estimate with its rationale and its comparison to every reference story, the cost
drivers, the suggested split above 13 points, and the evidence ids, each opening the feedback in the side sheet. As soon
as the PO edits a word, the checks say they describe the drafted text. Drafting shows what runs and a timer: it takes
about a minute on the local model. Then « Valider et envoyer dans Plane » (*Approve and send to Plane*), « Régénérer »
(*Regenerate*) or « Rejeter » (*Reject*).

## Still planned

- **A link to the work item in Plane** from a pushed story: the screen shows its reference (CAD-xx); the browse URL
  waits for its format to be checked on the running instance (one place for Plane URLs, rule 8).
