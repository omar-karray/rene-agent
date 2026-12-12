"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useLocale } from "@/components/locale";
import type { ChangeView } from "@/lib/changes";
import { DICTIONARIES } from "@/lib/i18n/locale";
import {
  changeInputs,
  draftsOf,
  MAX_CHANGES,
  movesById,
  type Draft,
  type PreviewRequest,
  type WhatIfAsked,
} from "@/lib/plan";
import { receiveSimulations } from "@/lib/plan-handoff";
import { ErrorNote } from "../_components/error-note";
import { usePanelPage, type PanelPage } from "../_components/feedback-sheet";
import { PageHeader } from "../_components/text";
import { useStrategy } from "./lens-explainer";
import { PlanToolbar } from "./plan-controls";
import type { CardsWhatIf } from "./plan-cards";
import { PlanFrame, PlanFrameError, PlanFrameLoading } from "./plan-frame";
import { RunStatus, usePrioritizeRun } from "./prioritize-run";
import { usePlan, usePlanPreview, useTrialPlan, type WhatIf } from "./use-plan";
import { APPLIED_SHOWN_MS } from "./what-if-bar";

/**
 * Priorisation (/priorisation, rev 2 « Tableau », design-2/priorisation): the plan of the next sprints, read and decided
 * by the PO. Code ranks every request and bug, René explains and proposes, and the page shows where each one stands
 * against the capacity. Top to bottom: the header (one line), the toolbar (the lens, the horizon, « ? », the run's
 * status and « Relancer la priorisation »), then the plan's frame: its capacity head, the simulation docked under it
 * while the PO tries something, the view bar (features, bugs, not ranked) and the table.
 *
 * A row opens its request in the side panel (`?request=`): its place, why, René's explanation and the « Simuler »
 * fields, which write into this page's simulation (lent through `usePanelPage`). René's own simulation opens here
 * too, from the chat's « Voir sur le plan » (`lib/plan-handoff.ts`). Nothing is saved until « Appliquer », through the
 * change log. Every number is the API's.
 */
export function PriorisationScreen() {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const [lens, setLens] = useState<string | null>(null);
  const [horizon, setHorizon] = useState<number | null>(null);
  const [drafts, setDrafts] = useState<ReadonlyMap<number, Draft>>(new Map());
  const [applied, setApplied] = useState<ChangeView[] | null>(null);
  const [fromChat, setFromChat] = useState(false);
  const [staleOnly, setStaleOnly] = useState(false);

  const plan = usePlan(lens);
  const strategy = useStrategy();
  const run = usePrioritizeRun();

  const features = plan.data?.features;
  const changes = useMemo(() => (features ? changeInputs(drafts, features) : []), [drafts, features]);
  const trialHorizon = horizon !== null && horizon !== plan.data?.horizon.default_sprints ? horizon : null;
  const body = useMemo<PreviewRequest | null>(
    () => (changes.length > 0 || trialHorizon !== null ? { lens, horizon_sprints: trialHorizon, changes } : null),
    [changes, trialHorizon, lens],
  );
  const preview = usePlanPreview(body);
  const shownPreview = body ? preview.data : undefined;
  const moves = useMemo(() => movesById(shownPreview), [shownPreview]);
  const trialPlan = useTrialPlan(lens, trialHorizon);

  // « Annuler » stays for a moment after « Appliquer »; the request's history keeps it after.
  useEffect(() => {
    if (applied === null) return;
    const timer = setTimeout(() => setApplied(null), APPLIED_SHOWN_MS);
    return () => clearTimeout(timer);
  }, [applied]);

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
  // A card dropped on another column (the cards view): its one change joins the simulation, in place of what an
  // earlier drop tried on it (a pin, a ceiling: a drop says where the card should stand); back on its own column
  // (`null`), that is withdrawn. Impact and Effort tried in the panel stay.
  const tryDrop = useCallback((requestId: number, change: Draft | null) => {
    setApplied(null);
    setDrafts((current) => {
      const next = new Map(current);
      const draft: Draft = { ...next.get(requestId) };
      delete draft.sprint;
      delete draft.moscow;
      Object.assign(draft, change);
      if (Object.keys(draft).length === 0) next.delete(requestId);
      else next.set(requestId, draft);
      return next;
    });
  }, []);
  const cardsWhatIf = useMemo<CardsWhatIf>(
    () => ({ drafts, full: drafts.size >= MAX_CHANGES, onTry: tryDrop }),
    [drafts, tryDrop],
  );
  const panelPage = useMemo<PanelPage>(() => ({ plan: { lens, whatIf } }), [lens, whatIf]);
  usePanelPage(panelPage);

  const discard = () => {
    setDrafts(new Map());
    setHorizon(null);
    setFromChat(false);
  };
  const startRun = () => run.start.mutate();
  const running = run.start.isPending || run.running;

  return (
    <div className="flex flex-col gap-4">
      <PageHeader title={t.screens.priorisation.title} subtitle={t.screens.priorisation.subtitle} />
      <PlanToolbar
        lenses={strategy.data?.lenses ?? []}
        lens={lens}
        onLens={setLens}
        horizon={(trialHorizon !== null ? trialPlan.data?.horizon : null) ?? plan.data?.horizon ?? null}
        trial={horizon}
        onTrial={(sprints) => {
          setApplied(null);
          setHorizon(sprints);
        }}
        strategy={strategy.data}
        status={
          <RunStatus
            plan={plan.data}
            run={run}
            staleOnly={staleOnly}
            onStaleOnly={setStaleOnly}
            locale={locale}
            t={t}
          />
        }
        onRun={startRun}
        running={running}
        locale={locale}
        t={t}
      />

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
      {strategy.isError && <ErrorNote error={strategy.error} byStatus={{ 500: t.strategy.unavailable }} tone="warn" />}

      {plan.isPending ? (
        <PlanFrameLoading t={t} />
      ) : plan.isError ? (
        <PlanFrameError error={plan.error} onRetry={() => void plan.refetch()} t={t} />
      ) : (
        <PlanFrame
          plan={plan.data}
          reloading={plan.isPlaceholderData}
          trial={trialHorizon !== null ? (trialPlan.data ?? null) : null}
          simulation={
            body
              ? {
                  changes,
                  trialHorizon,
                  fromChat,
                  preview: shownPreview,
                  previewError: preview.error,
                  moves,
                  onDrop: drop,
                  onDiscard: discard,
                  onApplied: (entries) => {
                    setDrafts(new Map());
                    setFromChat(false);
                    setApplied(entries);
                  },
                }
              : null
          }
          applied={applied}
          onAppliedDone={() => setApplied(null)}
          staleOnly={staleOnly}
          whatIf={cardsWhatIf}
          onRun={startRun}
          running={running}
          locale={locale}
          t={t}
        />
      )}
    </div>
  );
}
