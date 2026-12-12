"use client";

import { useEffect, useLayoutEffect, useRef, useState, type ReactNode, type RefObject } from "react";
import {
  FLASH_MS,
  MOUNT_GRACE_MS,
  flipShifts,
  listPhases,
  pickPlay,
  playMode,
  rewriteView,
  rowEntry,
  startRewrite,
  stepRewrite,
  type LiveEntry,
  type LiveField,
  type LiveKind,
  type PlayMode,
  type Rewrite,
  type RowPhase,
} from "@/lib/live-changes";
import { liveNow, useLiveEntries, writingRate } from "@/lib/live-store";
import { cn } from "@/lib/utils";
import { useReducedMotion } from "../chat/use-reveal";

/*
 * What a screen plays of a change that just landed (lib/live-changes.ts): a text rewritten (`useLivePlay`, drawn by
 * `AiText` with `live`), a row that changed (`useLiveRow`), rows that come and go (`useLiveList`), rows that move
 * (`useFlipRows`), a chip that changes state (`LiveSwap`). Each plays a change once, and only one that landed while it
 * was on screen (or just before it mounted: `MOUNT_GRACE_MS`).
 */

/** The object a text belongs to (« REQ-272 », « TH-31 », « FB-382 » for a need's chip) and which of its texts it is. */
export type LiveRef = { target: string; field?: LiveField };

/** The fade a row or chip comes in with, and the one it leaves with: the product's (tw-animate-css). */
export const ENTER = "animate-in fade-in-0 duration-300 ease-out";
export const LEAVE = "animate-out fade-out-0 duration-300 ease-in fill-mode-forwards pointer-events-none";
/** A leaving row is dropped once its fade is over. */
const LEAVE_MS = 320;
const SLIDE_MS = 320;

export type LivePlay = {
  /** What plays now; null: the text as it is. */
  mode: PlayMode | null;
  /** René's rewrite: what is written, the rest under the shimmer, whether his mark waves. */
  view: { written: string; rest: string; writing: boolean } | null;
};

type TextTrack = {
  text: string | null;
  entries: readonly LiveEntry[] | null;
  played: ReadonlySet<string>;
  mode: PlayMode | null;
  rewrite: Rewrite | null;
  /** A play's own id: its clock restarts for a new one. */
  take: number;
};

const IDLE: LivePlay = { mode: null, view: null };

/**
 * The play of `target`'s `field` whose text is `text` now. `shownAsRene`: the text carries René's mark (an undo's
 * words play as whoever wrote them). `target` null: nothing plays (a text with no live key).
 */
