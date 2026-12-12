"use client";

import type { ReactElement, WheelEvent } from "react";
import { ExternalLink } from "lucide-react";
import { useT } from "@/components/locale";
import { ObjectKey } from "@/components/object-key";
import { isSection, keyTypeOf, refLabel, type RecordType, type Ref } from "@/lib/assistant";
import { cn } from "@/lib/utils";
import { formatKey } from "@/lib/keys";
import { AiMark, PoMark } from "./ai";
import { useBacklogItem, useRefName } from "./catalog";
import { PANEL_TRIGGER, useOpenPanel } from "./feedback-sheet";
import { LiveWords, playMark, useLivePlay } from "./live/live-text";
import { ObjectHover } from "./object-hover";

/*
 * An object as a chip, one look everywhere (TU.9): René's chat, the panel's chain, a theme's requests, the « Sujet »
 * row. Its key, small, in its type's ink (IBM Plex Mono, `ObjectKey`), then its title, first in weight, cut with an
 * ellipsis on one line that never breaks; René's mark before a title René named or wrote (a theme's name, a request's
 * or a story's title), none before the PO's own (ADR-063). Hovered or focused, a card says more (object-hover.tsx).
 * A click opens it: in the side panel for an object of the chain, in a new tab for a work item. The current one (the
 * object on screen, in the chain) is filled and is no link.
 *
 * The words come from code only: the catalogue (catalog.ts `useRefName`), or what the caller read (the chat's thread
 * labels, a chain step's label). Never the model's prose.
 */

export const CHIP =
  "inline-flex h-5 max-w-64 min-w-0 shrink-0 items-baseline gap-1 rounded-md border bg-muted/40 px-1.5 text-xs leading-[18px] whitespace-nowrap";
/** A chip that opens something: the hover and focus states. */
const CHIP_LINK =
  "cursor-pointer align-baseline transition-colors outline-none hover:border-foreground/40 hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50";
/** The current step of a chain: filled, firmer border. */
const CHIP_CURRENT = "border-foreground/30 bg-muted align-baseline";

/**
 * A chip's face: its key in its type's ink (a work item's Plane reference when the snapshot has it; a section's « Wiki
 * » / « Doc » tag, it has no key), then its title. `mark`: René's mark before the title; `po`: the PO's (their own
 * title). `loading`: the title and the mark keep their place under a shimmer (a streamed answer's chip, before its
 * refs are checked: chat/refs.tsx). A request's, a theme's or a story's title follows a change as it lands
 * (`useLivePlay`): René's rewrite typed, the PO's at once under a highlight.
 */
export function KeyTitle({
  value,
  title,
  mark = false,
  po = false,
  loading = false,
}: {
  value: Ref;
  title: string | null;
  mark?: boolean;
  po?: boolean;
  loading?: boolean;
}) {
  const t = useT();
  const item = useBacklogItem(value);
  const keyType = keyTypeOf(value.type);
  const words = title ?? (isSection(value) ? refLabel(value) : null); // a section without its heading: wiki:123
  const target = !loading && words && LIVE_TYPES.has(value.type) && keyType ? formatKey(keyType, value.id) : null;
  const play = useLivePlay(target, "title", words ?? "", mark);
  const live = play.mode !== null;
  const who = live ? playMark(play, mark) : mark ? "rene" : po ? "po" : null;
  return (
    <>
      {isSection(value) ? (
        <span className="shrink-0 font-sans text-[11px] text-muted-foreground">{t.chat.sectionTag[value.type]}</span>
      ) : keyType !== null && item?.ref ? (
        <ObjectKey type={keyType} label={item.ref} className="shrink-0 text-[11px]" />
      ) : (
        keyType !== null && <ObjectKey type={keyType} id={value.id} className="shrink-0 text-[11px]" />
      )}
      {words && who === "rene" && (
        <AiMark className={cn("size-2.5 self-center", loading && "invisible")} writing={play.view?.writing ?? false} />
      )}
      {words && who === "po" && <PoMark size={10} className={cn("self-center", loading && "invisible")} />}
      {words && (
        <span
          className={cn(
            "min-w-0 truncate font-sans font-medium text-foreground",
            loading && "chip-shimmer self-center rounded-sm leading-[14px] text-transparent",
          )}
          lang="fr"
          aria-hidden={loading || undefined}
        >
          {target ? <LiveWords play={play} text={words} /> : words}
        </span>
      )}
    </>
  );
}

