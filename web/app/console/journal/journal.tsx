"use client";

import { useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { useMemo, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { api, type JournalEntry } from "../_lib/api";
import { Markdown } from "../_components/markdown";
import { QueryError } from "../_components/status";

const SECTIONS: { key: "done" | "verified" | "dead_ends"; title: string }[] = [
  { key: "done", title: "What was done" },
  { key: "verified", title: "Verified" },
  { key: "dead_ends", title: "Dead ends" },
];

/** A cell of "–" or "-" in the journal table means "nothing to say". */
const isEmpty = (text: string) => !text.trim() || /^[–—-]$/.test(text.trim());

function Entry({ entry }: { entry: JournalEntry }) {
  return (
    <Card size="sm">
      <CardHeader>
        <CardTitle className="flex flex-wrap items-center gap-2">
          <Badge variant="secondary" className="font-mono">
            {entry.date}
          </Badge>
          <span>{entry.task}</span>
          <span className="ml-auto text-xs font-normal text-muted-foreground">{entry.who}</span>
        </CardTitle>
      </CardHeader>
      <CardContent className="grid gap-4 lg:grid-cols-[2fr_1fr_1fr]">
        {SECTIONS.map((s) => (
          <section key={s.key} className="min-w-0">
            <h3 className="mb-1 text-[11px] tracking-wide text-muted-foreground uppercase">{s.title}</h3>
            {isEmpty(entry[s.key]) ? (
              <p className="text-sm text-muted-foreground">–</p>
            ) : (
              <Markdown text={entry[s.key]} className="text-sm" />
            )}
          </section>
        ))}
      </CardContent>
    </Card>
  );
}

export function Journal() {
  const query = useQuery({ queryKey: ["journal"], queryFn: api.journal });
  const [search, setSearch] = useState("");

  // The file is append-only (oldest first): show the newest first.
  const entries = useMemo(() => [...(query.data ?? [])].reverse(), [query.data]);
  const visible = useMemo(() => {
    const needle = search.trim().toLowerCase();
    if (!needle) return entries;
    return entries.filter((e) =>
      [e.date, e.task, e.who, e.done, e.verified, e.dead_ends].some((field) => field.toLowerCase().includes(needle)),
    );
  }, [entries, search]);

  if (query.error) return <QueryError error={query.error} />;
  if (!query.data) return <Skeleton className="h-[70vh]" />;

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
        <div className="space-y-1">
          <h1 className="text-xl font-semibold tracking-tight">Journal</h1>
          <p className="text-sm text-muted-foreground">
            <code className="font-mono text-xs">docs/JOURNAL.md</code>, newest first. {visible.length} of{" "}
            {entries.length} entries.
          </p>
        </div>
        <div className="relative w-full md:w-80">
          <Search className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search task, text, who…"
            className="h-8 pl-8"
            aria-label="Search the journal"
          />
        </div>
      </div>
      {visible.length === 0 && <p className="text-sm text-muted-foreground">Nothing matches.</p>}
      <div className="space-y-3">
        {visible.map((entry, i) => (
          <Entry key={`${entry.date}-${entry.task}-${i}`} entry={entry} />
        ))}
      </div>
    </div>
  );
}
