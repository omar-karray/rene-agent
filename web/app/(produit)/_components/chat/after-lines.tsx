"use client";

import { X } from "lucide-react";
import { VoiceRule } from "@/components/kit/card/voice-rule";
import { Button } from "@/components/ui/button";
import type { Heard } from "@/lib/heard";
import type { Dictionary } from "@/lib/i18n/fr";
import { TypedKeys, TypingItem, afterId } from "./typing";

/*
 * What René heard of the PO's clicks (rev 2 layer 2, L7.2; René logic 2), told by code the moment the server records
 * them, in the PO's locale (`lib/i18n/heard-fr.ts`), each once (`chat-view.ts` `splitHeard`):
 * - a click on a card of this thread (a story sent, a sheet rejected) is René's reaction, in the thread at the time of
 *   the click (`ReactionLine`), as a change card's decision line (René logic 1); the card only compacts;
 * - anything else (a page's change, the Stories page, a run's S1 alarm) goes to « Pendant ce temps » at the top of the
 *   thread (`DuringBlock`), newest first, each dismissable, never repeated after the next turns.
 * Code wrote them, in René's voice: his violet rule (`VoiceRule`), neutral ink, no model chip. René's next turn reads
 * the same events as notes.
 */

/** René's reaction to a click on one of the thread's cards, at its place in the thread. */
export function ReactionLine({ heard, t }: { heard: Heard; t: Dictionary }) {
  return (
    <TypingItem id={afterId(heard.id)}>
      <VoiceRule className="text-sm leading-relaxed">
        <p role="status">
          <TypedKeys at="000" text={t.chat.heard.line(heard)} />
        </p>
      </VoiceRule>
    </TypingItem>
  );
}

/** « Pendant ce temps »: what the PO did elsewhere, once, at the top of the thread, newest first. */
export function DuringBlock({
  heard,
  onDismiss,
  t,
}: {
  heard: readonly Heard[];
  /** Hides a line; without it no ✕ (the console's panel). */
  onDismiss?: (id: number) => void;
  t: Dictionary;
}) {
  if (heard.length === 0) return null;
  const h = t.chat.heard;
  return (
    <section aria-label={h.region} data-slot="during">
      <VoiceRule>
        <p className="text-[11px] font-medium text-muted-foreground">{h.during}</p>
        <ul aria-live="polite" className="mt-1 flex flex-col gap-0.5">
          {heard.map((after) => (
            <TypingItem key={after.id} id={afterId(after.id)}>
              <li className="flex items-start gap-1">
                <p className="min-w-0 flex-1 text-[13px] leading-snug">
                  <TypedKeys at="000" text={h.line(after)} />
                </p>
                {/* the ✕: the PO's control, not René's words */}
                {onDismiss && (
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon-xs"
                    className="-mt-0.5 shrink-0 rounded-full text-muted-foreground"
                    onClick={() => onDismiss(after.id)}
                    aria-label={h.dismiss}
                    title={h.dismiss}
                  >
                    <X aria-hidden />
                  </Button>
                )}
              </li>
            </TypingItem>
          ))}
        </ul>
      </VoiceRule>
    </section>
  );
}
