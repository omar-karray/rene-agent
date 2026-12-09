"use client";

import { useQuery } from "@tanstack/react-query";
import { ExternalLink } from "lucide-react";
import { api } from "../_lib/api";
import { StatusDot } from "./status";

/** The two Cloudflare sites, from the overview (same query and cache as the Architecture page). */
export const SITES: readonly string[] = ["docs-site", "cadenza-wiki"];

export function displayUrl(url: string): string {
  return url.replace(/^https?:\/\//, "").replace(/\/$/, "");
}

export function PublishedSites() {
  const query = useQuery({ queryKey: ["overview"], queryFn: api.overview, refetchInterval: 10_000 });
  const sites = SITES.map((id) => query.data?.components.find((c) => c.id === id)).filter((c) => c?.url);
  if (sites.length === 0) return null;
  return (
    <nav aria-label="Published sites" className="space-y-2 border-t pt-3" data-testid="published-sites">
      <p className="text-[11px] tracking-wide text-muted-foreground uppercase">Published sites</p>
      <ul className="space-y-2 text-sm">
        {sites.map((c) =>
          c?.url ? (
            <li key={c.id}>
              <a href={c.url} target="_blank" rel="noreferrer" className="group block">
                <span className="flex items-center gap-2 font-medium group-hover:underline">
                  <StatusDot status={c.status} />
                  {c.name}
                  <ExternalLink className="size-3" />
                </span>
                <span className="block truncate pl-4 text-xs text-muted-foreground">
                  {displayUrl(c.url)} · {c.details.access ?? "unreachable"}
                </span>
              </a>
            </li>
          ) : null,
        )}
      </ul>
    </nav>
  );
}
