"use client";

import { useState } from "react";
import { Pin, PinOff } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { useApply, usePreview, type OperationArgs } from "@/lib/changes";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatNumber, type Locale } from "@/lib/i18n/locale";
import {
  NOTE_MAX,
  overrideAfter,
  pinChoices,
  pinOf,
  type FeatureItem,
  type PreviewView,
  type SprintChange,
  type SprintPin,
} from "@/lib/plan";
import { cn } from "@/lib/utils";
import { usePlanPreview } from "../priorisation/use-plan";
import { ErrorNote } from "./error-note";
import { MovesList } from "./plan-parts";
import { SIGNAL_TEXT } from "./status";
import { SectionLabel } from "./text";

/*
 * The PO's pin on the next sprint (ADR-092): « Mettre dans le prochain sprint », « Pas ce sprint », « Retirer
 * l'épingle ». The pin acts on the « prochain sprint » line only; code places the pinned-in features above it first,
 * then fills the room left in plan order, and keeps the pinned-out ones below. Each choice is previewed (what the line
 * would move, `POST /prioritize/preview`, nothing saved; whether the change log accepts it, `POST /changes/preview`),
 * then confirmed (`POST /changes`, operation `reprioritize`), and « Annuler » in the request's history takes it back.
 * The same pieces serve the « pourquoi » side view and the request page's plan block.
 */

const PIN_ICON: Record<SprintPin, typeof Pin> = { in: Pin, out: PinOff };

/** The small pin on a plan row: the PO pinned it in or kept it out of the next sprint. Neutral: her choice. */
export function PinMarker({ pin, t }: { pin: SprintPin | null; t: Dictionary }) {
  if (pin === null) return null;
  const Icon = PIN_ICON[pin];
  const label = t.plan.pin.marker[pin];
  return (
    <span title={label} className="inline-flex shrink-0 items-center pt-0.5 text-muted-foreground">
      <Icon className="size-3.5" aria-hidden />
      <span className="sr-only">{label}</span>
    </span>
  );
}

/** « 41 points épinglés pour 32 de capacité … », when the pinned-in points exceed one sprint's: code's numbers. */
export function PinnedOverCapacity({
  view,
  locale,
  t,
  className,
}: {
  view: { pinned_points?: number; pinned_over_capacity?: boolean; horizon: { next_sprint_points: number } };
  locale: Locale;
  t: Dictionary;
  className?: string;
}) {
  if (!view.pinned_over_capacity) return null;
  const n = (value: number) => formatNumber(value, locale, 1);
  return (
    <p role="status" className={cn("text-xs", SIGNAL_TEXT.attention, className)}>
      {t.plan.pin.overCapacity(n(view.pinned_points ?? 0), n(view.horizon.next_sprint_points))}
    </p>
  );
}

/** A feature's pin: where it stands, the Won't it contradicts if any, and the choices left, each in its dialog. */
export function SprintPinControl({
  item,
  lens,
  locale,
  t,
}: {
  item: FeatureItem;
  /** The lens the plan is read under, for the preview's moves. */
  lens: string | null;
  locale: Locale;
  t: Dictionary;
}) {
  const p = t.plan.pin;
  const pin = pinOf(item);
  const [open, setOpen] = useState<SprintChange | null>(null);
  return (
    <section aria-labelledby={`pin-${item.request_id}`} className="flex flex-col gap-1.5 text-sm">
      {/* A quiet sub-label, as « Pourquoi ce rang ? » around it (the panel's direction: no uppercase title). */}
      <h3 id={`pin-${item.request_id}`} className="flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
        {p.label}
        <PinMarker pin={pin} t={t} />
      </h3>
      <p className={pin === null ? "text-xs text-muted-foreground" : undefined}>{pin === null ? p.none : p.state[pin]}</p>
      {pin === "in" && item.moscow.category === "wont" && <p className={cn("text-xs", SIGNAL_TEXT.attention)}>{p.wont}</p>}
      <div className="flex flex-wrap gap-2">
        {pinChoices(pin).map((choice) => {
          const Icon = choice === "out" ? PinOff : Pin;
          return (
            <Button key={choice} size="sm" variant={choice === "none" ? "ghost" : "outline"} onClick={() => setOpen(choice)}>
              <Icon aria-hidden />
              {p.actions[choice]}
            </Button>
          );
        })}
      </div>
      {open !== null && <PinDialog item={item} change={open} lens={lens} onClose={() => setOpen(null)} locale={locale} t={t} />}
    </section>
  );
}

