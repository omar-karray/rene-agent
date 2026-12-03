// @ts-check
import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';

// Public documentation site of PO Copilot (French). Static build served as Cloudflare Workers static assets,
// deployed by Workers Builds (wrangler.jsonc, settings in README.md). `pnpm run build` runs the docs lint
// (scripts/docs_lint.py) after `astro build`, so a leak fails the build and nothing is deployed.
export default defineConfig({
	// Production URL (the Worker's workers.dev address): enables the sitemap and canonical links.
	site: 'https://thiga-po-copilot.ok-demo.workers.dev',
	integrations: [
		starlight({
			title: 'PO Copilot',
			description:
				"Un agent IA qui aide un Product Owner à comprendre les retours clients, arbitrer les priorités et rédiger les user stories.",
			locales: {
				root: { label: 'Français', lang: 'fr' },
			},
			customCss: ['./src/styles/custom.css'],
			lastUpdated: false,
			pagination: true,
			sidebar: [
				{ label: 'La démarche', link: '/' },
				{
					label: 'Le produit',
					items: [
						{ label: 'Vue d’ensemble', slug: 'produit/vue-ensemble' },
						{ label: 'Comprendre les retours', slug: 'produit/comprendre' },
						{ label: 'Arbitrer les priorités', slug: 'produit/arbitrer' },
						{ label: 'Formaliser les stories', slug: 'produit/formaliser' },
						{ label: 'Confiance et sécurité', slug: 'produit/confiance' },
					],
				},
				{
					label: 'Les fondations',
					items: [
						{ label: 'Stack et infrastructure', slug: 'fondations/stack' },
						{ label: 'Couche LLM', slug: 'fondations/llm' },
						{ label: 'Stockage', slug: 'fondations/stockage' },
						{ label: 'Couche de données', slug: 'fondations/donnees' },
						{ label: 'Connecteurs', slug: 'fondations/connecteurs' },
						{ label: 'Jeu de données Cadenza', slug: 'fondations/jeu-de-donnees' },
						{ label: 'Spikes et mesures', slug: 'fondations/spikes' },
						{ label: 'Évaluations', slug: 'fondations/evaluations' },
					],
				},
				{ label: 'Décisions', slug: 'decisions' },
				{ label: 'Ce site', slug: 'ce-site' },
			],
		}),
	],
});
