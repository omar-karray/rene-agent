import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

/**
 * One thing an agent read in a source, as a card (`Panel/Evidence item`): its number in the agent's violet, its
 * statement (the agent's words), the source's words it rests on (neutral, on a 2 px rule that turns violet while the
 * item is `linked`: hovered or focused, the same words light up in the source), where it went (tags and chips), then
 * its route lines, quiet. `writing`: a live reading is writing it, the card's border in the agent's violet.
 *
 * Without a number, the card is a source cited as evidence (an object's panel lists them): `source` says which one
 * first (its key, who, when), then what the agent read in it and its words.
 *
 * The card reports its own hover and focus (`onLink`), and a click on its quote (`onQuote`): the panel scrolls the
 * source to the words. The quote is a button only then.
 *
 * The person's own controls on the item (`actions`: a pencil, a « ⋯ ») sit at the end of the statement's line, shown
 * while the card is hovered or holds the focus, or while one of them holds an open menu (`data-state="open"`), and
 * always on a screen without hover. `statementBlock` takes the statement paragraph's place with a block of its own: a
 * field while the person rewrites it, or several lines each with its controls.
 */
export function EvidenceItem({
  n,
  source,
  statement,
  quote,
  quoteNote,
  where,
  linked = false,
  writing = false,
  onLink,
  onQuote,
  quoteLabel,
  lang,
  actions,
  statementBlock,
  className,
  children,
}: {
  /** Its number as shown, from 1; none: the card has no number column. */
  n?: number;
  /** The source's line above the statement (its key, who, when): a card per source. */
  source?: ReactNode;
  statement?: ReactNode;
  /** The source's words, already in their quotation marks; none: `quoteNote` says why, or nothing shows. */
  quote?: ReactNode;
  quoteNote?: ReactNode;
  where?: ReactNode;
  linked?: boolean;
  writing?: boolean;
  onLink?: (linked: boolean) => void;
  onQuote?: () => void;
  /** The quote button's accessible name (« Show the words in the message »). */
  quoteLabel?: string;
  /** The statement's language (the agent writes in its own: `fr`). */
  lang?: string;
  /** The person's controls at the end of the statement's line, shown on hover and focus. */
  actions?: ReactNode;
  /** In the statement paragraph's place: a block (a field and its buttons, or lines with their controls). */
  statementBlock?: ReactNode;
  className?: string;
  /** The route lines under it. */
  children?: ReactNode;
}) {
  const rule = cn("border-l-2 pl-2.5 text-xs leading-4 text-muted-foreground transition-colors", linked ? "border-ai" : "border-border");
  return (
    <article
      data-slot="evidence-item"
      data-linked={linked || undefined}
      data-writing={writing || undefined}
      onMouseEnter={onLink && (() => onLink(true))}
      onMouseLeave={onLink && (() => onLink(false))}
      onFocus={onLink && (() => onLink(true))}
      onBlur={onLink && ((e) => !e.currentTarget.contains(e.relatedTarget as Node | null) && onLink(false))}
      className={cn(
        "group/evidence grid gap-x-2.5 rounded-lg border p-3 transition-colors",
        n !== undefined ? "grid-cols-[18px_minmax(0,1fr)]" : "grid-cols-1",
        writing ? "border-ai/40" : linked && "border-foreground/20",
        className,
      )}
    >
      {n !== undefined && (
        <span
          aria-hidden
          className="mt-px flex size-[18px] items-center justify-center rounded-full bg-ai-muted text-[11px] leading-none font-semibold text-ai tabular-nums"
        >
          {n}
        </span>
      )}
      <div className="flex min-w-0 flex-col gap-2">
        {source && (
          <div className="flex min-w-0 flex-wrap items-center gap-x-1.5 gap-y-1 text-xs leading-4 text-muted-foreground">
            {source}
          </div>
        )}
        {statementBlock ??
          (statement && actions ? (
            <div className="flex min-w-0 items-start gap-2">
              <p className="min-w-0 flex-1 text-sm leading-5 font-medium" lang={lang}>
                {statement}
              </p>
              <div
                data-slot="evidence-actions"
                className="-my-1 -mr-1 flex shrink-0 items-center gap-0.5 opacity-0 transition-opacity group-hover/evidence:opacity-100 group-has-[:focus-visible]/evidence:opacity-100 has-[[data-state=open]]:opacity-100 [@media(hover:none)]:opacity-100"
              >
                {actions}
              </div>
            </div>
          ) : (
            statement && (
              <p className="text-sm leading-5 font-medium" lang={lang}>
                {statement}
              </p>
            )
          ))}
        {quote ? (
          onQuote ? (
            <button
              type="button"
              onClick={onQuote}
              aria-label={quoteLabel}
              className={cn(rule, "w-fit text-left outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring/50")}
            >
              {quote}
            </button>
          ) : (
            <p className={rule}>{quote}</p>
          )
        ) : (
          quoteNote && <p className="text-xs leading-4 text-muted-foreground">{quoteNote}</p>
        )}
        {where && <div className="flex min-w-0 flex-wrap items-center gap-1.5">{where}</div>}
        {children && <div className="flex min-w-0 flex-col gap-1 text-xs leading-4 text-muted-foreground">{children}</div>}
      </div>
    </article>
  );
}
