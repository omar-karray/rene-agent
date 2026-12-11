"use client";

import { cn } from "@/lib/utils";

export type LanguageOption = { code: string; short: string; name: string };

/**
 * The languages as short codes side by side (« FR  EN »), as the docs' landing shows its language: the current one in
 * the text ink, the others muted and pressable; each named in itself for a screen reader. Words, not a flag or a globe.
 */
export function LanguageSwitch({
  options,
  current,
  onChange,
  label,
  className,
}: {
  options: readonly LanguageOption[];
  current: string;
  onChange: (code: string) => void;
  /** The group's accessible name (« Language »). */
  label: string;
  className?: string;
}) {
  return (
    <div role="group" aria-label={label} className={cn("flex items-center gap-0.5", className)} data-language-switch>
      {options.map((o) => {
        const active = o.code === current;
        return (
          <button
            key={o.code}
            type="button"
            lang={o.code}
            aria-label={o.name}
            aria-pressed={active}
            onClick={() => !active && onChange(o.code)}
            className={cn(
              "h-8 rounded-md px-2 font-mono text-xs tracking-wide transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring/40",
              active ? "cursor-default text-foreground" : "text-muted-foreground hover:text-foreground",
            )}
          >
            {o.short}
          </button>
        );
      })}
    </div>
  );
}
