import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

/*
 * The sets panel's forms (owner, round 6: « each label aligned with its control in one grid »), built like the
 * console's model editor (`app/console/settings/models/model-editor.tsx`): a two-column grid, the label muted on the
 * left, the control on the right. Every grid of the panel takes the same first column, so labels line up from one
 * section to the next, the system under test's inputs included (René's form uses these too). A numbered section
 * heads each part of the generator.
 */

/** The one column template: a fixed label column, then the control. */
export const FORM_GRID = "grid items-start gap-x-4 gap-y-3 text-xs md:grid-cols-[8rem_minmax(0,1fr)]";

export function FormGrid({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={cn(FORM_GRID, className)}>{children}</div>;
}

/** A label and its control, two cells of a `FormGrid`; the hint under the control. */
export function Row({ label, hint, children }: { label: ReactNode; hint?: ReactNode; children: ReactNode }) {
  return (
    <>
      <span data-row-label className="pt-1.5 text-muted-foreground">
        {label}
      </span>
      <div className="min-w-0 space-y-1">
        {children}
        {hint && <p className="text-[11px] leading-snug text-muted-foreground">{hint}</p>}
      </div>
    </>
  );
}

/** A row that spans both columns (a fold, a note). */
export function Wide({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={cn("min-w-0 md:col-span-2", className)}>{children}</div>;
}

/** A numbered part of a form (the generator's four). */
export function Section({ n, title, aside, children }: { n: number; title: string; aside?: ReactNode; children: ReactNode }) {
  return (
    <section aria-label={title} data-section={n} className="space-y-3 border-t pt-4 first:border-t-0 first:pt-0">
      <h3 className="flex items-center gap-2 text-sm font-medium">
        <span className="flex size-5 items-center justify-center rounded-full border text-[11px] text-muted-foreground tabular-nums">{n}</span>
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
    <details open={open} className="group rounded-md border px-3 py-2 text-xs">
      <summary className="cursor-pointer text-muted-foreground select-none hover:text-foreground">{summary}</summary>
      <div className="pt-3">{children}</div>
    </details>
  );
}
