"use client";

import { useEffect, useState, type Dispatch, type ReactNode, type Ref, type SetStateAction } from "react";
import { Search, SlidersHorizontal, X } from "lucide-react";
import { useT } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { PERIODS, type FeedCounts, type FeedFilters, type Period } from "@/lib/flux";
import {
  ANALYSIS_STATES,
  FEED_VIEWS,
  LEAD_KINDS,
  chipsOf,
  clearFilters,
  toggled,
  toggledSide,
  withoutChip,
  type Chip,
  type FeedView,
  type KindFilter,
} from "@/lib/flux-inbox";
import { CHANNELS, FEEDBACK_KINDS, SEGMENTS } from "@/lib/product";
import { cn } from "@/lib/utils";
import { ChannelIcon } from "./channel-icon";

/*
 * The feed's filters as an inbox's (design-2/flux/spec.md § 3, F1 the owner's default): the view bar with its counts,
 * the search, the « Filtres » menu (René's state, channel, type, period, segment, links; each value with its count),
 * and the chips of what is applied, each removable. Every count is the API's (`GET /feed/counts`, SQL), never the
 * rows counted here.
 */

const SEARCH_DELAY_MS = 300;

type FiltersProps = { filters: FeedFilters; onFilters: Dispatch<SetStateAction<FeedFilters>> };

/** The quick views as a segmented bar (the two-pane tabs' look), each with its count. */
export function ViewBar({ filters, onFilters, counts }: FiltersProps & { counts: FeedCounts | undefined }) {
  const t = useT();
  const v = t.flux.inbox.views;
  return (
    <div role="group" aria-label={v.label} className="inline-flex max-w-full shrink-0 self-start overflow-x-auto rounded-lg border bg-muted/60 p-0.5 scroll-thin">
      {FEED_VIEWS.map((view) => {
        const on = filters.view === view;
        const n = counts?.views[view];
        return (
          <button
            key={view}
            type="button"
            aria-pressed={on}
            aria-label={n === undefined ? v.names[view] : v.count(v.names[view], n)}
            onClick={() => onFilters((c) => ({ ...c, view }))}
            className={cn(
              "inline-flex h-7 shrink-0 items-center gap-1.5 rounded-md px-2.5 text-xs font-medium whitespace-nowrap transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring/50",
              on ? "bg-background text-foreground shadow-xs" : "text-muted-foreground hover:text-foreground",
            )}
          >
            {v.names[view]}
            <span aria-hidden className={cn("font-mono text-[11px] tabular-nums", on ? "text-muted-foreground" : "opacity-80")}>
              {n ?? "·"}
            </span>
          </button>
        );
      })}
    </div>
  );
}

/** The search box: the text is sent a beat after typing stops; « Effacer les filtres » from outside empties it. */
export function SearchBox({ filters, onFilters, inputRef }: FiltersProps & { inputRef?: Ref<HTMLInputElement> }) {
  const t = useT();
  const f = t.flux.feed;
  const [q, setQ] = useState(filters.q);
  const [shownQ, setShownQ] = useState(filters.q);
  // The filters were reset from outside: the box follows (React's derived-state pattern).
  if (filters.q !== shownQ) {
    setShownQ(filters.q);
    setQ(filters.q);
  }
  useEffect(() => {
    const timer = setTimeout(() => onFilters((current) => (current.q === q ? current : { ...current, q })), SEARCH_DELAY_MS);
    return () => clearTimeout(timer);
  }, [q, onFilters]);
  return (
    <label className="relative min-w-40 flex-1">
      <span className="sr-only">{f.search}</span>
      <Search aria-hidden className="pointer-events-none absolute top-1/2 left-2.5 size-3.5 -translate-y-1/2 text-muted-foreground" />
      <Input
        ref={inputRef}
        type="search"
        value={q}
        onChange={(e) => setQ(e.target.value)}
        placeholder={f.searchPlaceholder}
        className="h-8 pl-8"
      />
    </label>
  );
}

