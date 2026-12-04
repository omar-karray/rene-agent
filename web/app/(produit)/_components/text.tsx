import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

/**
 * A number or an id as the API gave it: IBM Plex Mono with tabular figures, so columns of scores and counts line up
 * and a « #123 » reads as an identifier. Formatting (decimals, locale) is the caller's, through lib/i18n/locale.
 */
export function Num({ children, className }: { children: ReactNode; className?: string }) {
  return <span className={cn("font-mono tabular-nums", className)}>{children}</span>;
}

/** A section label: small caps, muted, above a block of a page. */
export function SectionLabel({ children, id, className }: { children: ReactNode; id?: string; className?: string }) {
  return (
    <h2 id={id} className={cn("text-xs font-medium tracking-wide text-muted-foreground uppercase", className)}>
      {children}
    </h2>
  );
}

/** A page title and its one-line subtitle. */
export function PageHeader({ title, subtitle }: { title: string; subtitle: string }) {
  return (
    <div className="flex flex-col gap-1">
      <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
      <p className="max-w-4xl text-muted-foreground">{subtitle}</p>
    </div>
  );
}
