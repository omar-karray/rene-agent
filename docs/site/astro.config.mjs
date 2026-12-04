// @ts-check
import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';

// Public documentation site of PO Copilot, bilingual: English is the root locale and the reference version, French
// lives under /fr/ (one twin per English page, same relative path, so Starlight pairs them for the language picker).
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
				'An AI agent that helps a Product Owner understand customer feedback, prioritize, and write user stories.',
			locales: {
				root: { label: 'English', lang: 'en' },
				fr: { label: 'Français', lang: 'fr' },
			},
			customCss: ['./src/styles/custom.css'],
			lastUpdated: false,
			pagination: true,
			// `slug` entries are localized by Starlight (en at the root, fr under /fr/); `translations` gives the
			// French label.
			sidebar: [
				{
					label: 'The approach',
					translations: { fr: 'La démarche' },
					items: [
						{ label: 'Home', translations: { fr: 'Accueil' }, slug: 'index' },
						{ label: 'From problem to agent', translations: { fr: 'Du problème à l’agent' }, slug: 'approach/path' },
						{ label: 'How AI was used and checked', translations: { fr: 'L’IA au travail, et son contrôle' }, slug: 'approach/ai' },
					],
				},
				{
					label: 'The product',
					translations: { fr: 'Le produit' },
					items: [
						{ label: 'Overview', translations: { fr: 'Vue d’ensemble' }, slug: 'product/overview' },
						{ label: 'The pipeline, step by step', translations: { fr: 'Le pipeline, étape par étape' }, slug: 'product/pipeline' },
						{ label: 'Understand the feedback', translations: { fr: 'Comprendre les retours' }, slug: 'product/understand' },
						{ label: 'Prioritize the requests', translations: { fr: 'Arbitrer les priorités' }, slug: 'product/prioritize' },
						{ label: 'Formalize the stories', translations: { fr: 'Formaliser les stories' }, slug: 'product/formalize' },
						{ label: 'The assistant', translations: { fr: 'L’assistant' }, slug: 'product/assistant' },
						{ label: 'Trust and security', translations: { fr: 'Confiance et sécurité' }, slug: 'product/trust' },
					],
				},
				{
					label: 'Foundations',
					translations: { fr: 'Les fondations' },
					items: [
						{ label: 'Stack and infrastructure', translations: { fr: 'Stack et infrastructure' }, slug: 'foundations/stack' },
						{ label: 'LLM layer', translations: { fr: 'Couche LLM' }, slug: 'foundations/llm' },
						{ label: 'Storage', translations: { fr: 'Stockage' }, slug: 'foundations/storage' },
						{ label: 'Data layer', translations: { fr: 'Couche de données' }, slug: 'foundations/data' },
						{ label: 'Connectors', translations: { fr: 'Connecteurs' }, slug: 'foundations/connectors' },
						{ label: 'The Cadenza dataset', translations: { fr: 'Jeu de données Cadenza' }, slug: 'foundations/dataset' },
						{ label: 'Demo state', translations: { fr: 'État de démo' }, slug: 'foundations/demo-state' },
						{ label: 'Spikes and measurements', translations: { fr: 'Spikes et mesures' }, slug: 'foundations/spikes' },
						{ label: 'Evaluations', translations: { fr: 'Évaluations' }, slug: 'foundations/evaluations' },
					],
				},
				{ label: 'Decisions', translations: { fr: 'Décisions' }, slug: 'decisions' },
				{ label: 'This site', translations: { fr: 'Ce site' }, slug: 'this-site' },
			],
		}),
	],
});
