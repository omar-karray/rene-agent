import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

/**
 * A code fact as a small tag (the panel's `Panel/Tag`): a kind, a level, a resolution. `neutral` for the fact that
 * leads (bordered, foreground), `muted` for the ones beside it, `attention` for a fact that warns, `ai` for a fact about
 * the agent's own work (its violet). Never a link: a tag says, a chip opens.
 */
export const TAG_TONES = ["neutral", "muted", "attention", "ai"] as const;
export type TagTone = (typeof TAG_TONES)[number];

export const TAG_TONE: Record<TagTone, string> = {
  neutral: "border-border bg-background font-medium text-foreground",
  muted: "border-transparent bg-muted text-muted-foreground",
  attention: "border-warn-line bg-warn-subtle text-warn",
  ai: "border-ai/20 bg-ai-muted text-ai",
};

export function Tag({
  tone = "muted",
  title,
  className,
  children,
}: {
  tone?: TagTone;
  /** What the tag means, when its words are short (a tooltip). */
  title?: string;
  className?: string;
  children: ReactNode;
}) {
  return (
    <span
      data-slot="tag"
      data-tone={tone}
      title={title}
      className={cn(
        "inline-flex h-5 shrink-0 items-center rounded-md border px-1.5 text-[11px] leading-none whitespace-nowrap",
        TAG_TONE[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}
