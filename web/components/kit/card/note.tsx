import type { ReactNode } from "react";
import { Info } from "lucide-react";

import { cn } from "@/lib/utils";

/**
 * A line that informs (a rule of the product, a neutral fact): the lucide `Info` icon in the info tone, the words muted
 * at 12/16, no box (the owner's pick N2, 2026-12-11). `--info` is ≥ 9:1 on both themes, so the icon reads; the words
 * keep the muted ink every quiet line has. `align="start"`: a note that wraps keeps its icon on the first line.
 */
export function Note({
  children,
  align = "center",
  className,
}: {
  children: ReactNode;
  align?: "center" | "start";
  className?: string;
}) {
  return (
    <p
      data-slot="note"
      className={cn(
        "flex gap-1.5 text-xs leading-4 text-muted-foreground",
        align === "start" ? "items-start" : "items-center",
        className,
      )}
    >
      <Info aria-hidden className={cn("size-3.5 shrink-0 text-info", align === "start" && "mt-px")} />
      <span className="min-w-0">{children}</span>
    </p>
  );
}
