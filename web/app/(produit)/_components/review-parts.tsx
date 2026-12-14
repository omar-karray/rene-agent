"use client";

import { useState, type ReactNode } from "react";
import { ChevronDown, CircleAlert, CircleCheck, CircleDot, CircleMinus, Clock, Copy, ExternalLink, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { MenuActionItem, type MenuAction } from "@/components/kit/card/action-row";
import { ReneMark } from "@/components/kit/rene-mark";
import { useT } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { DropdownMenu, DropdownMenuContent, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import type { ReviewState } from "@/lib/stories";
import { cn } from "@/lib/utils";

/*
 * The pieces the story pane and the bug sheet pane share (design-2/stories/spec.md, boards 3 and 4): the item's state
 * mark (one look per state, the list's and the pane's), the pane's header, a section's head, the decision bar stuck to
 * the pane's foot with « Autres choix », and the line a delete leaves with its « Annuler ».
 */

type Look = { icon: LucideIcon | "rene"; ink: string };

const STATE_LOOK: Record<ReviewState, Look> = {
  drafting: { icon: "rene", ink: "text-ai" },
  waiting: { icon: CircleDot, ink: "text-foreground" },
  push_failed: { icon: CircleAlert, ink: "text-warn" },
  approved: { icon: Clock, ink: "text-muted-foreground" },
  sent: { icon: CircleCheck, ink: "text-ok" },
  fixed: { icon: CircleCheck, ink: "text-ok" },
  reopened: { icon: CircleAlert, ink: "text-warn" },
  set_aside: { icon: CircleMinus, ink: "text-muted-foreground" },
};

/** An item's state as a mark: its glyph and its words, in the state's ink (René's mark, working, while he drafts). */
export function ReviewMark({ state, className }: { state: ReviewState; className?: string }) {
  const t = useT();
  const look = STATE_LOOK[state];
  const Icon = look.icon;
  return (
    <span className={cn("inline-flex min-w-0 items-center gap-1.5 text-xs font-medium", look.ink, className)}>
      {Icon === "rene" ? (
        <ReneMark size={14} tone="current" motion="working" />
      ) : (
        <Icon aria-hidden strokeWidth={2} className="size-3.5 shrink-0" />
      )}
      <span className="truncate">{t.stories.itemState[state]}</span>
    </span>
  );
}

/**
 * The pane's header (board 3, 1): « Story US-30 » or « Fiche du bug REQ-278 », a copy button for the key, then the
 * actions: « Revoir avec René », the item's own page, close. In the side panel the panel's own header says it: none.
 */
export function PaneHeader({
  title,
  copyText,
  onReview,
  pageHref,
  onClose,
}: {
  title: string;
  /** The key the copy button puts on the clipboard (« US-30 »). */
  copyText?: string;
  onReview?: () => void;
  pageHref?: string;
  onClose?: () => void;
}) {
  const t = useT();
  const p = t.stories.pane;
  const [copied, setCopied] = useState(false);
  const copy = (text: string) =>
    void navigator.clipboard?.writeText(text).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    });
  return (
    <header className="flex h-11 shrink-0 items-center gap-1 border-b pr-2 pl-4">
      <h2 className="truncate text-sm font-medium">{title}</h2>
      {copyText && (
        <IconAction label={copied ? p.copied : p.copyKey(copyText)} onClick={() => copy(copyText)}>
          <Copy aria-hidden />
        </IconAction>
      )}
      <div className="ml-auto flex shrink-0 items-center gap-0.5">
        {onReview && (
          <Button variant="ghost" size="sm" onClick={onReview} className="text-muted-foreground hover:text-foreground">
            <ReneMark size={14} tone="current" />
            {p.reviewWithRene}
          </Button>
        )}
        {pageHref && (
          <Tooltip>
            <TooltipTrigger asChild>
              <Button asChild variant="ghost" size="icon-sm" className="text-muted-foreground hover:text-foreground">
                <Link href={pageHref} aria-label={p.openPage}>
                  <ExternalLink aria-hidden />
                </Link>
              </Button>
            </TooltipTrigger>
            <TooltipContent side="bottom">{p.openPage}</TooltipContent>
          </Tooltip>
        )}
        {onClose && (
          <IconAction label={p.close} onClick={onClose}>
            <span aria-hidden className="text-base leading-none">
              ×
            </span>
          </IconAction>
        )}
      </div>
    </header>
  );
}

