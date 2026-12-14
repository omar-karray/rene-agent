"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { CircleAlert, CircleCheck, CirclePause, X } from "lucide-react";
import { ObjectKey } from "@/components/object-key";
import { Button } from "@/components/ui/button";
import { ACTIVITY_STREAM_URL, parseNotice, toldInChat, type NoticeOutcome, type RunNotice } from "@/lib/activity";
import { parseHeard, type Heard } from "@/lib/heard";
import type { Dictionary } from "@/lib/i18n/fr";
import { cn } from "@/lib/utils";

/*
 * A run's end, in the open conversation (René v2 P4, ADR-064, D5): `GET /activity/stream` pushes it, the chat shows
 * a chip written by code (« Classement mis à jour · voir »), and the PO's click sends a ready-made question. René never
 * starts a turn by himself: a notice only waits for that click. UI only: never stored in the thread's checkpoint. Only
 * the runs the PO starts are told (`toldInChat`): ingest and the batch analysis are the console's (the owner, 2026-12-12).
 */

export const MAX_NOTICES = 3;
export const MAX_HEARD = 20; // the « after » events heard live in this conversation, newest last (René logic 2)

/**
 * The stream, open while there is a conversation, for that conversation (`?thread=`: its own events are not told
 * again): the last `MAX_NOTICES` notices and, rev 2 layer 2 (L7.2), the last `MAX_HEARD` « after » events, what the PO
 * did elsewhere or on a card (a page, the Flux panel, the Stories page), each newest last, and the ids of the lines the
 * PO hid (the ✕ of « Pendant ce temps », René logic 2). A new conversation starts with none.
 * Each after event also refreshes the proposal cards: one may have closed « déjà fait par vous ». `onNotice` hears
 * each notice or line as it comes (the pill's unread dot). EventSource reconnects by itself and resumes after its last
 * event (`Last-Event-ID`); an API without the stream closes it.
 */
export function useRunNotices(threadId: string | null, onNotice?: () => void) {
  const queryClient = useQueryClient();
  const [notices, setNotices] = useState<RunNotice[]>([]);
  const [heard, setHeard] = useState<Heard[]>([]);
  const [dismissedHeard, setDismissedHeard] = useState<ReadonlySet<number>>(new Set());
  const listener = useRef(onNotice);
  useEffect(() => {
    listener.current = onNotice;
  }, [onNotice]);

  // Another conversation, other notices. Adjusted while rendering, not in an effect: no frame shows the old ones.
  const [noticesOf, setNoticesOf] = useState(threadId);
  if (noticesOf !== threadId) {
    setNoticesOf(threadId);
    setNotices([]);
    setHeard([]);
    setDismissedHeard(new Set());
  }

  useEffect(() => {
    if (threadId === null) return;
    const source = new EventSource(`${ACTIVITY_STREAM_URL}?${new URLSearchParams({ thread: threadId })}`);
    const data = (message: Event) =>
      message instanceof MessageEvent && typeof message.data === "string" ? message.data : null;
    const receive = (message: Event) => {
      const raw = data(message);
      const notice = raw === null ? null : parseNotice(raw);
      if (!notice || !toldInChat(notice)) return;
      setNotices((current) =>
        current.some((n) => n.id === notice.id) ? current : [...current, notice].slice(-MAX_NOTICES),
      );
      listener.current?.();
    };
    const hear = (message: Event) => {
      const raw = data(message);
      const after = raw === null ? null : parseHeard(raw);
      if (!after) return;
      setHeard((current) => (current.some((h) => h.id === after.id) ? current : [...current, after].slice(-MAX_HEARD)));
      void queryClient.invalidateQueries({ queryKey: ["proposal"] });
      listener.current?.();
    };
    source.addEventListener("notice", receive);
    source.addEventListener("after", hear);
    return () => {
      source.removeEventListener("notice", receive);
      source.removeEventListener("after", hear);
      source.close();
    };
  }, [threadId, queryClient]);

  const dismiss = useCallback((id: number) => setNotices((current) => current.filter((n) => n.id !== id)), []);
  // a line kept in the thread is hidden too: by id, not only from the live list
  const dismissHeard = useCallback((id: number) => setDismissedHeard((current) => new Set(current).add(id)), []);
  return { notices, dismiss, heard, dismissHeard, dismissedHeard };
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
