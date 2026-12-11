"use client";

import { createLayoutStore } from "@/lib/layout-store";
import { BENCH } from "../dictionary";
import type { SetSummary } from "./api";

/*
 * The set loaded in the workbench, kept per browser (round 8): a reload opens it again; a first visit loads none and
 * the sets card asks to load one. Only the id is kept; the page drops it when the set is gone.
 */

const F = BENCH.sets.folders;

/** The stored id (the store writes JSON): a non-empty string, which the page checks against the sets; else none. */
export function parseLoadedSet(raw: string | null): string | null {
  if (raw === null) return null;
  try {
    const value: unknown = JSON.parse(raw);
    return typeof value === "string" && value.trim() !== "" ? value : null;
  } catch {
    return null;
  }
}

const store = createLayoutStore<string | null>("po-copilot.bench.set.v1", parseLoadedSet, null);
const keep = (setId: string) => {
  if (store.read() !== setId) store.write(setId);
};

/** The id this browser loaded last, and how to keep another. */
export function useLoadedSet(): { setId: string | null; keep: (setId: string) => void } {
  return { setId: store.useLayout(), keep };
}

/** Where a set lives, as the card says it: its folder, the lead's sets, or none. */
export function folderOf(s: Pick<SetSummary, "read_only" | "folder">): string {
  return s.read_only ? F.lead : (s.folder ?? F.none);
}
