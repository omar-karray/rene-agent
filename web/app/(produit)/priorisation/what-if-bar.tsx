"use client";

import { useState } from "react";
import { Check, FlaskConical, MessageSquare, X } from "lucide-react";
import { ObjectKey } from "@/components/object-key";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatNumber, type Locale } from "@/lib/i18n/locale";
import {
  currentOf,
  MAX_CHANGES,
  NOTE_MAX,
  overrideAfter,
  type ChangeInput,
  type FeatureItem,
  type PlanView,
  type PreviewView,
} from "@/lib/plan";
import { useChat } from "../_components/chat/chat-context";
import { ErrorNote } from "../_components/error-note";
import { MovesInWords, MovesList, moveSaid } from "../_components/plan-parts";
import { OverrideRefused, useApplyOverrides } from "./use-plan";

/**
 * The simulation, as a mode of the page (review §7.5 point 4, TU.12): a banner « Simulation : rien n'est enregistré »,
 * what the PO tries (« REQ-208 · Impact : Fort → Massif », a trial horizon), what it changes in words (« REQ-208 passe
 * de 7 à 1 et entre dans le prochain sprint ; … », computed by `POST /prioritize/preview`, never saved) with the
 * line-by-line detail folded, then « Appliquer » (each correction previewed and written through the change log,
 * undoable in its request's history) or « Abandonner ». « Demander à René » hands the simulation to the chat, in the
 * composer, for the PO to send: to discuss it, or to have René turn it into a priority proposal. A trial horizon is a
 * what-if too, never saved: it is set in the strategy.
 */
export function WhatIfBar({
  plan,
  changes,
  trialHorizon,
  fromChat,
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
  /** The number of sprints tried, null: the setting's. */
  trialHorizon: number | null;
  /** The simulation came from René's « Voir sur le plan ». */
  fromChat: boolean;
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
  const chat = useChat();
  const byId = new Map(plan.features.map((f) => [f.request_id, f]));
  const tried = changes.flatMap((change) => {
    const item = byId.get(change.request_id);
    return item ? [{ change, item, words: triedWords(change, item, locale, t) }] : [];
  });
  const horizonWords = trialHorizon !== null ? w.trialHorizon(trialHorizon) : null;

  const save = () =>
    apply.mutate(
      tried.map(({ change, item }) => ({
        requestId: change.request_id,
        key: item.key,
        override: overrideAfter(item.override, change, note),
      })),
      {
        onSuccess: (count) => {
          setNote("");
          onApplied(count);
        },
      },
    );

  const askRene = () => {
    if (!chat || !preview) return;
    const triedText = [...tried.map(({ item, words }) => `${item.key} · ${words.join(" · ")}`), horizonWords];
    const effects = preview.moves.map((move) => `${move.key} ${moveSaid(move, t)}`);
    chat.compose(
      w.askMessage(
        triedText.filter((x): x is string => x !== null),
        effects,
        w.cutLine(preview.cut_line_before, preview.cut_line_after),
      ),
    );
  };

  return (
    <section
      aria-labelledby="plan-whatif"
      aria-live="polite"
      className="flex flex-col gap-4 rounded-xl border-2 border-dashed border-info-line bg-info-subtle/40 p-4"
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex max-w-3xl flex-col gap-0.5">
          <h2 id="plan-whatif" className="flex items-center gap-1.5 font-medium">
            <FlaskConical className="size-4 text-info" aria-hidden />
            {w.banner}
          </h2>
          <p className="text-xs text-muted-foreground">{fromChat ? `${w.fromChat} ${w.hint}` : w.hint}</p>
        </div>
        <div className="flex flex-wrap items-center gap-1">
          {chat && (
            <Button variant="outline" size="sm" onClick={askRene} disabled={!preview || apply.isPending} title={w.askReneHint}>
              <MessageSquare aria-hidden />
              {w.askRene}
            </Button>
          )}
          <Button variant="ghost" size="sm" onClick={onDiscard} disabled={apply.isPending}>
            <X aria-hidden />
            {w.discard}
          </Button>
        </div>
      </div>

      <div className="flex flex-col gap-1.5">
        <h3 className="text-xs font-medium text-muted-foreground">{w.tried}</h3>
        <ul className="flex flex-col gap-1 text-sm">
          {tried.map(({ change, item, words }) => (
            <li key={change.request_id} className="flex flex-wrap items-center gap-x-2 gap-y-0.5">
              <ObjectKey type="request" id={change.request_id} className="text-xs" />
              <span className="font-medium" lang="fr">
                {item.title}
              </span>
              <span className="text-muted-foreground">· {words.join(" · ")}</span>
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
          ))}
          {horizonWords && <li className="text-muted-foreground">{horizonWords}</li>}
        </ul>
      </div>

      <div className="flex flex-col gap-1.5">
        <h3 className="text-xs font-medium text-muted-foreground">{w.effects}</h3>
        {previewError ? (
          <ErrorNote error={previewError} byStatus={{ 422: w.tooMany(MAX_CHANGES) }} />
        ) : !preview ? (
          previewPending && <Skeleton className="h-10 w-full" aria-label={w.loading} />
        ) : (
          <>
            <MovesInWords moves={preview.moves} t={t} />
            <p className="text-xs text-muted-foreground">{w.cutLine(preview.cut_line_before, preview.cut_line_after)}</p>
            {preview.moves.length > 0 && (
              <details className="group text-sm">
                <summary className="w-fit cursor-pointer text-xs text-muted-foreground hover:text-foreground">
                  {w.details}
                </summary>
                <div className="mt-2">
                  <MovesList moves={preview.moves} cutBefore={preview.cut_line_before} cutAfter={preview.cut_line_after} t={t} />
                </div>
              </details>
            )}
          </>
        )}
      </div>

      {tried.length > 0 ? (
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
            {horizonWords && <span className="text-xs text-muted-foreground">{w.horizonOnly}</span>}
          </div>
        </div>
      ) : (
        horizonWords && <p className="text-xs text-muted-foreground">{w.horizonOnly}</p>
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

/** What the PO tries on one request, field by field: « Impact : Fort → Massif ». */
function triedWords(change: ChangeInput, item: FeatureItem, locale: Locale, t: Dictionary): string[] {
  const w = t.plan.whatIf;
  const now = currentOf(item);
  const words: string[] = [];
  if (change.impact_level) {
    words.push(w.field(w.impact, t.ranking.impactLevels[now.impact_level], t.ranking.impactLevels[change.impact_level]));
  }
  if (change.effort_points !== undefined) {
    words.push(w.field(w.effort, formatNumber(now.effort_points, locale), formatNumber(change.effort_points, locale)));
  }
  if (change.moscow) words.push(w.field(w.moscow, t.plan.category[now.moscow], t.plan.category[change.moscow]));
  return words;
}
