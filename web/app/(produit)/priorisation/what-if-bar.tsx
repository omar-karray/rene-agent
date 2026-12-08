"use client";

import { useState } from "react";
import { Check, FlaskConical, X } from "lucide-react";
import { ObjectKey } from "@/components/object-key";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatNumber, type Locale } from "@/lib/i18n/locale";
import { formatKey } from "@/lib/keys";
import { MAX_CHANGES, NOTE_MAX, overrideAfter, type ChangeInput, type PlanView, type PreviewView } from "@/lib/plan";
import { ErrorNote } from "../_components/error-note";
import { MovesList } from "../_components/plan-parts";
import { OverrideRefused, useApplyOverrides } from "./use-plan";

/**
 * The page's simulation (review §7.5 point 4): what the PO tries, request by request (« Impact : Fort → Massif »), the
 * moves `POST /prioritize/preview` computed (never saved), where the next-sprint line goes, then « Appliquer »: each
 * correction previewed and written through the change log (`reprioritize`), undoable in its request's history. A trial
 * horizon is a what-if too, but it is not saved: it is set in the strategy.
 */
export function WhatIfBar({
  plan,
  changes,
  trialHorizon,
  preview,
  previewPending,
  previewError,
  onDrop,
  onDiscard,
  onApplied,
  locale,
  t,
}: {
  plan: PlanView;
  /** The tried values that differ from the plan (`changeInputs`). */
  changes: ChangeInput[];
  trialHorizon: boolean;
  preview: PreviewView | undefined;
  previewPending: boolean;
  previewError: Error | null;
  onDrop: (requestId: number) => void;
  onDiscard: () => void;
  /** The corrections were written: the page drops its simulation and says how many. */
  onApplied: (count: number) => void;
  locale: Locale;
  t: Dictionary;
}) {
  const w = t.plan.whatIf;
  const [note, setNote] = useState("");
  const apply = useApplyOverrides();
  const byId = new Map(plan.features.map((f) => [f.request_id, f]));

  const save = () =>
    apply.mutate(
      changes.map((change) => {
        const item = byId.get(change.request_id);
        return {
          requestId: change.request_id,
          key: item?.key ?? formatKey("request", change.request_id),
          override: overrideAfter(item?.override, change, note),
        };
      }),
      {
        onSuccess: (count) => {
          setNote("");
          onApplied(count);
        },
      },
    );

  return (
    <section
      aria-labelledby="plan-whatif"
      aria-live="polite"
      className="flex flex-col gap-4 rounded-xl border border-dashed border-info-line bg-info-subtle/40 p-4"
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex max-w-3xl flex-col gap-0.5">
          <h2 id="plan-whatif" className="flex items-center gap-1.5 text-sm font-medium">
            <FlaskConical className="size-4 text-info" aria-hidden />
            {w.title}
          </h2>
          <p className="text-xs text-muted-foreground">{w.hint}</p>
        </div>
        <Button variant="ghost" size="sm" onClick={onDiscard} disabled={apply.isPending}>
          <X aria-hidden />
          {w.discard}
        </Button>
      </div>

      {changes.length > 0 && (
        <ul className="flex flex-col gap-1.5 text-sm">
          {changes.map((change) => {
            const item = byId.get(change.request_id);
            if (!item) return null;
            const current = {
              impact: item.override?.impact_level ?? item.impact.level,
              effort: item.override?.effort_points ?? item.effort.points,
              moscow: item.override?.moscow ?? item.moscow.proposed,
            };
            const lines = [
              change.impact_level &&
                w.field(w.impact, t.ranking.impactLevels[current.impact], t.ranking.impactLevels[change.impact_level]),
              change.effort_points !== undefined &&
                w.field(w.effort, formatNumber(current.effort, locale), formatNumber(change.effort_points, locale)),
              change.moscow && w.field(w.moscow, t.plan.category[current.moscow], t.plan.category[change.moscow]),
            ].filter(Boolean);
            return (
              <li key={change.request_id} className="flex flex-wrap items-center gap-x-2 gap-y-0.5">
                <ObjectKey type="request" id={change.request_id} className="text-xs" />
                <span className="font-medium" lang="fr">
                  {item.title}
                </span>
                <span className="text-muted-foreground">· {lines.join(" · ")}</span>
                <Button
                  variant="ghost"
                  size="icon-xs"
                  aria-label={w.remove(item.key)}
                  title={w.remove(item.key)}
                  onClick={() => onDrop(change.request_id)}
                  disabled={apply.isPending}
                >
                  <X aria-hidden />
                </Button>
              </li>
            );
          })}
        </ul>
      )}

      <div className="flex flex-col gap-1.5">
        <h3 className="text-xs font-medium text-muted-foreground">{w.moves}</h3>
        {previewError ? (
          <ErrorNote error={previewError} byStatus={{ 422: w.tooMany(MAX_CHANGES) }} />
        ) : !preview ? (
          previewPending ? (
            <Skeleton className="h-10 w-full" aria-label={w.loading} />
          ) : null
        ) : (
          <MovesList moves={preview.moves} cutBefore={preview.cut_line_before} cutAfter={preview.cut_line_after} t={t} />
        )}
      </div>

      {changes.length > 0 ? (
        <div className="flex flex-col gap-2">
          <label className="flex max-w-xl flex-col gap-1 text-sm">
            <span className="text-muted-foreground">{w.note}</span>
            <Textarea value={note} maxLength={NOTE_MAX} rows={2} onChange={(e) => setNote(e.target.value)} lang="fr" />
          </label>
          <div className="flex flex-wrap items-center gap-2">
            <Button onClick={save} disabled={apply.isPending}>
              <Check aria-hidden />
              {apply.isPending ? w.applying : w.apply}
            </Button>
            {trialHorizon && <span className="text-xs text-muted-foreground">{w.horizonOnly}</span>}
          </div>
        </div>
      ) : (
        trialHorizon && <p className="text-xs text-muted-foreground">{w.horizonOnly}</p>
      )}
      {apply.isError &&
        (apply.error instanceof OverrideRefused ? (
          <p className="text-sm text-warn">{w.refused(apply.error.key)}</p>
        ) : (
          <ErrorNote error={apply.error} />
        ))}
    </section>
  );
}