/** « Filtres »: the menu under its button, a badge counting what is applied. */
export function FiltersButton({ filters, onFilters, counts }: FiltersProps & { counts: FeedCounts | undefined }) {
  const t = useT();
  const i = t.flux.inbox;
  const n = chipsOf(filters).length;
  return (
    <Popover>
      <PopoverTrigger asChild>
        <Button variant="outline" size="sm" className="h-8" aria-label={n ? i.filtersActive(n) : i.filters}>
          <SlidersHorizontal aria-hidden />
          {i.filters}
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
        <FiltersMenu filters={filters} onFilters={onFilters} counts={counts} />
      </PopoverContent>
    </Popover>
  );
}

function FiltersMenu({ filters, onFilters, counts }: FiltersProps & { counts: FeedCounts | undefined }) {
  const t = useT();
  const i = t.flux.inbox;
  const facets = counts?.facets;
  const set = (change: (f: FeedFilters) => FeedFilters) => onFilters((c) => change(c));
  // The kinds the boards list (feature, bug, mixed), then any other kind some feedback carries or the PO checked.
  const kinds: KindFilter[] = [
    ...LEAD_KINDS,
    ...FEEDBACK_KINDS.filter((k) => !LEAD_KINDS.includes(k) && ((facets?.kind[k] ?? 0) > 0 || filters.kinds.includes(k))),
  ];
  return (
    <>
      <div className="flex h-10 shrink-0 items-center justify-between border-b px-3">
        <span className="text-sm font-medium">{i.filters}</span>
        <button
          type="button"
          disabled={chipsOf(filters).length === 0}
          onClick={() => onFilters((c) => ({ ...clearFilters(c), q: c.q, backlogItem: c.backlogItem }))}
          className="text-xs text-muted-foreground underline-offset-4 outline-none hover:text-foreground hover:underline focus-visible:ring-2 focus-visible:ring-ring/50 disabled:opacity-50 disabled:hover:no-underline"
        >
          {i.clearAll}
        </button>
      </div>
      <div className="scroll-thin flex-1 overflow-y-auto p-1">
        <Section title={i.sections.analysis}>
          {ANALYSIS_STATES.map((s) => (
            <Option
              key={s}
              label={i.states[s]}
              count={facets?.analysis[s]}
              checked={filters.analysis.includes(s)}
              onToggle={() => set((f) => ({ ...f, analysis: toggled(f.analysis, s) }))}
            />
          ))}
        </Section>
        <Section title={i.sections.channel}>
          {CHANNELS.map((c) => (
            <Option
              key={c}
              label={t.common.channels[c]}
              icon={<ChannelIcon channel={c} className="size-3 text-muted-foreground" />}
              count={facets?.channel[c]}
              checked={filters.channels.includes(c)}
              onToggle={() => set((f) => ({ ...f, channels: toggled(f.channels, c) }))}
            />
          ))}
        </Section>
        <Section title={i.sections.kind}>
          {kinds.map((k) => (
            <Option
              key={k}
              label={k === "mixed" ? i.mixed : t.feedback.kinds[k]}
              count={facets?.kind[k]}
              checked={filters.kinds.includes(k)}
              onToggle={() => set((f) => ({ ...f, kinds: toggled(f.kinds, k) }))}
            />
          ))}
        </Section>
        <Section title={i.sections.period}>
          <div role="radiogroup" aria-label={i.sections.period}>
            {[null, ...PERIODS].map((days) => (
              <Option
                key={days ?? "all"}
                radio
                label={days === null ? t.flux.feed.allTime : t.flux.feed.lastDays(days)}
                checked={filters.days === days}
                onToggle={() => set((f) => ({ ...f, days: days as Period | null }))}
              />
            ))}
          </div>
        </Section>
        <Section title={i.sections.account}>
          {SEGMENTS.map((s) => (
            <Option
              key={s}
              label={t.common.segments[s]}
              count={facets?.segment[s]}
              checked={filters.segments.includes(s)}
              onToggle={() => set((f) => ({ ...f, segments: toggled(f.segments, s) }))}
            />
          ))}
        </Section>
        <Section title={i.sections.link} last>
          <Option
            label={i.linked}
            count={facets?.linked.true}
            checked={filters.linked === true}
            onToggle={() => set((f) => ({ ...f, linked: toggledSide(f.linked, true) }))}
          />
          <Option
            label={i.unlinked}
            count={facets?.linked.false}
            checked={filters.linked === false}
            onToggle={() => set((f) => ({ ...f, linked: toggledSide(f.linked, false) }))}
          />
          <Option
            label={i.inPlane}
            count={facets?.in_plane.true}
            checked={filters.inPlane === true}
            onToggle={() => set((f) => ({ ...f, inPlane: toggledSide(f.inPlane, true) }))}
          />
          <Option
            label={i.notInPlane}
            count={facets?.in_plane.false}
            checked={filters.inPlane === false}
            onToggle={() => set((f) => ({ ...f, inPlane: toggledSide(f.inPlane, false) }))}
          />
          <Option
            label={i.s1}
            count={facets?.s1}
            checked={filters.s1}
            onToggle={() => set((f) => ({ ...f, s1: !f.s1 }))}
          />
        </Section>
      </div>
    </>
  );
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
  icon,
  radio = false,
}: {
  label: string;
  count?: number;
  checked: boolean;
  onToggle: () => void;
  icon?: ReactNode;
  radio?: boolean;
}) {
  return (
    <label className="flex h-[30px] cursor-pointer items-center gap-2 rounded-md px-2 text-[13px] hover:bg-muted/60">
      {radio ? (
        <input
          type="radio"
          checked={checked}
          onChange={onToggle}
          className="size-3.5 shrink-0 accent-foreground"
        />
      ) : (
        <Checkbox checked={checked} onCheckedChange={onToggle} />
      )}
      {icon}
      <span className="min-w-0 flex-1 truncate">{label}</span>
      {count !== undefined && <span className="font-mono text-[11px] text-muted-foreground tabular-nums">{count}</span>}
    </label>
  );
}

