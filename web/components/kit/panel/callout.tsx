"use client";

import { useId, useState, type ReactNode } from "react";
import { ChevronDown, ChevronUp, type LucideIcon } from "lucide-react";

import { cn } from "@/lib/utils";

/**
 * A calm note about the source, closed to one sentence (`Panel/Callout`): its icon and title in the tone's ink, the
 * sentence in the body's ink, and « Why? » that unfolds the longer text under it. `attention` (amber: the source holds
 * something the PO must know) or `info` (sky: good to know). Words come from the caller.
 */
export const CALLOUT_TONES = ["attention", "info"] as const;
export type CalloutTone = (typeof CALLOUT_TONES)[number];

export const CALLOUT_TONE: Record<CalloutTone, { box: string; ink: string }> = {
  attention: { box: "border-warn-line bg-warn-subtle", ink: "text-warn" },
  info: { box: "border-info-line bg-info-subtle", ink: "text-info" },
};

export function Callout({
  tone = "attention",
  icon: Icon,
  title,
  more,
  moreLabel,
  lessLabel,
  defaultOpen = false,
  footer,
  className,
  children,
}: {
  tone?: CalloutTone;
  icon: LucideIcon;
  title: string;
  /** The longer text behind « Why? »; none: the callout is its sentence. */
  more?: ReactNode;
  moreLabel?: string;
  lessLabel?: string;
  defaultOpen?: boolean;
  /** Under the sentence, always shown: what the note is about (the sources it names, each opening). */
  footer?: ReactNode;
  className?: string;
  /** The one sentence. */
  children: ReactNode;
}) {
  const [open, setOpen] = useState(defaultOpen);
  const id = useId();
  const look = CALLOUT_TONE[tone];
  const Chevron = open ? ChevronUp : ChevronDown;
  return (
    <div data-slot="callout" data-tone={tone} role="note" className={cn("rounded-lg border px-3 py-2.5", look.box, className)}>
      <p className={cn("flex items-center gap-1.5 text-xs font-medium", look.ink)}>
        <Icon aria-hidden className="size-3.5 shrink-0" />
        {title}
      </p>
      <div className="mt-1 flex flex-col gap-1.5 pl-5 text-sm leading-5">
        <p className="text-foreground">{children}</p>
        {footer && <div className="flex min-w-0 flex-wrap items-center gap-1.5 text-xs">{footer}</div>}
        {more && open && (
          <div id={id} className="text-xs leading-4 text-muted-foreground">
            {more}
          </div>
        )}
        {more && moreLabel && (
          <button
            type="button"
            aria-expanded={open}
            aria-controls={open ? id : undefined}
            onClick={() => setOpen((v) => !v)}
            className="inline-flex w-fit items-center gap-0.5 rounded text-xs text-muted-foreground outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring/50"
          >
            {open ? (lessLabel ?? moreLabel) : moreLabel}
            <Chevron aria-hidden className="size-3" />
          </button>
        )}
      </div>
    </div>
  );
}
