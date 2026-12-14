"use client";

import { useEffect, useState, type ReactNode, type Ref } from "react";
import { Search, SlidersHorizontal, X } from "lucide-react";
import { useT } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { formatKey } from "@/lib/keys";
import {
  CHECK_FILTERS,
  ITEM_KINDS,
  NO_REVIEW_FILTERS,
  STORY_VIEWS,
  filterChips,
  toggledValue,
  withoutChip,
  type BatchFilter,
  type FilterChip,
  type FilterFacets,
  type ListView,
  type ReviewFilters,
} from "@/lib/stories";
import { cn } from "@/lib/utils";

/*
 * The list's filters in Flux's look (design-2/stories/spec.md, item 1): the view bar with its counts, the search, the
 * « Filtres » menu (Type, Demande, Contrôles, Lot, each value with its count) and the chips of what is applied, each
 * removable. Every count is code's, on the rows the API gave (lib/stories.ts); filtering runs in the browser.
 */

const SEARCH_DELAY_MS = 200;

type OnFilters = (change: (filters: ReviewFilters) => ReviewFilters) => void;

/** The views as a segmented bar, each with its count (« – » while the list loads). */
export function ViewBar({
  view,
  onView,
  counts,
}: {
  view: ListView;
  onView: (view: ListView) => void;
  counts: Record<ListView, number> | undefined;
}) {
  const t = useT();
  const v = t.stories.views;
  return (
    <div role="group" aria-label={v.label} className="inline-flex max-w-full shrink-0 self-start overflow-x-auto rounded-lg border bg-muted/60 p-0.5 scroll-thin">
      {STORY_VIEWS.map((name) => {
        const on = view === name;
        const n = counts?.[name];
        return (
          <button
            key={name}
            type="button"
            aria-pressed={on}
            aria-label={n === undefined ? v.names[name] : v.count(v.names[name], n)}
            onClick={() => onView(name)}
            className={cn(
              "inline-flex h-7 shrink-0 items-center gap-1.5 rounded-md px-2.5 text-xs font-medium whitespace-nowrap transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring/50",
              on ? "bg-background text-foreground shadow-xs" : "text-muted-foreground hover:text-foreground",
            )}
          >
            {v.names[name]}
            <span aria-hidden className={cn("font-mono text-[11px] tabular-nums", on ? "text-muted-foreground" : "opacity-80")}>
              {n ?? "–"}
            </span>
          </button>
        );
      })}
    </div>
  );
}

/** The search box: the text applies a beat after typing stops; « Effacer les filtres » from outside empties it. */
export function SearchBox({ q, onFilters, inputRef }: { q: string; onFilters: OnFilters; inputRef?: Ref<HTMLInputElement> }) {
  const t = useT();
  const s = t.stories.search;
  const [text, setText] = useState(q);
  const [shownQ, setShownQ] = useState(q);
  // The filters were reset from outside: the box follows (React's derived-state pattern).
  if (q !== shownQ) {
    setShownQ(q);
    setText(q);
  }
  useEffect(() => {
    const timer = setTimeout(() => onFilters((f) => (f.q === text ? f : { ...f, q: text })), SEARCH_DELAY_MS);
    return () => clearTimeout(timer);
  }, [text, onFilters]);
  return (
    <label className="relative min-w-32 flex-1">
      <span className="sr-only">{s.label}</span>
      <Search aria-hidden className="pointer-events-none absolute top-1/2 left-2.5 size-3.5 -translate-y-1/2 text-muted-foreground" />
      <Input
        ref={inputRef}
        type="search"
        value={text}
        onChange={(e) => setText(e.target.value)}
        placeholder={s.placeholder}
        className="h-8 pl-8 @max-[25rem]/list:placeholder:text-transparent"
      />
      {text === "" && (
        <span
          aria-hidden
          className="pointer-events-none absolute top-1/2 left-8 hidden -translate-y-1/2 text-sm text-muted-foreground @max-[25rem]/list:block"
        >
          {s.short}
        </span>
      )}
    </label>
  );
}

