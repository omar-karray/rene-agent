import { defineCollection } from 'astro:content';
import { glob, type Loader } from 'astro/loaders';
import { docsSchema } from '@astrojs/starlight/schema';
import { WIKI_DIR, WIKI_PATTERN, dropLeadingTitle, pageId } from './wiki-source.mjs';

// Starlight's docs collection, loaded from seed/docs/ in place (no copy). Starlight's own docsLoader() is the same
// glob loader pointed at src/content/docs/; here it points at the seed, builds ids as `<book>/<slug>`, and drops the
// seed's leading `# Title` from each rendered page (Starlight prints the front matter title as the <h1>).
function seedDocsLoader(): Loader {
	const inner = glob({
		base: WIKI_DIR,
		pattern: WIKI_PATTERN,
		generateId: ({ entry, data }) => pageId(entry, data.slug),
	});
	return {
		name: 'cadenza-seed-docs-loader',
		load: (context) =>
			inner.load({
				...context,
				// Same store, except that every entry is saved without its leading <h1>.
				store: new Proxy(context.store, {
					get(target, property) {
						if (property === 'set') {
							return (entry: Parameters<typeof target.set>[0]) =>
								target.set({ ...entry, rendered: dropLeadingTitle(entry.rendered) });
						}
						const value = Reflect.get(target, property, target);
						return typeof value === 'function' ? value.bind(target) : value;
					},
				}),
			}),
	};
}

export const collections = {
	docs: defineCollection({ loader: seedDocsLoader(), schema: docsSchema() }),
};
