"use client";

import type { KeyboardEvent, PointerEvent } from "react";
import type { Edges } from "@/lib/float-window";
import { cn } from "@/lib/utils";

/** A floating window's resize handles: four edges, four corners (the bottom-right one also takes the keyboard). */
const HANDLES: { edges: Edges; className: string }[] = [
  { edges: { n: true }, className: "inset-x-3 top-0 h-1.5 cursor-ns-resize" },
  { edges: { s: true }, className: "inset-x-3 bottom-0 h-1.5 cursor-ns-resize" },
  { edges: { w: true }, className: "inset-y-3 left-0 w-1.5 cursor-ew-resize" },
  { edges: { e: true }, className: "inset-y-3 right-0 w-1.5 cursor-ew-resize" },
  { edges: { n: true, w: true }, className: "top-0 left-0 size-3 cursor-nwse-resize" },
  { edges: { n: true, e: true }, className: "top-0 right-0 size-3 cursor-nesw-resize" },
  { edges: { s: true, w: true }, className: "bottom-0 left-0 size-3 cursor-nesw-resize" },
];

/**
 * The handles laid over a floating window's edges (René's, the activity window's): a press on one starts a resize
 * from those edges (`onResize`); the bottom-right corner is also a button the arrow keys resize (`onKey`). `ring`:
 * the corner's focus ring, in the window's accent.
 */
export function ResizeHandles({
  label,
  onResize,
  onKey,
  ring,
}: {
  label: string;
  onResize: (e: PointerEvent<HTMLElement>, edges: Edges) => void;
  onKey: (e: KeyboardEvent<HTMLElement>) => void;
  ring: string;
}) {
  return (
    <>
      {HANDLES.map((h) => (
        <div key={h.className} aria-hidden onPointerDown={(e) => onResize(e, h.edges)} className={cn("absolute", h.className)} />
      ))}
      <div
        role="button"
        tabIndex={0}
        aria-label={label}
        title={label}
        onPointerDown={(e) => onResize(e, { s: true, e: true })}
        onKeyDown={onKey}
        className={cn("group absolute right-0 bottom-0 size-4 cursor-nwse-resize rounded-br-2xl outline-none focus-visible:ring-2", ring)}
      >
        <span className="absolute right-1 bottom-1 size-1.5 rounded-full bg-border opacity-0 transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100" />
      </div>
    </>
  );
}
