"use client";

import { useCallback } from "react";
import { clamp, DEFAULT_LAYOUT, LAYOUT_KEY, PANEL, parseLayout, SPLIT, toggleFold, type BenchPane } from "@/lib/bench-layout";
import { createLayoutStore } from "@/lib/layout-store";
import { BENCH } from "../dictionary";

/* The workbench's layout, kept per browser by the shared layout store (as Flux's workspace). */

/** The shared panes' fold words, in the console's English (ADR-025). */
export const PANE_LABELS = BENCH.workbench.paneLabels;

const layout = createLayoutStore(LAYOUT_KEY, parseLayout, DEFAULT_LAYOUT);

export function useBenchLayout() {
  const { read, write } = layout;
  const current = layout.useLayout();
  const setSplit = useCallback((split: number) => write({ ...read(), split: clamp(SPLIT, split) }), [read, write]);
  const toggle = useCallback((pane: BenchPane) => write(toggleFold(read(), pane)), [read, write]);
  const setPanel = useCallback((panel: number) => write({ ...read(), panel: clamp(PANEL, panel) }), [read, write]);
  return { layout: current, setSplit, setPanel, toggle };
}
