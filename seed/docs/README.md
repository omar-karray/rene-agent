# seed/docs: the Cadenza product wiki

> Cadenza est une entreprise fictive. Toute personne, entreprise et adresse citée dans ces pages est inventée.

French Markdown pages that play the internal product wiki of Cadenza, the simulated company around PO Copilot.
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
| | `01-tableaux-kanban.md` … `14-api-webhooks-et-serveur-mcp.md` (14 module pages) | `module-<name>` |
| | `15-offres-et-tarifs.md` | `offres-et-tarifs` |
| **PRD** (`03-prd/`) | `00-modele-de-prd.md` | `modele-de-prd` |
| | `01-prd-vue-calendrier.md` | `prd-vue-calendrier-des-echeances` |
| | `02-prd-import-trello.md` | `prd-import-de-tableaux-depuis-trello` |
| **Notes de version** (`04-notes-de-version/`) | `01-version-4-10.md` (`days_ago: 70`) | `notes-de-version-4-10` |
| | `02-version-4-11.md` (`days_ago: 42`) | `notes-de-version-4-11` |
| | `03-version-4-12.md` (`days_ago: 21`) | `notes-de-version-4-12` |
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
`14` api (added with dataset wave 2; the pricing page moved from `14-` to `15-`, its slug is unchanged).

## Rules for editing these pages

- The canon wins. If a page and `seed/world/*.yaml` disagree, fix the page (or change the canon on purpose, then the
  page). Module statuses (`disponible` / `partiel` / `absent`) and known limits must match `product.yaml` exactly.
- Backlog states shown in module tables are a snapshot; Plane is the live source.
- Never describe as available what the canon marks as missing or promised (SSO SAML, SCIM, audit log, Gantt PDF
  export, Microsoft Teams, offline mobile mode, scoped or expiring API tokens, GitLab / Bitbucket / Azure DevOps
  links, sub-tasks / sprints / attachments / statuses in the Jira and Asana import).
- Release notes only describe what shipped; they never pre-announce problems that the agent must discover from
  customer feedback (Android push since 4.12, lost webhooks since 4.11, iPad photo uploads, invitation e-mails,
  MCP server misbehaviour). Feature gaps of a shipped feature are known limits, and may be stated.
- This README is an index, not a wiki page: the seeder skips it (no front matter).
