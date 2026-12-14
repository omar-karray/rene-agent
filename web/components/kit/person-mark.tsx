import { UserRound } from "lucide-react";
import { cn } from "@/lib/utils";

/*
 * A person's mark: words a person wrote, never the agent's (owner, 2026-12-12: « a change the PO made must never look
 * like René wrote it: it needs its distinctive mark »). The person glyph (lucide `UserRound`, as the inbox's « claimed »
 * state mark and the account menu use it), in the person's colour (`po` tokens, ADR-127 rule 5: the owner's « Pomme »,
 * 2026-12-14): violet stays the agent's. Two shapes, as the agent's mark has:
 * - `PersonMark`, the glyph beside a text, at the size and place of the agent's mark (12 px before a title);
 * - `PersonChip`, the glyph and a short word in the agent chip's shape (« Vous », or a person's display name): the
 *   band as its fill, the person's ring; its word in the person's ink on dark, the foreground on light (the light ink
 *   reads 4.34:1 on the band, under AA for an 11 px word).
 * The words come from the caller's dictionary; `title` says who and, when known, when (« Renommé par vous »).
 */

/** The glyph alone, beside a text; `label` names it for screen readers and as its tooltip. */
export function PersonMark({
  label,
  title,
  size = 12,
  className,
}: {
  label: string;
  title?: string;
  size?: number;
  className?: string;
}) {
  return (
    <span
      role="img"
      aria-label={label}
      title={title ?? label}
      data-slot="person-mark"
      className={cn("inline-flex shrink-0 align-middle text-po", className)}
    >
      <UserRound aria-hidden strokeWidth={2.25} style={{ width: size, height: size }} />
    </span>
  );
}

/** The glyph and a short word (« Vous »), in the agent chip's shape, in the person's colour. */
export function PersonChip({ word, title, className }: { word: string; title?: string; className?: string }) {
  return (
    <span
      title={title}
      data-slot="person-chip"
      className={cn(
        "inline-flex h-5 shrink-0 items-center gap-1 rounded-full bg-po-subtle px-1.5 text-[11px] leading-none font-medium whitespace-nowrap text-foreground dark:text-po",
        "ring-1 ring-po-line ring-inset",
        className,
      )}
    >
      <UserRound aria-hidden strokeWidth={2.25} className="size-3 text-po" />
      {word}
    </span>
  );
}
