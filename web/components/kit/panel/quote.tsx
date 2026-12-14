import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

/**
 * A source's own words, quoted on their own (`Panel/Quote`): the words on a 2 px neutral rule, upright, in the body's
 * ink (never the agent's violet: they are the source's, the agent only chose them), then the line that says whose
 * they are (`cite`: its key, its channel). The caller puts the quotation marks, in its language's style.
 */
export function Quote({
  cite,
  lang,
  className,
  children,
}: {
  cite?: ReactNode;
  lang?: string;
  className?: string;
  /** The words, already in their quotation marks. */
  children: ReactNode;
}) {
  return (
    <figure data-slot="quote" className={cn("flex min-w-0 flex-col gap-1 border-l-2 border-border pl-2.5", className)}>
      <blockquote className="text-sm leading-5" lang={lang}>
        {children}
      </blockquote>
      {cite && (
        <figcaption className="flex min-w-0 flex-wrap items-center gap-x-1.5 gap-y-0.5 text-xs leading-4 text-muted-foreground">
          {cite}
        </figcaption>
      )}
    </figure>
  );
}
