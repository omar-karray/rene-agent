// @ts-check
// The wiki's pages are read straight from seed/docs/ (single source of truth, also used by the copilot's strategy
// context and the BookStack seed): nothing is copied into this site. This module is the one place that knows how a
// seed page becomes a wiki page. It runs at config time only (astro.config.mjs, content.config.ts), never inside a rendered page.
//
//   seed/docs/02-produit/03-vue-gantt.md  (front matter: book: Produit, slug: module-vue-gantt, title: Vue Gantt)
//   → page id / URL  produit/module-vue-gantt   (folder without its number prefix + the page's citation slug)
//   → sidebar        group "Produit" (the `book` key), item "Vue Gantt" (the `title` key), in file-name order
//
// Fail-closed: a seed page without `title`, `book` or `slug`, or a folder whose pages disagree on `book`, stops the
// build with the file name instead of publishing a page with a guessed title.
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

/** Absolute path of seed/docs/, with a trailing slash. */
export const WIKI_DIR = fileURLToPath(new URL('../../docs/', import.meta.url));

/** Glob (relative to WIKI_DIR) of the wiki pages: numbered folders and files. Skips seed/docs/README.md (an index). */
export const WIKI_PATTERN = '[0-9][0-9]-*/[0-9][0-9]-*.md';

const NUMBERED = /^\d{2}-/;

/** "02-produit" → "produit": the number prefix orders the sidebar, it is not part of the URL. */
export const stripPrefix = (/** @type {string} */ name) => name.replace(NUMBERED, '');

/**
 * Page id (and URL path) of a seed page: `<folder without prefix>/<front matter slug>`. The default glob id would be
 * the bare slug and lose the book; the file name would put the number prefixes in the URLs.
 * @param {string} entry path relative to WIKI_DIR, e.g. "02-produit/03-vue-gantt.md"
 * @param {unknown} slug the page's front matter `slug`
 */
export function pageId(entry, slug) {
	const [folder] = entry.split('/');
	if (typeof slug !== 'string' || !slug) {
		throw new Error(`seed/docs/${entry}: front matter has no "slug"; the wiki cannot give the page a URL`);
	}
	return `${stripPrefix(folder)}/${slug}`;
}

/**
 * The scalar keys of a page's YAML front matter (title, book, slug), enough for the sidebar. Astro parses the full
 * front matter itself for the page; this only avoids a YAML dependency in the config.
 * @param {string} text
 * @returns {Record<string, string>}
 */
function frontMatter(text) {
	const block = text.match(/^---\r?\n([\s\S]*?)\r?\n---\r?\n/);
	/** @type {Record<string, string>} */
	const data = {};
	for (const line of block ? block[1].split(/\r?\n/) : []) {
		const pair = line.match(/^([A-Za-z_]+):\s*(.*)$/);
		if (pair) data[pair[1]] = pair[2].trim().replace(/^(["'])(.*)\1$/, '$2');
	}
	return data;
}

/**
 * @typedef {{ id: string, title: string }} WikiPage
 * @typedef {{ folder: string, label: string, pages: WikiPage[] }} WikiBook
 * @returns {WikiBook[]} the books (folders) and their pages, both in file-name order
 */
export function readWiki() {
	const folders = readdirSync(WIKI_DIR, { withFileTypes: true })
		.filter((d) => d.isDirectory() && NUMBERED.test(d.name))
		.map((d) => d.name)
		.sort();
	return folders.map((folder) => {
		const files = readdirSync(join(WIKI_DIR, folder))
			.filter((f) => NUMBERED.test(f) && f.endsWith('.md'))
			.sort();
		/** @type {string | undefined} */
		let label;
		const pages = files.map((file) => {
			const entry = `${folder}/${file}`;
			const data = frontMatter(readFileSync(join(WIKI_DIR, entry), 'utf-8'));
			for (const key of ['title', 'book', 'slug']) {
				if (!data[key]) throw new Error(`seed/docs/${entry}: front matter has no "${key}"`);
			}
			if (label && data.book !== label) {
				throw new Error(`seed/docs/${entry}: book "${data.book}" differs from "${label}" in the same folder`);
			}
			label = data.book;
			return { id: pageId(entry, data.slug), title: data.title };
		});
		if (!label) throw new Error(`seed/docs/${folder}/ has no page`);
		return { folder, label, pages };
	});
}

/**
 * Rendered HTML of a seed page without the `<h1>` that opens it. The seed keeps its `# Title` line (BookStack and
 * plain Markdown readers need it), but Starlight already renders the front matter `title` as the page's <h1>.
 * Done on the rendered entry because Astro 7 renders Markdown with Sätteri, which does not run remark plugins
 * (that would need `@astrojs/markdown-remark` and the slower unified pipeline for one line of output).
 * Only a heading at the very start of the page is dropped, and only an <h1>.
 * @template {{ html: string, metadata?: { headings?: Array<{ depth: number }> } } | undefined} R
 * @param {R} rendered
 * @returns {R}
 */
export function dropLeadingTitle(rendered) {
	if (!rendered) return rendered;
	const html = rendered.html.replace(/^\s*<h1\b[^>]*>[\s\S]*?<\/h1>\s*/, '');
	if (html === rendered.html) return rendered;
	const headings = rendered.metadata?.headings;
	return {
		...rendered,
		html,
		metadata: rendered.metadata && {
			...rendered.metadata,
			headings: headings && headings.filter((heading, index) => !(index === 0 && heading.depth === 1)),
		},
	};
}
