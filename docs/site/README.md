# René docs site (`docs/site`)

The public documentation site, bilingual (English the reference at the root, French translation under `src/content/docs/fr/`, same paths; ADR-036): Astro Starlight, built to static files in `dist/` and served by a
**Cloudflare Worker with static assets** (`thiga-po-copilot`), deployed by **Workers Builds** on every push.
This README is not published (only `src/` and `public/` end up in `dist/`).

## Local commands (from the repo root)

```bash
make docs        # dev server, http://localhost:4321
make docs-build  # pnpm install --frozen-lockfile && pnpm run build  (astro build, then the docs lint)
make docs-lint   # fresh build, then scripts/docs_lint.py on src/, public/ and dist/  (part of `make lint`)
```

From this folder: `pnpm run build` (fails closed: `astro build && python3 ../../scripts/docs_lint.py src public dist`),
`pnpm run deploy:dry-run` (`wrangler deploy --dry-run`: reads `dist/`, uploads nothing).

Content lives in `src/content/docs/` (one Markdown page per block, sidebar in `astro.config.mjs`); diagrams are
Mermaid blocks in the pages, in one shared style (next section).

## Diagrams

Every diagram on the site is a Mermaid block, drawn in the browser by `astro-mermaid` (the library loads only on pages
that have one; the build needs no headless browser). The style is defined **once**: `astro.config.mjs`
(`mermaidConfig`: `base` theme, site font, spacing, and `themeCSS` mapping the four classes below) and
`src/styles/custom.css` (the `--dg-*` colours, light and dark, and the frame). A diagram never styles itself.

Rules (the docs lint, `scripts/docs_lint.py`, enforces the mechanical ones on `src/content/**/*.md[x]`):

- **Mermaid only.** No text-art diagram in a code block (box-drawing characters, ▶ ▼ ⇄…), no image diagram (nothing
  under `public/diagrams/`, no `<img>` or `![]()` pointing at one). *Linted.*
- **No restyling.** No `%%{init}%%`, `classDef`, `style` or `linkStyle`: colours come from the config. *Linted.*
- **Accessible.** `accTitle:` and `accDescr:` on every diagram; the description says in a sentence or two what the
  diagram shows, facts included. *Linted.*
- **Four classes, one meaning each**, assigned with `class a,b step` (any other class name is refused, *linted*):

  | Class | Means | Colour |
  |---|---|---|
  | `src` | an input, a source of data, a result, or plain infrastructure | neutral grey |
  | `step` | a step run by our code or the agent | indigo (the site accent) |
  | `po` | a decision or pause that belongs to the PO (or a human) | amber |
  | `ext` | a system outside PO Copilot: Plane, the models, Mistral, Mailpit… | green |

- **Layout.** `flowchart LR` by default, `flowchart TD` when it reads better (branches, loops, or an LR diagram
  wider than the column). About 10 nodes at most: split a bigger one into two diagrams.
- **Labels.** Short, sentence case, no emojis, no trailing punctuation. A node may carry a second line of detail
  after `<br/>`; break long labels by hand with `<br/>` (Mermaid wraps at 200 px otherwise). English labels on
  English pages, French labels on the French twin (product UI names in French « » on English pages are fine).
  Keep every fact of the prose (numbers, bounds such as « 2 at most »).
- **Node ids** are plain words; avoid Mermaid keywords (`end`, `call`, `class`, `click`, `style`, `default`,
  `graph`, `subgraph`): `call` or `end` as an id breaks the parse.
- **Frame and caption.** Wrap the block in `<figure class="diagram">` with a one-line `<figcaption>` (blank lines
  around the fence, as below). The frame centres the diagram, scales it down to the content column on a wide
  screen and scrolls it sideways on a phone.
- **Check it with your eyes**, light and dark, before calling it done: `pnpm run build && pnpm run preview`.

Copy-ready:

````md
<figure class="diagram">

```mermaid
flowchart LR
  accTitle: From a request to Plane
  accDescr: A request becomes a draft; the PO approves it, then it is written to Plane.
  request[Request]
  draft[Draft<br/>written by the agent]
  review[The PO reviews]
  plane[Work item in Plane]
  request --> draft --> review -- approves --> plane
  class request src
  class draft step
  class review po
  class plane ext
```

<figcaption>One line that says what to take away from the diagram.</figcaption>
</figure>
````

