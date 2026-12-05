"use client";

import { useCallback, useMemo, useState } from "react";
import { Play, RefreshCw } from "lucide-react";
import { useLocale } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES, formatDateTime, formatNumber } from "@/lib/i18n/locale";
import type { NotRanked, Ranking, RankingItem } from "@/lib/product";
import { cn } from "@/lib/utils";
import { AiChip } from "../_components/ai";
import { ErrorNote } from "../_components/error-note";
import { PanelLink, useFeedbackSheet, usePanelPage, type PanelPage } from "../_components/feedback-sheet";
import { SectionLabel } from "../_components/text";
import { OnUrlId } from "../_components/url-param";
import { CapacityInput } from "./capacity-input";
import type { View } from "./priorisation-screen";
import { FrameworkTabs, IsolatedTag, type FrameworkShared } from "./framework-tabs";
import { LensExplainer, useStrategy } from "./lens-explainer";
import { PrioritizeProgress, usePrioritizeRun } from "./prioritize-run";
import { useRanking, type Scope } from "./use-ranking";

const NO_LENS = "none"; // Radix Select needs a non-empty value

/** A request's title opening its side panel, in a list that names it without the model's spark. */
export const TITLE_LINK =
  "rounded font-medium underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50";

/**
 * Priorisation › Classement (T7.2; on Demandes until TU.7): the ranking under a lens and a trial capacity, in three
 * frameworks (RICE, MoSCoW, value/effort), Impact and Effort edited inline, a title or « Pourquoi ? » opening the
 * request's side panel (its rank under the lens and capacity shown here, `usePanelPage`), then the requests not ranked
 * yet. Every number is the API's; a re-run of the model is followed live and reloads the ranking when it ends. The
 * bugs are the other tab's (priorisation-screen.tsx).
 */
export function RankingTable({ isolated, show }: { isolated: ReadonlySet<number>; show: (view: View) => void }) {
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
  const sheet = useFeedbackSheet();
  const openWhy = useCallback(
    (item: RankingItem) => sheet?.open({ kind: "request", id: item.request_id, focus: "why" }),
    [sheet],
  );
  // The panel's rank and « Pourquoi ? » follow the lens and trial capacity shown here; an override there lights the
  // rows it moved.
  const panelPage = useMemo<PanelPage>(() => ({ ranking: { scope: { lens, capacity }, onMoved } }), [lens, capacity, onMoved]);
  usePanelPage(panelPage);
  const conflictMessage =
    run.conflict === "prioritize"
      ? t.ranking.runConflictPrioritize
      : run.conflict === "analysis"
        ? t.ranking.runConflictAnalysis
        : t.ranking.runConflict;

  // `?request=12` (René's links, a shared address): the side panel opens it on any page; here, a bug also switches to
  // its tab, a ranked request to the ranking.
  const ranked = ranking.data?.items;
  const showTabOf = (id: number) => {
    if (ranked?.some((i) => i.request_id === id)) show("classement");
    else if (ranking.data?.excluded.some((r) => r.request_id === id)) show("bugs");
  };

  return (
    <div className="flex flex-col gap-6">
      {ranked && <OnUrlId name="request" onId={showTabOf} />}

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
          isolated={isolated}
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
      <NotRankedList items={ranking.unscored} isolated={shared.isolated} t={t} />
    </div>
  );
}

/** Requests the ranking could not score yet, with their reason (the bugs are the other tab's). */
function NotRankedList({ items, isolated, t }: { items: NotRanked[]; isolated: ReadonlySet<number>; t: Dictionary }) {
  if (items.length === 0) return null;
  return (
    <section className="flex flex-col gap-3 rounded-xl border bg-background p-5">
      <SectionLabel>{t.ranking.unscored}</SectionLabel>
      <ul className="flex flex-col gap-3 text-sm">
        {items.map((r) => (
          <li key={r.request_id} className="flex flex-wrap items-center gap-x-2 gap-y-1">
            <PanelLink
              to={{ kind: "request", id: r.request_id }}
              aria-label={t.objects.panel.openRequest(r.title)}
              className={TITLE_LINK}
              lang="fr"
            >
              {r.title}
            </PanelLink>
            <span className="text-muted-foreground">· {t.ranking.reasons[r.reason] ?? r.reason}</span>
            {isolated.has(r.request_id) && <IsolatedTag t={t} />}
          </li>
        ))}
      </ul>
    </section>
  );
}
