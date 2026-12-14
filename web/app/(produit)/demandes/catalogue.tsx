"use client";

import { useMemo, useState } from "react";
import { ArrowDownUp, Search, X } from "lucide-react";
import { useLocale } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { DICTIONARIES } from "@/lib/i18n/locale";
import type { Dictionary } from "@/lib/i18n/fr";
import {
  BACKLOG_FILTERS,
  countByKind,
  DEFAULT_SORT,
  firstDir,
  fold,
  KIND_FILTERS,
  kindFilterOf,
  narrowed,
  NO_REQUEST_FILTERS,
  selectRequests,
  SEVERITY_FILTERS,
  SORT_KEYS,
  STORY_FILTERS,
  type BacklogFilter,
  type KindFilter,
  type RequestFacts,
  type RequestFilters,
  type RequestSort,
  type SeverityFilter,
  type SortKey,
  type StoryFilter,
} from "@/lib/requests";
import { useRequests } from "../_components/catalog";
import { ErrorNote } from "../_components/error-note";
import { Num, PageHeader } from "../_components/text";
import { OnUrlParam, replaceUrlParam } from "../_components/url-param";
import { RequestCards, useRequestView, ViewSwitch } from "./request-cards";
import { useRequestDrafts, type RequestDraft } from "./request-live";
import { RequestTable, useJoins, type Joins } from "./request-table";

/**
 * Demandes (/demandes, TU.7: « what needs exist? »): the catalogue of every request of the analysis, both kinds, one
 * compact row each (request-table.tsx). A filter by kind, in the address (`?kind=feature|bug`, none: all), a search
 * over the titles and theme names, and filters by theme, backlog state, stories and (bugs) severity; the headers sort
 * by title, accounts, feedback and rank (lib/requests.ts, pure; the default: the most accounts first). A row's
 * title opens the request's side panel (`?request=`), ↗ there its page (/demandes/[id]); its rank leads to
 * Priorisation, where the order is decided. Until TU.7 this address held the ranking: `/demandes?tab=…` redirects
 * there (next.config.ts).
 */
const NO_DRAFTS: readonly RequestDraft[] = [];

export function Catalogue() {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const c = t.catalogue;
  const [filters, setFilters] = useState<RequestFilters>(NO_REQUEST_FILTERS);
  const [sort, setSort] = useState<RequestSort>(DEFAULT_SORT);
  const [view, setView] = useRequestView("po-copilot.demandes.view.v1");
  const requests = useRequests();
  const joins = useJoins();
  const facts = useMemo(() => factsOf(joins), [joins]);
  const { kind, query } = filters;
  const set = (patch: Partial<RequestFilters>) => setFilters((current) => ({ ...current, ...patch }));

  const choose = (next: KindFilter) => {
    // A severity belongs to bugs: leaving the bugs drops it.
    set(next === "bug" ? { kind: next } : { kind: next, severity: "all" });
    replaceUrlParam("kind", next === "all" ? null : next);
  };
  const sortBy = (key: SortKey) =>
    setSort((current) =>
      current.key === key ? { key, dir: current.dir === "asc" ? "desc" : "asc" } : { key, dir: firstDir(key) },
    );
  const counts = requests.data ? countByKind(requests.data) : null;
  const shown = requests.data ? selectRequests(requests.data, filters, sort, facts) : null;
  // The requests René writes now (R7): first in the grid or the list, unless the PO narrowed it (a draft has no theme,
  // no backlog state, no story yet: no filter would keep it).
  const writing = useRequestDrafts(requests.data);
  const drafts = narrowed(filters) || kind !== "all" ? NO_DRAFTS : writing;

  return (
    <div className="flex flex-col gap-6">
      <OnUrlParam name="kind" onValue={(value) => set({ kind: kindFilterOf(value) })} />
      <PageHeader title={t.screens.demandes.title} subtitle={t.screens.demandes.subtitle} />
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Tabs value={kind} onValueChange={(value) => choose(kindFilterOf(value))}>
          <TabsList variant="line" aria-label={c.kinds.label}>
            {KIND_FILTERS.map((k) => (
              <TabsTrigger key={k} value={k}>
                {c.kinds[k]}
                {counts && <Num className="text-xs text-muted-foreground">{counts[k]}</Num>}
              </TabsTrigger>
            ))}
          </TabsList>
        </Tabs>
        <div className="relative w-full max-w-72">
          <Search
            aria-hidden
            className="pointer-events-none absolute top-1/2 left-2.5 size-3.5 -translate-y-1/2 text-muted-foreground"
          />
          <Input
            type="search"
            value={query}
            onChange={(e) => set({ query: e.target.value })}
            aria-label={c.search}
            placeholder={c.searchPlaceholder}
            className="pr-8 pl-8"
          />
          {query && (
            <button
              type="button"
              onClick={() => set({ query: "" })}
              aria-label={c.clearSearch}
              className="absolute top-1/2 right-2 -translate-y-1/2 rounded text-muted-foreground outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50"
            >
              <X className="size-3.5" aria-hidden />
            </button>
          )}
        </div>
      </div>

      <div className="-mt-2 flex flex-wrap items-center justify-between gap-x-6 gap-y-2">
        <FilterBar
          filters={filters}
          set={set}
          joins={joins}
          t={t}
          onReset={() => setFilters({ ...NO_REQUEST_FILTERS, kind })}
        />
        <div className="flex items-center gap-2">
          {/* In the table the headers sort; the cards have this menu instead. */}
          {view === "cards" && <SortMenu sort={sort} onSort={setSort} t={t} />}
          <ViewSwitch view={view} onView={setView} t={t} />
        </div>
      </div>

      {requests.isPending ? (
        <Skeleton className="h-96 w-full rounded-xl" />
      ) : requests.isError ? (
        <ErrorNote error={requests.error} />
      ) : requests.data.length === 0 ? (
        <p className="rounded-xl border border-dashed bg-background p-5 text-sm text-muted-foreground">{c.empty}</p>
      ) : (
        <div className="flex flex-col gap-2">
          <p className="text-xs text-muted-foreground">
            {c.count(shown?.length ?? 0, requests.data.length)} · {c.sortedBy[sort.key]}
          </p>
          {shown && shown.length > 0 ? (
            view === "cards" ? (
              <RequestCards requests={shown} joins={joins} t={t} drafts={drafts} />
            ) : (
              <RequestTable requests={shown} joins={joins} t={t} sort={sort} onSort={sortBy} drafts={drafts} />
            )
          ) : (
            <p className="rounded-xl border border-dashed bg-background p-5 text-sm text-muted-foreground">
              {c.emptyFiltered}
            </p>
          )}
        </div>
      )}
    </div>
  );
}