export function useLivePlay(target: string | null, field: LiveField, text: string, shownAsRene: boolean): LivePlay {
  const entries = useLiveEntries();
  const reduced = useReducedMotion();
  const [mountedAt] = useState(liveNow);
  const [track, setTrack] = useState<TextTrack>({ text: null, entries: null, played: new Set(), mode: null, rewrite: null, take: 0 });

  // What landed since the last render, adjusted while rendering (no frame shows the new text before its play starts).
  if (target !== null && (track.text !== text || track.entries !== entries)) {
    const found = pickPlay(entries, { key: target, field, text, prev: track.text, played: track.played, mountedAt });
    if (found === null) {
      setTrack({ ...track, text, entries });
    } else {
      const mode = playMode(found.entry.writer, shownAsRene, reduced);
      setTrack({
        text,
        entries,
        played: new Set(track.played).add(found.entry.id),
        mode,
        rewrite: mode === "type" ? startRewrite(found.before, found.after, writingRate()) : null,
        take: track.take + 1,
      });
    }
  }

  const { mode, take } = track;
  const typing = mode === "type";
  // René's rewrite, frame by frame; a flash, its time.
  useEffect(() => {
    if (mode === null) return;
    if (!typing) {
      const timer = setTimeout(() => setTrack((t) => (t.take === take ? { ...t, mode: null } : t)), FLASH_MS);
      return () => clearTimeout(timer);
    }
    let frame = 0;
    let prev = performance.now();
    const step = (now: number) => {
      const ms = Math.min(now - prev, 100);
      prev = now;
      let done = false;
      setTrack((t) => {
        if (t.take !== take || t.rewrite === null) return t;
        const next = stepRewrite(t.rewrite, ms);
        done = next.phase === "done";
        return done ? { ...t, mode: null, rewrite: null } : { ...t, rewrite: next };
      });
      if (!done) frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [mode, typing, take]);

  if (target === null || mode === null) return IDLE;
  return { mode, view: track.rewrite ? rewriteView(track.rewrite) : null };
}

const PLAY_CLASS: Record<PlayMode, string> = {
  type: "text-ai",
  "flash-ai": "live-flash-ai",
  "flash-po": "live-flash",
  flash: "live-flash",
};

/** Whose mark a played text carries now: René's while he writes (or his words flash), the PO's while theirs do. */
export function playMark(play: LivePlay, shownAsRene: boolean): "rene" | "po" {
  if (play.mode === "type" || play.mode === "flash-ai") return "rene";
  if (play.mode === "flash-po") return "po";
  return shownAsRene ? "rene" : "po";
}

/**
 * The words of a play: René's rewrite (what is written, the rest in its place under the shimmer: the box keeps its
 * size; the whole text for screen readers), or the text under its highlight, or the text alone.
 */
export function LiveWords({ play, text, lang, className }: { play: LivePlay; text: string; lang?: string; className?: string }) {
  const { mode, view } = play;
  return (
    <span
      lang={lang}
      data-live={mode ?? undefined}
      // violet at once while René writes; back to its own ink slowly once he is done (the settle, then the end)
      className={cn("rounded-[3px]", !view?.writing && "transition-colors duration-700", mode && PLAY_CLASS[mode], className)}
    >
      {view ? (
        <>
          <span aria-hidden>
            {view.written}
            {view.rest && <span className="typing-rest">{view.rest}</span>}
          </span>
          <span className="sr-only">{text}</span>
        </>
      ) : (
        text
      )}
    </span>
  );
}

/** A text that follows its object's changes, with no mark of its own (René's summary under his state line). */
export function LiveText({
  live,
  text,
  shownAsRene = true,
  lang,
  className,
}: {
  live: LiveRef;
  text: string;
  shownAsRene?: boolean;
  lang?: string;
  className?: string;
}) {
  const play = useLivePlay(live.target, live.field ?? "title", text, shownAsRene);
  return <LiveWords play={play} text={text} lang={lang} className={className} />;
}

type RowTrack = { entries: readonly LiveEntry[] | null; played: ReadonlySet<string>; flash: number };

const ROW_KINDS: readonly LiveKind[] = ["rewrite", "touched", "moved"];

/** A row (or card) whose object just changed: its short highlight's class, empty otherwise. */
export function useLiveRow(target: string | null): string {
  const entries = useLiveEntries();
  const [mountedAt] = useState(liveNow);
  const [track, setTrack] = useState<RowTrack>({ entries: null, played: new Set(), flash: 0 });
  if (target !== null && track.entries !== entries) {
    const found = rowEntry(entries, target, ROW_KINDS, track.played, mountedAt);
    setTrack(found ? { entries, played: new Set(track.played).add(found.id), flash: track.flash + 1 } : { ...track, entries });
  }
  const [shown, setShown] = useState(0);
  const { flash } = track;
  useEffect(() => {
    if (flash === 0) return;
    const timer = setTimeout(() => setShown(flash), FLASH_MS);
    return () => clearTimeout(timer);
  }, [flash]);
  return flash > shown ? "live-row" : "";
}

type ListTrack<T> = {
  items: readonly T[] | null;
  rows: { key: string; item: T; phase: RowPhase }[];
};

/**
 * A list's rows as a live change leaves them: a row it removed stays at its place a moment, fading out (`LEAVE`); a
 * row it added comes in fading (`ENTER`), its title typed by its own `AiText live`. Any other change of the list (a
 * filter, a sort, a page) shows at once.
 */
export function useLiveList<T>(items: readonly T[], keyOf: (item: T) => string): { key: string; item: T; phase: RowPhase }[] {
  const entries = useLiveEntries();
  const [track, setTrack] = useState<ListTrack<T>>({ items: null, rows: [] });
  if (track.items !== items) {
    const byKey = new Map(items.map((item) => [keyOf(item), item]));
    const before = new Map(track.rows.filter((r) => r.phase !== "leaving").map((r) => [r.key, r.item]));
    const { keys, phase } =
      track.items === null
        ? { keys: [...byKey.keys()], phase: new Map<string, RowPhase>() }
        : listPhases([...before.keys()], [...byKey.keys()], entries);
    setTrack({
      items,
      rows: keys.flatMap((key) => {
        const item = byKey.get(key) ?? before.get(key);
        return item === undefined ? [] : [{ key, item, phase: phase.get(key) ?? "steady" }];
      }),
    });
  }
  const leaving = track.rows.some((r) => r.phase === "leaving");
  useEffect(() => {
    if (!leaving) return;
    const timer = setTimeout(
      () => setTrack((t) => ({ ...t, rows: t.rows.filter((r) => r.phase !== "leaving") })),
      LEAVE_MS,
    );
    return () => clearTimeout(timer);
  }, [leaving]);
  return track.rows;
}

/** A row's class for its phase in `useLiveList`. */
export function phaseClass(phase: RowPhase): string {
  return phase === "entering" ? ENTER : phase === "leaving" ? LEAVE : "";
}

/**
 * Rows that a live priority change moved slide to their new place (FLIP): each element under `container` with a
 * `data-live-key` is measured before and after the change, and played from its old place to its new one. Only when a
 * fresh `moved` entry names one of them: a sort the PO chose shows at once. Less motion: no slide.
 */
export function useFlipRows(container: RefObject<HTMLElement | null>, order: string): void {
  const entries = useLiveEntries();
  const reduced = useReducedMotion();
  const tops = useRef<Map<string, number>>(new Map());
  const moved = entries.some((e) => e.kind === "moved");
  useLayoutEffect(() => {
    const root = container.current;
    if (!root) return;
    const els = [...root.querySelectorAll<HTMLElement>("[data-live-key]")];
    const next = new Map(els.map((el) => [el.dataset.liveKey ?? "", el.getBoundingClientRect().top]));
    if (moved && !reduced) {
      const shifts = flipShifts(tops.current, next);
      for (const el of els) {
        const dy = shifts.get(el.dataset.liveKey ?? "");
        if (dy === undefined) continue;
        el.animate([{ transform: `translateY(${dy}px)` }, { transform: "translateY(0)" }], {
          duration: SLIDE_MS,
          easing: "cubic-bezier(0.2, 0, 0, 1)",
        });
      }
    }
    tops.current = next;
  }, [container, order, moved, reduced]);
}

type SwapTrack = {
  value: string;
  /** The face drawn for `value`, kept from when it came: the old face of the next swap. */
  face: ReactNode;
  old: ReactNode | null;
  take: number;
  played: ReadonlySet<string>;
};

/**
 * A chip whose state a live change just changed (a need placed, set aside « plus tard » or « sans suite »; the request
 * key it shows): the old face fades out over the new one fading in. `value` says the face (its state, its key).
 */
export function LiveSwap({
  target,
  field = "placement",
  value,
  children,
}: {
  target: string;
  field?: LiveField;
  value: string;
  children: ReactNode;
}) {
  const entries = useLiveEntries();
  const [mountedAt] = useState(liveNow);
  const [track, setTrack] = useState<SwapTrack>({ value, face: children, old: null, take: 0, played: new Set() });
  if (track.value !== value) {
    const found = entries.find(
      (e) => e.field === field && e.keys.includes(target) && !track.played.has(e.id) && e.at >= mountedAt - MOUNT_GRACE_MS,
    );
    setTrack({
      value,
      face: children,
      old: found ? track.face : null,
      take: track.take + (found ? 1 : 0),
      played: found ? new Set(track.played).add(found.id) : track.played,
    });
  }
  const { take, old } = track;
  useEffect(() => {
    if (old === null) return;
    const timer = setTimeout(() => setTrack((t) => (t.take === take ? { ...t, old: null } : t)), LEAVE_MS);
    return () => clearTimeout(timer);
  }, [old, take]);
  if (old === null) return <>{children}</>;
  return (
    <span className="inline-grid">
      <span aria-hidden className={`[grid-area:1/1] ${LEAVE}`}>
        {old}
      </span>
      <span key={take} className={`[grid-area:1/1] ${ENTER}`}>
        {children}
      </span>
    </span>
  );
}
