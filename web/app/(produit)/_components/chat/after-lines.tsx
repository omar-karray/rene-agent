"use client";

import { X } from "lucide-react";
import { VoiceRule } from "@/components/kit/card/voice-rule";
import { Button } from "@/components/ui/button";
import type { Heard } from "@/lib/heard";
import type { Dictionary } from "@/lib/i18n/fr";
import { TypedKeys, TypingItem, afterId } from "./typing";

/*
 * René's « after » lines (rev 2 layer 2, L7.2; conversation map §7): what the PO did elsewhere than in this
 * conversation (a page, the Flux panel, the Stories page), told by code the moment the server records it, in the PO's
 * locale. Code wrote them, but they are René's voice: his violet rule (`VoiceRule`, the owner's pick S3), neutral ink,
 * no model chip (only a model's words carry one). Live, the thread shows them once René's turn is
 * over (`AfterLines`, each one dismissable until the thread is read again); a reload reads them again from the feed and
 * shows each at its place between the messages (`AfterLine`, an entry of the thread, kept). René's next turn reads the
 * same events as notes.
 */

/** One « after » line, as its text in René's rule. */
export function AfterLine({ heard, t }: { heard: Heard; t: Dictionary }) {
  return (
    <VoiceRule className="min-w-0 flex-1">
      <p className="text-sm leading-relaxed">
        <TypedKeys at="000" text={t.chat.heard.line(heard)} />
      </p>
    </VoiceRule>
  );
}

/** The lines heard live since the thread was read, below it. */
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
        <TypingItem key={after.id} id={afterId(after.id)}>
        <li className="flex items-start gap-1">
          {/* the dismiss × outside the rule: the PO's control, not René's words */}
          <AfterLine heard={after} t={t} />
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
        </TypingItem>
      ))}
    </ul>
  );
}
