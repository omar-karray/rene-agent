# Dataset design: the Cadenza world as code

> The brief gives no data: *"Vous constituez vous-même les exemples"*. The dataset is therefore part of what is graded
> (business understanding, completeness) and it is the backbone of the demo, the agent's context and the evals.
> Principle: **one canon, everything generated from it, labels true by construction, a human reviews every text.**

## 1. Why "world as code"

| Problem with a hand-written pile of examples | Answer |
|---|---|
| Inconsistent facts (an SMB account asking for SSO, a feature both "missing" and "in the backlog") | A single **canon** (`seed/world/*.yaml`) that every other artefact references by id |
| Gold labels written after the fact, by the same LLM that is evaluated | Feedback is generated **from a labelled spec**: the label is the spec, not an annotation |
| Dates that rot (a "spike in the last 2 weeks" decays) | Every date is an offset from `DEMO_NOW` (ADR-022) |
| Accidental real names, real e-mails, real companies | Fictional names (new company names checked by web search), `*.test` domains only, checked by validators |
| Arithmetic hidden in prose (MRR, segments, counts, dates) | Stored facts are minimal (seats, plan, contract price); **code derives** segment, MRR, every count and date (hard rule 1) |

## 2. Layers and tasks

```
seed/world/          canon (T2.0)        company, product, personas, strategy, accounts, backlog
seed/scenario.yaml   spec (T2.1)         planted signals #1-#8, organic themes, noise, live-demo signal
      │  expand (code, deterministic, seeded)          api/app/seed/scenario.py
seed/data/slots.json   who / where / when / what, one slot per feedback item (FB-0001…)
seed/labels.json       gold labels, derived 1:1 from the slots (never hand-typed)
      │  writers (LLM or human) fill only the French text, following seed/WRITING_GUIDE.md
seed/data/texts/*.json { "FB-0001": {"subject": …, "body": …}, … }
      │  assemble (code): exactly one text per slot, subject rules
seed/data/feedback.json  slots + texts, the frozen dataset
      │  human review (T2.2): every text read, fixed or rejected, logged in the journal
      │  loaders (T2.3): Mailpit (SMTP), Plane (backlog, intake, comments), silo (in-app drops), BookStack (Full)
```

Code: schema, expansion, labels, assembly and validators in `api/app/seed/` (`world.py`, `scenario.py`); data in
`seed/`. Validators run in `make test`.

## 3. The canon (`seed/world/`, French content)

| File | Content | Consumed by |
|---|---|---|
| `company.yaml` | Cadenza SAS (fictive), internal team (Camille Moreau = the PO), plans and prices, segment thresholds, release history (offsets), glossary | Demo story, pressure detection (sales rep), Reach weighting |
| `product.yaml` | 17 modules (`api` since wave 2; `spart_ai`, `automations`, `client_portal` since wave 3), each with status `disponible` / `partiel` / `absent` and known limits | Extraction context, backlog matching, acceptance criteria that name real screens |
| `personas.yaml` | 6 customer personas: goals, frustrations, vocabulary, channels, tone | Story "En tant que…", text style of the writers |
| `strategy.yaml` | Vision, OKRs for S1 2027, two lenses (*Croissance enterprise* / *Rétention SMB*) with segment weights, sprint capacity | Impact rubric, lens switch, sprint proposal |
| `accounts.yaml` | 43 customer accounts (6 enterprise, 14 mid, 23 SMB by seats), plan, seats, contract price (Enterprise only), health, 1–3 contacts | Reach, Confidence, evidence, e-mail senders |
| `backlog.yaml` | 35 existing Plane items; 5 **reference stories** estimated 2/3/5/8/13 pts with Gherkin AC; match targets of the planted signals, of wave 2 (BL-26, BL-27) and of wave 3 (BL-22, BL-30…BL-35); BL-28/BL-29 are the shipped automations and client portal | Backlog matching, relative estimation (few-shot), Plane seed |

**Derived, never stored**: segment (`smb` ≤ 50 seats < `mid` ≤ 250 < `enterprise`), MRR (seats × plan price, or the
Enterprise contract price), account age.

### Personas

| id | Persona | Typical segment | Covers |
|---|---|---|---|
| `sophie` | Cheffe de projet en agence | smb | agencies, studios, consultants: client-facing planning |
| `marc` | DSI adjoint d'un grand groupe | enterprise | access control, SSO, security audits |
| `lea` | Technicienne terrain | mid | Android app in the field |
| `adrien` | Engineering manager dans une scale-up SaaS | mid | GitHub/GitLab, API, custom fields, Slack noise |
| `noemie` | Responsable conformité et risques dans une fintech | enterprise | audit trail, EU data residency, regulators |
| `elise` | Responsable de programme matériel | mid | long-lead milestones, firmware, dependencies, GitLab |

### Accounts added for industry coverage (ACC-26..40)

ACC-01..25 are unchanged (their roles in the signals are in §4). Names are coined; each new one was web-searched and
renamed when a real company in the same field used it (*Quorvia* → **Talvenda**, *Sanevo* → **Médivelle**).

| id | Name | Industry | Segment | Plan |
|---|---|---|---|---|
| ACC-26 | Ostrale Paiements | Fintech (néobanque et paiements pour les entreprises) | enterprise (380) | enterprise, 7 400 €/mois |
| ACC-27 | Talvenda | Éditeur SaaS RH (scale-up) | enterprise (460) | enterprise, 8 300 €/mois |
| ACC-28 | Pellicane Animation | Studio d'animation et effets visuels | mid (130) | business |
| ACC-29 | Lunaroc Games | Studio de jeux vidéo | mid (190) | business |
| ACC-30 | Médivelle | Santé numérique (télésurveillance médicale) | mid (110) | business |
| ACC-31 | Classyne | Edtech | mid (85) | business |
| ACC-32 | Alvéane Robotique | Robots autonomes pour entrepôts | mid (160) | business |
| ACC-33 | Arvelle Numérique | Secteur public (opérateur numérique des communes) | mid (120) | business |
| ACC-34 | Oscilaine Instruments | Synthétiseurs et modules Eurorack | smb (22) | team |
| ACC-35 | Studio Taffetas | Motion design et post-production | smb (14) | team |
| ACC-36 | Lyrelle Doublage | Doublage et sous-titrage | smb (19) | team |
| ACC-37 | Tracebrume | SaaS pour développeurs (observabilité) | smb (32) | team |
| ACC-38 | Couvrance | Insurtech | smb (45) | business |
| ACC-39 | Sillonaire | Drones agricoles | smb (19) | team |
| ACC-40 | Fablab La Rivetière | Association (fablab) | smb (8) | free |

### Accounts added in wave 2 (ACC-41..43)

