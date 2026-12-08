---
banner:
  content: 'Legacy page, kept while the documentation is rebuilt in three sections: <a href="/core/">Core</a>, <a href="/console/">Console</a> and <a href="/app/">René App</a>.'
pagefind: false
title: This site
description: How this documentation is built, published and checked before every release.
---

This site is the project's "Documentation" deliverable, written for an outside reader. It exists **in French and in
English** (language picker at the top of the page): English is the reference version and French its translation; every
task updates both.
The code, its comments and the internal development documentation are in English.

## Build and publishing

- **Astro Starlight**: a static site with navigation, built-in search and a light or dark theme, without a server.
  The default theme is kept, with an accent color.
- **Cloudflare Workers**, which serves the site's static files, connected to the Git repository (Workers Builds):
  every push to the main branch rebuilds and republishes the site. No pipeline to maintain. Access is protected by
  Cloudflare Access.
- **Fail closed**: building the site runs the check described below right after the pages are generated. If it
  finds a problem, the build fails and nothing is published.
- **Two languages**: English at the root, French under `/fr/`, each page paired with its translation by its path.
  Real artifacts of the product quoted on a page (prompt excerpts, model outputs, customer quotes, labels of the
  French interface) stay in French in the English version, with a short gloss: the content the product generates is
  in French by design.
- **Diagrams**: written in Mermaid next to the text they illustrate, and drawn in the browser in the site's own
  style (one palette for inputs, code steps, the PO's decisions and outside systems, in light and dark mode). The
  drawing library loads only on the pages that have a diagram, and the build needs no headless browser.

## What is never published

- The test assignment itself, which belongs to Thiga.
- The internal documents meant for the coding agents, and the raw journal: [From problem to agent](/legacy/approach/path/) publishes a summary
  of it.
- Any secret, private network address, private machine name or real e-mail address.

## The pre-publication check

A script checks both **the site's sources** and **the built site**: a leak added by a component, a plugin or the
build itself would be caught too. It fails, and blocks the project's lint, on:

| Rule | What is blocked |
|---|---|
| Secrets | Private keys, provider tokens (cloud, GitHub, Slack, Plane…), assignments such as "password = value"; and the exact value of every secret in the local configuration, reported by its name, never by its value |
| Private IP addresses | The ranges 10/8, 172.16/12, 192.168/16 and 100.64/10 (private networks and Tailscale) |
| Private machine names | Local or internal domains (`.local`, `.lan`, `.internal`, `.home.arpa`) and Tailscale names |
| E-mail addresses | Any address outside the domains reserved for examples (`.test`, `.example`, `example.com`, `example.org`) |
| Private documents | The file name of the test assignment, and any mention of Thiga's assignment as a cited source |

There is no comment to skip a rule: a page that has to talk about a rule does so without writing the forbidden
value, like this one. Local addresses under `*.localhost` are allowed: they point to each person's own machine.

```bash
make docs        # development server
make docs-build  # build the static site
make docs-lint   # build, then check the sources and the built site (part of make lint)
```
