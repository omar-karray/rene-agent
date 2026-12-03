// @ts-check
import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';
import { readWiki } from './src/wiki-source.mjs';

// Internal wiki of Cadenza, the FICTIONAL company PO Copilot works for (French). Pages come from seed/docs/ in place
// (src/wiki-source.mjs); the sidebar is built from the same files, so a new seed page shows up without touching this
// config. Static build deployed to a Cloudflare Worker with static assets (wrangler.jsonc, README.md). `pnpm run build`
// runs the docs lint on seed/docs, src, public and dist after `astro build`: a leak fails the build, nothing deploys.
// `site` is left unset on purpose: no canonical link or sitemap pointing at a URL that could pass for a real company.
const books = readWiki();

export default defineConfig({
	integrations: [
		starlight({
			title: 'Cadenza · Wiki interne',
			description:
				'Wiki produit de Cadenza, entreprise fictive : contenu de démonstration du projet PO Copilot.',
			locales: {
				root: { label: 'Français', lang: 'fr' },
			},
			// Behind Cloudflare Access anyway; never indexed, so the fictional company cannot surface in a search engine.
			head: [{ tag: 'meta', attrs: { name: 'robots', content: 'noindex, nofollow' } }],
			// Every page, the home page included, opens with the "fictional company" notice.
			components: { Banner: './src/components/FictionNotice.astro' },
			customCss: ['./src/styles/custom.css'],
			lastUpdated: false,
			pagination: true,
			sidebar: [
				{ label: 'Accueil', link: '/' },
				...books.map((book) => ({
					label: book.label,
					items: book.pages.map((page) => ({ slug: page.id })),
				})),
			],
		}),
	],
});
