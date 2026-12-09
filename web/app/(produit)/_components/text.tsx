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

/**
 * A page's header, the same on every page (TU.10): an optional small line above the title (`eyebrow`), the title, its
 * subtitle, an optional quiet line under it (`children`: the dashboard's window), and the page's few actions on the
 * right (`actions`), which wrap under the text on a narrow screen.
 */
export function PageHeader({
  title,
  subtitle,
  eyebrow,
  actions,
  children,
}: {
  title: string;
  subtitle: string;
  eyebrow?: string;
  actions?: ReactNode;
  children?: ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-x-8 gap-y-3">
      <div className="flex max-w-4xl min-w-0 flex-col gap-1">
        {eyebrow && <p className="text-xs font-medium text-muted-foreground">{eyebrow}</p>}
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        <p className="text-muted-foreground">{subtitle}</p>
        {children && <div className="pt-2 text-sm text-muted-foreground">{children}</div>}
      </div>
      {actions && <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}
