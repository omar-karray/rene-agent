"use client";

import { useMemo, useSyncExternalStore } from "react";
import type { Viewport } from "@/lib/float-window";

// The viewport as a stable string snapshot ("1440x900"): a new object per read would re-render forever.
function subscribeViewport(listener: () => void) {
  window.addEventListener("resize", listener);
  return () => window.removeEventListener("resize", listener);
}
const viewportKey = () => `${window.innerWidth}x${window.innerHeight}`;

/** The viewport, following resizes (the server assumes 1440 × 900). */
export function useViewport(): Viewport {
  const key = useSyncExternalStore(subscribeViewport, viewportKey, () => "1440x900");
  const [width, height] = key.split("x").map(Number);
  return useMemo(() => ({ width, height }), [width, height]);
}