## Rules for content (AGENTS.md rule 14)

English first, then its French twin, written for an outside reader. Never: the brief, agent-internal docs or the raw journal, secrets, private
IPs or hostnames, real e-mail addresses (use `*.test` or `example.com`), the owner's personal details. The internal
developer console gets at most one sentence. The docs lint enforces the mechanical part; the rest is review.

## Deployment: Cloudflare Workers (static assets) + Workers Builds

The Worker `thiga-po-copilot` already exists and is connected to the GitHub repo. `wrangler.jsonc` here holds its
config: same `name`, `assets.directory = ./dist`, `not_found_handling = "404-page"` (Starlight builds `dist/404.html`),
`html_handling = "auto-trailing-slash"`, `workers_dev = true`, no Worker script.

### Settings to set: Worker → Settings → Build

| Setting | Value |
|---|---|
| Git repository | the project repo, `thiga-po-copilot` (it is **private**: the Cloudflare GitHub app must be granted access to it, under GitHub → Settings → Applications → Cloudflare Workers and Pages → Repository access) |
| Root directory (path) | `docs/site` |
| Build command | `pnpm install --frozen-lockfile && pnpm run build` |
| Deploy command | `npx wrangler deploy` (the default; runs the `wrangler` pinned in this `package.json`) |
| Branch control → production branch | `main` |
| Branch control → Enable Preview Builds | **off** (recommended: only `main` is published; branch previews would put unreviewed pages on preview URLs) |
| Build variables | none required. Optional: `NODE_VERSION=24`. Do **not** set `PNPM_VERSION` (the `packageManager` field wins anyway) |

How the build image picks the tools (Workers Builds build image docs):

- **Node.js**: `.node-version` in the root directory (`24`) is honoured; the image's default is Node 24 anyway
  (22 also preinstalled). `NODE_VERSION` as a build variable overrides it.
- **pnpm**: the lockfile (`pnpm-lock.yaml` in the root directory) makes Workers Builds install with pnpm; Corepack
  runs the version from `package.json` → `"packageManager": "pnpm@12.25.1"`, which takes precedence over
  `PNPM_VERSION` and over the image default (pnpm 9). The lockfile is format 9.0.
- **Build scripts**: pnpm 12 fails an install on unreviewed dependency build scripts; `pnpm-workspace.yaml` here
  approves the two that come with wrangler (`esbuild`, `workerd`).
- **python3** (for the docs lint): the image ships Python 3.14 (listed with pip and uv), but the docs do not name the
  `python3` command explicitly. If it were missing, the build would fail and nothing would deploy: the safe direction.
  The lint is standard-library only.

### After the first green build

- The site is at `https://thiga-po-copilot.<account-subdomain>.workers.dev`. The **workers.dev route must be
  enabled** (Worker → Settings → Domains & Routes) for it to be reachable; `workers_dev = true` in `wrangler.jsonc`
  keeps it on, since a `wrangler deploy` re-applies that value over the dashboard.
- **Cloudflare Access** protects it (the owner's e-mail policy). Access can cover the production `workers.dev` URL,
  preview URLs, or both; if preview builds are ever turned on, protect the previews too.
- Then set `site` in `astro.config.mjs` to that URL (sitemap and canonical links; TODO left there).

### Cloudflare docs relied on (read 2026-12-03)

- Workers Builds build image (tool versions, `.node-version`, `packageManager` + Corepack precedence, Python 3.14):
  https://developers.cloudflare.com/workers/ci-cd/builds/build-image/
- Workers Builds configuration (root directory, build and deploy commands, default deploy `npx wrangler deploy`):
  https://developers.cloudflare.com/workers/ci-cd/builds/configuration/
- Branch control and preview builds: https://developers.cloudflare.com/workers/ci-cd/builds/build-branches/
- Static sites on Workers (`not_found_handling = "404-page"`, `html_handling`):
  https://developers.cloudflare.com/workers/static-assets/routing/static-site-generation/
- Astro on Workers (static: no `main`, `assets.directory = ./dist`):
  https://developers.cloudflare.com/workers/framework-guides/web-apps/astro/
- `workers.dev` route, `workers_dev`, Access on workers.dev and preview URLs:
  https://developers.cloudflare.com/workers/configuration/routing/workers-dev/
- Wrangler installed locally as a dev dependency: https://developers.cloudflare.com/workers/wrangler/install-and-update/
