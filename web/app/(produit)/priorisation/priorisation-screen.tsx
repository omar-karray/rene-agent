"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Play, RefreshCw } from "lucide-react";
import { useLocale } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { TwoPanes, useTwoPaneWorkspace } from "@/components/workspace/two-panes";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES, formatDateTime, type Locale } from "@/lib/i18n/locale";
import { formatKey } from "@/lib/keys";
import {
  changeInputs,
  draftsOf,
  MAX_CHANGES,
  movesById,
  type Draft,
  type PlanView,
  type PreviewRequest,
  type WhatIfAsked,
} from "@/lib/plan";
import { receiveSimulations } from "@/lib/plan-handoff";
import { cn } from "@/lib/utils";
import { AiChip } from "../_components/ai";
import { ErrorNote } from "../_components/error-note";
import { usePanelPage, type PanelPage } from "../_components/feedback-sheet";
import { SignalBadge } from "../_components/status";
import { PageHeader } from "../_components/text";
import { HorizonCard } from "./horizon-card";
import { LensExplainer, useStrategy } from "./lens-explainer";
import { PlanControls } from "./plan-controls";
import { BugPane, PlanPane } from "./plan-lanes";
import { PrioritizeProgress, usePrioritizeRun } from "./prioritize-run";
import { QuadrantChart } from "./quadrant-chart";
import { usePlan, usePlanPreview, type WhatIf } from "./use-plan";
import { WhatIfBar } from "./what-if-bar";
import { BUGS_PANE_ID, PLAN_PANE_ID, PLAN_SHORTCUTS, PLAN_WORKSPACE, type PlanPaneId } from "./workspace";

/** Below these widths a pane stops being readable: the divider stops there. */
const MIN_PLAN_PX = 520;
const MIN_BUGS_PX = 280;

/**
 * Priorisation (/priorisation, TV.1 review §7.5; TU.12's clarity pass): the plan over the horizon. Top to bottom: the
 * run that judged it and what waits (new requests not assessed, assessments older than their feedback), « Relancer la
 * priorisation » and its progress; the plan's three settings, each saying what it changes (the lens, the horizon, the
 * next-sprint line); the simulation, when the PO tries something, as a mode with its banner; the horizon sentence and
 * its capacity bar; then the plan in a two-pane workspace like Flux's (features in plan order with the next-sprint line
 * and the requests not ranked, beside the bugs by severity in their reserve: resizable, foldable, remembered); the
 * value/effort chart as the other tab.
 *
 * A request's title or « Pourquoi ? » opens its side panel (`?request=`): its place, why, René's explanation and the
 * « Simuler » fields, which write into this page's simulation (lent through `usePanelPage`). René's own simulation
 * opens here too, from the chat's « Voir sur le plan » (`lib/plan-handoff.ts`), and the page's can go back to him
 * (« Demander à René »). Nothing is saved until « Appliquer », through the change log. Every number is the API's.
 */
