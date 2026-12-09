"use client";

import { useCallback } from "react";
import { createLayoutStore } from "@/lib/layout-store";
import {
  clamp,
  DEFAULT_LAYOUT,
  LAYOUT_KEY,
  MODE_KEY,
  parseLayout,
  parseMode,
  SPLIT,
  STACK,
  toggleFold,
  type AskMode,
  type BenchPane,
} from "./bench-layout";

/* The workbench's layout and conversation switch, kept per browser by the shared layout store (as Flux's workspace). */

/** The shared panes' fold words, in the console's English (ADR-025). */
export const PANE_LABELS = {
  collapse: (pane: string) => `Fold ${pane}`,
  expand: (pane: string) => `Unfold ${pane}`,
};

const layout = createLayoutStore(LAYOUT_KEY, parseLayout, DEFAULT_LAYOUT);
const mode = createLayoutStore<AskMode>(MODE_KEY, parseMode, "alone");

export function useBenchLayout() {
  const { read, write } = layout;
  const current = layout.useLayout();
  const setSplit = useCallback((split: number) => write({ ...read(), split: clamp(SPLIT, split) }), [read, write]);
  const setStack = useCallback((stack: number) => write({ ...read(), stack: clamp(STACK, stack) }), [read, write]);
  const toggle = useCallback((pane: BenchPane) => write(toggleFold(read(), pane)), [read, write]);
  return { layout: current, setSplit, setStack, toggle };
}

export function useAskMode(): [AskMode, (next: AskMode) => void] {
  return [mode.useLayout(), mode.write];
}
