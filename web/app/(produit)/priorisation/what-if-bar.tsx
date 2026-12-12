"use client";

import { useState } from "react";
import { Check, CircleAlert, CircleCheck, FlaskConical, MessageSquare, Undo2, X } from "lucide-react";
import { ObjectKey } from "@/components/object-key";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Textarea } from "@/components/ui/textarea";
import type { ChangeView } from "@/lib/changes";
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
import { errorMessage } from "../_components/error-note";
import { MovesInWords, MovesList, moveSaid } from "../_components/plan-parts";
import { OverrideRefused, useApplyOverrides, useUndoOverrides } from "./use-plan";

/**
 * The simulation, docked on the plan under its capacity head (rev 2 « Tableau », board 3): one line with what the PO
 * tries (« REQ-245 Impact : Fort → Massif × », a trial horizon) and its three ways out, then code's preview in words
 * (« REQ-245 passe de 4 à 2 et entre dans le prochain sprint ; … », `POST /prioritize/preview`, never saved), the
 * line-by-line detail behind a popover. The rows meanwhile stand in their new order with their « 4 → 2 » chips.
 * « Appliquer » asks the note once, in its popover, then writes each correction through the change log; « Abandonner »
 * drops it all; a refusal (422 at the preview, 409 at the write) says why in red and the simulation stays.
 * « Demander à René » hands it to the chat, in the composer, for the PO to send. A trial horizon is never saved.
 */
