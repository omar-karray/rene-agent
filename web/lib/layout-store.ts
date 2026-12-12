"use client";

import { useCallback, useSyncExternalStore } from "react";

/*
 * A screen's layout, one per browser (where its dividers sit, which panes or blocks are folded): a tiny external store
 * over localStorage. The server renders `fallback`, the stored layout takes over once hydrated. Keys are versioned: a
 * later shape gets a new key, and old browsers fall back to the default instead of misreading. Flux's workspace,
 * Priorisation's plan blocks, the console's question workbench and the developer's activity window each keep theirs.
 */

export type LayoutStore<T> = {
  /** The layout now: stored, else the fallback. */
  read: () => T;
  /**
   * Stores a new layout and tells every component that shows it. `transient`: while a drag runs, the screen follows
   * but nothing is stored; the drag's last write (without it) stores the result.
   */
  write: (next: T, options?: { transient?: boolean }) => void;
  /** The layout, as a hook. */
  useLayout: () => T;
};

/** `parse` reads what the key holds (null: nothing) and must return a valid layout for anything it is given. */
export function createLayoutStore<T>(key: string, parse: (raw: string | null) => T, fallback: T): LayoutStore<T> {
  let cache: T | null = null;
  const listeners = new Set<() => void>();

  function read(): T {
    if (cache === null) {
      try {
        cache = parse(window.localStorage.getItem(key));
      } catch {
        cache = fallback;
      }
    }
    return cache;
  }

  function write(next: T, options?: { transient?: boolean }): void {
    cache = next;
    if (options?.transient !== true) {
      try {
        window.localStorage.setItem(key, JSON.stringify(next));
      } catch {
        // storage disabled: the layout lasts for the page
      }
    }
    listeners.forEach((listener) => listener());
  }

  function subscribe(listener: () => void) {
    listeners.add(listener);
    return () => listeners.delete(listener);
  }

  const getServerSnapshot = () => fallback;
  function useLayout(): T {
    return useSyncExternalStore(subscribe, read, getServerSnapshot);
  }
  return { read, write, useLayout };
}

/** A media query as a boolean; `fallback` is the server's (and first hydration's) answer. */
export function useMediaQuery(query: string, fallback: boolean): boolean {
  return useSyncExternalStore(
    useCallback(
      (listener: () => void) => {
        const list = window.matchMedia(query);
        list.addEventListener("change", listener);
        return () => list.removeEventListener("change", listener);
      },
      [query],
    ),
    () => window.matchMedia(query).matches,
    () => fallback,
  );
}
