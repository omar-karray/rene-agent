---
title: "This site"
description: "How this documentation site is built, linted, deployed and read by René."
sidebar:
  order: 200
---

This page describes how the documentation you are reading is produced and published, and how René uses it. It is written for developers who edit the site. The site is part of the product: each block of the system has a page on it, in English and in French, and René searches it to answer questions about itself.

## Built with Starlight

The site is an Astro Starlight project in `docs/site/`, managed with pnpm.

- **Content** is Markdown and MDX under `src/content/docs/`. The sidebar has six groups: the start page, the product's app, the assistant, the method, the developer console and this Core reference.
- **Diagrams** are Mermaid, drawn in the browser by the `astro-mermaid` integration, in one shared style. The colours come from custom properties in the site's stylesheet, so a diagram follows the light and dark switch without being drawn again. A diagram uses four node classes: grey for an input, indigo for an agent step, amber for a decision of the PO and green for a system outside René.
- **Search** is Pagefind, built with the site.
- **Hosting** is static: the build produces plain files, served by a Cloudflare Worker as static assets. There is no server code.

## Two languages

English is the reference and sits at the root of the site. The French translation lives under `/fr/` at the same relative path, so Starlight pairs the two pages and the language picker moves between them. Every English page has a full French twin, not a summary. The French pages use "la PO" for the Product Owner and "il" for René, and the labels inside their diagrams are in French.

Some headings are frozen anchors that other pages and the application link to; they keep their text in each language. A page that was moved keeps an entry in `redirects.json`, so a link shared earlier lands on the final page in one step.

## Lint rules

`pnpm run build` runs the docs lint after the Astro build, on the sources and on the built site, so a leak added by a component or by the build itself is caught too. A lint failure fails the build and nothing is deployed. The lint fails on:

- a secret: a private key, a provider token, or the literal value of a secret in the repository's environment file;
- a private network address, or a private host name (a local-network, internal or tailnet domain);
- an e-mail address outside the reserved test domains;
- a reference to the private assignment document;
- a diagram that is not Mermaid in the shared style: text art, an image of a diagram, a block that restyles itself with its own classes or directives, or a block with no title and description for assistive technology.

There is no comment that switches a rule off. A page that must describe a rule does so without writing the forbidden text.

## Deploy

The site is deployed by Cloudflare Workers Builds from the repository: a merge into the production branch runs the build command, which includes the lint, then `wrangler deploy` publishes the output directory, `dist`. The Worker's configuration is in `wrangler.jsonc`. `make docs-deploy` publishes the same build from a developer's machine when needed. Locally, `make docs` runs the development server.

## René reads this site

The pages of this site are one of the two sources of René's knowledge index (the other is the Cadenza wiki). The indexer reads the Markdown files of the content folder directly, English and French, cuts them at headings and stores the sections with their embeddings. René's chat can then search the documentation and cite a section, and a citation chip opens the public page. Only the published content folder is read: the project's internal notes are outside it and never enter the index. See [Knowledge](/core/knowledge/) for the chunking, the search and the rebuild.

## Related

- [Knowledge](/core/knowledge/): how this site is indexed and searched.
- [Stack](/core/stack/): where the docs site sits among the services.
- [Commands](/core/commands/): the `make` targets for the docs.
- [Privacy](/core/privacy/): the rules the lint protects.
