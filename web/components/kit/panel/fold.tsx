"use client";

import { useId, useState, type ReactNode } from "react";
import { ChevronDown, ChevronRight } from "lucide-react";

import { cn } from "@/lib/utils";

/**
 * A panel's foot, folded (`Panel/Fold`): a rule, then one quiet line (its chevron, its label, and closed, what is
 * inside in a few words on the right); open, its content under it. The panel's « Détails ». Words from the caller.
 */
export function Fold({
  label,
  summary,
  defaultOpen = false,
  className,
  children,
}: {
  label: string;
  /** What is inside, shown while closed (« 2 modifications »). */
  summary?: ReactNode;
  defaultOpen?: boolean;
  className?: string;
  children: ReactNode;
}) {
  const [open, setOpen] = useState(defaultOpen);
  const id = useId();
  const Chevron = open ? ChevronDown : ChevronRight;
  return (
    <section data-slot="fold" className={cn("flex flex-col gap-3 border-t pt-3", className)}>
      <button
        type="button"
        aria-expanded={open}
        aria-controls={open ? id : undefined}
        onClick={() => setOpen((v) => !v)}
        className="-mx-1 flex min-w-0 items-center gap-1.5 rounded px-1 text-xs text-muted-foreground outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring/50"
      >
        <Chevron aria-hidden className="size-3.5 shrink-0" />
        <span className="font-medium">{label}</span>
        {!open && summary && <span className="ml-auto min-w-0 truncate text-[11px] tabular-nums">{summary}</span>}
      </button>
      {open && (
        <div id={id} className="flex flex-col gap-3 animate-in fade-in-0 duration-150">
          {children}
        </div>
      )}
    </section>
  );
}
