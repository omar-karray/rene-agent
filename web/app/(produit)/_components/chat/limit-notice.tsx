"use client";

import { useEffect, useState } from "react";
import { X } from "lucide-react";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatTime, type Locale } from "@/lib/i18n/locale";
import { modelFamily } from "@/lib/health";
import {
  READY_GRACE_S,
  countdown,
  limitNotice,
  sameLocalDay,
  waitsNot,
  secondsLeft,
  type LimitNotice,
  type ProviderLimitView,
} from "@/lib/provider-limit";

/*
 * The provider's rate limit or quota (rev 3), docked on top of René's composer: the top of the input's own frame, one
 * shape with it, the way Claude Code shows « you've reached your limit » in a small panel attached above its prompt.
 * Calm, not an alarm: what happened (« Limite atteinte sur gemma-4 · Google AI Studio »), until when (a live countdown,
 * the day's reset in the PO's own time, or « in a moment »), and what the PO can do: switch model (the composer's own
 * model menu), try again once the wait is over, or close it. The rules are lib/provider-limit.ts; the thread keeps a
 * calm line for the turn (chat-entry.tsx).
 */

/**
 * The notice the composer shows now, read again from the thread: its clock moves only at the notice's own turning
 * points (read fresh when a limit shows, the wait over, the grace over), so the thread does not render every second;
 * the countdown ticks inside the notice. The clock is first read after the page is drawn (never while it is
 * prerendered). `dismissed`: the turns whose notice the PO closed, for this view only.
 */
export function useLimitNotice(entries: readonly { kind: string; turn: number; limit?: unknown; question?: string | null }[]) {
  const [now, setNow] = useState(0); // 0: not read yet
  const [dismissed, setDismissed] = useState<ReadonlySet<number>>(() => new Set());
  const candidate = limitNotice(entries, now, dismissed);
  const notice = now === 0 ? null : candidate;
  const until = candidate ? Date.parse(candidate.limit.until) : null;
  const grace = candidate && waitsNot(candidate.limit.kind) ? 0 : READY_GRACE_S * 1000;
  useEffect(() => {
    if (until === null) return;
    const at = Date.now();
    const stale = Math.abs(at - now) > 1000; // a limit just arrived, or the clock was never read
    const next = [until, until + grace].find((t) => t > at); // the wait over, then the grace over
    const delay = stale || next === undefined ? 0 : next - at + 50;
    const timer = window.setTimeout(() => setNow(Date.now()), delay);
    return () => window.clearTimeout(timer);
  }, [until, grace, now]);
  return {
    notice,
    dismiss: (turn: number) => setDismissed((d) => new Set(d).add(turn)),
  };
}

/** « gemma-4 · Google AI Studio »: the model's short name, then where it runs. */
export function limitModel(limit: ProviderLimitView): string {
  const name = limit.model ? modelFamily(limit.model) : "";
  return [name, limit.label].filter(Boolean).join(" · ");
}

/**
 * A run's line on a page when the provider's limit stopped it (Analyse, Priorisation): « Limite du fournisseur
 * atteinte : quota du jour épuisé chez Google AI Studio, de nouveau disponible demain à 09:00. » No dock on pages.
 */
export function limitLine(limit: ProviderLimitView, locale: Locale, t: Dictionary): string {
  const w = t.common.limit;
  const time = formatTime(limit.until, locale) ?? "";
  if (limit.kind === "minute") return w.minute(limit.label, time);
  if (limit.kind === "day") return w.day(limit.label, sameLocalDay(limit.until, Date.now()) ? w.todayAt(time) : w.tomorrowAt(time));
  if (limit.kind === "busy") return w.busy(limit.label);
  return w.unknown(limit.label);
}

/** The notice's title: « Limite atteinte sur gemma-4 · Google AI Studio », or « gemma-4 · Google AI Studio très sollicité ». */
export function noticeTitle(limit: ProviderLimitView, t: Dictionary): string {
  return limit.kind === "busy" ? t.chat.limit.busyTitle(limitModel(limit)) : t.chat.limit.title(limitModel(limit));
}

/** The notice's line on when, in the PO's words: a countdown, the day's reset in their own time, or « in a moment ». */
function whenLine(limit: ProviderLimitView, left: number, now: number, locale: Locale, t: Dictionary): string {
  const w = t.chat.limit;
  if (limit.kind === "day") {
    const time = formatTime(limit.until, locale) ?? "";
    return w.day(sameLocalDay(limit.until, now) ? t.common.limit.todayAt(time) : t.common.limit.tomorrowAt(time));
  }
  if (limit.kind === "unknown") return w.unknown;
  if (limit.kind === "busy") return w.busy;
  return left > 0 ? w.minute(countdown(left)) : w.ready;
}

export function LimitNotice({
  notice,
  onSwitchModel,
  onRetry,
  onClose,
  locale,
  t,
}: {
  notice: LimitNotice;
  /** Opens the composer's model menu; none while the providers' health is not known (no menu to open). */
  onSwitchModel?: () => void;
  /** Sends the failed turn's question again, as the thread's « Réessayer » does; none without a question. */
  onRetry?: () => void;
  onClose: () => void;
  locale: Locale;
  t: Dictionary;
}) {
  const w = t.chat.limit;
  const { limit } = notice;
  const [now, setNow] = useState(() => Date.now());
  const ticking = limit.kind === "minute" && notice.left > 0;
  useEffect(() => {
    if (!ticking) return;
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [ticking]);
  const left = ticking ? secondsLeft(limit, now) : notice.left;
  const canRetry = notice.canRetry || (limit.kind === "minute" && left === 0);
  const action =
    "rounded-md px-1.5 py-0.5 text-xs font-medium text-ai outline-none transition-colors hover:bg-ai/10 focus-visible:ring-2 focus-visible:ring-ai/50";
  return (
    <section
      aria-label={w.region}
      className="flex flex-col gap-0.5 rounded-t-[11px] border-b border-ai/20 bg-ai-muted py-2 pr-1.5 pl-3"
    >
      <div className="flex min-w-0 items-center gap-2">
        <p className="min-w-0 flex-1 truncate text-xs font-medium text-ai" title={noticeTitle(limit, t)}>
          {noticeTitle(limit, t)}
        </p>
        <button
          type="button"
          onClick={onClose}
          aria-label={w.close}
          title={w.close}
          className="inline-flex size-5 shrink-0 items-center justify-center rounded-md text-ai/70 outline-none transition-colors hover:bg-ai/10 hover:text-ai focus-visible:ring-2 focus-visible:ring-ai/50"
        >
          <X className="size-3.5" aria-hidden />
        </button>
      </div>
      <div className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1">
        <p className="min-w-0 flex-1 text-xs text-foreground/80 tabular-nums">{whenLine(limit, left, now, locale, t)}</p>
        {/* the countdown's seconds are not read out; its end is, once */}
        <span className="sr-only" aria-live="polite">
          {limit.kind === "minute" && left === 0 ? w.ready : ""}
        </span>
        <div className="-my-0.5 flex shrink-0 items-center gap-0.5">
          {onSwitchModel && (
            <button type="button" onClick={onSwitchModel} className={action}>
              {w.switchModel}
            </button>
          )}
          {canRetry && onRetry && (
            <button type="button" onClick={onRetry} className={action}>
              {w.retry}
            </button>
          )}
        </div>
      </div>
    </section>
  );
}
