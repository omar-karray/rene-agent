"use client";

import { X } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { Heard } from "@/lib/heard";
import type { Dictionary } from "@/lib/i18n/fr";
import { KeyedText } from "./refs";

/*
 * René's « after » lines (rev 2 layer 2, L7.2; conversation map §7): what the PO did elsewhere than in this
 * conversation (a page, the Flux panel, the Stories page), told by code the moment the server records it, in the PO's
 * locale. Code wrote them, so neutral ink, no violet and no model chip. The thread shows them once René's turn is over;
 * they are UI only, never stored in the thread: his next turn reads the same events as notes.
 */
export function AfterLines({
  heard,
  onDismiss,
  t,
}: {
  heard: readonly Heard[];
  onDismiss: (id: number) => void;
  t: Dictionary;
}) {
  if (heard.length === 0) return null;
  const h = t.chat.heard;
  return (
    <ul aria-label={h.region} aria-live="polite" className="flex flex-col gap-1.5">
      {heard.map((after) => (
        <li key={after.id} className="flex items-start gap-1 text-sm">
          <p className="min-w-0 flex-1 leading-relaxed">
            <KeyedText text={h.line(after)} />
          </p>
          <Button
            type="button"
            variant="ghost"
            size="icon-xs"
            className="shrink-0 rounded-full text-muted-foreground"
            onClick={() => onDismiss(after.id)}
            aria-label={h.dismiss}
            title={h.dismiss}
          >
            <X aria-hidden />
          </Button>
        </li>
      ))}
    </ul>
  );
}
