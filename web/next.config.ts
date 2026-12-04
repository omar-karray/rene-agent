import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Self-contained server bundle for the Docker image (see Dockerfile).
  output: "standalone",
  cacheComponents: true,
  partialPrefetching: true,
  // The assistant's launcher sits bottom left: the dev-only Next.js badge goes to the other corner.
  devIndicators: { position: "bottom-right" },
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
