"use client";

import { useState } from "react";
import { Search, X } from "lucide-react";
import { useLocale } from "@/components/locale";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { DICTIONARIES } from "@/lib/i18n/locale";
import { countByKind, filterRequests, KIND_FILTERS, kindFilterOf, type KindFilter } from "@/lib/requests";
import { useRequests } from "../_components/catalog";
import { ErrorNote } from "../_components/error-note";
import { Num, PageHeader } from "../_components/text";
import { OnUrlParam, replaceUrlParam } from "../_components/url-param";
import { RequestTable, useJoins } from "./request-table";

/**
 * Demandes (/demandes, TU.7: « what needs exist? »): the catalogue of every request of the analysis, both kinds, one
 * compact row each (request-table.tsx). A filter by kind, in the address (`?kind=feature|bug`, none: all), and a
 * search over the titles and theme names; the order is code's (lib/requests.ts: the most accounts first). A row's
 * title opens the request's side panel (`?request=`), ↗ there its page (/demandes/[id]); its rank leads to
 * Priorisation, where the order is decided. Until TU.7 this address held the ranking: `/demandes?tab=…` redirects
 * there (next.config.ts).
 */
export function Catalogue() {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const c = t.catalogue;
  const [kind, setKind] = useState<KindFilter>("all");
  const [query, setQuery] = useState("");
  const requests = useRequests();
  const joins = useJoins();

  const choose = (next: KindFilter) => {
    setKind(next);
    replaceUrlParam("kind", next === "all" ? null : next);
  };
  const counts = requests.data ? countByKind(requests.data) : null;
  const shown = requests.data ? filterRequests(requests.data, kind, query, (id) => joins.themes.get(id)) : null;

  return (
    <div className="flex flex-col gap-6">
      <OnUrlParam name="kind" onValue={(value) => setKind(kindFilterOf(value))} />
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
            onChange={(e) => setQuery(e.target.value)}
            aria-label={c.search}
            placeholder={c.searchPlaceholder}
            className="pr-8 pl-8"
          />
          {query && (
            <button
              type="button"
              onClick={() => setQuery("")}
              aria-label={c.clearSearch}
              className="absolute top-1/2 right-2 -translate-y-1/2 rounded text-muted-foreground outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50"
            >
              <X className="size-3.5" aria-hidden />
            </button>
          )}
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
            {c.count(shown?.length ?? 0, requests.data.length)} · {c.order}
          </p>
          {shown && shown.length > 0 ? (
            <RequestTable requests={shown} joins={joins} t={t} />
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
