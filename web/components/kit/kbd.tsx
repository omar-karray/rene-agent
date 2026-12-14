import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

/*
 * A key, as a shortcut shows it: on the page (a pane's footer, the shortcuts sheet) a quiet bordered cap; in a tooltip
 * (`inverted`) a cap in the tooltip's inverted colours. The key's name is the caller's (its dictionary's).
 */
export function Kbd({ children, inverted = false, className }: { children: ReactNode; inverted?: boolean; className?: string }) {
  return (
    <kbd
      data-slot="kbd"
      className={cn(
        "inline-flex items-center justify-center rounded font-mono",
        inverted
          ? "ml-1 h-4 min-w-4 bg-background/20 px-1 text-[10px]"
          : "h-[18px] min-w-[18px] border bg-muted/60 px-1 text-[11px] leading-none text-muted-foreground",
        className,
      )}
    >
      {children}
    </kbd>
  );
}