/**
 * One pin change, previewed then confirmed: the moves code computed for it, the over-capacity sentence when it applies,
 * the change log's refusal if any, an optional note, then « Annuler » / confirm. The note is the override's own (an
 * empty one keeps the current note).
 */
function PinDialog({
  item,
  change,
  lens,
  onClose,
  locale,
  t,
}: {
  item: FeatureItem;
  change: SprintChange;
  lens: string | null;
  onClose: () => void;
  locale: Locale;
  t: Dictionary;
}) {
  const p = t.plan.pin;
  const e = t.changes.edit;
  const [note, setNote] = useState("");
  const preview = usePlanPreview({ lens, changes: [{ request_id: item.request_id, sprint: change }] });
  const args = (text: string): OperationArgs => ({
    operation: "reprioritize",
    request: item.request_id,
    override: overrideAfter(item.override, { request_id: item.request_id, sprint: change }, text),
  });
  // The change log's answer on the pin itself (the note never makes it refused or accepted), asked once.
  const check = usePreview(args(""));
  const apply = useApply();
  const ready = check.isSuccess && check.data.refused === null && !apply.isPending;
  return (
    <Dialog open onOpenChange={(next) => !next && onClose()}>
      <DialogContent closeLabel={e.cancel} className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{p.titles[change](item.key)}</DialogTitle>
          <DialogDescription>{p.hints[change]}</DialogDescription>
        </DialogHeader>
        <div aria-live="polite" className="flex flex-col gap-2">
          <SectionLabel>{e.willDo}</SectionLabel>
          {preview.isError ? (
            <ErrorNote error={preview.error} />
          ) : preview.data ? (
            <PinMoves preview={preview.data} locale={locale} t={t} />
          ) : (
            <Skeleton className="h-10 w-full" aria-label={t.plan.whatIf.loading} />
          )}
          {check.isError ? (
            <ErrorNote error={check.error} />
          ) : check.data?.refused ? (
            <p role="alert" className="rounded-md border border-warn-line bg-warn-subtle px-3 py-2 text-sm text-warn">
              {e.refused[check.data.refused]}
            </p>
          ) : null}
        </div>
        <label className="flex flex-col gap-1 text-sm">
          <span className="text-muted-foreground">{p.note}</span>
          <Textarea value={note} maxLength={NOTE_MAX} rows={2} onChange={(ev) => setNote(ev.target.value)} lang="fr" />
        </label>
        <p className="text-xs text-muted-foreground">{p.undoHint}</p>
        {apply.isError && <ErrorNote error={apply.error} byStatus={{ 409: e.conflict }} tone="warn" />}
        <DialogFooter>
          <Button variant="outline" onClick={onClose} disabled={apply.isPending}>
            {e.cancel}
          </Button>
          <Button disabled={!ready} onClick={() => apply.mutate(args(note), { onSuccess: onClose })}>
            {apply.isPending ? e.applying : p.confirm[change]}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function PinMoves({ preview, locale, t }: { preview: PreviewView; locale: Locale; t: Dictionary }) {
  return (
    <div className="flex flex-col gap-1.5">
      <MovesList moves={preview.moves} cutBefore={preview.cut_line_before} cutAfter={preview.cut_line_after} t={t} />
      <PinnedOverCapacity view={preview} locale={locale} t={t} />
    </div>
  );
}
