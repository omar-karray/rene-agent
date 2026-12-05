"use client";

import Link from "next/link";
import { useLayoutEffect, useRef, type FormEvent, type RefObject } from "react";
import { ArrowUp, Loader2, Square, X } from "lucide-react";
import { useLocale } from "@/components/locale";
import { Button } from "@/components/ui/button";
import {
  MAX_QUESTION_CHARS,
  type Assistant,
  type Live,
  type Page,
  type PageContext,
  type Selection,
} from "@/lib/assistant";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES } from "@/lib/i18n/locale";
import { cn } from "@/lib/utils";
import { AiBlock } from "../ai";
import { useRefTitle } from "../catalog";
import { Entry } from "./chat-entry";
import { ModelControl, TokenControl, useLlmHealth } from "./composer-controls";
import { AnswerMarkdown } from "./refs";

const STICK_PX = 48; // within this of the bottom, new lines keep the view at the bottom
const HINT_ID = "chat-composer-hint"; // the keys, described to the textarea

export type ChatThreadProps = {
  /** The thread and its live stream (`useAssistant`), owned by the caller, which hooks its own `onEvent`. */
  assistant: Assistant;
  /** Sent with each question and shown above the composer; `null` sends none (no context line, the home starters). */
  context: PageContext | null;
  /** The draft is the caller's, so its « new conversation » can clear it. */
  draft: string;
  setDraft: (draft: string) => void;
  /** Removes the selection from the context line (its ×); without it the selection cannot be removed here. */
  onClearSelection?: () => void;
  /** The last final answer, for screen readers: tokens are never announced one by one. */
  announcement?: string;
  /** The textarea, for the caller's focus moves (⌘K, « new conversation »). */
  composerRef?: RefObject<HTMLTextAreaElement | null>;
  /** Changes when the frame changes shape (docked, floating…): the thread scrolls back to its end if it was there. */
  frameKey?: string;
  /** A frame that cannot be reduced (the console's panel): the keys' line says Esc only stops. The frame owns Esc. */
  fixed?: boolean;
};

/**
 * René's conversation (T7.5): the thread (questions, tool chips, the violet answers with their provenance chip and
 * sources, story cards, the turn as it streams), the context line and the composer (the input frame with the model
 * menu, the tokens and send or stop, the keys below). One component, two frames: René's window in the product
 * (chat-window.tsx: pill, docked or floating; it keeps the thread mounted in every state, so the scroll stays) and
 * the console's Assistant page (a fixed panel beside the event stream). It speaks the product locale in both
 * (ADR-025, addendum).
 */