/** The objects whose title a live change rewrites (lib/live-changes.ts). */
const LIVE_TYPES: ReadonlySet<string> = new Set(["request", "theme", "story"]);

/**
 * The chip itself. One of: `onOpen` (a button), `href` (a link to another site, in a new tab, with its icon),
 * `current` (the object on screen: filled, no link), or none of them (a plain label). Its card opens on hover and focus.
 */
export function ObjectChip({
  value,
  title,
  mark = false,
  po = false,
  current = false,
  onOpen,
  href,
  label,
  hint = null,
  panelTrigger = false,
  className,
}: {
  value: Ref;
  title: string | null;
  mark?: boolean;
  /** The title is the PO's own: the PO's mark. */
  po?: boolean;
  current?: boolean;
  onOpen?: () => void;
  href?: string | null;
  /** The accessible name when the face alone would not say what a click does. */
  label?: string;
  /** One muted line under the card (what a click does). */
  hint?: string | null;
  /** It opens the side panel: a click on it while the panel is open switches the panel instead of closing it. */
  panelTrigger?: boolean;
  className?: string;
}) {
  const face = <KeyTitle value={value} title={title} mark={mark} po={po} />;
  let chip: ReactElement;
  if (current) {
    chip = (
      <span aria-current="page" className={cn(CHIP, CHIP_CURRENT, className)}>
        {face}
      </span>
    );
  } else if (href) {
    chip = (
      <a
        href={href}
        target="_blank"
        rel="noopener noreferrer"
        aria-label={label}
        className={cn(CHIP, CHIP_LINK, className)}
      >
        {face}
        <ExternalLink className="size-3 shrink-0 self-center text-muted-foreground" aria-hidden />
      </a>
    );
  } else if (onOpen) {
    chip = (
      <button
        type="button"
        onClick={onOpen}
        aria-label={label}
        aria-haspopup={panelTrigger ? "dialog" : undefined}
        {...(panelTrigger ? { [PANEL_TRIGGER]: "" } : {})}
        className={cn(CHIP, CHIP_LINK, className)}
      >
        {face}
      </button>
    );
  } else {
    chip = <span className={cn(CHIP, "align-baseline", className)}>{face}</span>;
  }
  return (
    <ObjectHover value={value} hint={hint}>
      {chip}
    </ObjectHover>
  );
}

/**
 * An object of the chain (a feedback, a theme, a request, a story) as a chip that opens it in the side panel: fresh
 * from the page, one step deeper from inside the panel. Its title and René's mark come from the catalogue; `fallback`
 * stands in while it loads (a chain step's label, a theme's request title).
 */
export function PanelChip({
  type,
  id,
  fallback = null,
  current = false,
  onOpen,
  className,
}: {
  type: RecordType;
  id: number;
  fallback?: string | null;
  current?: boolean;
  /** Instead of opening it one step deeper: the panel's trail goes back to it. */
  onOpen?: () => void;
  className?: string;
}) {
  const openPanel = useOpenPanel();
  const value: Ref = { type, id };
  const name = useRefName(value);
  const title = name.title ?? fallback;
  return (
    <ObjectChip
      value={value}
      title={title}
      mark={name.title !== null && name.byRene}
      current={current}
      onOpen={onOpen ?? (openPanel ? () => openPanel({ kind: type, id }) : undefined)}
      panelTrigger
      className={className}
    />
  );
}

/**
 * A vertical wheel over a row of chips on one line (the chain, the « Sujet » row: `overflow-x-auto scroll-thin`, chips
 * `shrink-0`) scrolls it sideways: a mouse without a horizontal wheel still reaches every chip.
 */
export function sideways(event: WheelEvent<HTMLElement>) {
  const row = event.currentTarget;
  if (row.scrollWidth > row.clientWidth && Math.abs(event.deltaY) > Math.abs(event.deltaX))
    row.scrollLeft += event.deltaY;
}
