"use client";

import { useEffect, useLayoutEffect, useRef, useState, type ReactNode, type RefObject } from "react";
import { CircleAlert } from "lucide-react";
import { ReneMark } from "@/components/kit/rene-mark";
import { useLocale, useT } from "@/components/locale";
import { BRAND } from "@/lib/brand";
import { formatDuration } from "@/lib/i18n/locale";
import { rewriteView, startRewrite, stepRewrite, type Rewrite } from "@/lib/live-changes";
import { outcomeLine, workingLabel, type ObjectWork, type WorkKind } from "@/lib/live-work";
import { writingRate } from "@/lib/live-store";
import { cn } from "@/lib/utils";
import { useReducedMotion } from "../chat/use-reveal";
import { useReneOn } from "./live-work";

/*
 * René at work on an object, as the screens draw it (R7, design-2/rene-live/spec.md): the state sits where the result
 * will land. While a step works, his mark loops (`ReneMark motion="working"`, the only motion and the only sign: no
 * spinner) beside the step in his violet; once it is done, the mark rests and the outcome (code's words from the row)
 * reads in the foreground for the API's window (30 s), then the object settles into today's look. Code's numbers
 * (a count, the time since the step began) stay neutral mono. The words come from the dictionaries (`t.live`); the
 * name, where a sentence needs it, from `BRAND` (the dictionaries never hold it).
 */

/** Whole seconds since `since` (ms, the API's clock), ticking every second while `since` is set; never negative. */
export function useSecondsSince(since: number | null): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (since === null) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [since]);
  return since === null ? 0 : Math.max(0, Math.floor((now - since) / 1000));
}

/** How long a step has been going on, code's: « 12 s », « 1 min 20 s », neutral mono. */
export function Elapsed({ since, className }: { since: number; className?: string }) {
  const locale = useLocale();
  const seconds = useSecondsSince(since);
  return (
    <span aria-hidden className={cn("font-mono text-[11px] whitespace-nowrap text-muted-foreground tabular-nums", className)}>
      {formatDuration(Math.max(seconds, 1), locale)}
    </span>
  );
}

/**
 * A step going on: the working mark, the step in violet, then code's count and the time since it began (neutral mono,
 * « · »-separated). `size`: the mark's (12 on a row, 14 in a panel).
 */
export function ReneWorking({
  label,
  since,
  count,
  size = 12,
  className,
}: {
  label: string;
  since?: number | null;
  count?: ReactNode;
  size?: number;
  className?: string;
}) {
  return (
    <span data-rene-live="working" className={cn("inline-flex min-w-0 items-center gap-1.5", className)}>
      <ReneMark size={size} motion="working" />
      <span className="min-w-0 truncate text-ai">{label}</span>
      {count != null && (
        <span className="shrink-0 font-mono text-[11px] text-muted-foreground tabular-nums">
          <span aria-hidden>· </span>
          {count}
        </span>
      )}
      {since != null && (
        <span className="shrink-0 text-muted-foreground">
          <span aria-hidden>· </span>
          <Elapsed since={since} />
        </span>
      )}
    </span>
  );
}

/** What a step found: the mark at rest and the outcome in the foreground; a failure, its mark and « rien n'a changé ». */
export function ReneFound({
  text,
  failed = false,
  size = 12,
  sentence = false,
  className,
}: {
  text: string;
  failed?: boolean;
  size?: number;
  /** The line starts a sentence of its own (a card's line): its first letter in capital. */
  sentence?: boolean;
  className?: string;
}) {
  const t = useT();
  return (
    <span data-rene-live={failed ? "failed" : "found"} className={cn("inline-flex min-w-0 items-center gap-1.5", className)}>
      {failed ? (
        <CircleAlert aria-hidden strokeWidth={2} style={{ width: size, height: size }} className="shrink-0 text-bad" />
      ) : (
        <ReneMark size={size} />
      )}
      <span className={cn("min-w-0 truncate text-foreground", sentence && "first-letter:uppercase")}>{text}</span>
      {failed && <span className="shrink-0 text-muted-foreground">· {t.live.unchanged}</span>}
    </span>
  );
}

/** One object's work as one line: the step while it runs, then what it found; null when it says nothing. */
export function WorkLine({
  work,
  size = 12,
  sentence = false,
  className,
}: {
  work: ObjectWork;
  size?: number;
  sentence?: boolean;
  className?: string;
}) {
  const t = useT();
  if (work.phase === "start") {
    return <ReneWorking label={workingLabel(work, t.live)} since={work.since} size={size} className={className} />;
  }
  const found = outcomeLine(work, t.live);
  if (found === null) return null;
  return <ReneFound text={found} failed={work.phase === "fail"} size={size} sentence={sentence} className={className} />;
}

/**
 * A panel's strip (board 5, A): under its header, the same in the request, theme and story panels and the Stories
 * pane. While a step works on the object: « René travaille sur cette demande · rapproche du backlog », « depuis 12 s »
 * on the right; once done, « René a fini · <outcome> · à l'instant » for the API's window; failed, on the bad fill.
 * Nothing while nothing happens: the body keeps its place. It comes in sliding (its height), as it goes.
 */
