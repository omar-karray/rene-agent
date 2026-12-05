import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Self-contained server bundle for the Docker image (see Dockerfile).
  output: "standalone",
  cacheComponents: true,
  partialPrefetching: true,
  // The assistant's launcher sits bottom left: the dev-only Next.js badge goes to the other corner.
  devIndicators: { position: "bottom-right" },
  // The pages' older addresses, promised by the docs and by digests already sent: moved for good (308), the query
  // string kept (`/themes?theme=3` → `/analyse?theme=3`), each straight to its page (no chain). TU.7: Thèmes became
  // Analyse; the ranking left Demandes (now the requests' catalogue) for Priorisation, so its one address parameter,
  // `?tab=` (the bugs' triage), lands there; `/demandes?request=12` stays on the catalogue, its panel open.
  async redirects() {
    return [
      { source: "/insights", destination: "/analyse", permanent: true },
      { source: "/themes", destination: "/analyse", permanent: true },
      { source: "/themes/:id", destination: "/analyse/themes/:id", permanent: true },
      { source: "/demandes", has: [{ type: "query", key: "tab" }], destination: "/priorisation", permanent: true },
    ];
  },
  // In the stack, Traefik routes /api to the API. A dev server outside it (`pnpm dev`) can forward /api through
  // `API_PROXY_URL` (e.g. http://copilot.localhost); unset, no rewrite exists.
  async rewrites() {
    const target = process.env.API_PROXY_URL;
    return target ? [{ source: "/api/:path*", destination: `${target.replace(/\/$/, "")}/api/:path*` }] : [];
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