function IconAction({ label, onClick, children }: { label: string; onClick: () => void; children: ReactNode }) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <Button variant="ghost" size="icon-sm" aria-label={label} onClick={onClick} className="text-muted-foreground hover:text-foreground">
          {children}
        </Button>
      </TooltipTrigger>
      <TooltipContent side="bottom">{label}</TooltipContent>
    </Tooltip>
  );
}

/** A section of the pane: its head in small caps, muted, what it holds in a few words on the right, then the body. */
export function ReviewSection({
  id,
  title,
  meta,
  children,
  className,
}: {
  id: string;
  title: string;
  meta?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section aria-labelledby={id} className={cn("flex flex-col gap-2.5", className)}>
      <div className="flex min-w-0 items-baseline justify-between gap-3">
        <h3 id={id} className="text-[11px] font-medium tracking-wide text-muted-foreground uppercase">
          {title}
        </h3>
        {meta && <span className="min-w-0 truncate text-xs text-muted-foreground">{meta}</span>}
      </div>
      {children}
    </section>
  );
}

/**
 * The decision, stuck to the pane's foot (board 3, 11): « Rien ne part sans votre validation. » on the left while the
 * pane is wide enough (it drops in a narrow pane), then the buttons on one line, the primary last. `children` are the
 * buttons, and the state's own line where the note gives way to one.
 */
export function DecisionBar({ note = true, children }: { note?: boolean; children: ReactNode }) {
  const t = useT();
  return (
    <div
      data-slot="decision-bar"
      className="launcher-clear sticky bottom-0 z-[2] flex shrink-0 items-center justify-end gap-2 border-t bg-background py-3 [&>button]:shrink-0"
    >
      {note && (
        <p className="line-clamp-2 min-w-0 flex-1 text-xs text-muted-foreground @max-[35rem]/review:hidden">
          {t.stories.decision.note}
        </p>
      )}
      {children}
    </div>
  );
}

/** « Autres choix »: a menu whose choices each say what they do (the cards' menu items, the kit's). */
export function MoreChoices({ items, disabled = false }: { items: readonly MenuAction[]; disabled?: boolean }) {
  const t = useT();
  if (items.length === 0) return null;
  return (
    <DropdownMenu modal={false}>
      <DropdownMenuTrigger asChild disabled={disabled}>
        <Button type="button" size="sm" variant="ghost" disabled={disabled}>
          {t.stories.decision.more}
          <ChevronDown aria-hidden data-icon="inline-end" />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" side="top" className="w-72">
        {items.map((item) => (
          <MenuActionItem key={item.id} item={item} />
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

/** What a delete leaves in the pane: its line and « Annuler » (the delete is soft, the restore brings it back). */
export function DeletedLine({
  text,
  onUndo,
  undoing,
  error,
}: {
  text: string;
  onUndo: () => void;
  undoing: boolean;
  error?: ReactNode;
}) {
  const t = useT();
  return (
    <div role="status" className="m-4 flex flex-col gap-2 rounded-lg border bg-muted/40 px-3 py-2.5 text-sm">
      <p className="flex flex-wrap items-center gap-2">
        <span>{text}</span>
        <Button size="xs" variant="outline" onClick={onUndo} disabled={undoing} className="ml-auto">
          {t.stories.deleted.undo}
        </Button>
      </p>
      {error}
    </div>
  );
}
