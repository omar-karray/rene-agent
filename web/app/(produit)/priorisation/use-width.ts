"use client";

import { useCallback, useEffect, useState } from "react";

/**
 * An element's width in px, followed as it changes (the docked chat, the side panel, the window): what the plan's
 * columns and the capacity head's words are chosen by (`lib/plan-columns.ts`). null until measured, so the server
 * renders the widest layout and the browser narrows it once hydrated.
 */
export function useWidth<T extends HTMLElement>(): [(node: T | null) => void, number | null] {
  const [node, setNode] = useState<T | null>(null);
  const [width, setWidth] = useState<number | null>(null);
  const ref = useCallback((el: T | null) => setNode(el), []);
  useEffect(() => {
    if (!node || typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(([entry]) => setWidth(Math.round(entry.contentRect.width)));
    observer.observe(node);
    return () => observer.disconnect();
  }, [node]);
  return [ref, width];
}
