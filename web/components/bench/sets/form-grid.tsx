import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

/*
 * The sets dialog's forms (round 7: the console's modal standard, `components/kit/console/fields.tsx`): labels above
 * their control, hints muted below, one column. The system under test's inputs use the same rows (René's generator
 * form), so every label of a view reads alike. A numbered section heads each step of the generator.
 */

/** A range slider: the console's round focus ring (the kit's inputs'), no box at rest. */
export const RANGE =
  "h-4 min-w-0 cursor-pointer rounded-full accent-foreground outline-none focus-visible:ring-2 focus-visible:ring-ring/25 focus-visible:ring-offset-2 focus-visible:ring-offset-background disabled:cursor-not-allowed";

/** The one form template: one column, labels above. */
export const FORM_GRID = "grid min-w-0 gap-y-4 text-xs";

export function FormGrid({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={cn(FORM_GRID, className)}>{children}</div>;
}

/** A label above its control, the hint under it (the console's `Field`, for controls that hold several inputs). */
export function Row({ label, hint, children }: { label: ReactNode; hint?: ReactNode; children: ReactNode }) {
  return (
    <div className="flex min-w-0 flex-col gap-1.5" data-row>
      <span data-row-label className="text-xs font-medium text-foreground">
        {label}
      </span>
      <div className="min-w-0 space-y-1">{children}</div>
      {hint && <p className="text-xs leading-snug text-muted-foreground">{hint}</p>}
    </div>
  );
}

/** A numbered step of a form (the generator's). */
export function Section({ n, title, aside, children }: { n: number; title: string; aside?: ReactNode; children: ReactNode }) {
  return (
    <section aria-label={title} data-section={n} className="space-y-4 border-t pt-5 first:border-t-0 first:pt-0">
      <h3 className="flex items-center gap-2 text-sm font-medium">
        <span className="flex size-5 items-center justify-center rounded-full bg-muted text-[11px] text-muted-foreground tabular-nums">{n}</span>
        {title}
        {aside && <span className="ml-auto flex items-center gap-2 text-xs font-normal">{aside}</span>}
      </h3>
      {children}
    </section>
  );
}

/** A fold of a form, closed by default (the prompt preview, the advanced options). */
export function Fold({ summary, children, open }: { summary: ReactNode; children: ReactNode; open?: boolean }) {
  return (
    <details open={open} className="group rounded-lg border px-3 py-2 text-xs">
      <summary className="cursor-pointer text-muted-foreground select-none hover:text-foreground">{summary}</summary>
      <div className="pt-3">{children}</div>
    </details>
  );
}
