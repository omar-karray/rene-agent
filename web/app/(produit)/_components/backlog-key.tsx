"use client";

import type { MouseEvent } from "react";
import { ExternalLink } from "lucide-react";
import { useT } from "@/components/locale";
import { ObjectKey } from "@/components/object-key";
import type { Ref } from "@/lib/assistant";
import { cn } from "@/lib/utils";
import { useBacklogItem } from "./catalog";
import { ObjectHover } from "./object-hover";

/*
 * A Plane work item's key outside the chat (« CAD-7 »), the same everywhere it is written: Plane's ink, the work
 * item's card on hover (its reference, state and title, object-hover.tsx), and a click that opens it in Plane in a new
 * tab once its page is known (the backlog snapshot's `url`, or the caller's). It sits above a card's stretched link
 * (`relative z-10`), so a click on the key opens Plane, not the card. Inside a row that is itself a button (a Flux
 * feedback row), `link={false}` keeps it a plain span: the card still shows, the row's click still wins.
 */

const SEQUENCE = /-(\d+)$/; // « CAD-7 » → 7, the work item's sequence id in its project

function backlogRef(refText: string): Ref | null {
  const match = SEQUENCE.exec(refText);
  return match ? { type: "backlog", id: Number(match[1]) } : null;
}

const KEY_LINK =
  "relative z-10 inline-flex items-center rounded underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50";

export function BacklogKey({
  refText,
  url = null,
  link = true,
  external = false,
  className,
}: {
  refText: string;
  /** The work item's page, when the caller already has it; else the backlog snapshot's. */
  url?: string | null;
  link?: boolean;
  /** The small « opens elsewhere » arrow after the key, where the key stands alone (a backlog card). */
  external?: boolean;
  className?: string;
}) {
  const t = useT();
  const value = backlogRef(refText);
  const item = useBacklogItem(value);
  const key = <ObjectKey type="backlog" label={refText} />;
  if (!value) return <span className={className}>{key}</span>;
  const href = link ? (url ?? item?.url ?? null) : null;
  const trigger = href ? (
    <a
      href={href}
      target="_blank"
      rel="noreferrer"
      aria-label={t.objects.chain.planeOpen(refText)}
      onClick={(event: MouseEvent) => event.stopPropagation()}
      className={cn(KEY_LINK, "gap-1", className)}
    >
      {key}
      {external && <ExternalLink className="size-3" aria-hidden />}
    </a>
  ) : (
    <span tabIndex={link ? 0 : undefined} className={cn(link && KEY_LINK, className)}>
      {key}
    </span>
  );
  return (
    <ObjectHover value={value} hint={href ? t.objects.chain.planeOpen(refText) : null}>
      {trigger}
    </ObjectHover>
  );
}

/**
 * A dictionary sentence that names a work item (« Déjà au backlog : CAD-7 »), its key drawn as `BacklogKey`: the
 * sentence stays the dictionary's, in either locale, and only the key becomes the chip's.
 */
export function BacklogSentence({ text, refText, link }: { text: string; refText: string; link?: boolean }) {
  const at = text.lastIndexOf(refText);
  if (at < 0) return <>{text}</>;
  return (
    <>
      {text.slice(0, at)}
      <BacklogKey refText={refText} link={link} />
      {text.slice(at + refText.length)}
    </>
  );
}
