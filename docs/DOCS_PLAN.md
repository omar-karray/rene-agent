# Docs site v2: plan and writing briefs

Internal, never published (it is outside `docs/site/`). Written 2026-12-09 against `main` at `0635f89`, while the
`api/` reorganisation was still in flight: **every code path below uses the post-reorg layout; verify each one with
`git grep` after the merge before you cite it.**

This plan is the contract for the writing agents (Sonnet, medium effort). Read sections 1, 5 and 6 whole, then the
briefs of your own pages in section 3. Where this plan and the code disagree, **the code wins**: write what the code
does and note the gap in your hand-back.

Contents
1. Audiences and style guide
2. The tree, the fate of each current page, redirects
3. Writing briefs, page by page
4. Screenshot shot list (one later pass)
5. The three writing lanes
6. Acceptance checklist
7. Open questions for the owner

---

## 1. Audiences and style guide

### 1.1 Who reads the site

| Audience | Comes for | Main sections |
|---|---|---|
| **PO (app user)** | How to use René's screens and chat, what a number means, what René can and cannot do | René App, René the assistant, Method |
| **Console user** (the PO's technical side, a reviewer driving a demo) | What each console page does, which button writes what, how to re-run the pipeline | Console |
| **Developer** | How it is built: stack, graphs, data, API, models, connectors, tests | Core |
| **Technical reviewer** | Why it is built this way, how trust and quality are ensured | Start, Core (trust, quality, privacy), Method |
| **René himself** | He answers method and how-to questions from this site (French first) | All of it, mostly the French twins |

René indexes every page of `docs/site/src/content/docs/**` (`app/retrieval/knowledge.py`). He cuts each page at `##`,
then at `###`, then into paragraphs above ~350 words, and he searches **French first, English only when French finds
nothing**. So the French twin is not a courtesy translation: it is the page René reads. It must be as complete and as
exact as the English.

### 1.2 Tone and tense

- Product documentation, like Linear's or Stripe's: direct, calm and concrete. No marketing words ("powerful",
  "seamless", "magic"). No "we".
- **Present tense, always.** The site describes what the product does now. It does not describe what it did, what it
  will do, or how it got here.
- Second person for how-to pages ("Open « Priorisation »…"). Third person for reference pages ("The plan fills…").
- English: "the PO", with they/their. René is "he". French: « la PO », as the UI and the skills say. René is « il ».
- One topic per page. Short paragraphs, then a table when the content is a list of things with properties.
- A "why" is welcome when it is written as present-tense rationale on the page it concerns: "Code computes the
  score, so the same inputs always give the same rank." It is never a story: not "We first tried X, then ADR-042…".

### 1.3 Kitchen words: never on the site

The site is the product's documentation, not the project's diary. Remove:

- history, version talk, dates of change ("until 2026-12-04 it did…", "v1 did…", "no longer", "used to", "previously",
  "now" used to contrast with the past);
- plans and promises ("will", "coming", "planned", "not built yet", "for now", "at this stage", "being rebuilt");
- task ids (TC.x, TU.x, TV.x, T5.1, P6, G1, D3…), ADR numbers and ADR narratives, lane names, bench sessions, dead ends,
  "the owner", "the lead agent", builders, worktrees, the journal, Claude, Fable, Opus, "brief";
- a test's origin story. The quality page lists measured results only.

Before → after:

| Before (kitchen) | After (product) |
|---|---|
| "Since TV.1 the plan fills a 3-sprint horizon instead of one sprint." | "The plan fills a horizon of 3 sprints." |
| "ADR-092 adds pins, which act on the next-sprint line only." | "A pin acts on the next-sprint line only; the plan around it stays René's." |
| "The v1 assistant used get_ranking; v2 has eight general tools." | "René reads through eight tools: …" (console pages may name the tool set `v2` as a setting value) |
| "Mistral was locked until the PII masker landed (TC.12)." | "The Mistral provider receives masked text only: names, e-mails, phones and URLs become placeholders before the call." |
| "For now the Kanban spike is a known issue; it will be fixed." | (say nothing, or describe the current behaviour) |
| "After a long bench session we chose Gemma." | "The default local model is `google/gemma-4-26b-a4b-qat`." (the quality page carries its measured scores) |
| "Dead end: we tried clustering with HDBSCAN." | (remove) |

Allowed exceptions: `v1` / `v2` as **setting values** on console pages (the assistant tool set; prompt versions such
as `read_feedback v3`); "Rising themes (spike)" as a domain word; dates **inside worked examples from the demo data**
(the demo clock).

### 1.4 Quoting UI labels

- Quote French UI labels **exactly as in `web/lib/i18n/fr.ts`**, in French quotes with non-breaking spaces:
  « Priorisation ». Copy them from `fr.ts`, never from memory.
- English pages: quote the French label, then give an English gloss in parentheses the first time on the page:
  « Pourquoi ce rang ? » (Why this rank?). After that, the French label alone.
- French pages: the label alone.
- The console is English only: quote its labels in plain double quotes, exactly as in its source ("Reset analysis").
- Generated content (theme names, request titles, stories) is French on both twins. Never translate it.
- Keyboard keys in `<kbd>`: <kbd>⌘</kbd> <kbd>K</kbd>.

### 1.5 Glossary (define a term the first time it appears on each page; link the Method page on first use)

| EN | FR (as the UI says) | Meaning |
|---|---|---|
| feedback | retour | One message from a customer: e-mail, Plane intake item, in-app message or comment. Fixed input. |
| need | besoin | One thing a feedback asks for, read out of it by René. One feedback may hold several. |
| grounding | ancrage (« vérifié dans la doc ») | Checking a need against Cadenza's documentation: it already exists, is shipped, is a known limit, is a defect, or is new. |
| request | demande | A feature or a bug that one or more needs ask for. The unit that is ranked and written as a story. |
| theme | thème | A group of related requests. |
| account | compte | A Cadenza customer company. Reach counts accounts, not messages. |
| backlog | backlog | The work items already in Plane. |
| plan | plan | The ordered list of features for the horizon, plus the bug reserve. |
| horizon | horizon | The sprints the plan fills: 3 sprints of 40 points by default. |
| bug reserve | réserve bugs | The share of the horizon kept for bugs: 20 %. |
| next-sprint line | ligne du prochain sprint | What fits in the next sprint at 80 % of its capacity. |
| pin | épingle | The PO's decision to force a request in or out of the next sprint. |
| lens | lentille | A strategy weighting that re-orders the plan (e.g. favour retention). |
| story | story | A user story drafted from a request, checked, estimated and approved before Plane. |
| run | exécution / run | One recorded execution of a graph. |
| proposal | proposition | A change René suggests in chat; nothing happens until the PO says « oui ». |
| skill | compétence (UI: the `/` commands) | A guided mode started by the PO: `/analyser`, `/organiser`, `/point`. |
| provenance chip | puce de provenance | The small violet chip on AI-written content naming the model and run. |
| side panel | panneau latéral | The panel that opens on the right when you click a feedback, theme, request or story id. |

Check the exact French wording in `fr.ts` before you use it; adjust this glossary in your hand-back if `fr.ts`
differs.

### 1.6 Readable by humans and by LLMs

René reads this site in chunks cut at `##` and `###`. A chunk must stand on its own.

- **Explicit headings** that name the subject: "## How the RICE score is computed", not "## How it works".
- **Self-contained sections.** Repeat the noun instead of "it" at the start of a section. Never "see above",
  "as mentioned", "below". Link instead.
- **Define a term at its first use on the page**, even if another page defines it.
- **Stable anchors.** Headings that other code links to (section 3, "Anchor contract") are frozen. Don't put
  punctuation in a heading that matters for its anchor: Starlight's slugger drops `?`, `/`, `'`, `«`, `»`, so
  "## Value / effort" becomes `value--effort`.
- Numbers come with units and their source: "40 points per sprint (configurable in `seed/world/strategy.yaml`)" on
  Core and Method pages; "40 points per sprint" alone on App pages.
- Tables for lists of things with properties. No table cell over ~40 words.
- **No realistic object keys in prose, tables or alt text.** René's docs reader rewrites any text that matches
  `(FB|REQ|TH|US|CAD|ACC|RUN)-<n>` or `BL-<n>` into a live reference, or into « n°… (non retrouvé) » when the object
  does not exist. Name objects by their title. When the key format itself must be shown, write a placeholder:
  `REQ-<n>`, `FB-<n>`. (Screenshots may show keys.)
- Front matter: `title` and `description` on every page. The description is one plain sentence that says what the page
  answers; it is what search shows.

### 1.7 Rule 14: what never appears

No secrets, no tokens. No private host names or IP addresses: never the model server's address,
`host.docker.internal`, a `:1234` port, `LM Link`, Tailscale or `.ts.net`, a `.local`/`.lan` name. No real e-mail
address: demo customers use `.test` domains, examples use `example.com`. Never the test brief's file or its content.
The model server is "a self-hosted OpenAI-compatible model server (LM Studio on a Mac mini in the demo)": no more
detail than that. The `docs_lint.py` step of the build enforces most of this; the grep list in section 6 covers the
rest.

### 1.8 Mermaid diagrams

Mermaid only: no text art, no images of diagrams. The shared style is enforced by `docs/site/scripts/docs_lint.py`:

~~~md
<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Analysis in four steps
  accDescr: New feedback is read, grounded, gathered into requests, then grouped into themes.
  fb[Feedback]:::src --> read[Read new feedback]:::step
  read --> ground[Ground the needs]:::step
  ground --> plan[Plan requests]:::step
  plan --> themes[Group themes]:::step
```

<figcaption>Each run reads only the feedback it has not read yet.</figcaption>
</figure>
~~~

- Classes only `src` (inputs, grey), `step` (code or model steps, indigo), `po` (the PO's decision, amber), `ext`
  (outside systems: Plane, Mailpit, the model server, green). No `%%{init}`, `classDef`, `style`, `linkStyle`. The
  site's CSS colours them, light and dark.
- `accTitle` and `accDescr` are required.
- At most ~10 nodes. One idea per diagram. A one-line caption that says what to notice.
- Node labels are the **product's step names** (verb + object, as in the console's Graphs tab: "Read new feedback",
  "Ground the needs"). French pages translate the labels and the caption.
- `flowchart LR` for pipelines, `flowchart TB` for architecture, `sequenceDiagram` for a chat turn or a proposal.

### 1.9 Screenshots

Few, and only of the app and the console. Each one is listed in section 4 with its exact state. Writers **do not
take screenshots**: they insert the image reference and alt text from section 4, and the shooter fills the files
in one later pass. Until then a page references a file that does not exist, which breaks the build. So writers put
the reference inside an HTML comment `<!-- screen: app-dashboard.png -->` at the right place, and the shooter
replaces each comment with the image. Image syntax, once the file exists:

```md
![« Priorisation »: the plan with its horizon card and the next-sprint line](../../../assets/screens/app-prioritization.png)
```

(From `src/content/docs/app/x.md`: `../../../assets/screens/…`. From `src/content/docs/fr/app/x.md`:
`../../../../assets/screens/…`.) One image file serves
both twins; the alt text is in the page's language.

### 1.10 Worked examples

Take them from the demo data (the fictional company Cadenza, customers on `.test` domains). Find them with GET only,
on the running stack (`http://copilot.localhost/api/...`). Never POST, PATCH, PUT or DELETE. Ids change across demo
resets: **name objects by their title**, never by id. Each brief below gives the GET that finds its example.
Numbers in examples are those the GET returns on the day you write; say "in the demo data" before them.

### 1.11 Page skeleton

```md
---
title: Prioritization
description: How René orders features over the horizon and keeps a reserve for bugs, and how to read the plan.
---

One paragraph: what this page answers and who it is for.

## …sections…

## Related
- [The RICE score](/method/rice/): how Reach, Impact, Confidence and Effort combine.
```

App, assistant and method pages carry **no file paths** in the body. They may end with "## Under the hood" holding
one link to a Core page. Console pages cite endpoints and make targets, and end with a "Source:" line naming the
page's source file. Core pages cite code paths freely.

---

## 2. The tree

Sidebar order and labels (`docs/site/astro.config.mjs`, one `autogenerate` per directory). EN is the reference at
the root; each page has a French twin at the same path under `fr/`. Sidebar order inside a group comes from
`sidebar.order` in front matter: give every page an explicit order (10, 20, 30…).

| Group (EN / FR) | Directory |
|---|---|
| Start here / Commencer | `start.mdx` |
| René App / René App | `app/` |
| René, the assistant / René, l'assistant | `assistant/` |
| Method / Méthode | `method/` |
| Console / Console | `console/` |
| Core / Core | `core/` |

### 2.1 Pages

Audience codes: PO, CU (console user), DEV, REV (reviewer), R (René).

**Start**

| Path | EN title | FR title | Audience | Purpose | From |
|---|---|---|---|---|---|
| `start` | Start here | Commencer | all | What René is, the 30-second tour, the system film, where to go next | rewritten `start.mdx` |

**René App** (`app/`)

| Path | EN title | FR title | Aud. | Purpose | From |
|---|---|---|---|---|---|
| `app/index` | René App | René App | PO | The six screens, the header, the PO's loop (read → decide → write → push) | rewritten |
| `app/reading-a-screen` | Reading a screen | Lire un écran | PO | Shared conventions: AI violet + provenance chips, code numbers neutral, evidence ids, status badges, two-pane workspaces, keyboard | rewritten |
| `app/side-panel` | The side panel | Le panneau latéral | PO | Feedback / theme / request / story / evidence panels, the chain, history of changes | new |
| `app/dashboard` | Dashboard | Tableau de bord | PO | « Accueil »: the blocks, the window since the last visit | from `home-and-flux` |
| `app/flux` | Flux | Flux | PO | The feed and the backlog side by side, filters, links | from `home-and-flux` |
| `app/guided-analysis` | Guided analysis | Analyse guidée | PO | Placing new feedback one by one with René, from Flux or chat | new |
| `app/analysis` | Analysis: themes | Analyse : les thèmes | PO | « Analyse »: themes, trends, « Hors thème », theme page | new |
| `app/requests` | Requests | Demandes | PO | « Demandes »: catalogue of features and bugs, filters, request page | new |
| `app/changing-the-analysis` | Changing the analysis | Corriger l'analyse | PO | Rename, merge, move, « Pas une demande », undo, history; what a reset keeps | rewritten |
| `app/prioritization` | Prioritization | Priorisation | PO | Reading the plan: horizon card, lanes, columns, movement, « Pourquoi ce rang ? » | rewritten |
| `app/adjusting-the-plan` | Adjusting the plan | Ajuster le plan | PO | Lens, sprints trial, what-if, pins, effort override, MoSCoW correction, « Expliquer », undo | new |
| `app/stories` | Stories | Stories | PO | Drafting, batch, checks, review, approve, push to Plane, retry | rewritten |
| `app/settings` | Settings and system status | Réglages et état du système | PO | « Réglages », « État du système », language/theme/account menus | from `status-and-settings` |

**René, the assistant** (`assistant/`)

| Path | EN title | FR title | Aud. | Purpose | From |
|---|---|---|---|---|---|
| `assistant/index` | René, the assistant | René, l'assistant | PO, R | What René does in chat, in one page | from `app/assistant` |
| `assistant/window` | The chat window | La fenêtre de discussion | PO | Opening, docking, sizes, history, threads, keyboard | from `app/assistant` |
| `assistant/asking` | Asking René | Poser une question à René | PO, R | Subject bar, `@` mentions, starters, tool chips, evidence, how an answer is built and checked, method questions | from `app/assistant` |
| `assistant/proposals` | Proposals: « oui » / « non » | Les propositions : « oui » / « non » | PO, R | Proposal cards, typed « oui » / « non », what each change does, undo | new |
| `assistant/stories-from-chat` | Drafting a story in chat | Rédiger une story dans la discussion | PO | `draft_story`, the story card, where it goes next | new |
| `assistant/skills` | Skills | Les compétences | PO, R | What a skill is, `/` menu, the skill bar, « Quitter » | new |
| `assistant/skill-analyser` | /analyser: analyse new feedback | /analyser : analyser les retours | PO, R | The guided analysis in chat | new |
| `assistant/skill-organiser` | /organiser: tidy the analysis | /organiser : ranger l'analyse | PO, R | Rename/merge/move/delete proposals, one per message | new |
| `assistant/skill-point` | /point: catch up | /point : faire le point | PO, R | The three-paragraph digest | new |
| `assistant/limits` | What René can and cannot do | Ce que René peut et ne peut pas faire | PO, R, REV | Reads vs writes, rounds, budget, no Plane write without the PO, untrusted text, what he refuses | new |

**Method** (`method/`)

| Path | EN title | FR title | Aud. | Purpose | From |
|---|---|---|---|---|---|
| `method/index` | René's method | La méthode de René | PO, REV, R | Who judges (model), who computes (code), the chain feedback → story | new |
| `method/understanding-feedback` | From feedback to themes | Du retour au thème | PO, REV, R | Needs, grounding, requests, backlog match, themes, trends, flags | new |
| `method/rice` | The RICE score | Le score RICE | PO, REV, R | Reach, Impact, Confidence (4 criteria), Effort, value / effort | new |
| `method/plan` | The plan: horizon, MoSCoW, reserve | Le plan : horizon, MoSCoW, réserve | PO, REV, R | Horizon, MoSCoW fill, ceiling cap, bug reserve, next-sprint line, pins, movement | new |
| `method/strategy-lenses` | Strategy lenses | Les lentilles stratégiques | PO, R | Each lens, what it weights, how it re-orders | new |
| `method/bug-triage` | Bug triage | Le tri des bugs | PO, R | Severity S1–S4, the reserve, "now" | new |
| `method/stories` | Stories: INVEST, estimate, approval | Les stories : INVEST, estimation, approbation | PO, REV, R | INVEST critic, revise loop, points, approval before Plane, the Plane payload | new |
| `method/reference` | Method reference (generated) | Référence de la méthode (générée) | R, REV | The generated topic catalogue | moved from `app/method` |

**Console** (`console/`, English UI; French twins still required)

| Path | EN title | FR title | Aud. | Purpose | From |
|---|---|---|---|---|---|
| `console/index` | The developer console | La console développeur | CU, DEV | What the console is, its nav, who it is for, safe vs writing actions | from `console/index` + `project` |
| `console/architecture` | Architecture | Architecture | CU, DEV | The « Architecture » page (`/console`) | from `system` |
| `console/pipeline` | Pipeline stages | Les étapes du pipeline | CU | Anatomy of a stage page: runner, live view, comparison, tabs | from `graphs` / `reset-and-compare` |
| `console/ingest` | Ingest | Ingestion | CU | Seed + Ingest | new |
| `console/knowledge-index` | Knowledge index | Index de connaissances | CU | Rebuild the docs/wiki index | new |
| `console/analysis` | Analysis | Analyse | CU | Run analysis, Data tab | new |
| `console/reset-analysis` | Resetting the analysis | Réinitialiser l'analyse | CU | What a reset clears and keeps, « Also forget the PO's decisions » | from `reset-and-compare` |
| `console/prioritize` | Prioritize | Prioriser | CU | Run the prioritize graph | new |
| `console/runs` | Runs and graphs | Exécutions et graphes | CU, DEV | Run history, node view, call log, liveness, Graphs tab | from `runs` + `graphs` |
| `console/activity` | Activity | Activité | CU | The activity stream | new |
| `console/utilities` | Utilities | Utilitaires | CU, DEV | Storage switch, checks, step evals | new |
| `console/assistant` | Assistant | Assistant | CU, DEV | Assistant settings and threads in the console | from `assistant-bench` |
| `console/prompts` | Prompts | Prompts | CU, DEV | Every prompt, its version, rendered instructions | from `prompts` |
| `console/dataset-generator` | Dataset generator | Générateur de jeu de données | CU, DEV | Generating seed feedback | from `generator` |
| `console/question-sets` | Question sets | Jeux de questions | CU, DEV | Golden question sets for René | from `question-sets` |
| `console/assistant-workbench` | Assistant workbench | Atelier de l'assistant | CU, DEV | Running question sets, reading scores | from `assistant-bench` |
| `console/models` | Models | Modèles | CU | Model per graph | new |
| `console/providers` | Providers | Fournisseurs | CU | Providers, PII masking status | new |

**Core** (`core/`)

| Path | EN title | FR title | Aud. | Purpose | From |
|---|---|---|---|---|---|
| `core/index` | Core | Core | DEV, REV | The technical reference in one page: map of Core | rewritten |
| `core/stack` | Stack | Stack | DEV | Services, versions, addresses, why each | rewritten |
| `core/commands` | Commands | Commandes | DEV | The make targets, grouped | new |
| `core/graphs` | Graphs and runs | Graphes et exécutions | DEV | LangGraph use, recording, trace, call log, liveness, step names, interrupts | rewritten |
| `core/ingest` | Ingest | Ingestion | DEV | Connectors → normalised feedback | new |
| `core/analysis` | The analysis graph | Le graphe d'analyse | DEV, REV | `analyze` and its four subgraphs; guided analysis graph | new (from `graphs`) |
| `core/prioritization` | The prioritize graph and the plan | Le graphe de priorisation et le plan | DEV, REV | Graph, rules modules, preview, explain, fingerprint | new |
| `core/stories` | The story graph | Le graphe des stories | DEV, REV | Story graph, batch, push, Plane payload | new |
| `core/assistant` | The assistant graph | Le graphe de l'assistant | DEV, REV | Turn graph, tools, skills, budget, answer check, threads | new |
| `core/changes` | Changes and undo | Modifications et annulation | DEV | The changes graph, ops, preview, undo, fate, reset survival | new |
| `core/data` | Data | Données | DEV | Database, tables, keys, storage | rewritten |
| `core/knowledge` | Knowledge index | Index de connaissances | DEV, R | What is indexed, chunking, search order, docs reader | new |
| `core/models` | Models and providers | Modèles et fournisseurs | DEV, REV | Two providers, per-graph model, embeddings, structured output, retry | rewritten |
| `core/privacy` | Privacy | Confidentialité | REV, DEV | PII masker, placeholders, checks, embeddings in-house | new (from `trust`) |
| `core/trust` | Trust | Confiance | REV | Untrusted text, evidence, human-in-the-loop, determinism | rewritten |
| `core/connectors` | Connectors | Connecteurs | DEV | Mailpit, Plane, storage, the wiki | rewritten |
| `core/api` | API | API | DEV | Route map by package, OpenAPI | new |
| `core/quality` | Quality and evals | Qualité et évaluations | REV, DEV | Tests, evals, step evals, latest measured results | rewritten |
| `core/demo-world` | The demo world | Le monde de démo | DEV, REV | Cadenza, the seed, the demo clock, bake/reset | new |
| `core/docs-site` | This site | Ce site | DEV | How the site is built, lint, deploy, René reads it | new |

Total: 1 + 13 + 10 + 8 + 18 + 20 = **70 pages, 140 files** with the twins.

### 2.2 Fate of each current page

| Current page (EN; FR twin follows) | Fate |
|---|---|
| `start.mdx` | **rewritten** (keeps the SystemFilm) |
| `app/index.md` | **rewritten** |
| `app/home-and-flux.md` | **split** → `app/dashboard`, `app/flux`; file removed |
| `app/reading-a-screen.md` | **rewritten** |
| `app/prioritization.md` | **rewritten** for the v2 plan; part moves to `app/adjusting-the-plan` |
| `app/stories.md` | **rewritten** |
| `app/changing-the-analysis.md` | **rewritten** |
| `app/status-and-settings.md` | **moved + rewritten** → `app/settings` |
| `app/assistant.md` | **split** → the whole `assistant/` group; file removed |
| `app/method.md` | **moved** (generated) → `method/reference` |
| `console/index.md` | **rewritten** |
| `console/project.md` | **merged** into `console/index`; removed |
| `console/graphs.md` | **merged** into `console/runs`; removed |
| `console/runs.md` | **rewritten** |
| `console/prompts.md` | **rewritten** |
| `console/system.md` | **moved + rewritten** → `console/architecture` |
| `console/reset-and-compare.md` | **split** → `console/reset-analysis`, `console/pipeline` (comparison); removed |
| `console/assistant-bench.md` | **split** → `console/assistant`, `console/assistant-workbench`; removed |
| `console/question-sets.md` | **rewritten** |
| `console/generator.md` | **moved + rewritten** → `console/dataset-generator` |
| `core/index.md` | **rewritten** |
| `core/stack.md` | **rewritten** (drop BookStack, Prefect, MCP, replay) |
| `core/graphs.md` | **rewritten** (general); the analysis part moves to `core/analysis` |
| `core/data.md` | **rewritten** |
| `core/models.md` | **rewritten** |
| `core/connectors.md` | **rewritten** |
| `core/trust.md` | **rewritten**; privacy part moves to `core/privacy` |
| `core/quality.md` | **rewritten** (results table, no narrative) |
| `core/how-it-was-built.md` | **removed** |
| `core/decisions.md` | **removed** |
| `legacy/**` (all) | **removed** |

### 2.3 Redirects (`docs/site/redirects.json`)

Every removed or moved path redirects straight to its final page, and so does its `/fr/` twin (same mapping with
`/fr` prefixed on both sides). No chains: rewrite the existing entries of `redirects.json` to point at final targets.

| From | To |
|---|---|
| `/app/home-and-flux/` | `/app/dashboard/` |
| `/app/status-and-settings/` | `/app/settings/` |
| `/app/assistant/` | `/assistant/` |
| `/app/method/` | `/method/reference/` |
| `/console/project/` | `/console/` |
| `/console/graphs/` | `/console/runs/` |
| `/console/system/` | `/console/architecture/` |
| `/console/reset-and-compare/` | `/console/reset-analysis/` |
| `/console/assistant-bench/` | `/console/assistant-workbench/` |
| `/console/generator/` | `/console/dataset-generator/` |
| `/core/how-it-was-built/` | `/start/` |
| `/core/decisions/` | `/core/` |
| `/legacy/` | `/start/` |
| `/legacy/approach/ai/`, `/legacy/approach/path/` | `/start/` |
| `/legacy/foundations/connectors/` | `/core/connectors/` |
| `/legacy/foundations/data/`, `/legacy/foundations/storage/` | `/core/data/` |
| `/legacy/foundations/dataset/`, `/legacy/foundations/demo-state/` | `/core/demo-world/` |
| `/legacy/foundations/evaluations/`, `/legacy/foundations/spikes/` | `/core/quality/` |
| `/legacy/foundations/llm/` | `/core/models/` |
| `/legacy/foundations/stack/` | `/core/stack/` |
| `/legacy/product/assistant/` | `/assistant/` |
| `/legacy/product/flux/` | `/app/flux/` |
| `/legacy/product/formalize/` | `/app/stories/` |
| `/legacy/product/knowledge/` | `/core/knowledge/` |
| `/legacy/product/overview/` | `/app/` |
| `/legacy/product/pipeline/` | `/core/ingest/` |
| `/legacy/product/prioritize/` | `/app/prioritization/` |
| `/legacy/product/trust/` | `/core/trust/` |
| `/legacy/product/understand/` | `/app/analysis/` |
| `/legacy/this-site/` | `/core/docs-site/` |
| existing `/approach/*` | `/start/` |
| existing `/reference/method/` | `/method/reference/` |
| existing `/decisions/` | `/core/` |
| existing `/foundations/*`, `/product/*`, `/this-site/` | the same targets as their `/legacy/…` counterparts |

Before deleting `legacy/`, list its files (`git ls-files docs/site/src/content/docs/legacy`) and make sure each one has
a row above; add one if not.

### 2.4 Other site files that change

| File | Change | Lane |
|---|---|---|
| `docs/site/astro.config.mjs` | Sidebar groups of 2.1 with FR labels; remove the Legacy group | 2 (step 0) |
| `docs/site/redirects.json` | 2.3 | 2 (step 0) |
| `docs/site/README.md` | Replace "the internal developer console gets at most one sentence" with the new sections; describe the six groups, screenshots folder, the anchor contract | 2 |
| `docs/site/src/components/system-film/text.ts` | Chapter hrefs `/legacy/…` → Core pages: stack → `/core/stack/`, inputs → `/core/ingest/`, understand → `/core/analysis/`, prioritize → `/core/prioritization/`, formalize → `/core/stories/`, assistant → `/core/assistant/` (and `/fr/…`). Strings only. | 2 |
| `docs/site/src/assets/screens/` | New folder, filled by the shot pass (section 4) | shooter |
| `docs/site/src/pages/index.astro`, `Landing.astro` | Check links still resolve (`/start/`); no other change | 2 |

---

## 3. Writing briefs

Each brief gives: **Outline** (H2/H3), **Inventory** (what must be covered, with source files), **Read**, **Example**,
**Diagrams**, **Screens**, **Links**. Paths under `web/` are relative to `web/app/(produit)/` unless they start with
`web/lib` or `web/app/console`. Paths under `api/` use the post-reorg layout.

The UI-label inventory is given as `fr.ts` key groups: **every leaf label in the listed groups must appear, quoted,
somewhere on the page** (or on the page named in parentheses). Open `web/lib/i18n/fr.ts`, find the group, and work
through it leaf by leaf. A leaf that is a tooltip, an aria label or an error message is covered when the behaviour it
names is described (quote it if it is a visible text).

### Anchor contract (frozen headings)

Code links to these sections (`api/app/domain/method.py` `DocLink`s, checked by `api/tests/screens/test_method_docs.py`;
`api/app/method_docs.py`'s note). The heading text must be **exactly** this, in both twins. Lane 3 retargets the
`DocLink`s to these anchors after the pages land.

| Topic(s) in `method.py` | Page | EN heading → anchor | FR heading → anchor |
|---|---|---|---|
| `ANALYSIS_PAGE` (themes, tendances, demandes, rapprochement_backlog) | `method/understanding-feedback` | `## From feedback to themes` → `from-feedback-to-themes` | `## Du retour au thème` → `du-retour-au-thème` |
| `RICE_VIEW` (rice, reach, impact, confiance, effort) | `method/rice` | `## The RICE score` → `the-rice-score` | `## Le score RICE` → `le-score-rice` |
| who judges / who computes | `method/index` | `## Who judges, who computes` → `who-judges-who-computes` | `## Qui juge, qui calcule` → `qui-juge-qui-calcule` |
| valeur_effort | `method/rice` | `## Value / effort` → `value--effort` | `## Valeur / effort` → `valeur--effort` |
| moscow | `method/plan` | `## MoSCoW` → `moscow` | `## MoSCoW` → `moscow` |
| lentilles | `method/strategy-lenses` | `## Choosing a lens` → `choosing-a-lens` | `## Choisir une lentille` → `choisir-une-lentille` |
| triage | `method/bug-triage` | `## How a bug is triaged` → `how-a-bug-is-triaged` | `## Comment un bug est trié` → `comment-un-bug-est-trié` |
| `STORY_CHECKS` (invest, estimation) | `method/stories` | `## The INVEST checks` → `the-invest-checks` | `## Les contrôles INVEST` → `les-contrôles-invest` |
| validation | `method/stories` | `## Approval before Plane` → `approval-before-plane` | `## Approuver avant Plane` → `approuver-avant-plane` |
| the dashboard blocks topic | `app/dashboard` | `## The blocks` → `the-blocks` | `## Les blocs` → `les-blocs` |
| retours_signales | `core/trust` | `## Customer text is data, never instructions` → `customer-text-is-data-never-instructions` | `## Le texte client est une donnée, jamais une instruction` → `le-texte-client-est-une-donnée-jamais-une-instruction` |
| preuves | `assistant/asking` | `## How an answer is built and checked` → `how-an-answer-is-built-and-checked` | `## Comment une réponse se construit et se vérifie` → `comment-une-réponse-se-construit-et-se-vérifie` |
| method_docs note | `assistant/asking` | `## Method questions` → `method-questions` | `## Questions de méthode` → `questions-de-méthode` |

Verify the anchors after the build (`grep -o 'id="[^"]*"' dist/<page>/index.html`).

---

### 3.0 `start` (lane 2)

**Outline**
- (intro) René is the PO copilot of Cadenza (a fictional project-management SaaS). One paragraph: reads multichannel
  feedback, groups it, ranks it, drafts stories, pushes to Plane only after the PO approves.
- `## What René does`: the loop in four verbs, with one line per screen.
- `## The system film` (keep `<SystemFilm />` whole, as today).
- `## Where to go next`: a table "I want to… → page", one row per audience of 1.1.
- `## About this project`: one paragraph: who built it, for the Thiga AI Product Builder test, fiction notice (Cadenza
  and its customers are invented; e-mails are `.test`). No other history.

**Read**: current `start.mdx`; `docs/site/src/components/SystemFilm.astro`.
**Diagrams**: none (the film is the diagram).
**Screens**: none.
**Links**: `app/`, `assistant/`, `method/`, `console/`, `core/`.

---

### 3.1 René App (lane 1)

#### `app/index`

**Outline**
- `## The six screens`: table: screen (label quoted), URL, what you do there, page link.
- `## The PO's loop`: read (Accueil, Flux) → understand (Analyse, Demandes) → decide (Priorisation) → write
  (Stories) → push (Plane, after approval).
- `## The header`: wordmark, nav (a menu « Écrans » below 1024 px wide), the settings gear (opens « Réglages »),
  the language menu (« Français » / « English »), the theme menu (« Clair », « Sombre », « Système »), the account menu
  (« Non connecté », items marked « Bientôt disponible »).
- `## René is in every screen`: the chat button, ⌘K; link to `assistant/`.
- `## What is French, what follows the switch`: UI follows the switch; generated content stays French.

**Inventory**: `shell.*`, `screens.*` (titles and blurbs). Sources: `layout.tsx`, `_components/nav.tsx`,
`_components/locale-menu.tsx`, `_components/theme-menu.tsx`, `_components/account-menu.tsx` (check actual file names
under `_components/`). Old URLs that redirect (`next.config.ts`: `/insights`, `/themes`, `/themes/:id`,
`/demandes?tab=`; `/etat` → `/reglages#etat`): one sentence, no history ("Old links to /themes open « Analyse »").
**Diagrams**: the loop: `flowchart LR` Feedback (src) → Read → Group → Rank → Draft → PO approves (po) → Plane (ext).
**Screens**: none (the dashboard page has one).
**Links**: each screen page; `assistant/`; `method/`.

#### `app/reading-a-screen`

**Outline**
- `## AI-written content is violet`: the one violet accent; what is AI-written (theme names, titles, summaries,
  rationales, drafts).
- `## Provenance chips`: model + run; hover/click behaviour; what « Mac mini » and « Mistral » mean (`ai.hosts`,
  `ai.providers`, `ai.modelNames`). Say "the self-hosted model server" for « Mac mini », nothing more.
- `## Numbers computed by code are neutral`: counts, scores, ranks; never violet.
- `## Evidence ids`: every theme, score and story keeps the feedback that justifies it; clicking an id opens the side
  panel.
- `## Status badges`: `badge.*`, `status` component.
- `## Two-pane workspaces`: the divider (drag, double-click resets, arrow keys, Home, End), <kbd>[</kbd> and
  <kbd>]</kbd> fold a pane (`common.panes`).
- `## Hover cards`: object hover previews.
- `## Errors and empty states`: `common.errors`; what an empty list says.
- `## Keyboard shortcuts`: one table for the whole app (also chat keys, linking to `assistant/window`).

**Inventory**: `ai.*`, `badge.*`, `common.*` (`panes`, `channels`, `segments`, `errors`). Sources:
`_components/{ai,status,object-hover,object-chip,backlog-key}.tsx`, `web/lib/keys.ts`, the workspace component
(look for the divider in `flux/flux-screen.tsx` and the shared two-pane component).
**Example**: none needed; screenshots of other pages show chips.
**Diagrams**: none.
**Screens**: none (crops are in other pages).
**Links**: `app/side-panel`, `method/index`.

#### `app/side-panel`

**Outline**
- `## Opening the side panel`: click any feedback, theme, request or story id or title; the URL gains `?feedback=`,
  `?theme=`, `?request=`, `?story=` or `?evidence=` (shareable link); closing; it never covers the chat.
- `## Feedback`: kinds, channel, account, segment, the reading block (needs René read), flags, « via »
  (`feedback.*`).
- `## Theme`: summary, requests, trend, counts (`themes.*`, `objects.theme`).
- `## Request`: kind, needs, accounts, backlog link, plan position, story (`objects.request`).
- `## Story`: status, points, Plane link (`objects.story`).
- `## Evidence`: the list of feedback behind a number (`objects.evidence`).
- `## The chain`: feedback → need → request → theme → story (`objects.chain`).
- `## History of changes`: what was changed by whom, undo (`changes.history`, `changes.detail`, `changes.fate`).
- `## Grounding`: « vérifié dans la doc », the five resolutions, as shown to the PO.

**Inventory**: `objects.*`, `feedback.*`, `changes.history|detail|fate|needs`. Sources:
`_components/{feedback-sheet,feedback-detail,theme-detail,request-detail,evidence-panel,chain,changes}.tsx`,
`web/lib/product.ts`.
**Example**: the request « Mettre en œuvre l'authentification unique via SAML »:
`curl -s 'http://copilot.localhost/api/requests?kind=feature' | jq '.[] | select(.title|test("SAML")) | {id,title}'`
(check the real list route in the OpenAPI at `/api/docs`).
**Diagrams**: the chain as `flowchart LR` (Feedback → Need → Request → Theme; Request → Story → Plane).
**Screens**: `app-side-panel-request.png`.
**Links**: `app/changing-the-analysis`, `method/understanding-feedback`.

#### `app/dashboard`

**Outline**
- `## What the dashboard shows`: the window since the PO's last visit (on the demo clock: the last 7 days).
- `## The blocks` (**frozen heading**): one H3 per block: figures (`dashboard.figures`), bugs (`dashboard.bugs`),
  rising themes (`dashboard.rising`), stories (`dashboard.stories`), who speaks (`dashboard.speaking`). For each:
  what it counts, how it is computed (code, not the model), what a click opens.
- `## Empty and quiet days`: what each block says when there is nothing.

**Inventory**: `dashboard.*`, `screens.accueil`, `chat.starters.pages.accueil`. Sources:
`_home/{dashboard,blocks,who-speaks}.tsx`; `api/app/screens/home.py`.
**Example**: `curl -s http://copilot.localhost/api/home | jq` (verify the route). In the demo data: 123 new feedback
from 52 accounts since the last visit; « Exportation des vues et tâches » rising 34 vs 18; S1 bugs such as
« Rétablir les notifications push sur Android et iOS ».
**Diagrams**: none.
**Screens**: `app-dashboard.png`.
**Links**: `app/analysis`, `method/bug-triage`, `method/understanding-feedback`.

#### `app/flux`

**Outline**
- `## The feed and the backlog`: two panes (feed 7/12, backlog), the divider.
- `## The feed`: tabs (`flux.tabs`), tools and filters (`flux.tools`), a row (`flux.feed`): channel, account, read
  state, flags.
- `## The backlog`: Plane work items, links to requests (`flux.backlog`).
- `## Opening a feedback`: the side panel.
- `## Guided analysis from Flux`: one paragraph and a link.

**Inventory**: `flux.tabs|tools|feed|backlog|workspace`, `screens.flux`, `common.channels`. Sources:
`flux/{flux-screen,feed-column,feed-row,backlog-column}.tsx`, `web/lib/flux.ts`; `api/app/screens/feed.py`.
**Example**: a feedback with a backlog link: `curl -s 'http://copilot.localhost/api/feed?...' | jq` (find the param
that filters linked items in `screens/feed.py`).
**Diagrams**: none.
**Screens**: `app-flux.png`.
**Links**: `app/guided-analysis`, `app/side-panel`, `core/connectors`.

#### `app/guided-analysis`

**Outline**
- `## What guided analysis is`: René reads new feedback one at a time and proposes where its needs go; the PO decides.
  It places needs on requests; it does not make themes (a full analysis run does).
- `## Starting and resuming`: from the Flux panel or with `/analyser` in chat: one shared session; « Commencer »,
  « Reprendre », pause reasons (the PO paused; the model provider failed; nothing left).
- `## One step`: the feedback, the needs read, the grounding of each, the proposed placement, the choices
  (`flux.guided`, `chat.guided`, `chat.moves`).
- `## What a decision changes`: a `place` change, kept on reset, undoable.
- `## When the queue is empty`.

**Inventory**: `flux.guided`, `chat.guided`, `chat.moves`, `chat.phases`. Sources: `flux/guided-panel.tsx`,
`_components/chat/{guided-step,moves-list}.tsx`, `web/lib/guided.ts`; `api/app/analysis/guided/*`.
**Example**: `curl -s http://copilot.localhost/api/analysis/guided | jq` (status, unread count).
**Diagrams**: `flowchart LR`: Pick feedback → Read → Ground → Propose placement → PO decides (po) → Apply → next.
**Screens**: `app-guided-panel.png`.
**Links**: `assistant/skill-analyser`, `method/understanding-feedback`, `core/analysis`.

#### `app/analysis`

**Outline**
- `## Themes`: the list (`analyse.tabs`, `themes.*`): name, summary, counts, sentiment, trend sparkline.
- `## Rising themes`: how a trend is computed (window vs previous window), sparkline.
- `## Outside the themes`: « Hors thème » (`?tab=outside`, `analyse.outside`): requests no theme holds yet.
- `## The theme page`: `/analyse/themes/<id>`: requests, feedback, accounts.
- `## Running the analysis`: the run button and its progress (`analysisRun.*`): steps, states, what it reads.

**Inventory**: `analyse.*`, `themes.*`, `analysisRun.*`, `screens.analyse`. Sources:
`analyse/{analyse-screen,theme-list,outside-themes,analysis-run,sparkline}.tsx`,
`analyse/themes/[id]/theme-screen.tsx`; `api/app/screens/insights.py`.
**Example**: `curl -s http://copilot.localhost/api/insights | jq '.themes[] | {name, count}'` (verify). Demo: 25
themes; « Notifications et alertes » 30 vs 15.
**Diagrams**: none (method page has it).
**Screens**: `app-analysis-themes.png`.
**Links**: `app/changing-the-analysis`, `method/understanding-feedback`.

#### `app/requests`

**Outline**
- `## Features and bugs`: kinds (`catalogue.kinds`), `?kind=feature|bug`.
- `## Cards and table`: the two views, columns (`catalogue.columns`).
- `## Sorting and filters`: `catalogue.sortedBy`, `catalogue.sortMenu`, `catalogue.filters`.
- `## The request page`: `/demandes/<id>`: needs, accounts, grounding, backlog match, plan position, story.
- `## Bugs and severity`: `triage.levels`; link `method/bug-triage`.

**Inventory**: `catalogue.*`, `triage.*`, `screens.demandes`. Sources:
`demandes/{catalogue,request-cards,request-table}.tsx`, `demandes/[id]/request-screen.tsx`;
`api/app/screens/{catalog,requests,triage}.py`.
**Example**: the SAML request (see `app/side-panel`).
**Screens**: `app-requests.png`.
**Links**: `app/side-panel`, `app/prioritization`, `app/stories`.

#### `app/changing-the-analysis`

**Outline**
- `## What you can change`: rename (theme or request), merge, move a request to another theme, « Pas une demande »
  (delete), place a need; each with what it does.
- `## Preview before applying`: the preview dialog (`changes.edit`, `changes.problems`).
- `## Undo`: from the history; what cannot be undone.
- `## AI-generated versus PO-written`: `changes.generated`, `changes.renameLabel`, `changes.fieldLabel`.
- `## What a re-analysis keeps`: the PO's decisions survive a reset unless the console reset is told to forget them.
- `## Changing through René`: link to `assistant/proposals`.

**Inventory**: `changes.*` (except `proposal`, on `assistant/proposals`). Sources:
`_components/{analysis-edit,changes}.tsx`, `web/lib/changes.ts`; `api/app/changes/*`.
**Example**: `curl -s 'http://copilot.localhost/api/changes?target=...' | jq` on a theme with a history (find one via
`GET /api/changes`).
**Diagrams**: `sequenceDiagram`: PO → Preview → Apply → Change log → Undo.
**Screens**: none.
**Links**: `assistant/proposals`, `console/reset-analysis`, `core/changes`.

#### `app/prioritization`

**Outline**
- `## What the plan is`: features in plan order for the horizon plus the bug reserve; René ranks, code computes.
- `## The horizon card`: sprints × points, feature capacity, reserve, next-sprint line (`plan.capacity`).
- `## The lanes`: Must / Should / Could / « Pas cet horizon » (`plan.category`), bugs (`plan.bugFacts`).
- `## The columns`: one row per column (`plan.columns`): RICE rank, Reach (with theme roll-up), Impact, Confidence,
  Effort and its source (`plan.effortSource`, `plan.effortSourceHint`), value / effort, movement (`plan.movement`).
- `## Flags`: `plan.flags`, `plan.reasons` (single-account pressure, weak signal, suspicious evidence excluded…).
- `## Stale judgments`: when a judgment is older than the latest feedback.
- `## Why this rank`: « Pourquoi ce rang ? » panel (`plan.panel`, `_components/plan-why.tsx`).
- `## The quadrant chart`: value vs effort (`ranking.quadrants`, `ranking.quadrantAxes`).
- `## Running the prioritization`: progress (`plan.progress`).

**Inventory**: `plan.*` except `whatIf`, `pin`, `explain` (those on `app/adjusting-the-plan`); `ranking.*` keys still
used (check with `git grep 'ranking\.' web/app`), `strategy.*`. Sources:
`priorisation/{priorisation-screen,horizon-card,plan-blocks,quadrant-chart,prioritize-run,use-plan}.tsx`,
`_components/{plan-why,plan-parts}.tsx`, `web/lib/plan.ts`.
**Example**: `curl -s http://copilot.localhost/api/plan | jq '.features[:2]'` (verify the route). Demo: n°1
« Journaliser et exporter les actions des administrateurs » (7 accounts, effort 8 from René's size L, flag
suspicious evidence excluded); n°2 « Mettre en œuvre l'authentification unique via SAML » (6 enterprise accounts,
effort 8 from its pushed story).
**Diagrams**: `flowchart LR`: RICE score (step) → MoSCoW category (step) → plan order → horizon fill → next-sprint line.
**Screens**: `app-prioritization.png`, `app-why-panel.png`.
**Links**: `app/adjusting-the-plan`, `method/rice`, `method/plan`.

#### `app/adjusting-the-plan`

**Outline**
- `## Trying a lens`: `plan-controls.tsx`, `lens-explainer.tsx`; link `method/strategy-lenses`.
- `## Trying another number of sprints`: 1 to 12; a trial is never saved.
- `## What-if`: the bar (`plan.whatIf`): what you can vary, the preview, nothing saved until « Appliquer ».
- `## Pins`: « Mettre dans le prochain sprint », « Pas ce sprint », « Retirer l'épingle » (`plan.pin`); over capacity is
  stated, never dropped.
- `## Correcting effort or MoSCoW`: the override; effort source becomes the PO's.
- `## Asking for an explanation`: « Expliquer » (`plan.explain`): on demand, written by the model, in violet.
- `## Undoing a correction`.

**Inventory**: `plan.whatIf|pin|explain|tabs`, `ranking.override`, `ranking.frameworks`. Sources:
`priorisation/{plan-controls,lens-explainer,what-if-bar}.tsx`, `_components/plan-pin.tsx`.
**Example**: describe with the plan's n°2; do not run a preview (it is a POST).
**Diagrams**: none.
**Screens**: none (the what-if needs a POST).
**Links**: `method/plan`, `method/strategy-lenses`, `app/changing-the-analysis`.

#### `app/stories`

**Outline**
- `## The tabs`: « À valider », « À renvoyer », « Envoyées », « Rejetées », « Toutes » (`stories.list`).
- `## Drafting one story`: from a request; the progress steps (`stories.progress`, `stories.working`).
- `## Drafting the first five`: « Rédiger les N premières » (`stories.batch`): which requests are skipped and why
  (bug, already has a story, already in the backlog, rejected, in flight).
- `## Reading a draft`: fields (`stories.fields`), basis (`stories.basis`, evidence), checks (`stories.checks`).
- `## The checks` (**frozen heading**): INVEST verdicts, how many revisions; link `method/stories`.
- `## The decision` (**frozen heading**): approve, reject, regenerate (`stories.actions`); approval is the only door to
  Plane.
- `## The Plane preview`: what is sent (`stories.plane`): title, labels, priority, parent, external id, description
  without customer quotes.
- `## When sending fails`: « À renvoyer », retry (`stories.push`, `stories.errors`).
- `## Statuses`: `stories.statuses`, `stories.statusShort`, `stories.state`.

**Inventory**: `stories.*`, `screens.stories`. Sources: `stories/{stories-screen,story-list,batch-panel,draft-panel}.tsx`,
`stories/[id]/story-screen.tsx`, `_components/{story-workspace,story-basis,story-checks,plane-preview,story-detail}.tsx`,
`web/lib/stories.ts`.
**Example**: `curl -s http://copilot.localhost/api/stories | jq '.[] | {id,title,status}'` (verify). Use a waiting draft
with all INVEST checks passed.
**Diagrams**: `flowchart LR`: Draft → INVEST check ⇄ Revise → Estimate → PO review (po) → Push (ext Plane).
**Screens**: `app-story.png`.
**Links**: `method/stories`, `assistant/stories-from-chat`, `core/stories`.

#### `app/settings`

**Outline**
- `## Réglages`: the chat model per browser (`settings.model`), language, theme.
- `## System status`: « État du système » (`#etat`): overall, each check, columns (`health.*`); what to do when red.
- `## The header menus`: language, theme, account (cross-link `app/index`).

**Inventory**: `settings.*`, `health.*`, `screens.reglages`, `screens.etat`. Sources: `reglages/settings.tsx`,
`etat/system-health.tsx`; `api/app/platform/health.py`.
**Example**: `curl -s http://copilot.localhost/api/health | jq` (verify).
**Screens**: none (keeps host names off the site).
**Links**: `console/models`, `core/models`.

---

### 3.2 René, the assistant (lane 1)

The chat is one component across all screens: `web/app/(produit)/_components/chat/*`, `web/lib/{assistant,chat-model}.ts`,
`chat.*` in `fr.ts`. API: `api/app/assistant/*`.

#### `assistant/index`

**Outline**: `## What René does in chat` (answers about the data and the method, with evidence; proposes changes;
drafts stories; runs three skills) · `## What René never does alone` (link `assistant/limits`) · `## Where to start`
(table of the assistant pages).
**Inventory**: `chat.starters`. **Diagrams**: none. **Screens**: none. **Links**: all assistant pages.

#### `assistant/window`

**Outline**
- `## Opening René`: the chat button, <kbd>⌘</kbd><kbd>K</kbd> / <kbd>Ctrl</kbd><kbd>K</kbd>.
- `## Window sizes`: strip, open, resized, large; it never covers the side panel; it stays across pages.
- `## Threads and history`: new thread, rename, delete (erases for real), search the history (`chat.history`).
- `## Run notices`: notices when a run starts or ends (`chat.notices`).
- `## Keyboard`: Enter sends, Shift+Enter new line, Esc stops then reduces, arrows move the pill/window, history keys.

**Inventory**: `chat.history|notices|bar`. Sources: `chat/{chat-window,chat-entry,chat-history,run-notices,geometry,
chat-context}.tsx`.
**Screens**: `app-chat-window.png`. **Links**: `assistant/asking`.

#### `assistant/asking`

**Outline**
- `## The subject bar`: « Sujet », « À l'écran »: what René knows you are looking at (`chat.subject`).
- `## Mentioning an object`: `@` picker, keys ↑ ↓ Enter/Tab Esc (`chat.mention`).
- `## Starters`: per screen (`chat.starters`).
- `## What René reads`: the tools as the PO sees them in chips (`chat.tools`, `chat.toolGroup`, `chat.toolFilters`):
  get_items, list_items, count_items, search, get_method, get_activity, simulate_ranking, draft_story; what each
  reads. Name chips by their French label.
- `## How an answer is built and checked` (**frozen heading**): prepare → read (up to 4 rounds) → answer → check;
  one retry; the code's fallback answer; evidence refs (`chat.refTitles`, `chat.sectionTag`).
- `## Method questions` (**frozen heading**): René answers from the method catalogue and this site; French first.
- `## When a number is ambiguous`: the clarifying question.
- `## The conversation budget`: the warning when the context fills.

**Inventory**: `chat.subject|mention|starters|tools|toolGroup|toolFilters|refTitles|sectionTag`. Sources:
`chat/{subject-bar,mention-picker,refs,chat-thread,composer-controls}.tsx`; `api/app/assistant/graph*`,
`assistant/tools/sets/v2.py`.
**Example**: open the existing thread « Pourquoi la demande … est-elle à ce rang ? »:
`curl -s http://copilot.localhost/api/assistant/threads | jq '.[] | {id,title}'`.
**Diagrams**: `sequenceDiagram` of a turn: PO → René (prepare) → tools (reads) → answer → check → PO.
**Screens**: none (the window page has one).
**Links**: `assistant/limits`, `method/reference`, `core/assistant`.

#### `assistant/proposals`

**Outline**
- `## What a proposal is`: René suggests; nothing changes until the PO decides.
- `## The proposal card`: what it shows (`changes.proposal`, `chat/proposal-card.tsx`), « oui » / « non » buttons.
- `## Typing « oui » or « non »`: applies when exactly one proposal waits; otherwise René asks which.
- `## The proposals René can make`: rename, merge, move, « Pas une demande », priority (chips
  `propose_rename|merge|move|delete|priority`, `decide_proposal`).
- `## After the decision`: change log, undo; the same as a change made by hand.

**Inventory**: `changes.proposal`, the propose_* and decide_proposal chip labels. Sources: `chat/proposal-card.tsx`;
`api/app/changes/graph.py`.
**Example**: an existing `/organiser` thread (from the console's thread list:
`curl -s http://copilot.localhost/api/assistant/threads | jq`).
**Diagrams**: `sequenceDiagram`: René → proposal → PO (po) « oui » → apply → change log.
**Screens**: `app-proposal-card.png`.
**Links**: `assistant/skill-organiser`, `app/changing-the-analysis`, `core/changes`.

#### `assistant/stories-from-chat`

**Outline**: `## Asking for a story` · `## The story card` (`chat.story`, `chat.draft`, `chat.draftSteps`,
`chat/story-card.tsx`) · `## From the card to the Stories screen` (the draft waits for review like any other).
**Links**: `app/stories`, `method/stories`.

#### `assistant/skills`

**Outline**: `## What a skill is` (a guided mode the PO starts; it narrows what René may do) · `## Starting a skill`
(type the command or pick it from the `/` menu) · `## The skill bar` and « Quitter » (`chat.skill`,
`chat/skill-bar.tsx`) · `## The three skills` (table: command, title, what it does, tools it uses).
**Inventory**: `chat.skill`. Source: `api/app/assistant/skills/{registry,commands}.py`; `GET /api/assistant/skills`.
**Example**: `curl -s http://copilot.localhost/api/assistant/skills | jq`.
**Links**: the three skill pages.

#### `assistant/skill-analyser`, `assistant/skill-organiser`, `assistant/skill-point`

Read each `api/app/assistant/skills/<name>/SKILL.md` whole; describe it in product words (never paste its
instructions).

- **analyser**: `## What /analyser does` (drives the guided analysis in chat; same session as Flux) ·
  `## A step in chat` · `## Stopping and resuming`. Link `app/guided-analysis`.
- **organiser**: `## What /organiser does` · `## One proposal per message` · `## What it can propose` · `## What it
  never does` (no Plane, no themes created from nothing…). Link `assistant/proposals`.
- **point**: `## What /point does` · `## The three paragraphs` (« Depuis votre dernière visite », « Ce qui vous
  attend », « À surveiller ») · `## Where the facts come from` (the activity digest; counts are code).

#### `assistant/limits`

**Outline**
- `## Reads freely, writes only with a « oui »`.
- `## Never writes to Plane without the PO` (approval is the only door).
- `## Customer text is data`: a feedback that tries to give instructions is flagged, never obeyed (link
  `core/trust#customer-text-is-data-never-instructions`).
- `## Numbers come from code`: René never computes a score or a count in his head.
- `## Up to four rounds of reading per answer`; the budget.
- `## What René says when he does not know`.
- `## Which model answers`: chosen in « Réglages »; masked text only when the provider is Mistral.

**Links**: `core/trust`, `core/privacy`, `method/index`.

---

### 3.3 Method (lane 3)

Hand-written pages; **numbers must match the code**: `api/app/prioritization/rules/{scoring,factors,capacity,plan,
triage}.py`, `seed/world/strategy.yaml`, `api/app/analysis/**` constants. The code wins over `method/reference`.
No file paths in the body; one "## Under the hood" link to the Core page.

#### `method/index`

`## Who judges, who computes` (**frozen**): the model reads and writes (reads feedback, judges Impact level, sizes
effort, names themes, drafts stories); code computes (counts, Reach, Confidence, RICE, order, capacity, dates) · `## The
chain from feedback to story` (diagram) · `## Evidence everywhere` · `## The pages of the method` (table).
**Diagram**: `flowchart LR`: Feedback (src) → Needs → Requests → Themes; Requests → RICE → Plan → Story → PO (po) →
Plane (ext).

#### `method/understanding-feedback`

`## From feedback to themes` (**frozen**) · `### Reading needs` (one feedback, several needs; chunks of 25) ·
`### Grounding a need` (the five resolutions: exists, shipped, known limit, defect, new; only known limit, defect and
new become requests; 4 sections retrieved; similarity floor 0.30) · `### Requests` (attach to an existing one or group
new ones; match to the backlog) · `### Themes` (distance 0.22; a theme needs at least 2 requests or 4 feedback) ·
`## Trends` (how rising is computed) · `## Flags` (suspicious instruction, single-account pressure, weak signal).
Verify every constant in `api/app/analysis/**` (`GROUND_K`, floor, `THEME_DISTANCE`, minimum sizes).
**Example**: the need counts in the demo data: `curl -s http://copilot.localhost/api/insights | jq` (or the route
that returns need resolutions; check OpenAPI).
**Diagram**: four steps (the 1.8 sample).

#### `method/rice`

`## The RICE score` (**frozen**): the formula, units · `## Reach` (distinct accounts, segments weighting if any; theme
roll-up shown beside it) · `## Impact` (the model picks a level from the rubric; code turns the level into a number) ·
`## Confidence` (four criteria: volume = distinct accounts ≥ minimum, channels, agreement, grounding confirmed by the
documentation; the levels) · `## Effort` (sources in order: the PO's override, else the points of approved or pushed
stories, else René's T-shirt size; the size → points table) · `## Value / effort` (**frozen**) · `## A worked example`
(demo plan n°2, numbers from the GET).
Sources: `scoring.py`, `factors.py`, `strategy.yaml`.

#### `method/plan`

`## The horizon` (3 sprints × 40 points = 120; the PO may try 1 to 12) · `## The bug reserve` (20 %: 24 points; feature
capacity 96) · `## MoSCoW` (**frozen**): plan order = category then RICE; how the horizon fills Must → Should → Could;
« Pas cet horizon » · `## The ceiling on weak requests` (single-account pressure or weak signal: never proposed above
Could; René's proposal only) · `## The next-sprint line` (40 × 0.8 = 32 points) · `## Pins` (act on the next-sprint
line only; over capacity stated, never dropped) · `## Movement since the last run` (↑n, ↓n, nouvelle, =) · `## Stale
judgments` (fingerprint).
Sources: `capacity.py`, `plan.py`, `factors.py`.
**Diagram**: `flowchart TB` horizon: Horizon 120 → Reserve 24 (bugs) / Features 96 → Must → Should → Could → « Pas cet
horizon ».

#### `method/strategy-lenses`

`## What a lens is` · `## Choosing a lens` (**frozen**) · one `###` per lens from `strategy.yaml` (name as the UI shows
it, what it weights, a typical use) · `## A lens never changes the data`.
Sources: `seed/world/strategy.yaml`, `priorisation/lens-explainer.tsx`, `fr.ts strategy.*`.

#### `method/bug-triage`

`## How a bug is triaged` (**frozen**): severity levels S1–S4 (`triage.levels`), who sets what · `## The reserve` · `##
S1 means now` · `## A worked example` (demo S1: « Rétablir la fiabilité des réponses de l'assistant Spart AI », 18
accounts).
Source: `triage.py`.

#### `method/stories`

`## The INVEST checks` (**frozen**): each letter and what fails it · `## Revising` (up to 2 revisions) · `##
Estimating` (points scale) · `## Approval before Plane` (**frozen**) · `## What Plane receives` (title, labels `rené` +
module, priority must→high, should→medium, could→low, parent, external id `story-<id>`, description without customer
quotes).
Sources: `api/app/stories/graphs/story.py`, prompts `api/app/prompts/stories*.md`, `stories/push` module.

#### `method/reference` (generated)

Not hand-written. Lane 3 changes the generator (section 5, lane 3 step M0). Then `make method-docs` writes
`method/reference.md` and `fr/method/reference.md`.

---

### 3.4 Console (lane 3)

English UI; quote labels in double quotes; endpoints and make targets allowed; each page ends with "Source:". FR
twins are full translations (René searches French first), keeping English UI labels in quotes.

Common sources: `web/app/console/_components/nav*`, `web/app/console/**/page.tsx`, `api/app/console/*`.
**Safety note on every page that has a writing button**: one line naming what it writes ("Runs the analysis on the
model provider; writes requests and themes").

| Page | Outline (H2) | Sources | Screens |
|---|---|---|---|
| `console/index` | What the console is · The navigation (table of every nav item, group by group: Architecture; Pipeline: Ingest, Knowledge index, Analysis, Prioritize, Runs, Activity, Utilities; Agent: Assistant, Prompts; Playground: Dataset generator, Assistant workbench; Settings: Models, Providers; "René" opens the app) · Actions that write and actions that read · What only `make` does (up, demo-bake, demo-reset, docs-deploy, nuke) | console nav component; `api/app/console/*` | none |
| `console/architecture` | What the page shows · Services and their state · Graphs on the map | `web/app/console/page.tsx` | `console-architecture.png` |
| `console/pipeline` | Anatomy of a stage page (blurb, runner, comparison, tabs Runs / Graph / Data) · The live view · Comparing two runs | `web/app/console/pipeline/_components/stage-page.tsx` | `console-pipeline-analysis.png` |
| `console/ingest` | Seed · Ingest · What each writes · Make equivalents (`make seed`, `make ingest`) | `pipeline/ingest/*`; `api/app/console/seed.py`, `api/app/ingest/*` | none |
| `console/knowledge-index` | What is indexed · Rebuild · Checking it (`make knowledge-check`) | `pipeline/knowledge/*`; `api/app/console/knowledge.py` | none |
| `console/analysis` | Running the analysis · The Data tab · Steps and their names | `pipeline/analysis/*` | (pipeline shot) |
| `console/reset-analysis` | What a reset clears · What it keeps (the PO's decisions) · "Also forget the PO's decisions" · Afterwards: analysis, then prioritize | `api/app/console/reset.py` | none |
| `console/prioritize` | Running prioritize · What it writes | `pipeline/prioritize/*` | none |
| `console/runs` | Run history (tab Runs) · A run's nodes (`?run=&node=`) · The call log (each model call, rendered instructions) · Liveness · The Graphs tab | `web/app/console/runs/*`; `api/app/console/graphs.py`, `api/app/runtime/*` | `console-run-calls.png` |
| `console/activity` | What the stream lists · Filters | `web/app/console/activity/*`; `api/app/activity/routes.py` | none |
| `console/utilities` | Storage switch (s3 / local) · Checks (model, connectors, storage, database, knowledge, privacy) and their make twins · Step evals (kinds from `api/app/evalruns/kinds.py`) | `pipeline/utilities/*`; `api/app/console/checks.py` | none |
| `console/assistant` | Tool set (`v1` / `v2` setting values) · Skills listed · Threads (including console threads) · Writes switch | `web/app/console/assistant/*` | none |
| `console/prompts` | The prompt list · A prompt's versions · Rendered instructions (system prompt by sha) · Prompt usage | `web/app/console/prompts/*`; `api/app/console/prompts.py`, `prompt_usage.py` | `console-prompts.png` |
| `console/dataset-generator` | What it generates · Parameters · Where the output goes (`seed/generated/`) | `web/app/console/generate/*`; `api/app/simulator/*` | none |
| `console/question-sets` | What a question set is · Handles · Each question's why · Read-only sets | `api/app/questiongen/*`, `evals/assistant/sets/*` | none |
| `console/assistant-workbench` | Running a set · Reading the scores · Comparing models | `web/app/console/questions/*` | `console-workbench.png` |
| `console/models` | Model per graph (analyze, prioritize, stories, assistant) · The lab model · How a change applies | `web/app/console/settings/models/*`; `api/app/console/models.py` | `console-models.png` |
| `console/providers` | The two providers · PII masking status · Connection check | `web/app/console/settings/providers/*` | **never** (the page shows a private host) |

Redirects inside the console (`/console/graphs` → runs Graphs tab; `/console/settings` → models; `/console/pipeline` →
ingest): one sentence on `console/index`.

---

### 3.5 Core (lane 2)

Developer reference. Code paths and endpoints freely; Mermaid diagrams welcome. Present tense. Each page ends with
"## Related".

| Page | Outline (H2) | Sources | Diagrams |
|---|---|---|---|
| `core/index` | What Core covers · Map of the system (diagram) · The rules the code keeps (LLM reads and writes, code computes; structured output with one retry; provider-agnostic; interrupt before Plane; evidence; prompts are files; untrusted text; no raw PII to the cloud; demo determinism) as present-tense rules | `docs/ARCHITECTURE.md` (built parts only), `AGENTS.md` rules | `flowchart TB`: Mailpit, Plane intake, in-app (src) → copilot-api (step) → Postgres + pgvector; model server, Mistral (ext); copilot-web; Plane (ext) |
| `core/stack` | Services (table: service, image and version, role, address) · Why each · Our code (api, web, docs) · Outside the stack (model server, Mistral API) | `docker-compose.yml` (or `compose*.yml`), `api/pyproject.toml`, `web/package.json` | none |
| `core/commands` | Setup · Stack · Data · Tests and lint · Evals · Demo state · Docs · (one table per group from `make help`) | `Makefile` (`## ` help lines) | none |
| `core/graphs` | Graphs in the product (table: graph, entry, interrupt?) · Step names · How a run is recorded · The trace and the call log · Liveness · Structured output and the retry | `api/app/runtime/*`, `api/app/console/graphs.py` | none |
| `core/ingest` | Sources · Normalising · Storing · Idempotence | `api/app/ingest/*` | `flowchart LR` sources → normalise → store |
| `core/analysis` | The `analyze` graph · Reading · Grounding · Requests · Themes · Guided analysis graph · Constants | `api/app/analysis/graphs/pipeline.py`, `analysis/guided/*`, `analysis/requests/match.py` | two `flowchart LR` (analyze; guided) |
| `core/prioritization` | The graph · Rules modules · Preview and explain endpoints · Fingerprint and staleness · Pins | `api/app/prioritization/**` | `flowchart LR` |
| `core/stories` | The story graph · Batch · Push and retry · Plane payload | `api/app/stories/**`, `api/app/backlog/*` | `flowchart LR` with the review interrupt |
| `core/assistant` | The turn graph · Tool sets · Skills · Proposals and the changes graph · Answer check and fallback · Threads and checkpoints · Budget | `api/app/assistant/**` | `flowchart LR` prepare → agent ⇄ tools → answer; clarify branch |
| `core/changes` | Operations (rename, merge, move, delete, place, reprioritize, create, reanalyse) · Preview · Apply · Undo · Fate · Survival across resets | `api/app/changes/*` | `sequenceDiagram` |
| `core/data` | Database and extensions · Main tables · Keys and handles (`FB-<n>`, `REQ-<n>`… as placeholders) · Storage (s3 / local) · Migrations | `api/app/db/models.py`, `api/app/domain/keys.py`, `api/app/platform/storage.py` | none |
| `core/knowledge` | What is indexed (this site, the Cadenza wiki) · Chunking · Search (French first) · The docs reader and key rewriting · Rebuilding | `api/app/retrieval/*`, `assistant/tools/readers/knowledge.py` | none |
| `core/models` | Two providers · The model per graph · The chat model per browser · Embeddings (in-house, never a cloud API) · Structured output | `api/app/core/llm.py`, `api/app/console/models.py`, `api/app/core/settings.py` | none |
| `core/privacy` | What is masked · Placeholders (`[PERSONNE_n]`, `[ORGANISATION_n]`, `[EMAIL_n]`, `[TELEPHONE_n]`, `[URL_n]`) · Where masking runs · How it is checked (`make pii-check`, console Privacy check) | `api/app/core/redaction.py`, `pii_sources.py`, `api/app/console/privacy.py` | `flowchart LR` text → mask → Mistral (ext) → unmask |
| `core/trust` | `## Customer text is data, never instructions` (**frozen**) · Evidence on every object · The PO decides before Plane · Determinism (code computes; demo clock) | prompts, `assistant/tools/text.py`, `stories` interrupt | none |
| `core/connectors` | Mailpit · Plane (work items, intake; URLs in one place) · Storage · The Cadenza wiki | `api/app/connectors/*` (verify), `api/app/backlog/*` | none |
| `core/api` | The OpenAPI page (`/api/docs`) · Routes by package (table: prefix, package, reads or writes) | `api/app/main.py` routers | none |
| `core/quality` | Tests (`make test`, offline, fake models) · Lint · Evals (kinds, sets, `make eval PROVIDER=…`) · Latest measured results (table: metric, value, model, date, source file in `evals/runs/`) | `Makefile`, `evals/**` | none |
| `core/demo-world` | Cadenza and its customers (fiction, `.test`) · The seed · The demo clock (`DEMO_NOW`) · Bake and reset | `seed/**`, `Makefile` demo targets | none |
| `core/docs-site` | Built with Starlight · Two languages · Lint rules · Deploy · René reads this site | `docs/site/README.md`, `scripts/docs_lint.py` | none |

---

## 4. Screenshot shot list (one later pass)

**Who and how**: one shooter, after all three lanes merge. Headless browser (Playwright), GET navigation only:
open URLs, open panels and menus, hover. **Never** click a button that writes (Commencer, Reprendre, Appliquer,
Rédiger, Approuver, Envoyer, oui/non, any console Run/Reset/Rebuild/Seed). The lead runs `make demo-reset` before
the pass; the shooter never runs it.

**Settings**: app in French, light theme, viewport 1440×900, device scale factor 2, PNG. Console in English, light.
Files in `docs/site/src/assets/screens/`. Each image is used by the EN page and its FR twin. Crop the footer credit
on every app shot. Ids in URLs are found with GET (jq) the same day.

**Never in any shot**: the Providers page; any host name other than `copilot.localhost`; the browser's address bar;
the what-if preview (it is a POST); real names or real e-mails (the demo has none, check anyway); a toast or error.

| File | URL and state | Crop | Used on |
|---|---|---|---|
| `app-dashboard.png` | `/` after load; chat closed | full width, header to the last block | `app/dashboard` |
| `app-flux.png` | `/flux?feedback=<id of a feedback linked to a backlog item>` | both panes + side panel | `app/flux` |
| `app-side-panel-request.png` | `/demandes?request=<id of the SAML request>` | side panel only | `app/side-panel` |
| `app-analysis-themes.png` | `/analyse` | theme list, first ~8 themes | `app/analysis` |
| `app-requests.png` | `/demandes` list (table) view | table header + ~10 rows | `app/requests` |
| `app-prioritization.png` | `/priorisation` | horizon card + first lane | `app/prioritization` |
| `app-why-panel.png` | `/priorisation?request=<id of plan n°1>` with « Pourquoi ce rang ? » open | the panel | `app/prioritization` |
| `app-story.png` | `/stories/<id of a waiting draft with INVEST all passed>` | the workspace | `app/stories` |
| `app-chat-window.png` | any screen; open the chat; pick the thread « Pourquoi la demande … est-elle à ce rang ? » from history | chat window | `assistant/window` |
| `app-proposal-card.png` | open an existing `/organiser` thread with a proposal card already decided or pending (do not click) | the card | `assistant/proposals` |
| `app-guided-panel.png` | `/flux`, open the guided panel only | the panel | `app/guided-analysis` |
| `console-architecture.png` | `/console` | page body | `console/architecture` |
| `console-pipeline-analysis.png` | `/console/pipeline/analysis` | page body, Runs tab | `console/pipeline`, `console/analysis` |
| `console-run-calls.png` | `/console/runs?run=<latest analyze run>&node=read_feedback` | node + call log | `console/runs` |
| `console-prompts.png` | `/console/prompts?name=read_feedback` | page body | `console/prompts` |
| `console-workbench.png` | `/console/questions` | page body | `console/assistant-workbench` |
| `console-models.png` | `/console/settings/models` (check no host is shown; skip the shot if one is) | page body | `console/models` |

17 files. Alt text: one sentence saying what the screen shows, in the page's language, no object keys.

---

## 5. The three writing lanes

Each lane writes **its EN pages and their FR twins**, edits only the files listed for it, and leaves every other
file alone. All three start after the `api/` reorg merges and from the current `main` (`git reset --hard <sha>` on
the sha the lead gives). Commit per page pair. Each lane runs `pnpm --dir docs/site run build` before handing back.

### Step 0, the skeleton (lane 2, first, ~1 hour; the others start when it lands)

1. `astro.config.mjs`: the six groups (2.1) with FR labels; drop Legacy.
2. `redirects.json`: all of 2.3.
3. Delete `legacy/`, `fr/legacy/`, `core/how-it-was-built.md`, `core/decisions.md` (and FR), and the split/moved files
   of 2.2.
4. Create a **stub** for every page of 2.1 (EN and FR): front matter (title, description, `sidebar.order`), one
   sentence, and **every frozen heading of the anchor contract** that belongs to the page (EN and FR wording), so
   lane 3's M0 test passes from the start. Lanes 1 and 3 then only edit their stubs and keep those headings.
5. Move `app/method.md` → `method/reference.md` **only after lane 3's M0** (or leave the old file until M0; the build
   must stay green).
6. Build green. Hand the sha to the lead.

### Lane 1: René App + René, the assistant (23 pages, 46 files)

Order: `app/reading-a-screen`, `app/side-panel`, `app/index`, `app/dashboard`, `app/flux`, `app/analysis`,
`app/requests`, `app/changing-the-analysis`, `app/prioritization`, `app/adjusting-the-plan`, `app/stories`,
`app/settings`, `app/guided-analysis`, then `assistant/index`, `window`, `asking`, `proposals`, `stories-from-chat`,
`skills`, `skill-analyser`, `skill-organiser`, `skill-point`, `limits`.
Files: `docs/site/src/content/docs/{app,assistant}/**` and `fr/{app,assistant}/**`, except `app/method.md`.
Must not touch: any other content directory, config, components, `api/`, `web/`.

### Lane 2: Step 0 + Start + Core + site plumbing (1 + 20 pages, 42 files, plus config)

Order: Step 0; `core/index`, `stack`, `commands`, `data`, `graphs`, `ingest`, `analysis`, `prioritization`,
`stories`, `assistant`, `changes`, `knowledge`, `models`, `privacy`, `trust`, `connectors`, `api`, `quality`,
`demo-world`, `docs-site`; then `start.mdx`; then `README.md`, `system-film/text.ts` hrefs.
Files: `core/**`, `fr/core/**`, `start.mdx`, `fr/start.mdx`, `astro.config.mjs`, `redirects.json`, `README.md`,
`src/components/system-film/text.ts` (hrefs only).
Chapter embeds: embed a SystemFilm chapter on a Core page **only if its node names match the code**. Today they do
not (the film shows the older analysis steps and tools), so embed none until the film is updated (open question 1).
Must not touch: `app/`, `assistant/`, `method/`, `console/`, `api/`, `web/`, other components.

### Lane 3: Method + Console (8 + 18 pages, 52 files, plus the generator strings)

Order:
- **M0** (code strings, after the reorg merge): in `api/app/domain/method.py` set `REFERENCE_PAGE = "method/reference"`,
  retarget every `DocLink` to the anchor contract (section 3), fix stale code-path strings that the reorg moved
  (`git grep` each); in `api/app/method_docs.py` retarget the note's link to `/assistant/asking/#method-questions`
  (FR `/fr/assistant/asking/#questions-de-méthode`) and its docstring; in `api/tests/screens/test_method_docs.py` update the
  two path asserts; in `api/app/questiongen/subjects.py` set `METHOD_PAGES` to the method pages. Then
  `make method-docs`, remove the old `app/method.md` pair, and run
  `cd api && uv run pytest tests/screens/test_method_docs.py tests/domain/test_method.py -q` and `make lint`. The anchor test only
  passes once the anchored pages exist: run M0's test last in the lane, after lanes 1 and 2 merge, or write the
  frozen headings into the stubs at Step 0 (preferred: lane 2 puts every frozen heading in its stub).
- Then `method/index`, `understanding-feedback`, `rice`, `plan`, `strategy-lenses`, `bug-triage`, `stories`.
- Then `console/index`, `architecture`, `pipeline`, `ingest`, `knowledge-index`, `analysis`, `reset-analysis`,
  `prioritize`, `runs`, `activity`, `utilities`, `assistant`, `prompts`, `dataset-generator`, `question-sets`,
  `assistant-workbench`, `models`, `providers`.
Files: `method/**`, `fr/method/**`, `console/**`, `fr/console/**`, and the four `api/` files named in M0 (strings
and constants only).
Must not touch: any other content directory, config, components, any other `api/` or `web/` file.

### Follow-ups for the lead (not for writers)

These read the old page paths and need a decision or a stack:
- `evals/knowledge/queries.yaml` and `evals/assistant/questions.yaml` expect sections under `legacy/` and
  `core/decisions`: re-anchor them to the new pages (golden sets are lead-written), then `make knowledge-index`,
  `make knowledge-eval`, and the assistant eval.
- `api/app/retrieval/knowledge_search.py` `LEGACY` / `RENE_LEAVES_OUT` and the `legacy` case in
  `api/tests/retrieval/test_knowledge.py`: dead once `legacy/` is gone.
- `api/app/retrieval/chunking.py` `DECISIONS_PAGE = "core/decisions"`: dead once the page is gone.
- `api/app/assistant/tools/readers/method.py` docstring mentions `app/method` and `legacy/`.
- Rebuild the knowledge index after the site lands, so René reads the new pages.

---

## 6. Acceptance checklist

Run from the repo root after all lanes merge. A hit is reviewed by hand; each item in the "zero" lists must be zero.

**Coverage**
- [ ] Every page of 2.1 exists in EN and FR: `ls` both trees and diff the path lists (`comm -3`).
- [ ] Every frozen heading of the anchor contract exists with its exact anchor in the built HTML, both languages.
- [ ] Every `fr.ts` label used by a product screen appears on some app/assistant/method page. Script: extract the
      string leaves of `web/lib/i18n/fr.ts` (skip `{placeholder}`-only strings and aria/tooltip leaves listed in the
      writer's hand-back), then `grep -rF` each in `docs/site/src/content/docs/fr/{app,assistant,method}`. Report the
      misses; each one is either added or justified (dead key, see open question 4).
- [ ] Every console nav item has a page: compare the nav component's items with `console/*.md`.
- [ ] Every skill in `api/app/assistant/skills/` has a page; every chat tool chip label in `fr.ts chat.tools` is named
      on `assistant/asking` or `assistant/proposals`.

**Zero kitchen** (in `docs/site/src/content/docs/**`; review each hit; the exceptions of 1.3 stay):
```
rg -n -i 'ADR-|\bT[CUVTSRBQ]\.\d|\bT\d+\.\d|\blane\b|legacy|cutover|bench session|dead end|worktree|journal|\bowner\b|lead agent|builder|\bbrief\b|Claude|Fable|Opus' docs/site/src/content/docs
rg -n -i 'being (built|rebuilt)|not built yet|for now|at this stage|\bwill be\b|coming soon|\bplanned\b|\buntil\b|no longer|used to|previously' docs/site/src/content/docs
rg -n '\bP[0-9]\b|\bG1\b|\bD[0-9]\b|review §|\(owner, 2026-|2026-12-0' docs/site/src/content/docs
rg -n -i '\bv[12]\b' docs/site/src/content/docs   # allowed only on console pages as setting values
rg -n -i 'pas encore|bientôt construit|pour l.instant|à ce stade|ne .* plus|auparavant|jusqu.au' docs/site/src/content/docs/fr
```

**Zero rule 14**:
```
rg -n -i 'host\.docker\.internal|:1234\b|LM Link|tailscale|\.ts\.net|\.local\b|\.lan\b|\.internal\b|BREIF|brief Thiga' docs/site
rg -n '\b(10|192\.168|172\.(1[6-9]|2[0-9]|3[01])|100\.(6[4-9]|[7-9][0-9]|1[01][0-9]|12[0-7]))\.\d+\.\d+' docs/site/src
rg -n -o '[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[a-z]{2,}' docs/site/src | rg -v '\.test\b|example\.(com|org|net)'
```

**Zero object keys in hand-written pages** (the generated `method/reference` is excluded):
```
rg -n -i '\b(FB|REQ|TH|US|CAD|ACC|RUN|BL)[-\s]?\d' docs/site/src/content/docs -g '!**/method/reference.md'
```

**Diagrams**
- [ ] Every diagram is a `<figure class="diagram">` with `accTitle`, `accDescr`, a `<figcaption>`, classes only
      `src`/`step`/`po`/`ext`, ≤ ~10 nodes, French labels on FR pages (`rg -n 'mermaid' -A3 docs/site/src/content/docs/fr`).
- [ ] Each diagram renders in light and dark (open two pages in each theme on `pnpm --dir docs/site run dev`).

**Screens**
- [ ] No `<!-- screen: … -->` placeholder left after the shot pass; every file of section 4 is used at least once and
      exists; no Providers shot.

**Build and lint**
- [ ] `pnpm --dir docs/site run build` green (astro build + `docs_lint.py`).
- [ ] Redirects: for each row of 2.3, the built `dist/<from>/index.html` exists and points at the target (both
      languages).
- [ ] `make method-docs` produces no diff; `cd api && uv run pytest tests/screens/test_method_docs.py tests/domain/test_method.py -q`
      green.
- [ ] `make lint` clean (M0 touched `api/`).
- [ ] Spot-read: three random pages per lane, EN and FR, read by the lead against 1.2–1.6.

---

## 7. Open questions for the owner

1. **The system film shows the older analysis.** Its scenes and texts (`system-film/scenes.ts`, `text.ts`,
   `product-*.ts`) name steps and assistant tools that the code no longer has (e.g. no grounding step; old tool
   names). Decided here: keep the whole film on Start, embed no chapter on Core pages. Question: schedule a film truth
   pass (code task, outside these lanes), or hide the film's step labels until then?
2. **The method catalogue lags the plan.** `api/app/domain/method.py` has no topics for the horizon, the bug reserve,
   pins, the next-sprint line or grounding, still describes Confidence as five items (the code counts four criteria,
   on accounts) and MoSCoW on one sprint of 40. Decided here: the hand-written method pages follow the code; the
   generated reference ships as is. Question: extend `method.py` (a code task with `make eval`) before the docs go
   public, so René's `get_method` and the reference page agree with the method pages?
3. **The author and the test on Start.** Decided here: one "About this project" paragraph on Start only (author,
   Thiga AI Product Builder test, fiction notice), nowhere else. Keep it, or drop the test mention?
4. **Dead code and dead labels after the move.** `RENE_LEAVES_OUT`/`LEGACY`, `DECISIONS_PAGE` and the legacy knowledge
   test die with `legacy/`; some `ranking.*` keys in `fr.ts` may only serve removed screens. Decided here: writers
   cover the keys current screens use; the lead files the dead-code removal for the TQ/Q pass. Confirm?
5. **The golden sets point at removed pages** (`evals/knowledge/queries.yaml`, `evals/assistant/questions.yaml`). They
   are lead-written: re-anchor them yourself, or have lane 3 propose new expected sections for you to validate?
