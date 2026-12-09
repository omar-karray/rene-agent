"use client";

import { useInfiniteQuery } from "@tanstack/react-query";
import { X } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { ObjectKey } from "@/components/object-key";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { parseKey } from "@/lib/keys";
import { cn } from "@/lib/utils";
import { api, runHref, type ActivityActor, type ActivityEvent, type ActivityFilters } from "../_lib/api";
import { QueryError } from "../_components/status";

/*
 * The activity feed (René v2 P4, ADR-064): what happened and who did it, newest first, from `activity_event`.
 * Filters by person, type and day go to the API (`GET /console/activity`); « Load more » follows its cursor.
 * Everything here is written by code: counts and details, typed keys, never customer text.
 */

const ALL = "__all__"; // a Select item needs a non-empty value
const NO_FILTERS: ActivityFilters = { username: null, type: null, since: null, until: null };

const ACTOR_STYLE: Record<ActivityActor, string> = {
  po: "border-foreground/30 text-foreground",
  rene: "border-ai/40 text-ai", // a proposal of René's the PO accepted
  pipeline: "border-border text-muted-foreground",
  system: "border-dashed border-border text-muted-foreground",
};

const TIME = new Intl.DateTimeFormat(undefined, {
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
});

/** A value of `data` in one short line: numbers and strings as they are, a dict as « k v, k v », a list joined. */
function compact(value: unknown): string {
  if (value === null || value === undefined) return "–";
  if (Array.isArray(value)) return value.map(compact).join(", ");
  if (typeof value === "object") {
    return Object.entries(value as Record<string, unknown>)
      .map(([k, v]) => `${k} ${compact(v)}`)
      .join(", ");
  }
  return String(value);
}

/** A typed key as its chip; a run's opens its view on the Runs page. */
function RefChip({ text }: { text: string }) {
  const key = parseKey(text);
  if (!key) return <span className="font-mono text-xs text-muted-foreground">{text}</span>;
  const chip = <ObjectKey type={key.type} label={text} className="text-xs" />;
  if (key.type !== "run") return chip;
  return (
    <Link href={runHref(key.id)} className="rounded-sm underline-offset-2 outline-none hover:underline focus-visible:ring-2 focus-visible:ring-ring">
      {chip}
    </Link>
  );
}

function Data({ data }: { data: Record<string, unknown> }) {
  const entries = Object.entries(data);
  if (entries.length === 0) return null;
  return (
    <dl className="flex flex-wrap gap-x-3 gap-y-0.5 font-mono text-xs text-muted-foreground">
      {entries.map(([k, v]) => (
        <div key={k} className="flex min-w-0 gap-1">
          <dt>{k}:</dt>
          <dd className="truncate text-foreground/80" title={compact(v)}>
            {compact(v)}
          </dd>
        </div>
      ))}
    </dl>
  );
}

function Row({ event }: { event: ActivityEvent }) {
  return (
    <li className="grid gap-x-4 gap-y-1 px-3 py-2 md:grid-cols-[11rem_8rem_5.5rem_10rem_minmax(0,1fr)]">
      <time dateTime={event.at} className="font-mono text-xs tabular-nums text-muted-foreground">
        {TIME.format(new Date(event.at))}
      </time>
      <span className="truncate text-sm" title={event.username}>
        {event.username}
      </span>
      <span>
        <Badge variant="outline" className={cn("font-mono", ACTOR_STYLE[event.actor])}>
          {event.actor}
        </Badge>
      </span>
      <span className="font-mono text-xs">{event.type}</span>
      <div className="min-w-0 space-y-0.5">
        {event.refs.length > 0 && (
          <div className="flex flex-wrap gap-x-2 gap-y-0.5">
            {event.refs.map((r) => (
              <RefChip key={r} text={r} />
            ))}
          </div>
        )}
        <Data data={event.data} />
      </div>
    </li>
  );
}

/** One filter as a Select whose first item clears it. */
function Choice({
  label,
  value,
  options,
  none,
  onChange,
}: {
  label: string;
  value: string | null;
  options: readonly string[];
  none: string;
  onChange: (value: string | null) => void;
}) {
  return (
    <label className="flex flex-col gap-1 text-xs text-muted-foreground">
      {label}
      <Select value={value ?? ALL} onValueChange={(v) => onChange(v === ALL ? null : v)}>
        <SelectTrigger size="sm" className="min-w-40 font-mono text-foreground">
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value={ALL}>{none}</SelectItem>
          {options.map((o) => (
            <SelectItem key={o} value={o} className="font-mono">
              {o}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </label>
  );
}

function Day({ label, value, onChange }: { label: string; value: string | null; onChange: (value: string | null) => void }) {
  return (
    <label className="flex flex-col gap-1 text-xs text-muted-foreground">
      {label}
      <Input
        type="date"
        value={value ?? ""}
        onChange={(e) => onChange(e.target.value || null)}
        className="h-7 w-40 font-mono text-foreground"
      />
    </label>
  );
}

export function ActivityFeed() {
  const [filters, setFilters] = useState<ActivityFilters>(NO_FILTERS);
  const feed = useInfiniteQuery({
    queryKey: ["activity", filters],
    queryFn: ({ pageParam }) => api.activity(filters, pageParam),
    initialPageParam: null as number | null,
    getNextPageParam: (last) => last.next_before,
  });
  const set = (patch: Partial<ActivityFilters>) => setFilters((f) => ({ ...f, ...patch }));
  const first = feed.data?.pages[0];
  const events = feed.data?.pages.flatMap((p) => p.events) ?? [];
  const filtered = Object.values(filters).some((v) => v !== null);

  return (
    <div className="space-y-4">
      <div className="space-y-1">
        <h1 className="text-xl font-semibold tracking-tight">Activity</h1>
        <p className="text-sm text-muted-foreground">
          What happened and who did it, newest first: runs, ingests, rankings, the PO&apos;s changes, approvals and pushes,
          settings. Written by code in the same transaction as each fact; <code className="font-mono text-xs">local</code>{" "}
          is the person without a sign-in gate.
        </p>
      </div>

      <div className="flex flex-wrap items-end gap-3">
        <Choice
          label="Person"
          value={filters.username}
          options={first?.usernames ?? []}
          none="Everyone"
          onChange={(username) => set({ username })}
        />
        <Choice label="Type" value={filters.type} options={first?.types ?? []} none="All types" onChange={(type) => set({ type })} />
        <Day label="From" value={filters.since} onChange={(since) => set({ since })} />
        <Day label="To" value={filters.until} onChange={(until) => set({ until })} />
        {filtered && (
          <Button variant="ghost" size="sm" onClick={() => setFilters(NO_FILTERS)}>
            <X aria-hidden /> Clear
          </Button>
        )}
      </div>

      {feed.error && !feed.isFetchNextPageError ? (
        <QueryError error={feed.error} />
      ) : feed.isPending ? (
        <Skeleton className="h-[60vh]" />
      ) : events.length === 0 ? (
        <p className="text-sm text-muted-foreground">{filtered ? "No event matches these filters." : "No activity yet."}</p>
      ) : (
        <>
          <ul className="divide-y rounded-lg border">
            {events.map((e) => (
              <Row key={e.id} event={e} />
            ))}
          </ul>
          {feed.isFetchNextPageError && <QueryError error={feed.error} />}
          {feed.hasNextPage && (
            <Button variant="outline" size="sm" onClick={() => feed.fetchNextPage()} disabled={feed.isFetchingNextPage}>
              {feed.isFetchingNextPage ? "Loading…" : "Load more"}
            </Button>
          )}
        </>
      )}
    </div>
  );
}
