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

### Animation: the one exception

The site has **one animated synthesis of the whole system**, `src/components/SystemFilm.astro`: six chapters (the
stack, the inputs, Understand, Prioritize, Formalize, the assistant), each with a play/pause button, a subtitle
that explains each step as it fires, a caption that sums the chapter up, and a transcript. It is the only diagram on the site that is not Mermaid, by the owner's decision, and it stays the only
one: every other diagram is a Mermaid block.

- **Where it is.** The whole film, with clickable chapters, opens the Home's solution section (English and French).
  Each chapter also stands alone on its own page, after the page's opening paragraph or note and before the
  detail, in both languages: `<SystemFilm chapter="stack" />` on `foundations/stack`, `inputs` on
  `product/pipeline`, `understand`, `prioritize`, `formalize` on their `product/` pages, `assistant` on
  `product/assistant`. A single chapter puts only its own drawing in the page, loops (it plays, holds its last
  frame for a moment, fades out, plays again), and its caption links back to the Home film instead of to the page
  it is on.
  These pages are `.mdx` so they can hold the component; their Mermaid diagrams stay and carry the detail.
- **One step at a time, explained.** A chapter is a sequence of steps (a node is reached, a brick rises, a call
  goes to the model). As each fires, its node lights and a subtitle under the drawing names it in mono, coloured
  by what fires (indigo our code, green the model, amber the PO, grey infrastructure), with one short sentence
  true to the code (about 14 words at most). The subtitle is hidden from screen readers and never `aria-live`:
  the transcript lists every step, in order, in both languages.
- **Paced by the text, strictly in sequence** (`src/components/system-film/timing.ts`, computed, never
  hand-tuned). Each step stays on screen for its reading time, (words of its name and sentence) ÷ `READING_RATE`
  (3 words a second), at least `MIN_STEP` (2 s); only then does the motion move on to the next node (`MOVE`,
  0.6 s), so nothing reaches a node while the previous text is still being read. The scenes are drawn on a quick
  authored clock; `STEPS` in `scenes.ts` gives the authored moment each step fires, and every cue is mapped
  piecewise onto the real clock built from the reading times (the build-up before the first step is stretched by
  `INTRO`; no effect lasts more than `DUR_CAP` times its authored length). After the last step's reading time the
  chapter holds `HOLD` (1.5 s) and ends, exactly when its progress bar is full. French sentences are longer, so
  French chapters are a little longer.
- **Code, not an image.** Inline SVG drawn at build time, plus a small player on the Web Animations API: no video,
  GIF or image file, nothing in `public/`, no animation or 3D library. So it is text a reviewer can diff, it
  follows the light/dark switch live (the same `--dg-*` colours and `src`/`step`/`po`/`ext` meanings as the
  Mermaid diagrams), it is translated like a page, and it can be checked against the code. Each instance gets its
  own ids, so two films on a page never collide.
- **Two zones in the Stack chapter.** The Docker stack (the compose services) and the AI stack (the self-hosted
  server, LM Studio on the Mac mini today, with its swappable open-weight model, Gemma today or Mistral; apart,
  the Mistral cloud API, padlocked until pseudonymization). The graph chapters label the model brick « LLM ·
  active model »: the provider is a setting, not part of the drawing. The Docker logo on the Docker zone comes
  from Simple Icons (CC0); the trademark belongs to its owner and is used only to identify the product. The AI
  zone carries a neutral chip glyph drawn in the film's style; products and models are named in text, never by
  a logo.
- **Accessible.** It plays only when on screen and in a visible tab, the Pause button stops it (WCAG 2.2.2),
  `prefers-reduced-motion: reduce` shows each chapter as a still frame, and the transcript says everything the
  drawing shows.
- **Keep it true.** The bricks and nodes are the real names. When the stack or a graph changes, edit
  `src/components/system-film/scenes.ts` (what is drawn and when: services from `docker-compose.yml`, nodes from
  the `add_node` calls in `api/app/graphs/`, the assistant's tools from `assistant_tools.py`) and
  `src/components/system-film/text.ts` (labels, step subtitles, captions and transcript, English and French;
  labels three words at most). A new step needs its anchor and kind in `STEPS` (`scenes.ts`) and its words in
  `text.ts`, in the same order; the build fails if the counts differ. The player, `src/components/system-film/player.ts`, rarely needs a change. Then build and look at
  every chapter, light and dark, on the Home and on its page, as for a Mermaid diagram.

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
