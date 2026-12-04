// @ts-check
import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';
import { readWiki } from './src/wiki-source.mjs';

// Internal wiki of Cadenza, the FICTIONAL company René (the PO copilot) works for (French). Pages come from seed/docs/ in place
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
				'Wiki produit de Cadenza, entreprise fictive : contenu de démonstration du projet René.',
			locales: {
				root: { label: 'Français', lang: 'fr' },
			},
			// Behind Cloudflare Access anyway; never indexed, so the fictional company cannot surface in a search engine.
			head: [{ tag: 'meta', attrs: { name: 'robots', content: 'noindex, nofollow' } }],
			// Every page, the home page included, opens with the "fictional company" notice.
			components: {
				Banner: './src/components/FictionNotice.astro',
				// Dark look by default, like the product page at `/` (src/components/ThemeProvider.astro).
				ThemeProvider: './src/components/ThemeProvider.astro',
			},
			logo: { src: './src/assets/cadenza-mark.svg' },
			// IBM Plex, self-hosted; theme.css (cyan accent, near-black, hairlines) comes after custom.css and wins.
			customCss: [
				'@fontsource/ibm-plex-sans/400.css',
				'@fontsource/ibm-plex-sans/400-italic.css',
				'@fontsource/ibm-plex-sans/600.css',
				'@fontsource/ibm-plex-mono/400.css',
				'./src/styles/custom.css',
				'./src/styles/theme.css',
			],
			// The header's site title leads to the wiki home (/wiki/), not to the product page at `/`.
			routeMiddleware: './src/route-data.ts',
			lastUpdated: false,
			pagination: true,
			sidebar: [
				{ label: 'Accueil', link: '/wiki/' },
				...books.map((book) => ({
					label: book.label,
					items: book.pages.map((page) => ({ slug: page.id })),
				})),
			],
		}),
	],
});