/** « Filtres »: the menu under its button, a badge counting what is applied. */
export function FiltersButton({
  filters,
  onFilters,
  facets,
}: {
  filters: ReviewFilters;
  onFilters: OnFilters;
  facets: FilterFacets | undefined;
}) {
  const t = useT();
  const f = t.stories.filters;
  const n = filterChips(filters).length;
  return (
    <Popover>
      <PopoverTrigger asChild>
        <Button variant="outline" size="sm" className="h-8" aria-label={n ? f.active(n) : f.button}>
          <SlidersHorizontal aria-hidden />
          {f.button}
          {n > 0 && (
            <span aria-hidden className="inline-flex size-4 items-center justify-center rounded-full bg-foreground font-mono text-[10px] text-background tabular-nums">
              {n}
            </span>
          )}
        </Button>
      </PopoverTrigger>
      <PopoverContent
        align="end"
        collisionPadding={12}
        className="flex max-h-(--radix-popover-content-available-height) w-80 flex-col overflow-hidden p-0"
      >
        <div className="flex h-10 shrink-0 items-center justify-between border-b px-3">
          <span className="text-sm font-medium">{f.button}</span>
          <button
            type="button"
            disabled={n === 0}
            onClick={() => onFilters((c) => ({ ...NO_REVIEW_FILTERS, q: c.q }))}
            className="text-xs text-muted-foreground underline-offset-4 outline-none hover:text-foreground hover:underline focus-visible:ring-2 focus-visible:ring-ring/50 disabled:opacity-50 disabled:hover:no-underline"
          >
            {f.clearAll}
          </button>
        </div>
        <div className="scroll-thin flex-1 overflow-y-auto p-1">
          <Section title={f.sections.kind}>
            {ITEM_KINDS.map((kind) => (
              <Option
                key={kind}
                label={f.kinds[kind]}
                count={facets?.kinds[kind]}
                checked={filters.kinds.includes(kind)}
                onToggle={() => onFilters((c) => ({ ...c, kinds: toggledValue(c.kinds, kind) }))}
              />
            ))}
          </Section>
          <Section title={f.sections.request}>
            {(facets?.requests ?? []).map((request) => (
              <Option
                key={request.id}
                label={`${formatKey("request", request.id)} ${request.title ?? ""}`}
                count={request.n}
                checked={filters.requests.includes(request.id)}
                onToggle={() => onFilters((c) => ({ ...c, requests: toggledValue(c.requests, request.id) }))}
              />
            ))}
          </Section>
          <Section title={f.sections.checks}>
            {CHECK_FILTERS.map((check) => (
              <Option
                key={check}
                label={f.checks[check]}
                count={facets?.checks[check]}
                checked={filters.checks.includes(check)}
                onToggle={() => onFilters((c) => ({ ...c, checks: toggledValue(c.checks, check) }))}
              />
            ))}
          </Section>
          <Section title={f.sections.batch} last>
            {(facets?.batches ?? []).map(({ batch, n: count }) => (
              <Option
                key={String(batch)}
                label={batchLabel(batch, f.alone)}
                count={count}
                checked={filters.batches.includes(batch)}
                onToggle={() => onFilters((c) => ({ ...c, batches: toggledValue(c.batches, batch) }))}
              />
            ))}
          </Section>
        </div>
      </PopoverContent>
    </Popover>
  );
}

function batchLabel(batch: BatchFilter, alone: string): string {
  return batch === "alone" ? alone : formatKey("run", batch);
}

function Section({ title, last = false, children }: { title: string; last?: boolean; children: ReactNode }) {
  return (
    <section className={cn("py-1", !last && "border-b")}>
      <h3 className="px-2 pt-1.5 pb-1 text-[11px] font-medium tracking-wide text-muted-foreground uppercase">{title}</h3>
      {children}
    </section>
  );
}

function Option({
  label,
  count,
  checked,
  onToggle,
}: {
  label: string;
  count?: number;
  checked: boolean;
  onToggle: () => void;
}) {
  return (
    <label className="flex h-[30px] cursor-pointer items-center gap-2 rounded-md px-2 text-[13px] hover:bg-muted/60">
      <Checkbox checked={checked} onCheckedChange={onToggle} />
      <span className="min-w-0 flex-1 truncate" lang="fr">
        {label}
      </span>
      {count !== undefined && <span className="font-mono text-[11px] text-muted-foreground tabular-nums">{count}</span>}
    </label>
  );
}

/** What is applied, as chips (« Type : Fiches de bug × »), then « Effacer les filtres ». Nothing when nothing is. */
export function AppliedFilters({ filters, onFilters }: { filters: ReviewFilters; onFilters: OnFilters }) {
  const t = useT();
  const f = t.stories.filters;
  const chips = filterChips(filters);
  if (chips.length === 0) return null;
  return (
    <div className="flex flex-wrap items-center gap-1.5">
      {chips.map((chip) => {
        const { field, value } = chipWords(chip, t);
        const label = `${field} ${value}`;
        return (
          <span
            key={`${chip.field}:${String(chip.value)}`}
            className="inline-flex h-6 items-center gap-1 rounded-md border bg-muted/60 pr-0.5 pl-2 text-xs text-muted-foreground"
          >
            {field} <span className="font-medium text-foreground">{value}</span>
            <button
              type="button"
              aria-label={f.remove(label)}
              title={f.remove(label)}
              onClick={() => onFilters((c) => withoutChip(c, chip))}
              className="rounded p-0.5 outline-none hover:bg-background hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring/50"
            >
              <X aria-hidden className="size-3" />
            </button>
          </span>
        );
      })}
      <button
        type="button"
        onClick={() => onFilters((c) => ({ ...NO_REVIEW_FILTERS, q: c.q }))}
        className="px-1 text-xs text-muted-foreground underline-offset-4 hover:text-foreground hover:underline"
      >
        {f.clear}
      </button>
    </div>
  );
}

function chipWords(chip: FilterChip, t: ReturnType<typeof useT>): { field: string; value: string } {
  const f = t.stories.filters;
  switch (chip.field) {
    case "kind":
      return { field: f.fields.kind, value: f.kinds[chip.value] };
    case "request":
      return { field: f.fields.request, value: formatKey("request", chip.value) };
    case "check":
      return { field: f.fields.check, value: f.checks[chip.value] };
    case "batch":
      return { field: f.fields.batch, value: batchLabel(chip.value, f.alone) };
  }
}
