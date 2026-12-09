// @ts-check
import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';
import mermaid from 'astro-mermaid';
import { readFileSync } from 'node:fs';

// Every URL the docs had before the current structure, sent straight to its final page (no chains): links already shared keep working.
const redirects = JSON.parse(readFileSync(new URL('./redirects.json', import.meta.url), 'utf-8'));

// Diagrams: Mermaid, drawn in the browser (no headless browser at build time), in ONE shared style defined here and
// in src/styles/custom.css. Rules for authors: README.md, "Diagrams" (the docs lint enforces the mechanical part).
// - `theme: 'base'` with `autoTheme: false`: astro-mermaid's auto mode would swap in Mermaid's own default/dark
//   themes. Colours instead come from the --dg-* custom properties in custom.css, which change with Starlight's
//   light/dark switch: the SVG updates instantly, nothing is re-rendered.
// - `themeCSS` is appended to every diagram's own stylesheet (scoped to it by Mermaid): it maps the four node
//   classes (src, step, po, ext) and the edges, labels and groups to those properties.
// - themeVariables only hold the font and fallback colours (Mermaid computes derived colours from them, so they
//   must be real colours, not var()).
const fontFamily =
	"-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', 'Noto Sans', Arial, sans-serif";
const nodeShapes = ['rect', 'polygon', 'circle', 'ellipse', 'path'];
const shapes = (cls) => nodeShapes.map((shape) => `.node${cls} ${shape}`).join(',');
const diagramCss = [
	`${shapes('')}{fill:var(--dg-src-fill);stroke:var(--dg-src-stroke);stroke-width:1.25px;rx:8px;ry:8px;filter:none}`,
	`.node .nodeLabel,.node .nodeLabel p{color:var(--dg-src-text)}`,
	...['step', 'po', 'ext'].flatMap((cls) => [
		`${shapes(`.${cls}`)}{fill:var(--dg-${cls}-fill);stroke:var(--dg-${cls}-stroke)}`,
		`.node.${cls} .nodeLabel,.node.${cls} .nodeLabel p{color:var(--dg-${cls}-text)}`,
	]),
	`.flowchart-link{stroke:var(--dg-line);stroke-width:1.25px}`,
	`.marker,.marker path{fill:var(--dg-line);stroke:var(--dg-line)}`,
	`.edgeLabel,.edgeLabel p,.edgeLabel span{background-color:var(--dg-panel);color:var(--dg-muted)}`,
	`.edgeLabel rect,.labelBkg{fill:var(--dg-panel);background-color:var(--dg-panel)}`,
	`.cluster rect{fill:transparent;stroke:var(--dg-hairline);stroke-width:1px;stroke-dasharray:4 4;rx:10px;ry:10px}`,
	`.cluster-label .nodeLabel,.cluster-label span,.cluster-label p{color:var(--dg-muted)}`,
].join('\n');

// Public documentation site of René (ADR-048), bilingual: English is the root locale and the reference version, French
// lives under /fr/ (one twin per English page, same relative path, so Starlight pairs them for the language picker).
// Static build served as Cloudflare Workers static assets, deployed by Workers Builds (wrangler.jsonc, settings in
// README.md). `pnpm run build` runs the docs lint (scripts/docs_lint.py) after `astro build`, so a leak fails the
// build and nothing is deployed.
export default defineConfig({
	redirects,
	// Production URL (the Worker's workers.dev address): enables the sitemap and canonical links.
	site: 'https://thiga-po-copilot.ok-demo.workers.dev',
	integrations: [
		// Before starlight: otherwise Expressive Code turns ```mermaid fences into code blocks.
		mermaid({
			theme: 'base',
			autoTheme: false,
			enableLog: false,
			mermaidConfig: {
				fontFamily,
				look: 'classic',
				themeVariables: {
					fontFamily,
					fontSize: '15px',
					primaryColor: '#f1f5f9',
					primaryBorderColor: '#94a3b8',
					primaryTextColor: '#0f172a',
					lineColor: '#64748b',
					clusterBkg: '#ffffff',
					clusterBorder: '#cbd5e1',
					edgeLabelBackground: '#ffffff',
				},
				themeCSS: diagramCss,
				flowchart: {
					htmlLabels: true,
					wrappingWidth: 200,
					minNodeWidth: 96,
					// Natural size; custom.css scales a diagram down to the column, or scrolls it on a phone.
					useMaxWidth: false,
					curve: 'basis',
					padding: 12,
					nodeSpacing: 28,
					rankSpacing: 36,
					diagramPadding: 8,
				},
			},
		}),
		starlight({
			title: 'René',
			// A single string in Starlight (no per-locale value): only a fallback, every page sets its own description.
			description:
				"René, the Product Owners' copilot at Cadenza: an AI agent that helps a Product Owner understand customer feedback, prioritize, and write user stories.",
			locales: {
				root: { label: 'English', lang: 'en' },
				fr: { label: 'Français', lang: 'fr' },
			},
			customCss: ['./src/styles/custom.css'],
			// The source repository (private: readable by the people it is shared with).
			social: [{ icon: 'github', label: 'GitHub', href: 'https://github.com/omar-karray/thiga-po-copilot' }],
			lastUpdated: false,
			pagination: true,
			// `slug` entries are localized by Starlight (en at the root, fr under /fr/); `translations` gives the
			// French label.
			// Six groups, each listed from its folder (pages order themselves with `sidebar.order`).
			sidebar: [
				{ label: 'Start here', translations: { fr: 'Commencer' }, slug: 'start' },
				{ label: 'René App', translations: { fr: 'René App' }, items: [{ autogenerate: { directory: 'app' } }] },
				{
					label: 'René, the assistant',
					translations: { fr: "René, l'assistant" },
					items: [{ autogenerate: { directory: 'assistant' } }],
				},
				{ label: 'Method', translations: { fr: 'Méthode' }, items: [{ autogenerate: { directory: 'method' } }] },
				{ label: 'Console', translations: { fr: 'Console' }, items: [{ autogenerate: { directory: 'console' } }] },
				{ label: 'Core', translations: { fr: 'Core' }, items: [{ autogenerate: { directory: 'core' } }] },
			],
		}),
	],
});