export function ChatThread({
  assistant,
  context,
  draft,
  setDraft,
  onClearSelection,
  announcement = "",
  composerRef,
  frameKey,
  fixed = false,
}: ChatThreadProps) {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const log = useRef<HTMLDivElement>(null);
  const stick = useRef(true);

  const llm = useLlmHealth();

  const entries = assistant.chat.entries;
  const live = assistant.chat.live;
  const running = assistant.running;
  const page: Page = context?.page ?? "accueil";
  const selection = context?.selection ?? null;

  // Keep to the bottom while the PO has not scrolled up to read.
  useLayoutEffect(() => {
    const el = log.current;
    if (el && stick.current) el.scrollTop = el.scrollHeight;
  }, [assistant.chat, frameKey]);

  // The live health first: the model menu below (or Réglages) may have switched the provider since the thread was read.
  const canChat = llm.data ? llm.data.active !== "replay" : assistant.canChat;

  function send(text: string) {
    const question = text.trim();
    if (!question || running || canChat === false) return;
    stick.current = true;
    void assistant.send(question, context);
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    send(draft);
    setDraft("");
  }

  const keys = fixed ? t.chat.hintFixed : t.chat.hint;
  const starters = [
    ...(selection ? t.chat.starters.selection[selection.type](selection.id) : []),
    ...t.chat.starters.pages[page],
  ].slice(0, 4);

  return (
    <>
      <div
        ref={log}
        role="log"
        aria-label={t.chat.log}
        aria-live="off"
        aria-busy={running}
        onScroll={(e) => {
          const el = e.currentTarget;
          stick.current = el.scrollHeight - el.scrollTop - el.clientHeight < STICK_PX;
        }}
        className="scroll-thin min-h-0 flex-1 space-y-4 overflow-y-auto px-4 py-4"
      >
        {entries.length === 0 && !running ? (
          <div className="flex flex-col gap-4 pt-1">
            <p className="text-sm leading-relaxed text-muted-foreground">{t.chat.intro}</p>
            {canChat !== false && (
              <div className="flex flex-col gap-1.5">
                <p className="text-xs font-medium text-muted-foreground">{t.chat.starters.title}</p>
                {starters.map((s) => (
                  <button
                    key={s}
                    type="button"
                    lang="fr"
                    onClick={() => send(s)}
                    className="rounded-lg border px-3 py-2 text-left text-sm transition-colors outline-none hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50"
                  >
                    {s}
                  </button>
                ))}
              </div>
            )}
          </div>
        ) : (
          entries.map((entry, i) => <Entry key={`${entry.kind}-${entry.turn}-${i}`} entry={entry} onRetry={send} />)
        )}
        {live && <LiveTurn live={live} t={t} />}
      </div>
      <p className="sr-only" aria-live="polite">
        {announcement}
      </p>

      <form onSubmit={submit} className="border-t p-3">
        {context && <ContextLine page={page} selection={selection} onClear={onClearSelection} t={t} />}
        {/* Violet: this is where the PO talks to the model. Focused, a 2 px violet line (6:1 on white) and a light halo. */}
        <div className="rounded-xl border bg-background transition-[border-color,box-shadow] focus-within:border-ai focus-within:shadow-[0_0_0_1px_var(--ai),0_0_0_4px_var(--ai-muted)]">
          <Composer
            value={draft}
            onChange={setDraft}
            onSend={() => {
              send(draft);
              setDraft("");
            }}
            disabled={canChat === false}
            busy={running}
            composerRef={composerRef}
            t={t}
          />
          {/* One row inside the frame, as in Claude Code: the model on the left; the tokens, then send or stop. */}
          <div className="flex items-center gap-2 px-2 pb-2">
            <div className="flex min-w-0 flex-1 items-center">
              <ModelControl />
            </div>
            <TokenControl entries={entries} />
            {running ? (
              <Button type="button" size="icon-sm" variant="outline" onClick={() => void assistant.stop()} aria-label={t.chat.stop} title={t.chat.stop}>
                <Square className="fill-current" aria-hidden />
              </Button>
            ) : (
              <Button
                type="submit"
                size="icon-sm"
                disabled={!draft.trim() || canChat === false}
                aria-label={t.chat.send}
                title={t.chat.send}
                className="bg-ai text-ai-foreground hover:bg-ai/90 focus-visible:border-ai focus-visible:ring-ai/40 disabled:bg-muted disabled:text-muted-foreground disabled:opacity-100"
              >
                <ArrowUp aria-hidden />
              </Button>
            )}
          </div>
        </div>
        {/* The keys, below the frame: one quiet line, cut when narrow (whole in its title), only read out on a phone. */}
        <p id={HINT_ID} title={keys} className="mt-1.5 truncate px-1 text-[11px] text-muted-foreground max-sm:sr-only">
          {keys}
        </p>
        {canChat === false && (
          <p className="mt-2 text-xs text-warn">
            {t.chat.replay}{" "}
            <Link href="/reglages" className="underline underline-offset-2">
              {t.chat.replayLink}
            </Link>
            .
          </p>
        )}
      </form>
    </>
  );
}

