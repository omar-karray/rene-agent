// @ts-check
import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';

// Public documentation site of PO Copilot, bilingual: French is the root locale and the reference version, English
// lives under /en/ (one twin per French page, same relative path, so Starlight pairs them for the language picker).
// Static build served as Cloudflare Workers static assets, deployed by Workers Builds (wrangler.jsonc, settings in
// README.md). `pnpm run build` runs the docs lint (scripts/docs_lint.py) after `astro build`, so a leak fails the
// build and nothing is deployed.
export default defineConfig({
	// Production URL (the Worker's workers.dev address): enables the sitemap and canonical links.
	site: 'https://thiga-po-copilot.ok-demo.workers.dev',
	integrations: [
		starlight({
			title: 'PO Copilot',
			// A single string in Starlight (no per-locale value): only a fallback, every page sets its own description.
			description:
				"Un agent IA qui aide un Product Owner à comprendre les retours clients, arbitrer les priorités et rédiger les user stories.",
			locales: {
				root: { label: 'Français', lang: 'fr' },
				en: { label: 'English', lang: 'en' },
			},
			customCss: ['./src/styles/custom.css'],
			lastUpdated: false,
			pagination: true,
			// `slug` entries are localized by Starlight (fr at the root, en under /en/); `translations` gives the
			// English label.
			sidebar: [
				{ label: 'La démarche', translations: { en: 'The approach' }, slug: 'index' },
				{
					label: 'Le produit',
					translations: { en: 'The product' },
					items: [
						{ label: 'Vue d’ensemble', translations: { en: 'Overview' }, slug: 'produit/vue-ensemble' },
						{ label: 'Comprendre les retours', translations: { en: 'Understand the feedback' }, slug: 'produit/comprendre' },
						{ label: 'Arbitrer les priorités', translations: { en: 'Prioritize the requests' }, slug: 'produit/arbitrer' },
						{ label: 'Formaliser les stories', translations: { en: 'Formalize the stories' }, slug: 'produit/formaliser' },
						{ label: 'Confiance et sécurité', translations: { en: 'Trust and security' }, slug: 'produit/confiance' },
					],
				},
				{
					label: 'Les fondations',
					translations: { en: 'Foundations' },
					items: [
						{ label: 'Stack et infrastructure', translations: { en: 'Stack and infrastructure' }, slug: 'fondations/stack' },
						{ label: 'Couche LLM', translations: { en: 'LLM layer' }, slug: 'fondations/llm' },
						{ label: 'Stockage', translations: { en: 'Storage' }, slug: 'fondations/stockage' },
						{ label: 'Couche de données', translations: { en: 'Data layer' }, slug: 'fondations/donnees' },
						{ label: 'Connecteurs', translations: { en: 'Connectors' }, slug: 'fondations/connecteurs' },
						{ label: 'Jeu de données Cadenza', translations: { en: 'The Cadenza dataset' }, slug: 'fondations/jeu-de-donnees' },
						{ label: 'Spikes et mesures', translations: { en: 'Spikes and measurements' }, slug: 'fondations/spikes' },
						{ label: 'Évaluations', translations: { en: 'Evaluations' }, slug: 'fondations/evaluations' },
					],
				},
				{ label: 'Décisions', translations: { en: 'Decisions' }, slug: 'decisions' },
				{ label: 'Ce site', translations: { en: 'This site' }, slug: 'ce-site' },
			],
		}),
	],
});
