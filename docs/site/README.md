# René docs site (`docs/site`)

The public documentation site, bilingual (English the reference at the root, French translation under `src/content/docs/fr/`, same paths; ADR-036): Astro Starlight, built to static files in `dist/` and served by a
**Cloudflare Worker with static assets** (`rene-docs`, https://rene-docs.ok-demo.workers.dev), deployed from `main` by **Workers Builds**: path `docs/site`, build `pnpm install --frozen-lockfile && pnpm run build` (the lint included), deploy `npx wrangler deploy`, `NODE_VERSION=24`. The Worker's name must equal `name` in `wrangler.jsonc`. `make docs-deploy` publishes the same build from a machine.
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
Mermaid blocks in the pages, in one shared style (next section). The docs start at `/start/` (« Start here »,
`start.mdx`); the root is the landing.

## The landing (`/` and `/fr/`)

René's front door, not a docs page: `src/pages/index.astro` and `src/pages/fr/index.astro`, both thin wrappers
around `src/components/Landing.astro`. It is a standalone Astro page rather than Starlight's splash template,
because the splash keeps Starlight's header (search, theme switch) and follows the light/dark switch, while the
landing must stay black and carry nothing but the essentials. It is always black, with René's violet as its one
accent: the product's AI colour in its dark variant (`--ai` #a898f5, tint #1e1a30, text on violet #15112b, from
`web/app/globals.css`), so the page reads as the product, not as the documentation; IBM Plex Sans and Mono,
vendored in `src/fonts/` (the same latin files as the app, OFL). **The first screen** (owner, round 2: the film
visible without scrolling on a laptop) holds a compact hero and the whole film: one row with « René » (the page's
`h1`) with its « copilote des Product Owners de Cadenza » line under it on the left and, on the same row, the ways in on the
right: « Read the documentation → » (`/start/`), GitHub and the EN/FR link; the sentence on what René does under
it; then René's product film (next paragraph), wider than the text column (up to 86rem), set directly on the black,
with no card or border around it (its inner frames keep their thin outlines). On a laptop (at least 1024 × 560) the
film's width is also capped by the height left under the hero (`(100svh − 14rem) × 2`, its frame being 2:1), so
title, sentence and film fit the first screen with the browser's own bars too: checked at 1440 × 900, 1280 × 800 and
1440 × 780. On a phone the hero wraps (the three links stay on one line). Below the film: Cadenza and the author
line. The landing has no light/dark switch: it is always black. It sets the few Starlight variables the film reads,
with René's neutrals.