function Composer({
  value,
  onChange,
  onSend,
  disabled,
  busy,
  composerRef,
  t,
}: {
  value: string;
  onChange: (value: string) => void;
  onSend: () => void;
  disabled: boolean;
  busy: boolean;
  composerRef?: RefObject<HTMLTextAreaElement | null>;
  t: Dictionary;
}) {
  // Grows with its text up to a cap, then scrolls (`field-sizing: content`; one scrolling line where unsupported).
  return (
    <textarea
      ref={composerRef}
      rows={1}
      value={value}
      maxLength={MAX_QUESTION_CHARS}
      disabled={disabled}
      placeholder={t.chat.placeholder}
      aria-label={t.chat.placeholder}
      aria-describedby={HINT_ID}
      onChange={(e) => onChange(e.target.value)}
      onKeyDown={(e) => {
        if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
          e.preventDefault();
          if (!busy) onSend(); // while an answer runs, Enter waits: the button is Stop
        }
      }}
      className="scroll-thin block max-h-45 min-h-10 w-full resize-none field-sizing-content bg-transparent px-3 pt-2.5 pb-1 text-sm outline-none placeholder:text-muted-foreground disabled:cursor-not-allowed"
    />
  );
}

/**
 * What René receives with the question, in words, on one line: « Contexte : Insights · Retour #397 ». The page is
 * informative; the selection (with its title from the catalogue) can be removed when the caller allows it. The
 * whole line is the tooltip when it is cut.
 */
function ContextLine({
  page,
  selection,
  onClear,
  t,
}: {
  page: Page;
  selection: Selection | null;
  onClear?: () => void;
  t: Dictionary;
}) {
  const title = useRefTitle(selection);
  const item = selection ? t.chat.contextItem[selection.type](selection.id, title) : null;
  const whole = [`${t.chat.contextLead} ${t.chat.pages[page]}`, item].filter(Boolean).join(" · ");
  return (
    <p className="mb-2 flex h-6 min-w-0 items-center gap-1.5 text-xs text-muted-foreground" title={`${whole}\n${t.chat.contextHint}`}>
      <span className="shrink-0">{t.chat.contextLead}</span>
      <span className="shrink-0 text-foreground/80">{t.chat.pages[page]}</span>
      {item && (
        <>
          <span aria-hidden className="shrink-0">
            ·
          </span>
          <span className={cn("inline-flex h-6 min-w-0 items-center rounded-md border bg-muted/40 pl-1.5 text-foreground", !onClear && "pr-1.5")}>
            <span className="min-w-0 truncate" lang="fr">
              {item}
            </span>
            {onClear && (
              <Button
                type="button"
                variant="ghost"
                size="icon-xs"
                className="shrink-0 text-muted-foreground"
                onClick={onClear}
                aria-label={t.chat.contextClear(item)}
                title={t.chat.contextClear(item)}
              >
                <X aria-hidden />
              </Button>
            )}
          </span>
        </>
      )}
    </p>
  );
}

/** What the running turn does now, in the PO's words. */
export function liveLabel(live: Live, t: Dictionary): string {
  const status = live.status;
  if (status === null) return t.chat.phases.thinking;
  if (status.phase === "tool" && status.tool === "draft_story") {
    return [t.chat.drafting, status.step && t.chat.draftSteps[status.step]].filter(Boolean).join(" · ");
  }
  if (status.phase === "tool" && status.tool) return `${t.chat.tools[status.tool] ?? status.tool}…`;
  return t.chat.phases[status.phase];
}

/** The running turn: what it does now, then the answer as it streams. */
function LiveTurn({ live, t }: { live: Live; t: Dictionary }) {
  const status = live.status;
  const showStatus = status === null || status.phase !== "answering" || live.text === "";
  return (
    <div className="flex flex-col gap-2">
      {live.text && (
        <AiBlock className="after:ml-0.5 after:inline-block after:h-3.5 after:w-1.5 after:animate-pulse after:bg-ai/60">
          <AnswerMarkdown text={live.text} allowed={null} />
        </AiBlock>
      )}
      {showStatus && (
        <p className="flex items-center gap-2 text-xs text-muted-foreground">
          <Loader2 className="size-3.5 animate-spin" aria-hidden />
          {liveLabel(live, t)}
        </p>
      )}
    </div>
  );
}
