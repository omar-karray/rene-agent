# Cadenza wiki (`seed/site`)

The internal wiki of **Cadenza, the fictional company** René (the PO copilot) works for: vision, OKRs, product pages, PRDs,
release notes and support, so the jury and the owner can browse the world the copilot reads. French, Astro Starlight
(same versions as `docs/site`), built to static files in `dist/` and published to the **Cloudflare Worker `cadenza-wiki`**
(static assets, like `docs/site`) by **Workers Builds** on every merge into `main` (path `seed/site`, build
`pnpm install --frozen-lockfile && pnpm run build`, deploy `npx wrangler deploy`, `NODE_VERSION=24`), or by hand
with `make cadenza-deploy`. Every page carries the notice
"Entreprise fictive : contenu de démonstration du projet René", and the site asks not to be indexed
(`robots.txt`, `noindex`). This README is not published.

It is not René's documentation: that is `docs/site` (the Thiga deliverable, a Cloudflare Worker).

## Where the content comes from

`seed/docs/` is the single source of truth (it also feeds the copilot's strategy context and the future BookStack
seed). Nothing is copied here: `src/content.config.ts` points Starlight's collection at `../docs` with Astro's glob
loader, and `src/wiki-source.mjs` holds the mapping:

- URL = folder without its number + the page's front matter `slug`: `02-produit/03-vue-gantt.md` → `/produit/module-vue-gantt/`
  (the same slug the copilot cites);
- sidebar group = front matter `book`, item = front matter `title`, both in file-name order (`01-`, `02-` prefixes);
- the seed's leading `# Title` line is dropped from the rendered page (Starlight prints the `title` as the `<h1>`);
- a page without `title`, `book` or `slug` stops the build. `seed/docs/README.md` (an index, no front matter) is skipped.

Two pages are written for the site itself:

- `/`, **Cadenza's product page** (`src/pages/index.astro`), a standalone page outside Starlight: all its copy is in
  `src/data/landing.ts` (the Spart AI section, features, plans, the « Nouveautés » list, which renders only when not empty), its styles and
  motion in `src/styles/landing.css`, its screenshots are inline SVG components in `src/components/shots/`. Every
  claim must match the canon (`seed/world/*.yaml`) and the wiki page it links to. The footer carries the fiction notice.
- `/wiki/`, the **wiki home** (`src/pages/wiki/index.astro`), with one block per book (`src/components/BookCards.astro`).
  The header's site title leads there (`src/route-data.ts`).

The wiki's look (IBM Plex, cyan accent, dark by default with the light theme still offered) is `src/styles/theme.css`
and `src/components/ThemeProvider.astro`; fonts are self-hosted with `@fontsource` (no font CDN).

Motion on the product page: screenshots pop in and their layers drift with the scroll through CSS scroll-driven
animations (`animation-timeline: view()`); browsers without them get the same effect from a small inline script
(IntersectionObserver + one rAF-throttled scroll handler); `prefers-reduced-motion` turns all of it off.

## Commands (from the repo root)

```bash
make cadenza         # dev server, http://localhost:4322
make cadenza-build   # pnpm install --frozen-lockfile && pnpm run build  (astro build, then the docs lint)
make cadenza-deploy  # cadenza-build, then: pnpm exec wrangler deploy  (Worker cadenza-wiki)
```

`pnpm run build` fails closed: `astro build && python3 ../../scripts/docs_lint.py ../docs src public dist` (secrets,
private IPs and hostnames, e-mails outside `*.test` / `example.com`, the brief). `make lint` runs `cadenza-build`.
`make cadenza-deploy` reads `CLOUDFLARE_ACCOUNT_ID` from `.env` and uses your `wrangler login` session.
Dry run: `cd seed/site && pnpm exec wrangler deploy --dry-run`; local check: `pnpm preview` (http://localhost:4322).

## First time (once): placeholder, then Access, then the real site

Since wrangler 4.170 (2026-12-03), creating a Pages project is delegated to Workers, so the wiki is a Worker with static
assets, exactly like `docs/site`. A Worker exists only once something is deployed, so the content is never public:

1. Deploy a one-line placeholder page (no wiki content) to create the Worker and its
   `cadenza-wiki.<subdomain>.workers.dev` address:
   `pnpm exec wrangler deploy --assets <dir with a placeholder index.html>`.
2. Dashboard → Workers & Pages → `cadenza-wiki` → Settings → Domains & Routes → `workers.dev` → enable
   **Cloudflare Access**. It creates the Access application "cadenza-wiki - Cloudflare Workers". In Zero Trust →
   Access → Applications, attach an **Allow** policy whose **Include** rule is **Emails** = the people who may read
   (owner, jury); login methods: One-time PIN (and the Cloudflare account login).
3. Check it is closed: `curl -sI https://cadenza-wiki.<subdomain>.workers.dev/` answers a redirect to
   `<team>.cloudflareaccess.com`, not a page.
4. `make cadenza-deploy`, then open the site in a browser and log in through Access.

## Sources (Cloudflare docs, read 2026-12-03)

- Static assets on Workers: https://developers.cloudflare.com/workers/static-assets/
- `workers.dev` routes and Access on them: https://developers.cloudflare.com/workers/configuration/routing/workers-dev/
- Wrangler `deploy` (`--assets`, `--dry-run`): https://developers.cloudflare.com/workers/wrangler/commands/
