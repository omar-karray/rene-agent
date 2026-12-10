"use client";

import { MessageSquareDashed } from "lucide-react";
import { useEffect, useRef, useState, type RefObject } from "react";
import { useLocale } from "@/components/locale";
import type { ChatView, Jump } from "@/components/bench/target";
import { AiBlock } from "@/app/(produit)/_components/ai";
import { ChatThread } from "@/app/(produit)/_components/chat/chat-thread";
import { FeedbackSheetProvider } from "@/app/(produit)/_components/feedback-sheet";
import { useAssistant, type Assistant } from "@/lib/assistant";
import { segments } from "@/lib/chat-view";
import { lineOfTurn } from "./thread-lines";
import { THREAD } from "./thread-words";

/*
 * René's thread in the workbench's chat (TC.15, TC.17, ADR-120): René's own thread component, read-only (the bench
 * asks; the PO judges on the left). Alone, it shows the thread of the answer in view; in conversation, the session's
 * conversation thread, its turns following one another, and a click on a question scrolls the thread to its turn and
 * marks it for a moment (or says it was not asked there yet). The thread is René's: violet, in the product's language,
 * the same chips and sources as in the app, its feedback ids opening the side sheet in place. A thread deleted since
 * (René's history) shows the answer the bench kept.
 */

const MARK_MS = 1600;
const LINE_GAP_PX = 8;
const noDraft = () => undefined;

/** René's thread for `view`, read back whenever its version moves (a turn of it started or ended on the API). */
function useShownThread(view: ChatView) {
  const assistant = useAssistant(null, undefined, "console");
  const { open, reset } = assistant;
  const [gone, setGone] = useState<string | null>(null); // a thread René's history no longer holds
  const opener = useRef(open);
  useEffect(() => {
    opener.current = open;
  });
  const { threadId, version } = view;

  useEffect(() => {
    let current = true;
    if (threadId === null) reset();
    else void opener.current(threadId, { reload: true }).then((found) => current && setGone(found ? null : threadId));
    return () => {
      current = false;
    };
  }, [threadId, version, reset]);

  return { assistant, shown: threadId !== null && gone !== threadId };
}

/**
 * Scrolls the thread to the jump's turn and marks its first line for a moment, once the thread holds it. René's thread
 * (`ChatThread`, shared with the app) draws one element per line, in order, in its `role="log"`: `segments`, the same
 * function it lays its entries out with (a turn's tool calls grouped), gives the turn's line index, its element's.
 * Returns what the pane says about it: « q03: turn 2 » for screen readers, or that the question was not asked in this
 * conversation yet.
 */
function useJumpToTurn(frame: RefObject<HTMLDivElement | null>, assistant: Assistant, jump: Jump | null): string | null {
  const tick = jump?.tick ?? null;
  const index = jump?.turn == null ? null : lineOfTurn(segments(assistant.chat.entries), jump.turn);
  const done = useRef<number | null>(null); // the tick already scrolled to
  const marked = useRef<{ line: HTMLElement; timer: number } | null>(null);

  // The mark outlives the renders the polling brings; only a new mark or the pane's end takes it off early.
  const unmark = () => {
    if (marked.current === null) return;
    window.clearTimeout(marked.current.timer);
    delete marked.current.line.dataset.benchMark;
    marked.current = null;
  };
  useEffect(() => unmark, []);

  useEffect(() => {
    if (tick === null || index === null || done.current === tick) return;
    const log = frame.current?.querySelector('[role="log"]');
    const line = log?.children.item(index);
    if (!log || !(line instanceof HTMLElement)) return;
    done.current = tick;
    unmark();
    // The log scrolls, not the page: the turn's first line at the top of the pane.
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const top = log.scrollTop + line.getBoundingClientRect().top - log.getBoundingClientRect().top - LINE_GAP_PX;
    log.scrollTo({ top, behavior: still ? "auto" : "smooth" });
    line.dataset.benchMark = "true";
    marked.current = { line, timer: window.setTimeout(unmark, MARK_MS) };
  }, [frame, tick, index]);

  if (jump === null) return null;
  if (jump.turn === null) return THREAD.notAsked(jump.question);
  return THREAD.turnOf(jump.question, jump.turn);
}

export function ReneThread({ view }: { view: ChatView }) {
  const locale = useLocale();
  const { assistant, shown } = useShownThread(view);
  const frame = useRef<HTMLDivElement>(null);
  const jumped = useJumpToTurn(frame, assistant, shown ? view.jump : null);
  const notAsked = view.jump !== null && view.jump.turn === null;

  return (
    <FeedbackSheetProvider>
      <div
        ref={frame}
        lang={locale}
        className="relative flex min-h-0 flex-1 flex-col [&_[data-bench-mark=true]]:rounded-lg [&_[data-bench-mark=true]]:bg-ai-muted [&_[data-bench-mark=true]]:ring-2 [&_[data-bench-mark=true]]:ring-ai/40 [&_[data-bench-mark=true]]:transition-colors"
      >
        {notAsked && (
          <p className="border-b px-4 py-1.5 text-[11px] text-muted-foreground" lang="en">
            {jumped}
          </p>
        )}
        <p className="sr-only" aria-live="polite" lang="en">
          {jumped}
        </p>
        {shown ? (
          <ChatThread assistant={assistant} context={null} draft="" setDraft={noDraft} fixed readOnly />
        ) : view.threadId !== null && view.kept?.answer ? (
          <div className="scroll-thin min-h-0 flex-1 space-y-2 overflow-y-auto p-4 text-sm">
            <p className="text-xs text-muted-foreground" lang="en">
              {THREAD.deleted}
            </p>
            <AiBlock>{view.kept.answer}</AiBlock>
          </div>
        ) : (
          <p className="flex flex-1 items-center justify-center gap-2 p-4 text-center text-xs text-muted-foreground" lang="en">
            <MessageSquareDashed className="size-4 shrink-0" aria-hidden />
            {view.kept?.error ?? view.empty}
          </p>
        )}
      </div>
    </FeedbackSheetProvider>
  );
}
