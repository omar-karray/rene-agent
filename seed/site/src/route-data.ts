// Starlight route middleware (astro.config.mjs `routeMiddleware`): the site title in the wiki's header leads to the
// wiki home, /wiki/, not to `/`, which is Cadenza's product page (src/pages/index.astro).
import { defineRouteMiddleware } from '@astrojs/starlight/route-data';

export const onRequest = defineRouteMiddleware((context) => {
	context.locals.starlightRoute.siteTitleHref = '/wiki/';
});