export function WhatIfBar({
  plan,
  changes,
  trialHorizon,
  fromChat,
  preview,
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
  previewError: Error | null;
  onDrop: (requestId: number) => void;
  onDiscard: () => void;
  /** The corrections were written: the page drops its simulation and offers « Annuler » for a moment. */
  onApplied: (entries: ChangeView[]) => void;
  locale: Locale;
  t: Dictionary;
}) {
  const w = t.plan.whatIf;
  const apply = useApplyOverrides();
  const chat = useChat();
  const byId = new Map(plan.features.map((f) => [f.request_id, f]));
  const tried = changes.flatMap((change) => {
    const item = byId.get(change.request_id);
    return item ? [{ change, item, words: triedWords(change, item, locale, t) }] : [];
  });
  const horizonWords = trialHorizon !== null ? w.trialHorizon(trialHorizon) : null;

  const save = (note: string, close: () => void) =>
    apply.mutate(
      tried.map(({ change, item }) => ({
        requestId: change.request_id,
        key: item.key,
        override: overrideAfter(item.override, change, note),
      })),
      {
        onSuccess: (entries) => {
          close();
          onApplied(entries);
        },
        onError: close, // the refusal is said in red in the bar, under the popover otherwise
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

  const refusal = previewError
    ? errorMessage(previewError, t, { 422: w.tooMany(MAX_CHANGES) })
    : apply.isError
      ? apply.error instanceof OverrideRefused
        ? w.refused(apply.error.key)
        : errorMessage(apply.error, t)
      : null;

  return (
    <section
      aria-labelledby="plan-whatif"
      aria-live="polite"
      className="flex flex-col gap-1.5 border-y border-b-info-line bg-info-subtle/60 px-4 py-2.5"
    >
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <h2 id="plan-whatif" className="flex shrink-0 items-center gap-1.5 text-sm font-medium">
          <FlaskConical className="size-4 text-info" aria-hidden />
          {w.banner}
        </h2>
        <ul className="flex min-w-0 flex-wrap items-center gap-1.5" aria-label={w.tried}>
          {tried.map(({ change, item, words }) => (
            <li
              key={change.request_id}
              className="inline-flex h-6 items-center gap-1.5 rounded-md border border-info-line bg-background pr-0.5 pl-2 text-xs"
            >
              <ObjectKey type="request" id={change.request_id} />
              <span lang="fr">{words.join(" · ")}</span>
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
          {horizonWords && (
            <li className="inline-flex h-6 items-center rounded-md border border-info-line bg-background px-2 text-xs">
              {horizonWords}
            </li>
          )}
        </ul>
        <div className="ml-auto flex shrink-0 items-center gap-1.5">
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
          {tried.length > 0 && (
            <ApplyPopover tried={tried} pending={apply.isPending} onApply={save} t={t} />
          )}
        </div>
      </div>
      {refusal ? (
        <p role="alert" className="flex items-center gap-1.5 text-sm text-bad">
          <CircleAlert className="size-4 shrink-0" aria-hidden />
          {refusal}
        </p>
      ) : preview ? (
        <div className="flex flex-wrap items-baseline gap-x-2 text-sm">
          <MovesInWords moves={preview.moves} t={t} />
          {preview.moves.length > 0 && (
            <Popover>
              <PopoverTrigger asChild>
                <button
                  type="button"
                  className="rounded text-xs text-muted-foreground outline-none hover:text-foreground hover:underline focus-visible:ring-2 focus-visible:ring-ring/50"
                >
                  {w.details}
                </button>
              </PopoverTrigger>
              <PopoverContent align="start" className="w-[32rem] max-w-[calc(100vw-2rem)]">
                <MovesList
                  moves={preview.moves}
                  cutBefore={preview.cut_line_before}
                  cutAfter={preview.cut_line_after}
                  t={t}
                />
              </PopoverContent>
            </Popover>
          )}
          {tried.length === 0 && horizonWords && <span className="text-xs text-muted-foreground">{w.horizonOnly}</span>}
          {fromChat && <span className="text-xs text-muted-foreground">{w.fromChat}</span>}
        </div>
      ) : (
        <p className="text-xs text-muted-foreground">{w.loading}</p>
      )}
    </section>
  );
}

/** « Appliquer »: the note asked once, at the click, in its popover; then each correction is written. */
function ApplyPopover({
  tried,
  pending,
  onApply,
  t,
}: {
  tried: { change: ChangeInput; item: FeatureItem; words: string[] }[];
  pending: boolean;
  onApply: (note: string, close: () => void) => void;
  t: Dictionary;
}) {
  const w = t.plan.whatIf;
  const [open, setOpen] = useState(false);
  const [note, setNote] = useState("");
  const close = () => {
    setOpen(false);
    setNote("");
  };
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button size="sm" disabled={pending}>
          <Check aria-hidden />
          {w.apply}
        </Button>
      </PopoverTrigger>
      <PopoverContent align="end" className="flex w-80 flex-col gap-2 text-sm">
        <p className="font-medium">{w.applyTitle(tried.length)}</p>
        <ul className="flex flex-col gap-0.5 text-xs text-muted-foreground">
          {tried.map(({ change, item, words }) => (
            <li key={change.request_id} lang="fr">
              {item.key} · {words.join(" · ")}
            </li>
          ))}
        </ul>
        <label className="flex flex-col gap-1 text-xs text-muted-foreground">
          {w.note}
          <Textarea
            value={note}
            maxLength={NOTE_MAX}
            rows={2}
            onChange={(e) => setNote(e.target.value)}
            lang="fr"
            className="text-sm text-foreground"
          />
        </label>
        <p className="text-xs text-muted-foreground">{w.undoHint}</p>
        <div className="flex justify-end gap-2">
          <Button variant="ghost" size="sm" onClick={close}>
            {t.changes.cancel}
          </Button>
          <Button size="sm" onClick={() => onApply(note, close)} disabled={pending}>
            <Check aria-hidden />
            {pending ? w.applying : w.apply}
          </Button>
        </div>
      </PopoverContent>
    </Popover>
  );
}

/**
 * The bar once applied, for a moment (`APPLIED_SHOWN_MS`): « 1 correction appliquée. Annulable dans l'historique de
 * la demande. » and « Annuler », each entry's inverse through the change log.
 */
export function AppliedBar({
  entries,
  onDone,
  t,
}: {
  entries: readonly ChangeView[];
  /** Undone, or the moment passed: the bar leaves. */
  onDone: () => void;
  t: Dictionary;
}) {
  const w = t.plan.whatIf;
  const undo = useUndoOverrides();
  return (
    <section aria-live="polite" className="flex flex-col gap-1 border-y bg-ok-subtle/40 px-4 py-2.5 text-sm">
      <div className="flex flex-wrap items-center gap-2">
        <CircleCheck className="size-4 text-ok" aria-hidden />
        <span className="font-medium">{w.applied(entries.length)}</span>
        <span className="text-muted-foreground">{w.undoHint}</span>
        <Button
          variant="ghost"
          size="sm"
          className="ml-auto"
          onClick={() => undo.mutate(entries, { onSuccess: onDone })}
          disabled={undo.isPending}
        >
          <Undo2 aria-hidden />
          {undo.isPending ? w.undoing : w.undo}
        </Button>
      </div>
      {undo.isError && <p className="text-xs text-bad">{errorMessage(undo.error, t)}</p>}
    </section>
  );
}

/** How long « Annuler » stays on the bar after « Appliquer » (the request's history keeps it after). */
export const APPLIED_SHOWN_MS = 8_000;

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
  if (change.sprint) words.push(t.plan.pin.actions[change.sprint]);
  return words;
}