**The product film** (`<SystemFilm film="product" />`). Owner's requests of 2026-12-05, kept: « the main animation
in the centre, well worked; use the left and the right; show the console, the web app and Plane; no steps at the
bottom; the system as a whole, how René is built, then all the interactions, following the scenario », and no orbit or
halo around René's chip. The v2 pass of 2026-12-09: « the two-cubes chip at the top; the stack with the LLM server at
the top, LangGraph below, Postgres and silo on the other side; Mailpit and Plane, cute like them, each one; the signals
come from those bricks; the right part complies with v2, its graphs; more minimal and good-looking ».
One continuous scene of 36 s that loops seamlessly (below), on a stage wider than the docs film's (960 × 480) and
wider than the text column (up to 86rem). **Centre: the stack as bricks**, all in the chip's isometric style, each
with one detail of its own and a name and short sub-lines beside it: **René's chip** (the `model()` chip, a slab and
its die: the « two cubes »), in René's violet, sitting on the **LLM server** (« self-hosted · Gemma 4,
or the Mistral API »: its slots and lights), which stands above **LangGraph** (« René's graphs »: a tiny graph on
its top); **Postgres** (+ pgvector: its disks) and **silo** (S3 storage: its objects) on the right; **Mailpit** (« or
any SMTP / e-mail provider »: an envelope) and **Plane** (« or Jira, Asana…: any backlog tool with an intake »: its
backlog rows) on the left. Quiet wires join every brick to LangGraph. **Every signal leaves a brick**: an e-mail
leaves Mailpit, an Intake ticket and a comment leave Plane, an in-app message leaves silo (the in-app widget drops
it there: `fetch_storage_drops`), each carrying its key (`FB-128`…); the model's work lights the chip and the server
(the call goes up from LangGraph in grey, the answer comes down in violet); saves light Postgres, the archive and the
export light silo, the backlog match lights Plane; the approved story goes into the Plane brick, and from it into
Plane's backlog. **Right: three minimal product frames**: the **developer console** (one run a row, `ingest`,
`analyze`, `prioritize`, `stories`, `assistant`, a pip per node of the v2 graph lighting in turn with its real
`add_node` name beside it, `analyze` as its four stages, `interrupt()` while the story waits, a tick when done;
English, as the console is) and the **PO's web app** (its real menu, Dashboard to Stories, and words from
`web/lib/i18n/`: « En hausse », « Impact Fort · taille M », « À valider », « Valider et envoyer dans Plane »,
« Envoyée dans Plane : CAD-58 », the « Demander à René » chat), both on one bus from LangGraph, and **Plane's backlog**,
wired from the Plane brick, with no name over its frame (its title bar says « Plane · Backlog »). The Priorisation screen's RICE values are computed in `product-scenes.ts` with the
formula of `rules/scoring.py` and the demo strategy's values (`seed/world/strategy.yaml`), its MoSCoW categories as
the capacity rule would place them. The frames' smallest text is 10 units: at 1440 px the film is 1344 px wide, a
unit is 1.4 px, so that text is 14 px. The web app's menu is one `<text>` the browser lays out, its current screen an
overlay of the same line with only that screen shown. The scenario: the stack builds up (0–2.4 s); collect (2.5:
four messages leave their bricks, are saved in Postgres, archived in silo; Flux lists them); understand (7.1: the
four stages, Analyse shows the rising theme with its ids); prioritize (13.2: René judges, code computes RICE and the
plan); write (18.0: René drafts, critiques, estimates; the graph stops at `review`; the PO clicks approve, the click
goes back to LangGraph and only then does the story travel into Plane, with its ids, and its copy to silo); ask René
(26.1: a tool reads Postgres, René answers citing ids that code checks); the whole system held (31.6–33.6). A caption
of a few words at the top, over René's chip, where a « René » heading used to be (round 2: the page's title says it;
8 words at most, or the build fails) and a quiet legend of the colours, top left: violet
René and what it writes, grey code, its numbers and the outside systems, white the PO. The four feedback keys travel
with the work, from their bricks to the chat's answer. No subtitle band, no chapter bar, no visible caption under the
film: a discreet play/pause only (the figure keeps its accessible name, description and a caption for assistive
tech). Reduced motion: the final frame, which shows the whole system (the stack, every run done, the story in Plane,
the chat's answer). The landing is always black, so the film has no light variant.
**Phones**: under 720 px wide (the player's `COMPACT`) the film would be under about 660 px, its frames' text under
7 px, unreadable while it moves; 720 sits under the narrowest tablet in portrait (744 px) and above every phone held
upright (≤ 430 px). There the page shows the same still, the whole system, and a « Watch the animation » / « Voir
l’animation » button (« View full screen » under reduced motion) opens the film in a native modal `<dialog>` over the
whole viewport: the stage and the play button move into it and the film plays from its start; Escape or the close
button shut it, focus goes to the close button and comes back to the button, the page does not scroll behind it
(`html.sf-locked`), reduced motion still shows the still. Held upright, it says to turn the phone; on its side the
film takes the whole height and, being 2:1, nearly the whole width, the close and play buttons in a slim rail on the
right. Its words are in `product-text.ts`.
**The loop, seamless**: the scene is drawn in three layers. The build-up (bricks, labels, wires, empty frames) is
settled by the loop point, 2.4 s, and never changes after; Plane's two backlog rows slide down when the story lands
and back up at the end; everything else sits in one group (`sf-held`) that fades out from 33.6 s. So the last frame
is exactly the frame at 2.4 s, and when the scene ends the player (`data-loop`, `loop()` in `player.ts`) sets every
animation back to that point together and plays on: no fade to black, no rebuild, nothing to see. The build fails if
the build-up runs past the loop point or the story past its clearing. (The earlier restart faded the whole film out
and rebuilt it from its empty first frame, the stack dropping in again each time: read as a glitch.) Without motion
`sf-held` stays shown (`SystemFilm.astro`), since its markup is the still. It shares
the system film's engine: the primitives (`scenes.ts` exports them, and `drawScene()` around one scene; `model()`
takes an optional name, width, cue and `bare`), the cues and the player (a `drop` effect for the stack; `outDur`, a slower leave; a film
without a progress bar keeps time with an empty animation), but it is authored directly on the real clock (no
subtitles to hold, so no `timing.ts` pace); its scene is `src/components/system-film/product-scenes.ts`, its words
`product-text.ts` (English and French, reusing the system film's shared words). Its palette is set on
`.sf-product` (René's violet from the landing's `--ai`, neutrals, white for the PO), since it only ever plays on the
black. Its anchor is `#rene-film`; the whole system film lives on « Start here » (`/start/#system-film`), where every
single chapter's « See the whole system → » leads.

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
stack, Analyze, Prioritize, a story, René the assistant, changes and undo), each with a play/pause button, a subtitle
that explains each step as it fires, a caption that sums the chapter up, and a transcript. It is the only diagram on the site that is not Mermaid, by the owner's decision, and it stays the only
one (the landing's product film is the same component, `film="product"`): every other diagram is a Mermaid block.

- **Where it is.** The whole film, with clickable chapters, opens the solution section of « Start here » (English
  and French); the landing plays René's shorter product film instead (« The landing », above).
  Each chapter also stands alone on its own page, after the page's opening paragraph or note and before the
  detail, in both languages: `<SystemFilm chapter="stack" />` on `core/stack`, `analyze` on
  `core/analysis`, `prioritize` on `core/prioritization`, `story` on `core/stories`, `assistant` on
  `core/assistant`, `changes` on `core/changes`. A single chapter puts only its own drawing in the page, loops (it plays, holds its last
  frame for a moment, fades out, plays again), and its caption links back to the whole film on « Start here »
  instead of to the page it is on.
  These pages are `.mdx` so they can hold the component; their Mermaid diagrams stay and carry the detail.
- **One step at a time, explained.** A chapter is a sequence of steps (a node is reached, a brick rises, a call
  goes to the model). At each, its node lights (only the current node is lit) and a subtitle under the drawing
  names it in mono, coloured by what fires (indigo our code, green the model, amber the PO, grey infrastructure),
  with one short sentence true to the code. Under the subtitle, the step marker: one dot per step, past dots
  full grey, the current one filling in its colour during the dwell, the next ones empty. The band is hidden from
  screen readers and never `aria-live`: the transcript lists every step, « Step k of n », in both languages.
- **An eased rhythm: travel, then dwell** (`src/components/system-film/timing.ts`, computed, never hand-tuned).
  The run travels to the next node in `MOVE` (0.5 s at the reading pace), easing out into it; then the step
  dwells for `DWELL` (2.8 s, the same for every step) while its subtitle is read. The motion never freezes: during a dwell the
  step's own effects unfold gently (a beam to the model, a chip, a label, never longer than `DUR_CAP` × their
  authored length) and the lit node breathes (`BREATH`, 1.75 s); nothing reaches the next node before the dwell
  is over, and only the current node or brick is lit. Whatever leaves during a step (`out`: a beam, a
  highlight) leaves when the run moves on, so it stays for the whole dwell. A subtitle is at most `MAX_WORDS`
  words (10, the name excluded: shown from its node's arrival until the next one's, about 3.3 s at a brisk
  3 words a second): a longer one fails the build.
  The scenes are drawn on a quick authored clock; `STEPS` in `scenes.ts` gives the authored moment each step
  fires, and every cue is mapped piecewise onto the real clock after drawing (the build-up before the first step
  is stretched by `INTRO`). After the last dwell, `END` (1 s), and the chapter ends exactly when its progress
  bar is full. Every chapter lasts the same in English and French. These are the reading pace (`PACES.read`:
  0.5 s travel, 2.8 s dwell, the six chapters in about 3 min), used on the docs pages. An overview pace remains available (`<SystemFilm pace="overview" />`,
  `PACES.overview`: an eased 0.3 s travel, 1 s per step, effects capped at 1.2 × their length, 0.5 s at the end;
  the six chapters in about 74 s), where the subtitles act as labels; the landing used it until it got its own
  product film.
  In the Stack chapter every brick stands before the first step; a request then travels in through Traefik,
  Authelia and copilot-web to copilot-api, which reaches each service in turn, then the models. A token's
  path through several nodes is built by `tour()` (in the helpers block at the end of `scenes.ts`): it stops at
  the timed points and passes the others during the move, timed by distance.
- **Code, not an image.** Inline SVG drawn at build time, plus a small player on the Web Animations API: no video,
  GIF or image file, nothing in `public/`, no animation or 3D library. So it is text a reviewer can diff, it
  follows the light/dark switch live (the same `--dg-*` colours and `src`/`step`/`po`/`ext` meanings as the
  Mermaid diagrams), it is translated like a page, and it can be checked against the code. Each instance gets its
  own ids, so two films on a page never collide.
- **Two zones in the Stack chapter.** The Docker stack (the compose services, and Authelia, which the production
  overlay adds in front of every public route) and the AI stack: the self-hosted, OpenAI-compatible model server
  (LM Studio on the Mac mini today, Gemma by default) for chat and, by default, embeddings (EmbeddingGemma, 768
  numbers; in-process fastembed is the fallback, never a cloud API); apart, the Mistral cloud API, which only ever
  reads text pseudonymised by copilot-api (`[PERSONNE_1]`). The graph chapters label the model brick « LLM ·
  active model »: the provider is a setting, not part of the drawing. The Docker logo on the Docker zone comes
  from Simple Icons (CC0); the trademark belongs to its owner and is used only to identify the product. The AI
  zone carries a neutral chip glyph drawn in the film's style; products and models are named in text, never by
  a logo.
- **Accessible.** It plays only when on screen and in a visible tab, the Pause button stops it (WCAG 2.2.2),
  `prefers-reduced-motion: reduce` shows each chapter as a still frame, and the transcript says everything the
  drawing shows.
- **Keep it true.** The bricks and nodes are the real names. When the stack or a graph changes, edit
  `src/components/system-film/scenes.ts` (what is drawn and when: services from `docker-compose.yml`, nodes from
  the `add_node` calls of the graph modules in `api/app/`, the assistant's tools from
`api/app/assistant/tools/sets/v2.py`, numbers from `api/app/domain/method.py` and `api/app/prioritization/rules/`,
feedback ids as FB-xxx and Plane items as CAD-xx as `web/lib/keys.ts` shows them) and
  `src/components/system-film/text.ts` (labels, step subtitles of about ten words, captions and transcript,
  English and French; labels three words at most). A new step needs its anchor and kind in `STEPS` (`scenes.ts`) and its words in
  `text.ts`, in the same order; the build fails if the counts differ. The player, `src/components/system-film/player.ts`, rarely needs a change. Then build and look at
  every chapter, light and dark, on « Start here » and on its page, as for a Mermaid diagram (and the landing's
  product film, if the change touches a graph it draws under the hood).

## Rules for content (AGENTS.md rule 14)

English first, then its French twin, written for an outside reader. Never: the brief, agent-internal docs or the raw journal, secrets, private
IPs or hostnames, real e-mail addresses (use `*.test` or `example.com`), the owner's personal details. The docs lint enforces the mechanical part; the rest is review.

### The six groups

The sidebar has six groups, each with its own audience and voice:

| Group | Folder | For | Voice |
|---|---|---|---|
| Start here | `start.mdx` | everyone | A short tour, the system film, where to go next |
| René App | `app/` | the PO | How to use each screen, second person |
| René, the assistant | `assistant/` | the PO | How to ask, the skills, the proposals |
| Method | `method/` | the PO and reviewers | How a score, a plan or a story is built |
| Console | `console/` | operators and developers | How to run and tune the pipeline |
| Core | `core/` | developers and reviewers | The technical reference, third person, present tense |

Every English page has a full French twin under `fr/` at the same path. Pages say what the product does now: no history, no task or decision numbers, no plans.

### Screenshots

Screenshots of the product live in `src/assets/screens/`, one file per screen, named after the page that uses them. They show the demo data only.

### Anchor contract

Some headings are anchors that other pages and the application link to. Their text is frozen in both languages (for example Core's « Customer text is data, never instructions »). Change such a heading only together with every link to it, and keep a redirect in `redirects.json` for a page that moves.

## Deployment: Cloudflare Workers (static assets) + Workers Builds

The Worker `rene-docs` exists and is connected to the GitHub repo `omar-karray/rene-agent` (public). `wrangler.jsonc` here holds its
config: same `name`, `assets.directory = ./dist`, `not_found_handling = "404-page"` (Starlight builds `dist/404.html`),
`html_handling = "auto-trailing-slash"`, `workers_dev = true`, no Worker script.

### Settings to set: Worker → Settings → Build

| Setting | Value |
|---|---|
| Git repository | the project repo, `omar-karray/rene-agent` (the Cloudflare GitHub app must have access to it: GitHub → Settings → Applications → Cloudflare Workers and Pages → Repository access) |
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
