"use client";

import { useCallback, useMemo, useSyncExternalStore } from "react";
import { parsePicks, PICKS_STORAGE_KEY, RECOMMENDED, type Choice, type MomentId, type Picks } from "./picks";

/*
 * The owner's picks in this browser (localStorage, like the product's UI preferences): a tiny external store, so every
 * section reads the same picks and a reload keeps them. The server renders the recommended set; the stored one takes
 * over once hydrated. Storage refused (a private window): the picks last for the page.
 */

const listeners = new Set<() => void>();
let pageOnly: string | null = null;

function subscribe(onChange: () => void) {
  listeners.add(onChange);
  window.addEventListener("storage", onChange);
  return () => {
    listeners.delete(onChange);
    window.removeEventListener("storage", onChange);
  };
}

function read(): string | null {
  if (pageOnly !== null) return pageOnly;
  try {
    return window.localStorage.getItem(PICKS_STORAGE_KEY);
  } catch {
    return null;
  }
}

function write(picks: Picks) {
  const raw = JSON.stringify(picks);
  try {
    window.localStorage.setItem(PICKS_STORAGE_KEY, raw);
    pageOnly = null;
  } catch {
    pageOnly = raw;
  }
  listeners.forEach((notify) => notify());
}

export function usePicks() {
  const raw = useSyncExternalStore(subscribe, read, () => null);
  const picks = useMemo(() => parsePicks(raw), [raw]);
  const pick = useCallback((id: MomentId, choice: Choice) => write({ ...picks, [id]: choice }), [picks]);
  const reset = useCallback(() => write(RECOMMENDED), []);
  return { picks, pick, reset };
}
