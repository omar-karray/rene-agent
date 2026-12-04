"use client";

import { useCallback, useState } from "react";
import { Play, RefreshCw } from "lucide-react";
import { useLocale } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES, formatDateTime, formatNumber } from "@/lib/i18n/locale";
import type { BugTriage, NotRanked, Ranking } from "@/lib/product";
import { cn } from "@/lib/utils";
import { AiChip } from "../_components/ai";
import { SeverityBadge, TriageFacts, useTriage } from "../_components/bug-triage";
import { ErrorNote } from "../_components/error-note";
import { PageHeader, SectionLabel } from "../_components/text";
import { OnUrlId } from "../_components/url-param";
import { CapacityInput } from "./capacity-input";
import { FrameworkTabs, type FrameworkShared } from "./framework-tabs";
import { LensExplainer, useStrategy } from "./lens-explainer";
import { PrioritizeProgress, usePrioritizeRun } from "./prioritize-run";
import { useRanking, type Scope } from "./use-ranking";
import { useOpenWhy } from "./why-sheet";

const NO_LENS = "none"; // Radix Select needs a non-empty value

/**
 * Priorisation (T7.2): the ranking under a lens and a trial capacity, in three frameworks (RICE, MoSCoW,
 * value/effort), Impact and Effort edited inline, « Pourquoi ? » in the side sheet with the evidence one click
 * away. Every number is the API's; a re-run of the model is followed live and reloads the ranking when it ends.
 */