/** What the filters and the sort read beyond a row, from the joins the table already loads. */
function factsOf(joins: Joins): RequestFacts {
  return {
    themeLabel: (id) => joins.themes.get(id),
    stories: (id) => {
      const stories = joins.stories.get(id) ?? [];
      return {
        count: stories.length,
        waiting: stories.some((s) => s.waiting),
        pushed: stories.some((s) => s.status === "pushed"),
      };
    },
    severity: (id) => joins.triage?.get(id)?.severity,
    rank: (id) => joins.ranks.get(id),
  };
}

const ALL = "all";
const NONE = "none";

/**
 * The filters under the tabs: theme (or « Hors thème »), backlog state, stories, and a bug's severity once the bugs
 * are picked; « Réinitialiser » when any is set (the kind keeps its tab).
 */
function FilterBar({
  filters,
  set,
  joins,
  t,
  onReset,
}: {
  filters: RequestFilters;
  set: (patch: Partial<RequestFilters>) => void;
  joins: Joins;
  t: Dictionary;
  onReset: () => void;
}) {
  const f = t.catalogue.filters;
  const themes = [...joins.themes].sort(([, a], [, b]) => fold(a).localeCompare(fold(b), "fr"));
  const themeValue = filters.theme === "all" ? ALL : filters.theme === "none" ? NONE : String(filters.theme);
  return (
    <div role="group" aria-label={f.label} className="flex flex-wrap items-center gap-2">
      <Select
        value={themeValue}
        onValueChange={(v) => set({ theme: v === ALL ? "all" : v === NONE ? "none" : Number(v) })}
      >
        <SelectTrigger size="sm" aria-label={f.theme} className="max-w-64">
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value={ALL}>{f.allThemes}</SelectItem>
          <SelectItem value={NONE}>{f.noTheme}</SelectItem>
          {themes.map(([id, label]) => (
            <SelectItem key={id} value={String(id)}>
              <span lang="fr">{label}</span>
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
      <Select value={filters.backlog} onValueChange={(v) => set({ backlog: v as BacklogFilter })}>
        <SelectTrigger size="sm" aria-label={f.backlog.label}>
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          {BACKLOG_FILTERS.map((value) => (
            <SelectItem key={value} value={value}>
              {f.backlog[value]}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
      <Select value={filters.stories} onValueChange={(v) => set({ stories: v as StoryFilter })}>
        <SelectTrigger size="sm" aria-label={f.stories.label}>
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          {STORY_FILTERS.map((value) => (
            <SelectItem key={value} value={value}>
              {f.stories[value]}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
      {filters.kind === "bug" && (
        <Select value={filters.severity} onValueChange={(v) => set({ severity: v as SeverityFilter })}>
          <SelectTrigger size="sm" aria-label={f.severity.label}>
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {SEVERITY_FILTERS.map((value) => (
              <SelectItem key={value} value={value}>
                {f.severity[value]}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      )}
      {narrowed({ ...filters, query: "" }) && (
        <Button variant="ghost" size="sm" onClick={onReset} className="text-muted-foreground">
          {f.reset}
        </Button>
      )}
    </div>
  );
}

/** The cards' sort: each column's first direction (most accounts, most feedback, rank n° 1 first, A → Z). */
function SortMenu({ sort, onSort, t }: { sort: RequestSort; onSort: (sort: RequestSort) => void; t: Dictionary }) {
  const o = t.catalogue.sortMenu;
  return (
    <Select value={sort.key} onValueChange={(v) => onSort({ key: v as SortKey, dir: firstDir(v as SortKey) })}>
      <SelectTrigger size="sm" aria-label={o.label}>
        <ArrowDownUp className="size-3.5 text-muted-foreground" aria-hidden />
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        {SORT_KEYS.map((key) => (
          <SelectItem key={key} value={key}>
            {o[key]}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}