export function PriorisationScreen() {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const [lens, setLens] = useState<string | null>(null);
  const [horizon, setHorizon] = useState<number | null>(null);
  const [drafts, setDrafts] = useState<ReadonlyMap<number, Draft>>(new Map());
  const [applied, setApplied] = useState<number | null>(null);
  const [fromChat, setFromChat] = useState(false);

  const plan = usePlan(lens);
  const strategy = useStrategy();
  const selectedLens = strategy.data?.lenses.find((l) => l.id === lens) ?? null;
  const run = usePrioritizeRun();

  const features = plan.data?.features;
  const changes = useMemo(() => (features ? changeInputs(drafts, features) : []), [drafts, features]);
  const trialHorizon = horizon !== null && horizon !== plan.data?.horizon.default_sprints;
  const body = useMemo<PreviewRequest | null>(
    () =>
      changes.length > 0 || trialHorizon
        ? { lens, horizon_sprints: trialHorizon ? horizon : null, changes }
        : null,
    [changes, trialHorizon, lens, horizon],
  );
  const preview = usePlanPreview(body);
  const shownPreview = body ? preview.data : undefined;

  // René's simulation from the chat (« Voir sur le plan »): it replaces the page's, lens and horizon included.
  const openAsked = useCallback((asked: WhatIfAsked) => {
    setApplied(null);
    setLens(asked.lens ?? null);
    setHorizon(asked.horizon_sprints ?? null);
    setDrafts(draftsOf(asked));
    setFromChat(true);
  }, []);
  useEffect(() => receiveSimulations(openAsked), [openAsked]);

  const setField = useCallback<WhatIf["setField"]>((requestId, field, value) => {
    setApplied(null);
    setDrafts((current) => {
      const next = new Map(current);
      const draft = { ...(next.get(requestId) ?? {}) };
      if (value === undefined) delete draft[field];
      else draft[field] = value;
      if (Object.keys(draft).length === 0) next.delete(requestId);
      else next.set(requestId, draft);
      return next;
    });
  }, []);
  const drop = useCallback((requestId: number) => {
    setDrafts((current) => {
      const next = new Map(current);
      next.delete(requestId);
      return next;
    });
  }, []);
  const whatIf = useMemo<WhatIf>(
    () => ({ drafts, setField, drop, full: drafts.size >= MAX_CHANGES }),
    [drafts, setField, drop],
  );
  const panelPage = useMemo<PanelPage>(() => ({ plan: { lens, whatIf } }), [lens, whatIf]);
  usePanelPage(panelPage);

  const discard = () => {
    setDrafts(new Map());
    setHorizon(null);
    setFromChat(false);
  };

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={t.screens.priorisation.title}
        subtitle={t.screens.priorisation.subtitle}
        actions={
          <>
            <Button variant="outline" onClick={() => plan.refetch()} disabled={plan.isFetching}>
              <RefreshCw className={cn(plan.isFetching && "animate-spin")} aria-hidden />
              {t.plan.reload}
            </Button>
            <Button onClick={() => run.start.mutate()} disabled={run.start.isPending || run.running} title={t.plan.runHint}>
              <Play aria-hidden />
              {t.plan.run}
            </Button>
          </>
        }
      >
        {plan.data && <RunLine plan={plan.data} locale={locale} t={t} />}
      </PageHeader>

      {run.start.isError && (
        <ErrorNote
          error={run.start.error}
          byStatus={{
            409:
              run.conflict === "prioritize"
                ? t.plan.runConflictPrioritize
                : run.conflict === "analysis"
                  ? t.plan.runConflictAnalysis
                  : t.plan.runConflict,
          }}
          tone="warn"
        />
      )}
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

      <PlanControls
        lenses={strategy.data?.lenses ?? []}
        lens={lens}
        onLens={setLens}
        horizon={(trialHorizon ? shownPreview?.horizon : null) ?? plan.data?.horizon ?? null}
        trial={horizon}
        onTrial={(sprints) => {
          setApplied(null);
          setHorizon(sprints);
        }}
        locale={locale}
        t={t}
      />

      {strategy.isError && <ErrorNote error={strategy.error} byStatus={{ 500: t.strategy.unavailable }} tone="warn" />}
      {selectedLens && strategy.data && <LensExplainer lens={selectedLens} strategy={strategy.data} locale={locale} t={t} />}

      {plan.isPending ? (
        <Skeleton className="h-96 w-full rounded-xl" />
      ) : plan.isError ? (
        <ErrorNote error={plan.error} />
      ) : (
        <div className={cn("flex flex-col gap-6 transition-opacity", plan.isPlaceholderData && "opacity-60")} aria-busy={plan.isPlaceholderData}>
          {applied !== null && (
            <p role="status" className="text-sm text-ok">
              {t.plan.whatIf.applied(applied)}
            </p>
          )}
          {body && (
            <WhatIfBar
              plan={plan.data}
              changes={changes}
              trialHorizon={trialHorizon ? horizon : null}
              fromChat={fromChat}
              preview={shownPreview}
              previewPending={preview.isFetching}
              previewError={preview.error}
              onDrop={drop}
              onDiscard={discard}
              onApplied={(count) => {
                setDrafts(new Map());
                setFromChat(false);
                setApplied(count);
              }}
              locale={locale}
              t={t}
            />
          )}
          <HorizonCard plan={plan.data} trial={trialHorizon ? (shownPreview?.horizon ?? null) : null} locale={locale} t={t} />
          <PlanTabs plan={plan.data} simulating={body !== null} moves={movesById(shownPreview)} locale={locale} t={t} />
        </div>
      )}
    </div>
  );
}

