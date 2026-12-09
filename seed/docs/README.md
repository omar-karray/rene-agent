# seed/docs: the Cadenza product wiki

> Cadenza est une entreprise fictive. Toute personne, entreprise et adresse citée dans ces pages est inventée.

French Markdown pages that play the internal product wiki of Cadenza, the simulated company around René (the PO copilot).
They are written **from the canon** (`seed/world/*.yaml`, single source of truth) and serve three purposes:

1. **BookStack seed** (`make seed-docs`, TS.2): shelf "Cadenza Produit" → one book per folder → one page per file.
2. **Strategy context for Impact scoring** (ARCHITECTURE §10): pages are chunked by `##` heading and cited. Every
   `##` section is self-contained: module pages prefix their headings with the module name
   (`## Vue Gantt : limites connues`), so a chunk still makes sense out of its page.
3. **Public docs page** "Le monde Cadenza" on the project's docs site.

## Page format

Each page starts with YAML front matter:

| Key | Meaning |
|---|---|
| `title` | Page title in BookStack |
| `book` | Book the page belongs to |
| `slug` | Stable page id (used for citations) |
| `tags` | BookStack tags |
| `sources` | Canon ids the page relies on (see mapping below) |
| `days_ago` | Release notes only: offset from `DEMO_NOW`, copied from `company.yaml`. Bodies never contain absolute dates. |

File name prefixes (`01-`, `02-`…) give the page order inside a book; they are not part of the slug.

## Shelf map: "Cadenza Produit"

| Book (folder) | Page (file) | Slug |
|---|---|---|
| **Vision et stratégie** (`01-vision-et-strategie/`) | `01-vision.md` | `vision-produit` |
| | `02-okr-s1-2027.md` | `okr-s1-2027` |
| | `03-lentilles-strategiques.md` | `lentilles-strategiques` |
| | `04-principes-de-priorisation.md` | `principes-de-priorisation` |
| | `05-rituels-produit.md` | `rituels-produit` |
| **Produit** (`02-produit/`) | `00-vue-d-ensemble.md` | `vue-d-ensemble-du-produit` |
| | `01-tableaux-kanban.md` … `17-portail-client.md` (17 module pages) | `module-<name>` |
| | `20-offres-et-tarifs.md` | `offres-et-tarifs` |
| **PRD** (`03-prd/`) | `00-modele-de-prd.md` | `modele-de-prd` |
| | `01-prd-vue-calendrier.md` | `prd-vue-calendrier-des-echeances` |
| | `02-prd-import-trello.md` | `prd-import-de-tableaux-depuis-trello` |
| | `03-prd-portail-client.md` | `prd-portail-client` |
| **Notes de version** (`04-notes-de-version/`) | `01-version-4-10.md` (`days_ago: 70`) | `notes-de-version-4-10` |
| | `02-version-4-11.md` (`days_ago: 42`) | `notes-de-version-4-11` |
| | `03-version-4-12.md` (`days_ago: 21`) | `notes-de-version-4-12` |
| | `04-version-4-13.md` (`days_ago: 14`) | `notes-de-version-4-13` |
| **Support** (`05-support/`) | `01-faq.md` | `faq` |
| | `02-limites-connues-et-contournements.md` | `limites-connues-et-contournements` |
| | `03-securite-et-conformite.md` | `securite-et-conformite` |
| | `04-niveaux-de-service.md` | `niveaux-de-service` |

Persona and customer pages are intentionally absent here: they come from `personas.yaml` / `accounts.yaml`.

## How pages map to canon ids

| Canon id form | Source | Used by |
|---|---|---|
| `company.<key>` (`company.plans`, `company.plans.enterprise`, `company.segments`, `company.glossary`, `company.team`) | `seed/world/company.yaml` | Vision, Offres et tarifs, Rituels, Niveaux de service |
| `release <version>` (`release 4.10` …) | `company.yaml › releases` | Notes de version, module pages, PRDs |
| `product.<module id>` (`product.gantt`, `product.auth` …) | `seed/world/product.yaml` | One module page each; status and known limits copied verbatim |
| `strategy.<id>` (`strategy.vision`, `strategy.O1`, `strategy.KR1.2`, `strategy.lenses`, `strategy.principles`, `strategy.delivery`) | `seed/world/strategy.yaml` | Vision et stratégie book |
| `BL-xx` | `seed/world/backlog.yaml` | Module pages (related items), PRDs, Support |

Module page ↔ `product.yaml` id: `01` kanban, `02` tasks, `03` gantt, `04` sprints, `05` reporting, `06` comments,
`07` notifications, `08` mobile, `09` integrations, `10` auth, `11` admin, `12` search, `13` onboarding,
`14` api (added with dataset wave 2), `15` spart_ai, `16` automations, `17` client_portal (added with dataset wave 3).
The pricing page moved from `14-` to `15-` (wave 2), then to `20-` (wave 3) so it stays last; its slug is unchanged,
so its URL and citations do not move.

## Rules for editing these pages

- The canon wins. If a page and `seed/world/*.yaml` disagree, fix the page (or change the canon on purpose, then the
  page). Module statuses (`disponible` / `partiel` / `absent`) and known limits must match `product.yaml` exactly.
- Backlog states shown in module tables are a snapshot; Plane is the live source.
- Never describe as available what the canon marks as missing or promised (SSO SAML, SCIM, audit log, Gantt PDF
  export, Microsoft Teams, offline mobile mode, scoped or expiring API tokens, GitLab / Bitbucket / Azure DevOps
  links, sub-tasks / sprints / attachments / statuses in the Jira and Asana import; since wave 3: API filters, sort
  and field selection, per-token quotas, MCP tools beyond projects and tasks, Spart AI on Team or per project,
  date-based or workspace-wide automations, client comments or validation in the portal, a Gantt in the portal,
  a whole project exported to PDF, comments in the Markdown export, Discord threads or task creation from Discord,
  search filters other than full text, attachment indexing).
- Release notes only describe what shipped; they never pre-announce problems that the agent must discover from
  customer feedback (Android push since 4.12, lost webhooks since 4.11, iPad photo uploads, invitation e-mails,
  MCP server misbehaviour; since wave 3: Spart AI wrong answers, slowness and language, MCP updates that erase
  fields and connections refused under mandatory 2FA, API pagination and API overage billing, search indexing and
  accents, Markdown and task PDF exports, Discord notifications that stop or render badly, automations that run
  twice or in a loop, private tasks or comments shown in the client portal). Pages state the documented behaviour
  (for example « une automatisation s'exécute une seule fois par événement »), so that a customer report contradicting
  it reads as a bug. Feature gaps of a shipped feature are known limits, and may be stated.
- This README is an index, not a wiki page: the seeder skips it (no front matter).
