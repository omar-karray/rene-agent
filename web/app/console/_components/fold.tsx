"use client";

import { ChevronRight } from "lucide-react";
import { useCallback, useId, useMemo, useSyncExternalStore, type ReactNode } from "react";
import { cn } from "@/lib/utils";

/*
 * Foldable blocks whose fold state is remembered per browser: one localStorage entry per page, under a versioned key
 * (`po-copilot.console.arch.v1`) holding the folded block ids. Read as a small external store, like the locale
 * (components/locale.tsx): the server snapshot is "nothing folded", so hydration matches the prerendered page, then
 * React re-renders with what the browser remembers. A change in another tab follows through the `storage` event.
 */

const listeners = new Set<() => void>();

function subscribe(onChange: () => void) {
  listeners.add(onChange);
  window.addEventListener("storage", onChange);
  return () => {
    listeners.delete(onChange);
    window.removeEventListener("storage", onChange);
  };
}

function read(key: string): string {
  try {
    return window.localStorage.getItem(key) ?? "";
  } catch {
    return ""; // storage disabled: every block starts open
  }
}

function parse(raw: string): ReadonlySet<string> {
  try {
    const value: unknown = JSON.parse(raw);
    return new Set(Array.isArray(value) ? value.filter((id): id is string => typeof id === "string") : []);
  } catch {
    return new Set();
  }
}

export type Folds = {
  isFolded: (id: string) => boolean;
  toggle: (id: string) => void;
  /** Folds (or opens) every block named. */
  setAll: (ids: readonly string[], folded: boolean) => void;
};

/** The folded blocks of one page, remembered under `key`. */
export function useFolds(key: string): Folds {
  const raw = useSyncExternalStore(
    subscribe,
    () => read(key),
    () => "",
  );
  const folded = useMemo(() => parse(raw), [raw]);
  const write = useCallback(
    (next: ReadonlySet<string>) => {
      try {
        window.localStorage.setItem(key, JSON.stringify([...next].sort()));
      } catch {
        return; // storage disabled: the fold lasts until the page re-renders from the store
      }
      listeners.forEach((notify) => notify());
    },
    [key],
  );
  return {
    isFolded: (id) => folded.has(id),
    toggle: (id) => {
      const next = new Set(folded);
      if (!next.delete(id)) next.add(id);
      write(next);
    },
    setAll: (ids, fold) => {
      const next = new Set(folded);
      ids.forEach((id) => (fold ? next.add(id) : next.delete(id)));
      write(next);
    },
  };
}

/**
 * A block with a header that folds it: the title, then the blurb when open or `summary` (one line) when folded.
 * `aside` sits at the header's right, outside the toggle (a control of the block).
 */
export function FoldBlock({
  title,
  blurb,
  summary,
  folded,
  onToggle,
  aside,
  children,
}: {
  title: string;
  blurb: string;
  summary: ReactNode;
  folded: boolean;
  onToggle: () => void;
  aside?: ReactNode;
  children: ReactNode;
}) {
  const bodyId = useId();
  return (
    <section className={cn("rounded-xl border bg-background", folded ? "" : "pb-4")}>
      <div className="flex items-center gap-3 pr-3">
        <button
          type="button"
          onClick={onToggle}
          aria-expanded={!folded}
          aria-controls={bodyId}
          className="group flex min-w-0 flex-1 items-center gap-3 rounded-xl px-4 py-3 text-left outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <ChevronRight
            aria-hidden
            className={cn(
              "size-4 shrink-0 text-muted-foreground transition-transform group-hover:text-foreground",
              !folded && "rotate-90",
            )}
          />
          <h2 className="shrink-0 text-sm font-semibold tracking-wide uppercase">{title}</h2>
          <span className="min-w-0 truncate text-xs text-muted-foreground">{folded ? summary : blurb}</span>
        </button>
        {aside}
      </div>
      <div id={bodyId} hidden={folded} className="px-4">
        {children}
      </div>
    </section>
  );
}