/** What is applied, as chips (« Canal : E-mail × »), then « Effacer les filtres ». Nothing when nothing is. */
export function AppliedFilters({ filters, onFilters }: FiltersProps) {
  const t = useT();
  const i = t.flux.inbox;
  const chips = chipsOf(filters);
  if (chips.length === 0) return null;
  return (
    <div className="flex flex-wrap items-center gap-1.5">
      {chips.map((chip) => {
        const { field, value } = chipWords(chip, t);
        const label = `${i.appliedField(field)} ${value}`;
        return (
          <span
            key={`${chip.field}:${String(chip.value)}`}
            className="inline-flex h-6 items-center gap-1 rounded-md border bg-muted/60 pr-0.5 pl-2 text-xs text-muted-foreground"
          >
            {i.appliedField(field)} <span className="font-medium text-foreground">{value}</span>
            <button
              type="button"
              aria-label={i.remove(label)}
              title={i.remove(label)}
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
        onClick={() => onFilters((c) => ({ ...clearFilters(c), q: c.q, backlogItem: c.backlogItem }))}
        className="px-1 text-xs text-muted-foreground underline-offset-4 hover:text-foreground hover:underline"
      >
        {t.flux.feed.clearFilters}
      </button>
    </div>
  );
}

/** A chip's field and value, in the dictionary's words. */
function chipWords(chip: Chip, t: ReturnType<typeof useT>): { field: string; value: string } {
  const i = t.flux.inbox;
  switch (chip.field) {
    case "channel":
      return { field: i.fields.channel, value: t.common.channels[chip.value] };
    case "kind":
      return { field: i.fields.kind, value: chip.value === "mixed" ? i.mixed : t.feedback.kinds[chip.value] };
    case "analysis":
      return { field: i.fields.analysis, value: i.states[chip.value] };
    case "segment":
      return { field: i.fields.segment, value: t.common.segments[chip.value] };
    case "period":
      return { field: i.fields.period, value: t.flux.feed.lastDays(chip.value) };
    case "linked":
      return { field: i.fields.link, value: chip.value ? i.linked : i.unlinked };
    case "inPlane":
      return { field: i.fields.link, value: chip.value ? i.inPlane : i.notInPlane };
    case "s1":
      return { field: i.fields.link, value: i.s1 };
  }
}

/** The view a narrow rail folds into: one menu, « Vue : Tous · 612 ». */
export function viewLabel(view: FeedView, counts: FeedCounts | undefined, t: ReturnType<typeof useT>): string {
  const v = t.flux.inbox.views;
  const n = counts?.views[view];
  return n === undefined ? v.names[view] : v.pick(v.names[view], n);
}