export function ReneStrip({ kind, id, className }: { kind: WorkKind; id: number | null | undefined; className?: string }) {
  const work = useReneOn(kind, id);
  const t = useT();
  const s = t.live.strip;
  if (work === null) return null;
  const working = work.phase === "start";
  const failed = work.phase === "fail";
  const found = working ? null : outcomeLine(work, t.live);
  if (!working && found === null) return null;
  return (
    <div
      role="status"
      data-rene-strip={work.phase}
      className={cn(
        "flex h-9 shrink-0 items-center gap-2 border-b px-4 text-xs",
        "animate-in fade-in-0 slide-in-from-top-2 duration-200 motion-reduce:animate-none",
        failed ? "border-bad-line bg-bad-subtle" : "border-ai/25 bg-ai-muted",
        className,
      )}
    >
      {failed ? (
        <CircleAlert aria-hidden className="size-3.5 shrink-0 text-bad" />
      ) : (
        <ReneMark size={14} motion={working ? "working" : "rest"} />
      )}
      <span className="flex min-w-0 flex-1 items-center gap-1.5 truncate">
        <span className="shrink-0 font-medium text-foreground">
          {BRAND.name} {working ? (s.working[kind] ?? s.working.request) : failed ? s.failed : s.done}
        </span>
        <span aria-hidden className="text-muted-foreground">
          ·
        </span>
        <span className={cn("min-w-0 truncate", working ? "text-ai" : "text-foreground")}>
          {working ? workingLabel(work, t.live) : found}
        </span>
        {failed && <span className="shrink-0 text-muted-foreground">· {t.live.unchanged}</span>}
      </span>
      {working ? (
        <span className="shrink-0 font-mono text-[11px] text-muted-foreground tabular-nums">
          <StripSince since={work.since} />
        </span>
      ) : (
        <span className="shrink-0 text-muted-foreground">{s.justNow}</span>
      )}
    </div>
  );
}

function StripSince({ since }: { since: number }) {
  const t = useT();
  const locale = useLocale();
  const seconds = useSecondsSince(since);
  return <>{t.live.since(formatDuration(Math.max(seconds, 1), locale))}</>;
}

/**
 * René's words typed in as they arrive (a title his step just wrote), at the chat's pace, once, in his violet; the rest
 * of the box kept under the shimmer so nothing jumps; then back to the ink around it (today's live play). Less motion
 * asked: the words at once.
 */
export function TypedText({ text, className }: { text: string; className?: string }) {
  const reduced = useReducedMotion();
  const [rewrite, setRewrite] = useState<{ for: string; r: Rewrite } | null>(null);
  if (!reduced && (rewrite === null || rewrite.for !== text)) setRewrite({ for: text, r: startRewrite("", text, writingRate()) });
  const playing = !reduced && rewrite !== null && rewrite.r.phase !== "done";
  useEffect(() => {
    if (!playing) return;
    let frame = 0;
    let prev = performance.now();
    const step = (now: number) => {
      const ms = Math.min(now - prev, 100);
      prev = now;
      setRewrite((held) => (held === null ? held : { ...held, r: stepRewrite(held.r, ms) }));
      frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [playing]);
  if (!playing || rewrite === null) return <span className={cn("transition-colors duration-700", className)}>{text}</span>;
  const view = rewriteView(rewrite.r);
  return (
    <span className={cn("text-ai", className)}>
      <span aria-hidden>
        {view.written}
        {view.rest && <span className="typing-rest">{view.rest}</span>}
      </span>
      <span className="sr-only">{text}</span>
    </span>
  );
}

const LAND_MS = 320;

/**
 * A card René just saved slides from the place its draft held (first in the list) to its sorted place (FLIP): each
 * element under `container` with a `data-live-key` is measured on every change of `order`; one whose key was
 * `landing` (a saved draft's card) on the render before plays from its old box to its new one. Less motion: no slide.
 */
export function useFlipLanding(container: RefObject<HTMLElement | null>, order: string, landing: readonly string[]): void {
  const reduced = useReducedMotion();
  const boxes = useRef<Map<string, { x: number; y: number }>>(new Map());
  const wasLanding = useRef<ReadonlySet<string>>(new Set());
  useLayoutEffect(() => {
    const root = container.current;
    if (!root) return;
    const els = [...root.querySelectorAll<HTMLElement>("[data-live-key]")];
    const next = new Map(
      els.map((el) => {
        const r = el.getBoundingClientRect();
        return [el.dataset.liveKey ?? "", { x: r.left, y: r.top }] as const;
      }),
    );
    if (!reduced) {
      for (const el of els) {
        const key = el.dataset.liveKey ?? "";
        const before = boxes.current.get(key);
        const now = next.get(key);
        if (!wasLanding.current.has(key) || before === undefined || now === undefined) continue;
        const dx = before.x - now.x;
        const dy = before.y - now.y;
        if (dx === 0 && dy === 0) continue;
        el.animate([{ transform: `translate(${dx}px, ${dy}px)` }, { transform: "translate(0, 0)" }], {
          duration: LAND_MS,
          easing: "cubic-bezier(0.2, 0, 0, 1)",
        });
      }
    }
    boxes.current = next;
    wasLanding.current = new Set(landing);
  }, [container, order, landing, reduced]);
}
