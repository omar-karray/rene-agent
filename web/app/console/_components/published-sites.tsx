/** The two Cloudflare sites, from the overview (same query and cache as the Architecture page). */
export const SITES: readonly string[] = ["docs-site", "cadenza-wiki"];

export function displayUrl(url: string): string {
  return url.replace(/^https?:\/\//, "").replace(/\/$/, "");
}
