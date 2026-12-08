"use client";

import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { cn } from "@/lib/utils";
import { sideways } from "./object-chip";

/*
 * A line of chips with no scrollbar (owner, 2026-12-08): a breadcrumb, René's « Sujet » row. One line that still scrolls sideways (a trackpad, a
 * horizontal wheel, a vertical wheel through `sideways`, the keyboard's focus), with no bar: an edge fades out where
 * there is more to see. A breadcrumb opens scrolled to its end (`align="end"`, the step on screen being the last), the
 * « Sujet » row at its start (the subject first); a change of `deps` (a new step) scrolls it there again.
 */

const FADE = "24px";

export function FadeRow({
  children,
  deps,
  as: Tag = "ol",
  align = "end",
  className,
}: {
  children: ReactNode;
  deps: unknown;
  /** `ol` for a breadcrumb (its steps are `li`), `div` for a row of chips. */
  as?: "ol" | "div";
  align?: "start" | "end";
  className?: string;
}) {
  const row = useRef<HTMLElement>(null);
  const [edges, setEdges] = useState({ start: false, end: false });
  const measure = useCallback(() => {
    const el = row.current;
    if (!el) return;
    const start = el.scrollLeft > 1;
    const end = el.scrollLeft + el.clientWidth < el.scrollWidth - 1;
    setEdges((now) => (now.start === start && now.end === end ? now : { start, end }));
  }, []);

  useEffect(() => {
    const el = row.current;
    if (!el) return;
    el.scrollLeft = align === "end" ? el.scrollWidth : 0; // a breadcrumb: where the PO is, the last step
    measure();
  }, [deps, align, measure]);

  useEffect(() => {
    const el = row.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(measure);
    observer.observe(el);
    return () => observer.disconnect();
  }, [measure]);

  const mask = `linear-gradient(to right, ${edges.start ? "transparent" : "#000"} 0, #000 ${FADE}, #000 calc(100% - ${FADE}), ${
    edges.end ? "transparent" : "#000"
  } 100%)`;
  return (
    <Tag
      ref={row as never}
      onWheel={sideways}
      onScroll={measure}
      style={{ maskImage: mask, WebkitMaskImage: mask }}
      className={cn(
        "flex min-w-0 items-center gap-1 overflow-x-auto overflow-y-hidden text-muted-foreground",
        "[scrollbar-width:none] [&::-webkit-scrollbar]:hidden",
        className,
      )}
    >
      {children}
    </Tag>
  );
}