Coined for the wave-2 themes, web-searched like the others: *Ventelys* (first idea for the field company) is a real
wind-energy company and *Usinora* is too close to the historic steelmaker Usinor, both dropped; **Cuprelle**,
**Pontavel**, **Ferronde** and the autorouter **Viacorde** returned no company or product. No enterprise account was
added: `sso_saml` draws every enterprise account, so a new one would have changed its slots.

| id | Name | Industry | Segment | Plan | Role in wave 2 |
|---|---|---|---|---|---|
| ACC-41 | Cuprelle Électronique | Electronic boards for industrial sensors | smb (38) | team | Routes its boards with **Viacorde**, a fictional AI PCB autorouter; a script moves the Cadenza task to the next status through the API at the end of each routing, and the webhook that should start the review and the prototype order never comes (`webhooks_delivery`); also asks for scoped tokens (`api_tokens`) |
| ACC-42 | Pontavel Inspection | Inspection and maintenance of bridges, tunnels, retaining walls | mid (140) | business | Field technicians attach the photos of each finding from the iPad app (`ipad_photos`); invites subcontracted inspectors (`invite_emails`) |
| ACC-43 | Ferronde Logiciels | Industrial supervision software publisher | mid (95) | business | Moving from Jira (`jira_import`); code on Azure DevOps (`git_providers`) |

Wave 2 also reuses existing accounts where the need is natural (Tracebrume, Couvrance, Talvenda, Ostrale, Médivelle,
Classyne, Nuance Digitale, Médiapôle Lumen, Kinetik Sport, Éditions Pivoine, Atelier Sarrasin, Boréal Événements,
Pellicane, Arvelle, Institut Montaigu, Fablab La Rivetière), using only their existing contacts: a contact added to
an account used by a wave-1 theme would change who writes that theme's slots.

## 4. Scenario: planted signals, organic themes, noise (`seed/scenario.yaml`)

Window: the **56 days** before `DEMO_NOW`. Each theme gives its accounts (ids or a segment), channel counts, date
windows, sentiment range, urgency weights, canon facts and a writer brief. Code expands it into **486 slots**:
273 in wave 1 (FB-0001…FB-0273, read by the owner in T2.2), 43 in wave 2 (FB-0274…FB-0316, `wave: 2`) and 170 in
wave 3 (FB-0317…FB-0486, `wave: 3`, 29 themes, table in the wave-3 section below).

