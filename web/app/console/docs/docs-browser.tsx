"use client";

import { useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";
import { api, type DocName } from "../_lib/api";
import { Markdown, slugify } from "../_components/markdown";
import { PublishedSites } from "../_components/published-sites";
import { QueryError } from "../_components/status";

/** The API's whitelist (api/app/console.py). The brief and agent-internal files are never served. */
const DOCS: { name: DocName; label: string }[] = [
  { name: "plan", label: "Plan" },
  { name: "architecture", label: "Architecture" },
  { name: "decisions", label: "Decisions (ADRs)" },
  { name: "dataset", label: "Dataset" },
  { name: "plane", label: "Plane" },
  { name: "demo", label: "Demo" },
  { name: "evals", label: "Eval report" },
];

type Heading = { level: number; text: string; id: string };

/** Headings h1–h3 outside fenced code, as plain text, with the same ids the renderer gives them. */
function headingsOf(markdown: string): Heading[] {
  const out: Heading[] = [];
  let fenced = false;
  for (const line of markdown.split("\n")) {
    if (/^\s*(```|~~~)/.test(line)) fenced = !fenced;
    if (fenced) continue;
    const match = /^(#{1,3})\s+(.+?)\s*#*\s*$/.exec(line);
    if (!match) continue;
    const text = match[2]
      .replace(/!?\[([^\]]*)\]\([^)]*\)/g, "$1") // links and images → their text
      .replace(/[*_`~]/g, "");
    out.push({ level: match[1].length, text, id: slugify(text) });
  }
  return out;
}

export function DocsBrowser() {
  const [name, setName] = useState<DocName>("plan");
  const query = useQuery({ queryKey: ["doc", name], queryFn: () => api.doc(name) });
  const headings = useMemo(() => headingsOf(query.data?.markdown ?? ""), [query.data]);

  return (
    <div className="grid gap-6 lg:grid-cols-[16rem_1fr]">
      <aside className="space-y-4 lg:sticky lg:top-20 lg:max-h-[calc(100vh-6rem)] lg:self-start lg:overflow-y-auto">
        <nav className="flex flex-wrap gap-1 lg:flex-col" aria-label="Documents">
          {DOCS.map((d) => (
            <button
              key={d.name}
              type="button"
              onClick={() => {
                setName(d.name);
                window.scrollTo({ top: 0 });
              }}
              className={cn(
                "rounded-md px-3 py-1.5 text-left text-sm font-medium transition-colors",
                name === d.name ? "bg-foreground text-background" : "text-muted-foreground hover:bg-muted hover:text-foreground",
              )}
            >
              {d.label}
            </button>
          ))}
        </nav>
        <PublishedSites />
        {headings.length > 1 && (
          <nav aria-label="Table of contents" className="hidden border-t pt-3 lg:block">
            <p className="mb-2 text-[11px] tracking-wide text-muted-foreground uppercase">On this page</p>
            <ul className="space-y-1 text-sm">
              {headings
                .filter((h) => h.level > 1)
                .map((h, i) => (
                  <li key={`${h.id}-${i}`} className={cn(h.level === 3 && "pl-3 text-xs")}>
                    <a href={`#${h.id}`} className="block truncate text-muted-foreground hover:text-foreground" title={h.text}>
                      {h.text}
                    </a>
                  </li>
                ))}
            </ul>
          </nav>
        )}
      </aside>

      <div className="min-w-0 rounded-xl bg-background p-6 ring-1 ring-foreground/10">
        {query.error ? (
          <QueryError error={query.error} />
        ) : !query.data ? (
          <Skeleton className="h-[60vh]" />
        ) : (
          <>
            <p className="mb-4 font-mono text-xs text-muted-foreground">{query.data.path}</p>
            <Markdown text={query.data.markdown} />
          </>
        )}
      </div>
    </div>
  );
}
