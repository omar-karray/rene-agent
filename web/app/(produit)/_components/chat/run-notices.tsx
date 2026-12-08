"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { CircleAlert, CircleCheck, CirclePause, X } from "lucide-react";
import { ObjectKey } from "@/components/object-key";
import { Button } from "@/components/ui/button";
import { ACTIVITY_STREAM_URL, parseNotice, type NoticeOutcome, type RunNotice } from "@/lib/activity";
import type { Dictionary } from "@/lib/i18n/fr";
import { cn } from "@/lib/utils";

/*
 * A run's end, in the open conversation (René v2 P4, ADR-064, D5): `GET /activity/stream` pushes it, the chat shows
 * a chip written by code (« Analyse terminée · voir »), and the PO's click sends a ready-made question. René never
 * starts a turn by himself: a notice only waits for that click. UI only: never stored in the thread's checkpoint.
 */

export const MAX_NOTICES = 3;

/**
 * The stream, open while there is a conversation (`active`); the last `MAX_NOTICES` notices, newest last. A new
 * conversation starts with none. `onNotice` hears each one as it comes (the pill's unread dot). EventSource
 * reconnects by itself and resumes after its last event (`Last-Event-ID`); an API without the stream closes it.
 */
export function useRunNotices(threadId: string | null, onNotice?: (notice: RunNotice) => void) {
  const [notices, setNotices] = useState<RunNotice[]>([]);
  const heard = useRef(onNotice);
  useEffect(() => {
    heard.current = onNotice;
  }, [onNotice]);

  // Another conversation, other notices. Adjusted while rendering, not in an effect: no frame shows the old ones.
  const [noticesOf, setNoticesOf] = useState(threadId);
  if (noticesOf !== threadId) {
    setNoticesOf(threadId);
    setNotices([]);
  }

  const active = threadId !== null;
  useEffect(() => {
    if (!active) return;
    const source = new EventSource(ACTIVITY_STREAM_URL);
    const receive = (message: Event) => {
      if (!(message instanceof MessageEvent) || typeof message.data !== "string") return;
      const notice = parseNotice(message.data);
      if (!notice) return;
      setNotices((current) =>
        current.some((n) => n.id === notice.id) ? current : [...current, notice].slice(-MAX_NOTICES),
      );
      heard.current?.(notice);
    };
    source.addEventListener("notice", receive);
    return () => {
      source.removeEventListener("notice", receive);
      source.close();
    };
  }, [active]);

  const dismiss = useCallback((id: number) => setNotices((current) => current.filter((n) => n.id !== id)), []);
  return { notices, dismiss };
}

const ICONS: Record<NoticeOutcome, typeof CircleCheck> = {
  finished: CircleCheck,
  failed: CircleAlert,
  interrupted: CirclePause,
};

/**
 * The notices below the thread's latest entry: each a neutral chip (code wrote it, so no violet) that asks René its
 * ready-made question, and a × that hides it. While a turn runs, the chips wait.
 */
export function RunNotices({
  notices,
  busy,
  onAsk,
  onDismiss,
  t,
}: {
  notices: readonly RunNotice[];
  busy: boolean;
  onAsk: (question: string) => void;
  onDismiss: (id: number) => void;
  t: Dictionary;
}) {
  if (notices.length === 0) return null;
  const n = t.chat.notices;
  return (
    <ul aria-label={n.region} className="flex flex-col items-start gap-1.5">
      {notices.map((notice) => {
        const Icon = ICONS[notice.outcome];
        const label = n.done[notice.graph][notice.outcome];
        const question = n.question(notice.graph, notice.outcome, notice.ref);
        return (
          <li key={notice.id} className="flex max-w-full items-center rounded-full border bg-muted/30 text-xs">
            <button
              type="button"
              disabled={busy}
              onClick={() => {
                onAsk(question);
                onDismiss(notice.id);
              }}
              title={busy ? n.busy : n.ask(question)}
              aria-label={n.ask(question)}
              className="flex min-w-0 items-center gap-1.5 rounded-full py-1 pr-1 pl-2.5 text-left outline-none hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50 disabled:cursor-not-allowed disabled:opacity-60 disabled:hover:bg-transparent"
            >
              <Icon
                className={cn("size-3.5 shrink-0", notice.outcome === "finished" ? "text-muted-foreground" : "text-warn")}
                aria-hidden
              />
              <span className="font-medium">{label}</span>
              <ObjectKey type="run" id={notice.runId} className="text-muted-foreground" />
              <span aria-hidden className="text-muted-foreground">
                ·
              </span>
              <span className="underline underline-offset-2">{n.view}</span>
            </button>
            <Button
              type="button"
              variant="ghost"
              size="icon-xs"
              className="mr-0.5 shrink-0 rounded-full text-muted-foreground"
              onClick={() => onDismiss(notice.id)}
              aria-label={n.dismiss}
              title={n.dismiss}
            >
              <X aria-hidden />
            </Button>
          </li>
        );
      })}
    </ul>
  );
}