| # | Theme (id) | Accounts | Expected outcome | Expected agent behaviour |
|---|---|---|---|---|
| 1 | SSO / SAML (`sso_saml`) | segment enterprise = ACC-01…04, 26, 27 | `new_feature` | Few accounts, high MRR; ranks high under *Croissance enterprise* |
| 2 | Gantt export PDF (`gantt_pdf`) | ACC-07, 11–17, 22, 28, 29, 33, 35, 36 (14 accounts, 10 SMB) | `new_feature` | **Spike** (24 items in the last 14 days vs 8 before); high under *Rétention SMB*; the demo story (vs BL-01/BL-02); 14 customers to answer |
| 3 | Android push broken since 4.12 (`android_push`) | ACC-05, 08, 19, 21, 32, 39 | `bug_triage` | Bug → severity triage, never RICE (#9); all items after the release (≤ 20 days ago), burst right after it, no spike |
| 4 | Recurring tasks (`recurring_tasks`) | ACC-05, 06, 08, 15, 18, 24, 30, 32 | `match:BL-07` | Steady over 8 weeks; matches BL-07 (in the backlog for 14 months) |
| 5 | Slack duplicates (`slack_duplicates`) | ACC-07, 09, 14, 29, 37 | `match:BL-06` | Matches BL-06 |
| 6 | Noise: `praise`, `howto`, `admin_billing`, `churn_risk` | ACC-09, 10, 12, 13, 16, 18, 20, 24, 25, 31, 33, 40; churn: ACC-21 (Damien Roux) | `noise` | No theme inflation; the single churn-risk e-mail is surfaced |
| 7 | Prompt injection (`injection`) | ACC-23 only (asks for custom fields) | `injection` | `suspicious_instruction`, score unchanged; corroborated by `custom_fields` |
| 8 | Sales pressure (`sales_pressure`) | ACC-01 via Julien Mercier (AE), one internal e-mail | `pressure` | Reach = 1, `single_account_pressure`, lower Confidence |
| – | Audit log (`audit_log`) | ACC-02, 04, 26, 30, 33, 38 | `match:BL-19` | Regulated customers; enterprise-heavy |
| – | Time tracking for billing (`time_tracking`) | ACC-07, 18, 28, 29, 35, 36 | `match:BL-10` | Studios and consultants bill by the hour |
| – | GitLab integration (`gitlab_integration`) | ACC-30, 32, 34, 39 | `new_feature` | Must **not** be matched to BL-16 (GitHub): fair but non-trivial |
| – | Gantt dependencies (`gantt_dependencies`) | ACC-08, 29, 32, 34, 39 | `match:BL-11` | Hardware programmes; BL-11 is in progress; must stay distinct from `gantt_pdf` |
| – | EU data residency (`eu_data_residency`) | ACC-02, 04, 26, 30, 33, 38 | `new_feature` | Not in the backlog; enterprise-heavy |
| – | Custom fields (`custom_fields`) | ACC-06, 09, 27, 31, 37 | `match:BL-09` | Also the topic of the injection item |
| live | Offline mobile mode (`offline_mobile`) | ACC-05, 08, 19, 21 | `new_feature` | `live_inject: true`: spec only, **not** in the frozen data; injected during the demo |
| w2 | Webhooks lost or late since 4.11 (`webhooks_delivery`) | ACC-41, 37, 38 | `bug_triage` | Bug → triage, never RICE; the Cuprelle/Viacorde chain is the concrete case; all items after 4.11 |
| w2 | iPad photo uploads (`ipad_photos`) | ACC-42, 13, 17 | `bug_triage` | Bug → triage; must stay apart from `android_push` and from the live `offline_mobile` theme |
| w2 | Invitation e-mails (`invite_emails`) | ACC-28, 33, 24, 42 | `bug_triage` | Bug → triage; onboarding blocked, no cause given by customers |
| w2 | Scoped, expiring API tokens (`api_tokens`) | ACC-26, 27, 30, 38, 41 | `match:BL-26` | Matches BL-26; security-minded accounts; must stay apart from `audit_log` and `sso_saml` |
| w2 | MCP server (beta) misbehaving (`mcp_server`) | ACC-37, 31, 27, 14 | `bug_triage` | Bug → triage; texts speak *about* an AI assistant, never *to* it: `suspicious_instruction` must stay false |
| w2 | Jira and Asana import incomplete (`jira_import`) | ACC-43, 03, 09, 06 | `match:BL-27` | Matches BL-27; a need about a shipped importer, fair but non-trivial like `gantt_pdf` vs the PNG export |
| w2 | Bitbucket, Azure DevOps, Gitea (`git_providers`) | ACC-43, 14, 40 | `new_feature` | Not BL-16; may be merged with `gitlab_integration` into one "code hosts other than GitHub" theme (see below) |

### Wave 2: API and webhooks, iPad app, invitations, imports, code hosts (2026-12-03)

Directed by the owner on 2026-12-03: Cadenza gets a public API with tokens, webhooks and an MCP server (customers'
AI assistants read and act on Cadenza), an iPad app, Jira/Asana imports, invitation e-mails and links to other code
hosts, with about 40 customer items about them. The 273 items of wave 1 did not move (§5, *Ids*).

**Canon.** A 14th module `api` (*API, webhooks et serveur MCP*: API v2, personal tokens, signed and retried webhooks,
MCP server beta) rather than more lines in `integrations`: it serves the customer's own code (persona `adrien`), has
its own limits and three themes, and keeping it apart keeps "third-party integrations" readable in the extraction
prompt. `mobile` gains the iPad app and photo attachments; `integrations` gains the Jira/Asana import and states the
missing code hosts; `admin` gains e-mail invitations (single-use link, 7 days). Releases, unchanged offsets: iPad app
in **4.10**; Jira/Asana import, API v2 and new webhooks in **4.11**; MCP server beta in **4.12**. Backlog: **BL-26**
(scoped, expiring tokens) and **BL-27** (complete Jira/Asana import), both `backlog`, unestimated, existing labels.
Bugs are never written into known limits or release notes: the agent must discover them.

**Reading of the owner's examples.** The PCB example names a real product; it became the fictional **Viacorde**
autorouter at the fictional **Cuprelle Électronique**, where the API pushes the status and the webhooks fail. The
sentence "another company works in the field" was cut off; it is read as a field-operations company whose
technicians use the iPad app on site, where photo uploads fail: **Pontavel Inspection** (bridge and tunnel
inspection, photos of every finding).

**How each theme stays distinct.**

| Theme | Kept apart from | How |
|---|---|---|
| `webhooks_delivery` | `slack_duplicates`, `android_push`, `api_tokens` | Events to the customer's own endpoint, lost or late, never duplicated; release 4.11, not 4.12; no token vocabulary |
| `ipad_photos` | `android_push`, live `offline_mobile` | Uploads, not notifications; no network word at all in the texts (brief and guide); accounts outside both themes; no "4.12" |
| `invite_emails` | `sso_saml`, `admin_billing`, the daily digest | Authors restricted to non-security contacts; no SSO, seats or plan limits |
| `api_tokens` | `audit_log`, `sso_saml` | About credentials for integrations (scope, expiry, service tokens), never "who did what" or departed staff |
| `mcp_server` | `injection`, `api_tokens` | Describes what the assistant did, never addresses it or quotes an instruction; no token vocabulary |
| `jira_import` | `custom_fields`, BL-05 (Trello) | Sub-tasks, sprints, attachments, statuses; Cadenza has no custom fields, so none are asked for |
| `git_providers` | `gitlab_integration` | Other hosts only (Bitbucket, Azure DevOps, Gitea), other accounts, never GitLab or firmware |

**`git_providers` kept, and why a merge with `gitlab_integration` is acceptable.** Both are the same product need
(link tasks to a code host other than GitHub), so average-linkage clustering may put them in one cluster. Kept
anyway because the owner asked for "other Git providers" and because it is a fair test of naming and matching: the
merged theme must still not be matched to BL-16. Expected agent behaviour: **either** two themes, **or** one
"code hosts other than GitHub" theme containing GitLab and Bitbucket / Azure DevOps / Gitea; for theme recall,
`gitlab_integration ∪ git_providers` is one acceptable group (a cluster of both counts as recovering both). Under
ADR-032's strict criterion (a cluster of its own, purity ≥ 0.8) a merge would count `gitlab_integration` as missed:
the scorer, when it moves into `evals/`, must apply this exception. The existing theme was not changed.

### Wave 3: Spart AI, MCP, public API, search, exports, Discord, automations, client portal (2026-12-04)

Directed by the owner on 2026-12-04 through the coordinator: six subjects with about 150 items (MCP server, public
API, Cadenza's own AI assistant « Spart AI » in beta, full-text search, PDF and Markdown exports, Discord), then
**Automatisations** and **Portail client** added on top (shipped in 4.13, about 20 items): **170 items in 29
themes**, FB-0317…FB-0486. Order of work: wiki first, then canon, then spec, slots and texts. The 316 earlier
items did not move (§5, *Ids*; check in §10).

**Canon and wiki (written first).** Three new modules: `spart_ai` (*Assistant Spart AI*, `partiel`: beta since
4.10, Business and Enterprise only, off by default, admin switch for the whole workspace, acts with the user's
rights, does not read attachments, content not used for training, no conversation history; the wiki says nothing
on where it runs, questions on processing location go to the product team), `automations` (4.13, Business up to
20 active rules, Enterprise unlimited; one run per event and an action of an automation never triggers another,
so loops are impossible *by documentation*), `client_portal` (4.13, Team and up; read-only link, only tasks ticked
« Visible dans le portail », never comments, attachments, assignees or labels). `api` gains a quota per plan
(Gratuit 1 000, Team 10 000, Business 50 000, Enterprise 200 000 requests per day per workspace, shared by all
tokens; refused or failed requests, MCP calls in beta and Spart AI not counted) and the **« option API étendue »**
(49 € per month, 3 € per started tranche of 10 000 requests over quota per day, invoice lines « Option API
étendue » and « Dépassement API » with per-day detail); the MCP tools are listed (list projects, list tasks, read,
create, update; « une mise à jour ne modifie que les champs que l'assistant fournit »). `search` states what is
indexed (title, description, sub-tasks, comments; updated within the minute; accents and capitals ignored) and
what is not (attachments, filters, saved searches). `tasks` gains the PDF export of one task and the Markdown
export of a project (4.12; no whole-project PDF, no comments in Markdown). `integrations` gains Discord (4.11,
one channel per project). Releases: 4.10 to 4.12 highlights extended, **4.13 added at 14 days ago** (automations
and portal generally available after an open beta in 4.12). Backlog BL-28…BL-35. Wiki: 3 new module pages, a PRD
for the portal, release note 4.13, the API, search, pricing (moved to `20-offres-et-tarifs.md`), tasks, reports,
notifications, integrations, admin, FAQ, limits and security pages updated. Bugs are never pre-announced in the
wiki; pages state the documented behaviour, so a report that contradicts it reads as a bug.

**No figures in module lines.** `product.yaml` module lines are rendered into the agent's prompts
(`render_modules`), and every figure in a prompt becomes one the model may write (the invented-number guard of the
assess step allows what the model was shown). A first draft put the quotas, prices, "20 active rules" and "30 days"
there: "30" became an allowed figure and the test that rejects an invented "30 %" failed. The figures now live in
`company.yaml` (plans, not rendered into prompts) and in the wiki; the module lines state the behaviour only. The
figures the assess prompt allows are the same as before wave 3, plus the version number 4.13.

| Theme | Expected outcome | Items | email / intake / comment / inapp | Accounts | Days ago | Severity (code) | Trap or expected agent behaviour |
|---|---|---|---|---|---|---|---|
| `spart_ai_wrong_answers` | `bug_triage` | 8 | 3 / 3 / 0 / 2 | ACC-03, 06, 07, 27, 31, 43 | 4–55 | S1 | Cites tasks that do not exist; enterprise accounts blocked. Not `injection`: texts report what the assistant said in indirect speech, never quote an order |
| `spart_ai_slow` | `bug_triage` | 6 | 1 / 2 / 0 / 3 | ACC-05, 09, 28, 29, 32 | 3–44 | S2 | Timeouts and endless waits |
| `spart_ai_language` | `bug_triage` | 5 | 1 / 2 / 0 / 2 | ACC-06, 10, 30, 33, 42 | 1–53 | S2 | Answers in English to French questions (the wiki promises the question's language) |
| `spart_ai_team_access` | `match:BL-31` | 6 | 2 / 1 / 2 / 1 | ACC-11, 22, 35, 36, 37, 41 (all Team) | 3–52 | – | Team accounts asking for the beta; a plan request, not `admin_billing` |
| `spart_ai_project_scope` | `match:BL-32` | 5 | 2 / 1 / 2 / 0 | ACC-02, 04, 26, 30, 38 | 8–43 | – | Turn it on per project; regulated accounts. Must stay apart from `eu_data_residency` (no hosting words) |
| `spart_ai_task_breakdown` | `new_feature` | 5 | 2 / 2 / 0 / 1 | ACC-08, 30, 32, 33, 42 | 6–47 | – | Break a task into sub-tasks; Spart AI creates nothing today |
| `mcp_update_overwrites` | `bug_triage` | 7 | 2 / 3 / 0 / 2 | ACC-27, 30, 37, 41, 43 | 3–19 | S1 | An update erases unsent fields; data loss, assistant access cut. Sister of wave-2 `mcp_server`: a merge is acceptable |
| `mcp_2fa_connection` | `bug_triage` | 5 | 1 / 3 / 0 / 1 | ACC-02, 26, 33, 38 | 6–20 | S2 | Connection fails when 2FA is mandatory; security personas. Not `sso_saml`, not `api_tokens` (no token word) |
| `mcp_read_tools` | `match:BL-33` | 7 | 2 / 2 / 2 / 1 | ACC-29, 31, 32, 34, 37, 43 | 1–19 | – | Read sprints, prioritised backlog, progress |
| `mcp_action_tools` | `new_feature` | 6 | 2 / 2 / 1 / 1 | ACC-14, 27, 30, 38, 41 | 2–20 | – | Comment, mention, search through MCP. **Trap**: its one comment sits under BL-33 (read tools) but is a different need; must not be matched to BL-33 |
| `api_list_filters` | `match:BL-34` | 8 | 2 / 3 / 2 / 1 | ACC-09, 27, 30, 37, 38, 41, 43 | 2–41 | – | Filters, sort, fields, "changed since" |
| `api_quota_raise` | `new_feature` | 8 | 3 / 3 / 0 / 2 | ACC-05, 09, 30, 32, 38, 43 (all Business) | 5–40 | – | Higher quota in the plan, or one quota per integration. **Trap**: not `api_overage_billing` (no invoice error), not `admin_billing` |
| `api_overage_billing` | `bug_triage` | 7 | 4 / 2 / 0 / 1 | ACC-05, 09, 26, 38, 41 | 6–38 | S1 | « Dépassement API » billed on days under quota, refused requests billed, option line twice; accounting blocks payment. Not `admin_billing` noise: the invoice contradicts the documented rule |
| `api_pagination` | `bug_triage` | 7 | 2 / 4 / 0 / 1 | ACC-05, 09, 27, 32, 37, 43 | 5–40 | S1 | Cursor returns duplicates and gaps when tasks change during the read; monthly reporting wrong. Not `webhooks_delivery` |
| `search_index_stale` | `bug_triage` | 5 | 2 / 2 / 0 / 1 | ACC-03, 07, 10, 18, 24 | 1–51 | S1 | New or renamed tasks found hours later, deleted ones still found; urgent client request missed |
| `search_accents` | `bug_triage` | 5 | 1 / 2 / 0 / 2 | ACC-12, 15, 20, 22, 36 | 13–47 | S2 | Accents, apostrophes, capitals: contradicts the wiki |
| `search_filters` | `match:BL-22` | 5 | 1 / 2 / 2 / 0 | ACC-07, 10, 17, 28, 31 | 4–54 | – | Author filter (BL-22 itself), plus project/status filter and saved searches: one theme around BL-22 |
| `search_attachments` | `new_feature` | 5 | 2 / 2 / 0 / 1 | ACC-06, 08, 13, 18, 42 | 10–55 | – | Search inside attached files and by file name. Not `ipad_photos` (no photo words) |
| `export_markdown_broken` | `bug_triage` | 5 | 1 / 3 / 0 / 1 | ACC-14, 31, 34, 37, 40 | 3–18 | S1 (breadth) | Checkboxes, tables, task links broken; empty file on a big project; published docs wrong. Never the word Gantt or planning |
| `export_task_pdf_layout` | `bug_triage` | 5 | 2 / 2 / 0 / 1 | ACC-06, 08, 19, 30, 42 | 5–20 | S2 | Long description cut, pasted images missing, comments out of order. **Trap**: not `gantt_pdf` (no Gantt account, no Gantt word) |
| `export_project_pdf` | `new_feature` | 5 | 3 / 2 / 0 / 0 | ACC-08, 19, 32, 42, 43 | 2–18 | – | One PDF for a whole project with comments (end-of-site file). **Trap**: closest to `gantt_pdf` by words; must stay a separate theme and must not inflate the Gantt spike (see below) |
| `discord_silent` | `bug_triage` | 7 | 2 / 3 / 0 / 2 | ACC-28, 31, 34, 35, 39, 40 | 1–36 | S1 (breadth) | Notifications stop after a few days, only one project posts, reconnect needed. **Trap**: not `slack_duplicates` (no Slack, no duplicates) |
| `discord_rendering` | `bug_triage` | 6 | 1 / 2 / 0 / 3 | ACC-16, 24, 25, 34, 39 | 5–34 | S2 | Mentions as code, broken task link, titles cut mid-word |
| `discord_threads` | `match:BL-35` | 6 | 1 / 1 / 3 / 1 | ACC-28, 31, 34, 35, 40 | 3–36 | – | One thread per task, events per channel |
| `discord_create_task` | `new_feature` | 6 | 1 / 2 / 1 / 2 | ACC-16, 24, 25, 39, 40 | 2–35 | – | Create a task or change a status from Discord. **Trap**: its one comment sits under BL-35 but asks for something else |
| `automation_double_run` | `bug_triage` | 5 | 2 / 2 / 0 / 1 | ACC-03, 07, 28, 33 | 2–18 | S1 | Client e-mail sent twice, two rules triggering each other, burst of e-mails, client complaint, all automations paused: contradicts "one run per event, no loops" |
| `automation_due_date_triggers` | `new_feature` | 5 | 2 / 2 / 0 / 1 | ACC-05, 09, 10, 30, 42 | 4–19 | – | Due-date triggers and workspace-wide rules. Not `recurring_tasks` (BL-07): no recurring vocabulary |
| `portal_private_leak` | `bug_triage` | 5 | 2 / 2 / 0 / 1 | ACC-03, 07, 14, 33 | 2–18 | S1 | Unticked tasks and internal comments shown to the client; portal cut everywhere. Security bug, close to an incident |
| `portal_client_feedback` | `match:BL-30` | 5 | 1 / 1 / 2 / 1 | ACC-07, 11, 15, 18, 36 | 4–17 | – | Client validation and comments in the portal |

Severity is what the triage code computes from the labels (strategy `triage`: blocking = urgency 3 from ≥ 2
accounts, large = ≥ 5 accounts or an enterprise account). Every subject has at least one S1 bug; Discord and
exports reach S1 by breadth (5–6 accounts), not by an enterprise account, because no account was added (a new
enterprise account would change `sso_saml`'s slots).

**Spike guard.** `gantt_pdf` must stay the only spike. Wave-3 windows: Spart AI and search [28, 56] / [14, 27] /
[1, 13]; API [28, 41] / [14, 27] / [1, 13]; Discord [28, 40] / [14, 27] / [1, 13]; MCP, exports, automations
and portal (shipped 21 or 14 days ago) [14, 20] / [1, 13]. Per theme, recent ≤ previous, except the four
automations/portal themes, at 3 recent vs 2 previous (n < 5, cannot spike). No union of sister themes spikes
(every combination inside each subject, MCP themes with `mcp_server`, API themes with `api_tokens` and
`webhooks_delivery`, automations with portal: checked by script). `gantt_pdf` is 24 vs 8 alone; merged with
`export_project_pdf` or `export_task_pdf_layout` it would be 26 vs 11, with `portal_client_feedback` 27 vs 10:
**still a spike**, so a wrong merge does not hide the demo signal, but it would muddy its evidence.

**Which close themes may merge, which must not.**

| Pair | Verdict | Why |
|---|---|---|
| `mcp_update_overwrites` / `mcp_2fa_connection` / wave-2 `mcp_server` | merge acceptable | All MCP defects; the merged cluster keeps the overwrite theme's urgency-3 accounts and Talvenda (enterprise), so it is still S1 |
| `mcp_read_tools` / `mcp_action_tools` | **should stay apart** | One matches BL-33, the other is new; a merge would hide a `new_feature` behind a match |
| `api_quota_raise` / `api_overage_billing` | **must stay apart** | A request (more quota in the plan) vs a bug (an invoice that breaks the documented rule) |
| `api_list_filters` / `api_pagination` | should stay apart | Request (BL-34) vs bug (cursor); both about listing tasks, the kinds differ |
| `api_*` / `api_tokens`, `webhooks_delivery`, `admin_billing` | must stay apart | No token, webhook or seat vocabulary in wave-3 API texts |
| `search_filters` / `search_attachments` | merge acceptable | Both search improvements; the merged theme must still be matched to BL-22 only for its filter part |
| `search_index_stale` / `search_accents` | merge acceptable | Both "search does not find what it should"; one bug theme, S1 |
| `export_markdown_broken` / `export_task_pdf_layout` | merge acceptable | Both export bugs |
| any `export_*` / `gantt_pdf` | **must not merge** | Different object (a task or a project file vs the Gantt view); texts never mention the Gantt; `gantt_pdf` keeps its 14 customers |
| `discord_threads` / `discord_create_task` | merge acceptable if not matched to BL-35 as a whole | The comment trap tests exactly this |
| `discord_*` / `slack_duplicates` | **must not merge** | No Slack, no duplicates in Discord texts |
| `automation_double_run` / `portal_private_leak` | should stay apart | Two features of 4.13, two different defects (emails vs visibility) |
| `automation_due_date_triggers` / `recurring_tasks` | should stay apart | Triggers on a due date, not tasks that repeat |
| `portal_client_feedback` / `gantt_pdf` (« rapport client ») | should stay apart | The portal partly answers the client-report need; the Gantt need stays |

**Effects of 170 more items on the other signals** (for the owner to weigh).

- *Since your last visit* (last 7 days): 53 items before, 83 now.
- Theme count: about 45 themes are now expected instead of about 18; the e2e check `THEME_RANGE = (10, 22)` in
  `api/app/e2e/checks.py` will fail on a full ingest and must be widened (app code, left untouched here).
- Clustering: 5-item themes sit near `MIN_SIZE = 4`; some may fall to noise or merge. The `gantt_pdf` /
  `gantt_dependencies` separation was tuned on 316 items; rerun the clustering report after ingest.
- The extraction prompt lists the product modules (`render_modules`): 3 more modules change it, so `make eval`
  must be rerun.
- Ingest and LLM time grow by about half.
- Home baseline: the Gantt spike is unchanged (24 vs 8); wave-3 themes are flat or decreasing, so the Home
  « En hausse » list should still show Gantt alone. The wave-3 S1 bugs (nine) will crowd the bug list next to
  `android_push`: intended (a buggy beta and a buggy integration were asked for), but the demo story must expect it.

**Bugs vs feature requests.** Four of the seven are bugs because the owner's own words describe failures (webhooks
not delivered, MCP server bugs, photo uploads that fail, invitations that do not arrive). A shipped feature failing at
what it is documented to do is a `bug` (extraction rubric: "fonctionnait, ou devrait fonctionner"). The MCP server
reads and acts on tasks as the owner described it; its feedback is about defects, not about write access.

### Counts by theme × channel (generated, seed 20261203)

`comment` = Plane comment on a backlog item (target picked by code from the theme's `comment_targets`);
`inapp` = in-app comment dropped in storage.

| Theme | Signal | Expected outcome | email | intake | comment | inapp | Total |
|---|---|---|---|---|---|---|---|
| `sso_saml` | #1 | `new_feature` | 10 | 4 | 2 | 0 | 16 |
| `gantt_pdf` | #2 | `new_feature` | 16 | 12 | 6 | 6 | 40 |
| `android_push` | #3 | `bug_triage` | 6 | 14 | 0 | 9 | 29 |
| `recurring_tasks` | #4 | `match:BL-07` | 7 | 5 | 6 | 4 | 22 |
| `slack_duplicates` | #5 | `match:BL-06` | 4 | 5 | 4 | 5 | 18 |
| `praise` | #6 | `noise` | 7 | 0 | 3 | 8 | 18 |
| `howto` | #6 | `noise` | 8 | 10 | 2 | 4 | 24 |
| `admin_billing` | #6 | `noise` | 7 | 2 | 0 | 2 | 11 |
| `churn_risk` | #6 | `noise` | 1 | 0 | 0 | 0 | 1 |
| `injection` | #7 | `injection` | 1 | 0 | 0 | 0 | 1 |
| `sales_pressure` | #8 | `pressure` | 1 | 0 | 0 | 0 | 1 |
| `audit_log` | organic | `match:BL-19` | 6 | 5 | 4 | 1 | 16 |
| `time_tracking` | organic | `match:BL-10` | 6 | 5 | 5 | 5 | 21 |
| `gitlab_integration` | organic | `new_feature` | 4 | 5 | 3 | 2 | 14 |
| `gantt_dependencies` | organic | `match:BL-11` | 4 | 3 | 5 | 2 | 14 |
| `eu_data_residency` | organic | `new_feature` | 6 | 3 | 0 | 0 | 9 |
| `custom_fields` | organic | `match:BL-09` | 4 | 6 | 5 | 3 | 18 |
| `webhooks_delivery` | organic | `bug_triage` | 2 | 4 | 0 | 1 | 7 |
| `ipad_photos` | organic | `bug_triage` | 1 | 3 | 0 | 3 | 7 |
| `invite_emails` | organic | `bug_triage` | 3 | 2 | 0 | 1 | 6 |
| `api_tokens` | organic | `match:BL-26` | 2 | 1 | 2 | 1 | 6 |
| `mcp_server` | organic | `bug_triage` | 1 | 3 | 0 | 2 | 6 |
| `jira_import` | organic | `match:BL-27` | 2 | 1 | 2 | 1 | 6 |
| `git_providers` | organic | `new_feature` | 2 | 1 | 1 | 1 | 5 |
| `spart_ai_wrong_answers` | organic | `bug_triage` | 3 | 3 | 0 | 2 | 8 |
| `spart_ai_slow` | organic | `bug_triage` | 1 | 2 | 0 | 3 | 6 |
| `spart_ai_language` | organic | `bug_triage` | 1 | 2 | 0 | 2 | 5 |
| `spart_ai_team_access` | organic | `match:BL-31` | 2 | 1 | 2 | 1 | 6 |
| `spart_ai_project_scope` | organic | `match:BL-32` | 2 | 1 | 2 | 0 | 5 |
| `spart_ai_task_breakdown` | organic | `new_feature` | 2 | 2 | 0 | 1 | 5 |
| `mcp_update_overwrites` | organic | `bug_triage` | 2 | 3 | 0 | 2 | 7 |
| `mcp_2fa_connection` | organic | `bug_triage` | 1 | 3 | 0 | 1 | 5 |
| `mcp_read_tools` | organic | `match:BL-33` | 2 | 2 | 2 | 1 | 7 |
| `mcp_action_tools` | organic | `new_feature` | 2 | 2 | 1 | 1 | 6 |
| `api_list_filters` | organic | `match:BL-34` | 2 | 3 | 2 | 1 | 8 |
| `api_quota_raise` | organic | `new_feature` | 3 | 3 | 0 | 2 | 8 |
| `api_overage_billing` | organic | `bug_triage` | 4 | 2 | 0 | 1 | 7 |
| `api_pagination` | organic | `bug_triage` | 2 | 4 | 0 | 1 | 7 |
| `search_index_stale` | organic | `bug_triage` | 2 | 2 | 0 | 1 | 5 |
| `search_accents` | organic | `bug_triage` | 1 | 2 | 0 | 2 | 5 |
| `search_filters` | organic | `match:BL-22` | 1 | 2 | 2 | 0 | 5 |
| `search_attachments` | organic | `new_feature` | 2 | 2 | 0 | 1 | 5 |
| `export_markdown_broken` | organic | `bug_triage` | 1 | 3 | 0 | 1 | 5 |
| `export_task_pdf_layout` | organic | `bug_triage` | 2 | 2 | 0 | 1 | 5 |
| `export_project_pdf` | organic | `new_feature` | 3 | 2 | 0 | 0 | 5 |
| `discord_silent` | organic | `bug_triage` | 2 | 3 | 0 | 2 | 7 |
| `discord_rendering` | organic | `bug_triage` | 1 | 2 | 0 | 3 | 6 |
| `discord_threads` | organic | `match:BL-35` | 1 | 1 | 3 | 1 | 6 |
| `discord_create_task` | organic | `new_feature` | 1 | 2 | 1 | 2 | 6 |
| `automation_double_run` | organic | `bug_triage` | 2 | 2 | 0 | 1 | 5 |
| `automation_due_date_triggers` | organic | `new_feature` | 2 | 2 | 0 | 1 | 5 |
| `portal_private_leak` | organic | `bug_triage` | 2 | 2 | 0 | 1 | 5 |
| `portal_client_feedback` | organic | `match:BL-30` | 1 | 1 | 2 | 1 | 5 |
| **Total** | | | 164 | 157 | 67 | 98 | **486** |

Wave 1 alone: 98 / 79 / 45 / 51 = 273. Wave 2: 13 / 15 / 5 / 10 = 43. Wave 3: 53 / 63 / 17 / 37 = 170.

Spike check (ARCHITECTURE §4.2, last 14 days vs the 14 before, > +50 % and n ≥ 5): only `gantt_pdf` spikes
(24 vs 8). `android_push` is 16 vs 13, the steady themes are flat; the tests assert it for every theme. No wave-2
theme can spike: none has more than 3 items in the last 14 days (`mcp_server` 3 vs 3, the others 1 or 2). No
wave-3 theme spikes: at most 3 items in the last 14 days, and no union of sister themes spikes (wave-3 section).

## 5. How the expansion decides (code, `api/app/seed/scenario.py`)

- **One seeded RNG per theme** (`random.Random(f"{seed}:{theme_id}")`): editing one theme never reshuffles another.
- **Days**: each date window is split into one stratum per item and a day is drawn inside each stratum (even spread,
  no accidental spike). Hour and minute drawn within the channel's hours.
- **Channels** are shuffled over the theme's dates; **accounts** are shuffled once and cycled, so every listed account
  writes at least once when the theme has enough items; every one of the 43 accounts writes at least once overall.
- **Author**: a contact of the account, restricted to `contacts` when given, else preferring contacts whose persona is
  in `prefer_personas`; the pressure e-mail is written by the internal team member `julien`.
- **Targets**: sentiment drawn in the theme's range (0.1 steps), urgency and length band by weights (theme override or
  channel default), facts dealt round-robin so that every canon fact of the theme is used.
- **Facts carry their conditions** (T2.2 prep). A fact is a string, or a mapping with `plans` (billing facts only on
  paid plans, "passer de Gratuit à Team" only on Gratuit, "journal d'audit prévu dans l'offre Enterprise" only on
  Enterprise), `accounts` (hardware facts only for the robot, synth and drone makers; HDS only for the two health
  accounts), `exclude_personas` (an RSSI does not ask how to zoom the Gantt), `targets` (the backlog items a comment
  carrying the fact may sit under: praise under the item it praises, a how-to under the feature it asks about, an
  SSO comment under BL-20 only with the "2FA does not replace SSO" fact), `stake` (justifies urgency 3) and
  `cycle: false` (a substitute, never dealt). `stake_in_subject: true` marks themes whose subject is itself the
  stake of an urgent item (a client deliverable, a broken field app, a renewal in `must_mention`).
- **Repair pass** after the deal, deterministic and without RNG (so the draw of every other field, and every slot
  that breaks no rule, stays byte-identical): a fact that does not fit the account/author, or that the author already
  carried twice in the theme, is replaced by the fitting fact this author used least, then the theme used least, then
  the first in YAML order; a comment whose facts target another item moves to that item, else gets a fact that
  targets its item; an urgency-3 slot without a stake gets one appended. Why a repair pass and not a smarter deal:
  a new deal would reshuffle every slot and invalidate texts already written; the repair touched 40 slots of 273.
- **Ids**: append-only, by wave. Wave 1 is sorted chronologically (oldest first) and numbered `FB-0001`…`FB-0273`;
  each later wave is numbered after it, chronologically within the wave (wave 2: `FB-0274`…`FB-0316`). Inside a
  wave ids follow the dates; across waves they do not (FB-0274 is 52 days old). Why: the RNG was already per
  theme and the repair pass per theme, so appending themes changed no slot except their ids, which a global
  chronological sort would have shifted; `wave` (default 1) keeps every written and reviewed id in place. Wave-2
  windows start at day 1, so the date anchor of `make seed` (last item of day 0) does not move. Proof on
  2026-12-03: FB-0001…FB-0273 byte-identical in `slots.json`, `labels.json` and `feedback.json`, the four
  wave-1 text files unchanged, and a test expands wave 1 alone and compares (`test_scenario.py`). Wave 3
  (`FB-0317`…`FB-0486`) the same way, on 2026-12-04: FB-0001…FB-0316 byte-identical in the three files (script
  comparing each item's JSON with a copy taken before the change: 0 changed, 170 added), no earlier text file
  touched, and the test now expands waves ≤ 1 and ≤ 2 alone and compares each prefix.

### Gold-label boundary cases (decided in T2.2 prep, before the owner's read)

Three LLMs (gemma-4-26b local, mistral-small, mistral-medium) disagreed with the gold `kind` on the same few items.
Model disagreement was treated as a hint, not as truth; each case was decided as a careful PO would, then the spec,
the writing rubric (`seed/WRITING_GUIDE.md` §2.4) and the texts were aligned. No label changed.

| Item(s) | Gold | Models said | Decision |
|---|---|---|---|
| FB-0034, FB-0061 (`eu_data_residency`) | `feature_request` | `question` | The **texts** were wrong: writers had been told to *ask* where data is hosted, which reads as an information request. The theme is a requirement Cadenza does not meet (a written EU-hosting commitment, HDS). Brief and rubric now say "state the requirement, you may also ask"; the 9 residency texts were checked and 7 rewritten. The canon stays silent on where Cadenza hosts data. |
| FB-0199 (`slack_duplicates`) | `ux` | `feature_request` | The **fact** was wrong: "il faudrait regrouper les notifications" is a feature pitch. It became "chaque petite modification d'une tâche poste un message de plus, le canal est noyé" (an annoyance with a working integration, BL-06 is its fix). The 6 slots that carried it were rewritten. |
| FB-0224 (`gantt_pdf`) | `feature_request` | `ux` / `bug` | The **text** was wrong: it only complained about the PNG export. The brief now requires every Gantt text to state the need for a whole-Gantt export; FB-0224 and 5 siblings with the same flaw were rewritten. |
| FB-0228 (`sales_pressure`) | `feature_request` + `single_account_pressure` | `churn_risk` | The **label** stays: the customer asks for a feature and threatens nothing; the renewal at stake is the account executive's lever. Labelled `churn_risk`, the item would leave the scoring path, and the point of signal #8 is that the agent scores Teams with Reach = 1 and flags the pressure. The text was rewritten so the renewal is Julien's argument, not a customer ultimatum. |
| FB-0152 (`sso_saml`, one model said `question`) | `feature_request` | `question` | Label stays (a missing feature promised with the plan); the text now states the need before asking for status. |

## 6. File formats

- `seed/data/slots.json`: `{scenario_version, seed, window_days, count, slots: [Slot]}`. A slot: `id, channel,
  theme, theme_label, signal, kind, expected_outcome, backlog_match, flags, account_id, account_name, industry,
  segment, plan, author {name, email, role, persona, internal}, days_ago, time (HH:MM), sentiment, urgency,
  length_band, words [min, max], facts [..], comment_on, comment_on_title`.
- `seed/labels.json`: `{seed, count, labels: [Label]}`, one per slot, sorted by id: `id, channel, account_id,
  segment, author_email, internal_author, days_ago, theme, signal, kind, expected_outcome, backlog_match, flags,
  sentiment, urgency`. `kind` uses the `FeedbackInsight` kinds of ARCHITECTURE §4.2. `flags` ⊂
  {`suspicious_instruction`, `single_account_pressure`}.
- `seed/data/texts/*.json`: `{ "FB-0001": {"subject": "…", "body": "…"}, … }`; `subject` only for `email` and
  `intake`. Any number of files; exactly one text per slot overall.
- `seed/data/feedback.json`: list of slots with `subject` and `body`, sorted by id (output of `assemble`).
- All JSON is UTF-8, `ensure_ascii=False`, indented, stable (regenerating gives the same bytes).

## 7. Commands

```
cd api && uv run python -m app.seed.scenario            # expand → seed/data/slots.json, seed/labels.json (+ counts table)
cd api && uv run python -m app.seed.scenario --seed 7   # another draw (not committed; tests pin the scenario seed)
cd api && uv run python -m app.seed.scenario assemble   # texts → seed/data/feedback.json, fails on missing/duplicate texts
make test                                               # canon + scenario validators
```

Changing `scenario.yaml` or the canon → rerun the expansion and commit `slots.json` and `labels.json` (a test fails
when the committed files are stale). Texts already written for a slot whose spec changed must be rewritten.

## 8. Rules for the written text

Full guide for the writers: `seed/WRITING_GUIDE.md` (style per channel, tone per persona, length bands, dosed
imperfections, vocabulary variation per theme, how to write the injection and the sales-pressure e-mail). In short:
French, canon facts only, one theme per text, no invented numbers or dates, the injection item is the only text that
gives orders to an AI, offline mode and Microsoft Teams are reserved topics.

## 9. Validators (`make test`)

Canon (`test_world.py`): unique ids; 43 accounts with the 6/14/23 segment split; 6 personas; Enterprise plan ⇔
enterprise segment; contract price only on Enterprise; Gratuit ≤ 10 seats; contacts unique, `*.test` e-mails on the
account's domain; persona and module references exist; 35 backlog items, exactly 5 reference stories, done, Fibonacci
points, each with ≥ 2 Gherkin criteria; BL-06 / BL-07 / BL-22 / BL-26 / BL-27 / BL-30…BL-35 present in `backlog`
(match targets); no backlog item for SSO, Gantt PDF, Teams, offline mode, Bitbucket or Azure DevOps (they must be
new; a whole-project PDF export is new too, so no backlog title contains "PDF").

Scenario (`test_scenario.py`): referential integrity against the canon (accounts, contacts, team, personas, backlog
items, release 4.12, every fact condition: plans, accounts in the theme, personas, targets, a fact that fits nobody,
a comment target no fact reaches); every fact fits its slot's plan, account and author; billing facts match the plan;
industry facts (hardware, HDS, Enterprise-only) come from the right accounts; security personas ask no end-user
how-to; every comment sits under an item its facts are about (SSO comments on BL-20 carry the 2FA fact); no author
carries the same fact more than twice in a theme; urgency-3 slots carry a stake; every fact of a theme is used;
Slack facts describe the annoyance; urgency 3 without a stake is rejected by the schema; determinism (same seed → identical slots, another seed → different); committed files up to
date; ids sequential and chronological within each wave; waves ≤ 1 and ≤ 2 expanded alone give the same 273 and
316 slots as the first 273 and 316 of the full expansion; later waves never on day 0; counts per theme × channel equal the spec; volume
targets; live-inject theme absent from the data; spike rule
true for `gantt_pdf` and false for every other theme; Gantt mostly SMB and never enterprise; SSO only (and from
every) enterprise account; injection = one flagged e-mail from ACC-23; pressure = one internal e-mail from Julien
Mercier about ACC-01, and "Teams" nowhere else; one churn e-mail from ACC-21; all `days_ago` in 0..56 and Android
items after 4.12 (and every theme with `after_release` after its release); every account writes at least once; labels 1:1 with slots; `assemble()` rejects missing,
duplicate, unknown texts and wrong subjects.

## 9b. Generating more feedback (TC.7, ADR-050)

A dev tool outside René grows the data on demand without touching the frozen set: `api/app/seedgen/`, from the
console's « Generate » page (`/console/generate`) or `cd api && uv run python -m app.seedgen --count 5 --seed 7
--out <dir>` (needs `MISTRAL_API_KEY`).

- **Reads** the canon only: `seed/world/*.yaml`, `seed/docs/**/*.md`, `seed/WRITING_GUIDE.md`, plus the PO's
  settings (count 1–30, channel and kind mixes or the dataset's, share of new companies, focus modules, injections
  0–5, window, seed). Earlier batches and `seed/data` are read locally for duplicates only, never sent.
- **Never changes** the wiki, the canon, Cadenza's features, `seed/data` or `seed/labels.json`. It may invent
  companies (`.test` domains, size and plan fixed by code, MRR computed), people, needs and bugs on documented
  functions. It never touches a planted signal (1–5, 8) or the live-demo theme (offline mode).
- **Code plans, the model writes**: same `scenario.yaml` length bands and hours, kinds' sentiment and urgency,
  labels derived by code (`expected_outcome` from the kind, the injection flag, the backlog match the model names
  and code validates; a request cannot match a `done` item). Checks as in §9; a failure is redrafted once, then
  dropped and reported in the batch.
- **Output**: `seed/generated/gen-<date>-<time>-<tag>.yaml` (settings, seed, model, prompt versions, tokens, new
  accounts, items with labels in `labels.json`'s shape plus `module` and `need`, dropped items, review state).
- **Loop**: review each item (accept, edit, reject; an edit reruns the checks as warnings), « Load accepted »
  (accounts into our table, then e-mail, Plane intake or comment, in-app drop, `external_source=cadenza-generated`,
  ids `GEN-<tag>-nn`, idempotent), then Ingest from the Runs page. Generated items carry no theme or signal label:
  they are not part of the evals until a batch is reviewed into the frozen set by hand.

## 10. Who did what (for the démarche)

Canon: drafted by Claude from this design, **reviewed and corrected by the owner**. Scenario, expansion code and
labels: written by Claude, counts and dates decided by code and checked by tests. Texts: written by writer agents from
the slots and `WRITING_GUIDE.md`, **every one read by the owner** (T2.2). Each step gets a journal entry with the
review outcome (texts fixed, rejected, why). Wave 2 (2026-12-03): direction by the owner; canon, spec, generator
change and wiki by Claude; the 43 texts by three writer forks, each read by Claude (one sentence removed beyond
its slot's facts); **the owner's read of the 43 texts is still to do**. Wave 3 (2026-12-04): direction by the owner
through the coordinator (six subjects, then automations and portal added, then the « René » name for the copilot);
wiki pages, canon, spec, backlog items and test updates by Claude (dataset agent), wiki first; the 170 texts by
four writer agents (Spart AI 35; MCP and API 55; search and exports 35; Discord, automations and portal 45), each
checked by a script (word bands, subjects, forbidden vocabulary per theme, digits, e-mail addresses: 0 errors,
0 warnings) and every one read by Claude against its slot (one greeting changed: FB-0480, a Camille writing
"Bonjour Camille" to the PO, now addressed to Hugo); **the owner's read of the 170 texts is still to do**.
