# Cadenza wiki (`seed/site`)

The internal wiki of **Cadenza, the fictional company** PO Copilot works for: vision, OKRs, product pages, PRDs,
release notes and support, so the jury and the owner can browse the world the copilot reads. French, Astro Starlight
(same versions as `docs/site`), built to static files in `dist/` and published to the **Cloudflare Pages project
`cadenza-wiki` by direct upload** from the owner's Mac. No Git integration. Every page carries the notice
"Entreprise fictive : contenu de démonstration du projet PO Copilot", and the site asks not to be indexed
(`robots.txt`, `noindex`). This README is not published.

It is not the PO Copilot documentation: that is `docs/site` (the Thiga deliverable, a Cloudflare Worker).

## Where the content comes from

`seed/docs/` is the single source of truth (it also feeds the copilot's strategy context and the future BookStack
seed). Nothing is copied here: `src/content.config.ts` points Starlight's collection at `../docs` with Astro's glob
loader, and `src/wiki-source.mjs` holds the mapping:

- URL = folder without its number + the page's front matter `slug`: `02-produit/03-vue-gantt.md` → `/produit/module-vue-gantt/`
  (the same slug the copilot cites);
- sidebar group = front matter `book`, item = front matter `title`, both in file-name order (`01-`, `02-` prefixes);
- the seed's leading `# Title` line is dropped from the rendered page (Starlight prints the `title` as the `<h1>`);
- a page without `title`, `book` or `slug` stops the build. `seed/docs/README.md` (an index, no front matter) is skipped.

The only page written for the site is the home page, `src/pages/index.astro`.

## Commands (from the repo root)

```bash
make cadenza         # dev server, http://localhost:4322
make cadenza-build   # pnpm install --frozen-lockfile && pnpm run build  (astro build, then the docs lint)
make cadenza-deploy  # cadenza-build, then: pnpm exec wrangler pages deploy dist --project-name cadenza-wiki --branch main
```

`pnpm run build` fails closed: `astro build && python3 ../../scripts/docs_lint.py ../docs src public dist` (secrets,
private IPs and hostnames, e-mails outside `*.test` / `example.com`, the brief). `make lint` runs `cadenza-build`.
`make cadenza-deploy` reads `CLOUDFLARE_ACCOUNT_ID` from `.env` and uses your `wrangler login` session.
`wrangler pages deploy` has no dry run: check with `make cadenza-build` and `pnpm preview` (http://localhost:4322).

## First time (owner, once): project, then Access, then deploy

Put Access on the project **before** the first upload, so the content is never public.

1. `cd seed/site && pnpm exec wrangler login` (if not logged in), then
   `pnpm exec wrangler pages project create cadenza-wiki --production-branch main`.
   Note the `*.pages.dev` hostname it prints: if `cadenza-wiki` is taken, Pages adds a suffix; use that hostname below.
   (A first `wrangler pages deploy` would also create the project, but it would publish before Access exists.)
2. Access on the preview hostnames: dashboard → Workers & Pages → `cadenza-wiki` → Settings → General →
   **Enable access policy**. This creates a Zero Trust Access application for `*.cadenza-wiki.pages.dev`
   (preview and branch URLs only, not the production hostname).
3. Access on the production hostname (Pages known issue "Enable Access on your `*.pages.dev` domain"): select
   **Manage** on that policy → Zero Trust → Access controls → Applications → the `cadenza-wiki` application →
   **Configure** → Public hostname: remove the `*` from the Subdomain field so it reads `cadenza-wiki.pages.dev`
   → save (rename the application if asked). Back in the project's Settings → General, **Enable access policy**
   again: it recreates the `*.cadenza-wiki.pages.dev` application.
4. In Zero Trust → Access controls → Applications, check that there are now **two** self-hosted applications,
   `cadenza-wiki.pages.dev` and `*.cadenza-wiki.pages.dev`, and that each has an **Allow** policy whose
   **Include** rule is **Emails** = the owner's address (plus the jury's when they get access); One-time PIN is
   enough as a login method.
5. Check both are closed: `curl -sI https://cadenza-wiki.pages.dev/` and `curl -sI https://x.cadenza-wiki.pages.dev/`
   must answer a redirect to `<team>.cloudflareaccess.com`, not a page.
6. `make cadenza-deploy`, then open the site in a browser and log in through Access.

Cloudflare docs relied on (read 2026-12-03):

- Direct Upload (create a project with Wrangler, deploy, `--branch`, deploy can create the project; a Direct Upload
  project cannot switch to Git integration later): https://developers.cloudflare.com/pages/get-started/direct-upload/
- `wrangler pages` commands (`project create --production-branch`, `deploy --project-name --branch`; no dry-run flag):
  https://developers.cloudflare.com/workers/wrangler/commands/pages/
- Wrangler configuration for Pages (`name`, `pages_build_output_dir`, `compatibility_date`; the file becomes the
  source of truth for the project's settings): https://developers.cloudflare.com/pages/functions/wrangler-configuration/
- Preview deployments, "Enable access policy" (protects previews only, not the `*.pages.dev` production hostname):
  https://developers.cloudflare.com/pages/configuration/preview-deployments/
- Known issues, "Enable Access on your `*.pages.dev` domain" (steps 3 above, two applications):
  https://developers.cloudflare.com/pages/platform/known-issues/
- Self-hosted public application in Access (Access controls → Applications, Allow policies, deny by default):
  https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/self-hosted-public-app/
