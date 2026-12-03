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
| `product.yaml` | 13 modules, each with status `disponible` / `partiel` / `absent` and known limits | Extraction context, backlog matching, acceptance criteria that name real screens |
| `personas.yaml` | 6 customer personas: goals, frustrations, vocabulary, channels, tone | Story "En tant que…", text style of the writers |
| `strategy.yaml` | Vision, OKRs for S1 2027, two lenses (*Croissance enterprise* / *Rétention SMB*) with segment weights, sprint capacity | Impact rubric, lens switch, sprint proposal |
| `accounts.yaml` | 40 customer accounts (6 enterprise, 12 mid, 22 SMB by seats), plan, seats, contract price (Enterprise only), health, 1–3 contacts | Reach, Confidence, evidence, e-mail senders |
| `backlog.yaml` | 25 existing Plane items; 5 **reference stories** estimated 2/3/5/8/13 pts with Gherkin AC; match targets of the planted signals | Backlog matching, relative estimation (few-shot), Plane seed |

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

## 4. Scenario: planted signals, organic themes, noise (`seed/scenario.yaml`)

Window: the **56 days** before `DEMO_NOW`. Each theme gives its accounts (ids or a segment), channel counts, date
windows, sentiment range, urgency weights, canon facts and a writer brief. Code expands it into **273 slots**.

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
| **Total** | | | 98 | 79 | 45 | 51 | **273** |

Spike check (ARCHITECTURE §4.2, last 14 days vs the 14 before, > +50 % and n ≥ 5): only `gantt_pdf` spikes
(24 vs 8). `android_push` is 16 vs 13, the steady themes are flat; the tests assert it for every theme.

## 5. How the expansion decides (code, `api/app/seed/scenario.py`)

- **One seeded RNG per theme** (`random.Random(f"{seed}:{theme_id}")`): editing one theme never reshuffles another.
- **Days**: each date window is split into one stratum per item and a day is drawn inside each stratum (even spread,
  no accidental spike). Hour and minute drawn within the channel's hours.
- **Channels** are shuffled over the theme's dates; **accounts** are shuffled once and cycled, so every listed account
  writes at least once when the theme has enough items; every one of the 40 accounts writes at least once overall.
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
- **Ids**: all slots sorted chronologically (oldest first) and numbered `FB-0001`…`FB-0273`.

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

Canon (`test_world.py`): unique ids; 40 accounts with the 6/12/22 segment split; 6 personas; Enterprise plan ⇔
enterprise segment; contract price only on Enterprise; Gratuit ≤ 10 seats; contacts unique, `*.test` e-mails on the
account's domain; persona and module references exist; 25 backlog items, exactly 5 reference stories, done, Fibonacci
points, each with ≥ 2 Gherkin criteria; BL-06 / BL-07 present (match targets); no backlog item for SSO, Gantt PDF,
Teams, offline mode (they must be new).

Scenario (`test_scenario.py`): referential integrity against the canon (accounts, contacts, team, personas, backlog
items, release 4.12, every fact condition: plans, accounts in the theme, personas, targets, a fact that fits nobody,
a comment target no fact reaches); every fact fits its slot's plan, account and author; billing facts match the plan;
industry facts (hardware, HDS, Enterprise-only) come from the right accounts; security personas ask no end-user
how-to; every comment sits under an item its facts are about (SSO comments on BL-20 carry the 2FA fact); no author
carries the same fact more than twice in a theme; urgency-3 slots carry a stake; every fact of a theme is used;
Slack facts describe the annoyance; urgency 3 without a stake is rejected by the schema; determinism (same seed → identical slots, another seed → different); committed files up to
date; counts per theme × channel equal the spec; volume targets; live-inject theme absent from the data; spike rule
true for `gantt_pdf` and false for every other theme; Gantt mostly SMB and never enterprise; SSO only (and from
every) enterprise account; injection = one flagged e-mail from ACC-23; pressure = one internal e-mail from Julien
Mercier about ACC-01, and "Teams" nowhere else; one churn e-mail from ACC-21; all `days_ago` in 0..56 and Android
items after 4.12; every account writes at least once; labels 1:1 with slots; `assemble()` rejects missing,
duplicate, unknown texts and wrong subjects.

## 10. Who did what (for the démarche)

Canon: drafted by Claude from this design, **reviewed and corrected by the owner**. Scenario, expansion code and
labels: written by Claude, counts and dates decided by code and checked by tests. Texts: written by writer agents from
the slots and `WRITING_GUIDE.md`, **every one read by the owner** (T2.2). Each step gets a journal entry with the
review outcome (texts fixed, rejected, why).