/** The header's line: who judged the plan (René's chip with the run), and what waits for a new run. */
function RunLine({ plan, locale, t }: { plan: PlanView; locale: Locale; t: Dictionary }) {
  if (!plan.run) return <span>{t.plan.noRun}</span>;
  const date = formatDateTime(plan.run.judged_at, locale) ?? "";
  const by = { provider: plan.run.provider, model: plan.run.model, run_id: plan.run.run_id, at: plan.run.judged_at, prompts: [] };
  return (
    <span className="flex flex-wrap items-center gap-2">
      <AiChip by={by} showRun />
      <span>{t.plan.judged(formatKey("run", plan.run.run_id), date)}</span>
      {plan.not_judged > 0 && <SignalBadge signal="attention">{t.plan.notJudged(plan.not_judged)}</SignalBadge>}
      {plan.stale_judgments > 0 && <SignalBadge signal="attention">{t.plan.staleJudgments(plan.stale_judgments)}</SignalBadge>}
    </span>
  );
}

/**
 * The plan and the value/effort chart as two tabs. The plan is the two-pane workspace (TU.12): features left, bugs
 * right, growing with their rows (the page scrolls, not the panes); while a simulation runs, its frame is dashed like
 * the banner, so the ghost moves read as the simulation's.
 */
function PlanTabs({
  plan,
  simulating,
  moves,
  locale,
  t,
}: {
  plan: PlanView;
  simulating: boolean;
  moves: ReturnType<typeof movesById>;
  locale: Locale;
  t: Dictionary;
}) {
  const workspace = useTwoPaneWorkspace(PLAN_WORKSPACE);
  const [tab, setTab] = useState<PlanPaneId>("plan");
  return (
    <Tabs defaultValue="plan" className="gap-4">
      <TabsList variant="line" aria-label={t.plan.tabs.label}>
        <TabsTrigger value="plan">{t.plan.tabs.plan}</TabsTrigger>
        <TabsTrigger value="value_effort">{t.plan.tabs.valueEffort}</TabsTrigger>
      </TabsList>
      <TabsContent value="plan">
        <TwoPanes
          workspace={workspace}
          tab={tab}
          onTab={setTab}
          tabsLabel={t.plan.lanes}
          resizeLabel={t.common.panes.resize}
          resizeHint={t.common.panes.resizeHint}
          shortcuts={PLAN_SHORTCUTS}
          className={cn(simulating && "border-dashed border-info-line")}
          slots={[
            {
              pane: "plan",
              id: PLAN_PANE_ID,
              tab: t.plan.features,
              minPx: MIN_PLAN_PX,
              render: (fold) => <PlanPane plan={plan} moves={moves} fold={fold} locale={locale} t={t} />,
            },
            {
              pane: "bugs",
              id: BUGS_PANE_ID,
              tab: t.plan.bugs,
              minPx: MIN_BUGS_PX,
              render: (fold) => <BugPane bugs={plan.bugs} fold={fold} locale={locale} t={t} />,
            },
          ]}
        />
      </TabsContent>
      <TabsContent value="value_effort">
        {plan.value_effort && plan.features.length > 0 ? (
          <div className="rounded-xl border bg-background p-4">
            <QuadrantChart items={plan.features} lines={plan.value_effort} locale={locale} t={t} />
          </div>
        ) : (
          <p className="rounded-xl border border-dashed bg-background p-5 text-sm text-muted-foreground">
            {t.plan.valueEffortEmpty}
          </p>
        )}
      </TabsContent>
    </Tabs>
  );
}