export function RankingTable() {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const [lens, setLens] = useState<string | null>(null);
  const [capacity, setCapacity] = useState<number | null>(null);
  const [moved, setMoved] = useState<ReadonlySet<number>>(new Set());
  const scope: Scope = { lens, capacity };

  const ranking = useRanking(scope);
  const strategy = useStrategy();
  const selectedLens = strategy.data?.lenses.find((l) => l.id === lens) ?? null;
  const run = usePrioritizeRun();
  const onMoved = useCallback((ids: Set<number>) => setMoved(ids), []);
  const openWhy = useOpenWhy(scope, onMoved);
  const conflictMessage =
    run.conflict === "prioritize"
      ? t.ranking.runConflictPrioritize
      : run.conflict === "analysis"
        ? t.ranking.runConflictAnalysis
        : t.ranking.runConflict;

  // `?request=12` (an assistant link): that request's « Pourquoi ? », once the ranking is there.
  const ranked = ranking.data?.items;
  const openRequest = (id: number) => {
    const item = ranked?.find((i) => i.feature_request_id === id);
    if (item) openWhy(item);
  };

  return (
    <div className="flex flex-col gap-6">
      {ranked && <OnUrlId name="request" onId={openRequest} />}
      <PageHeader title={t.screens.priorisation.label} subtitle={t.ranking.subtitle} />

      <div className="flex flex-wrap items-end gap-x-6 gap-y-3">
        <label className="flex flex-col gap-1 text-sm">
          <span className="text-muted-foreground">{t.ranking.lens}</span>
          <Select
            value={lens ?? NO_LENS}
            onValueChange={(v) => {
              setLens(v === NO_LENS ? null : v);
              setMoved(new Set());
            }}
          >
            <SelectTrigger className="min-w-56">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={NO_LENS}>{t.ranking.lensNone}</SelectItem>
              {strategy.data?.lenses.map((l) => (
                <SelectItem key={l.id} value={l.id} lang="fr">
                  {l.name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </label>
        <CapacityInput
          value={capacity}
          onChange={setCapacity}
          defaultCapacity={ranking.data?.default_capacity}
          t={t}
        />
        <div className="ml-auto flex flex-wrap items-center gap-2">
          <Button variant="outline" onClick={() => ranking.refetch()} disabled={ranking.isFetching}>
            <RefreshCw className={cn(ranking.isFetching && "animate-spin")} aria-hidden />
            {t.ranking.reload}
          </Button>
          <Button onClick={() => run.start.mutate()} disabled={run.start.isPending || run.running} title={t.ranking.runHint}>
            <Play aria-hidden />
            {t.ranking.run}
          </Button>
        </div>
      </div>

      {strategy.isError && <ErrorNote error={strategy.error} byStatus={{ 500: t.strategy.unavailable }} tone="warn" />}
      {selectedLens && strategy.data && (
        <LensExplainer lens={selectedLens} strategy={strategy.data} locale={locale} t={t} />
      )}
      {run.start.isError && <ErrorNote error={run.start.error} byStatus={{ 409: conflictMessage }} tone="warn" />}
      {run.runId !== null && (
        <PrioritizeProgress
          runId={run.runId}
          summary={run.summary}
          elapsed={run.elapsed}
          lost={run.lost}
          locale={locale}
          t={t}
        />
      )}

      {ranking.isPending ? (
        <Skeleton className="h-96 w-full rounded-xl" />
      ) : ranking.isError ? (
        <ErrorNote error={ranking.error} />
      ) : (
        <RankingBody
          ranking={ranking.data}
          scope={scope}
          moved={moved}
          onMoved={onMoved}
          onWhy={openWhy}
          stale={ranking.isPlaceholderData}
          locale={locale}
          t={t}
        />
      )}
    </div>
  );
}

function RankingBody({
  ranking,
  stale,
  ...shared
}: {
  ranking: Ranking;
  stale: boolean;
} & FrameworkShared) {
  const { locale, t } = shared;
  const scoredAt = formatDateTime(ranking.scored_at, locale);
  const triage = useTriage();
  const points = formatNumber(ranking.capacity, locale);
  const by = ranking.items.find((item) => item.generated_by)?.generated_by;
  return (
    <div className={cn("flex flex-col gap-4 transition-opacity", stale && "opacity-60")} aria-busy={stale}>
      <p className="text-sm text-muted-foreground">
        {ranking.run_id !== null && scoredAt && `${t.ranking.scoredAt(ranking.run_id, scoredAt)} `}
        {ranking.capacity === ranking.default_capacity ? t.ranking.capacityDefault(points) : t.ranking.capacityTried(points)}
      </p>
      {ranking.items.length > 0 && (
        <p className="-mt-2 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
          <AiChip by={by} showRun />
          {t.ai.legend}
        </p>
      )}
      {ranking.items.length === 0 ? (
        <p className="rounded-xl border border-dashed bg-background p-5 text-sm text-muted-foreground">
          {t.ranking.empty}
        </p>
      ) : (
        <FrameworkTabs ranking={ranking} {...shared} />
      )}
      <NotRankedList title={t.ranking.excluded} items={ranking.excluded} triage={triage} t={t} />
      <NotRankedList title={t.ranking.unscored} items={ranking.unscored} t={t} />
    </div>
  );
}

/**
 * Requests left out of the ranking, with their reason. Bugs set aside for triage carry their severity from
 * `GET /triage` (TT.4), joined by request id, and come in the triage's order: most severe first.
 */
function NotRankedList({
  title,
  items,
  triage,
  t,
}: {
  title: string;
  items: NotRanked[];
  triage?: Map<number, BugTriage>;
  t: Dictionary;
}) {
  if (items.length === 0) return null;
  const order = triage ? [...triage.keys()] : [];
  const position = (id: number) => (order.includes(id) ? order.indexOf(id) : order.length);
  const sorted = [...items].sort((a, b) => position(a.feature_request_id) - position(b.feature_request_id));
  return (
    <section className="flex flex-col gap-3 rounded-xl border bg-background p-5">
      <SectionLabel>{title}</SectionLabel>
      <ul className="flex flex-col gap-3 text-sm">
        {sorted.map((r) => {
          const bug = triage?.get(r.feature_request_id);
          return (
            <li key={r.feature_request_id} className="flex flex-col gap-1">
              <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                {bug && <SeverityBadge bug={bug} t={t} />}
                <span className="font-medium" lang="fr">
                  {r.title}
                </span>
                {!bug && <span className="text-muted-foreground">· {t.ranking.reasons[r.reason] ?? r.reason}</span>}
              </div>
              {bug && <TriageFacts bug={bug} t={t} />}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
