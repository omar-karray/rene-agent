"use client";

import Link from "next/link";
import { useLayoutEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { ArrowUp, Loader2, MessageSquarePlus, Sparkles, Square, X } from "lucide-react";
import { useLocale } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { MAX_QUESTION_CHARS, type Live, type PageContext } from "@/lib/assistant";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES } from "@/lib/i18n/locale";
import { cn } from "@/lib/utils";
import { CHAT_WIDTH, useChat } from "./chat-context";
import { Entry } from "./chat-entry";
import { AnswerMarkdown } from "./refs";

const STICK_PX = 48; // within this of the bottom, new lines keep the view at the bottom

/**
 * The assistant panel (T7.5): fixed on the right, 400 px, kept mounted while closed (the thread's scroll and the draft
 * stay). Esc stops a running answer first, then closes the panel; a sheet opened from a link closes itself first.
 */
export function ChatPanel() {
  const chat = useChat();
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const [draft, setDraft] = useState("");
  const log = useRef<HTMLDivElement>(null);
  const stick = useRef(true);

  const assistant = chat?.assistant;
  const entries = assistant?.chat.entries ?? [];
  const live = assistant?.chat.live ?? null;

  // Keep to the bottom while the PO has not scrolled up to read.
  useLayoutEffect(() => {
    const el = log.current;
    if (el && stick.current) el.scrollTop = el.scrollHeight;
  }, [assistant?.chat, chat?.open]);

  if (!chat || !assistant) return null;
  const { open, setOpen, docked, page, selection, composer } = chat;
  const running = assistant.running;
  const context: PageContext = { page, selection };

  function send(text: string) {
    const question = text.trim();
    if (!question || running || assistant?.canChat === false) return;
    stick.current = true;
    void assistant?.send(question, context);
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    send(draft);
    setDraft("");
  }

  function onKeyDown(e: KeyboardEvent<HTMLElement>) {
    if (e.key !== "Escape") return;
    e.preventDefault();
    if (running) void assistant?.stop();
    else setOpen(false);
  }

  const starters = [
    ...(selection ? t.chat.starters.selection[selection.type](selection.id) : []),
    ...t.chat.starters.pages[page],
  ].slice(0, 4);

  return (
    <aside
      id="chat-panel"
      aria-label={t.chat.title}
      hidden={!open}
      onKeyDown={onKeyDown}
      style={{ width: `min(100vw, ${CHAT_WIDTH}px)` }}
      className={cn(
        "fixed inset-y-0 right-0 z-40 flex-col border-l bg-background",
        open ? "flex" : "hidden",
        !docked && "shadow-2xl",
      )}
    >
      <header className="flex items-center gap-2 border-b px-3 py-2.5">
        <Sparkles className="size-4" aria-hidden />
        <h2 className="text-sm font-semibold">{t.chat.title}</h2>
        <div className="ml-auto flex items-center gap-1">
          <Button
            variant="ghost"
            size="icon-sm"
            disabled={running || entries.length === 0}
            onClick={() => {
              assistant.reset();
              setDraft("");
              composer.current?.focus();
            }}
            aria-label={t.chat.newConversation}
            title={running ? t.chat.newConversationBusy : t.chat.newConversation}
          >
            <MessageSquarePlus aria-hidden />
          </Button>
          <Button variant="ghost" size="icon-sm" onClick={() => setOpen(false)} aria-label={t.chat.close} title={t.chat.close}>
            <X aria-hidden />
          </Button>
        </div>
      </header>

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
        className="flex-1 space-y-4 overflow-y-auto px-4 py-4"
      >
        {entries.length === 0 && !running ? (
          <div className="flex flex-col gap-4 pt-2">
            <p className="text-sm text-muted-foreground">{t.chat.intro}</p>
            {assistant.canChat !== false && (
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
        {chat.announcement}
      </p>

      <form onSubmit={submit} className="border-t p-3">
        {selection && (
          <p className="mb-2 flex items-center gap-1.5 text-xs text-muted-foreground" title={t.chat.contextHint}>
            {t.chat.context} ·{" "}
            <span className="rounded border bg-muted/50 px-1 font-mono text-foreground">
              {t.chat.refs[selection.type](selection.id)}
            </span>
            <Button
              type="button"
              variant="ghost"
              size="icon-xs"
              onClick={() => chat.setSelection(null)}
              aria-label={t.chat.contextClear}
              title={t.chat.contextClear}
            >
              <X aria-hidden />
            </Button>
          </p>
        )}
        <div className="rounded-xl border bg-background focus-within:ring-3 focus-within:ring-ring/50">
          <Composer
            value={draft}
            onChange={setDraft}
            onSend={() => {
              send(draft);
              setDraft("");
            }}
            disabled={assistant.canChat === false}
            busy={running}
            t={t}
          />
          <div className="flex items-center justify-between gap-2 px-2 pb-2">
            <span className="truncate text-[11px] text-muted-foreground">{t.chat.hint}</span>
            {running ? (
              <Button type="button" size="icon-sm" variant="outline" onClick={() => void assistant.stop()} aria-label={t.chat.stop} title={t.chat.stop}>
                <Square className="fill-current" aria-hidden />
              </Button>
            ) : (
              <Button type="submit" size="icon-sm" disabled={!draft.trim() || assistant.canChat === false} aria-label={t.chat.send} title={t.chat.send}>
                <ArrowUp aria-hidden />
              </Button>
            )}
          </div>
        </div>
        {assistant.canChat === false && (
          <p className="mt-2 text-xs text-amber-800">
            {t.chat.replay}{" "}
            <Link href="/reglages" className="underline underline-offset-2">
              {t.chat.replayLink}
            </Link>
            .
          </p>
        )}
      </form>
    </aside>
  );
}

function Composer({
  value,
  onChange,
  onSend,
  disabled,
  busy,
  t,
}: {
  value: string;
  onChange: (value: string) => void;
  onSend: () => void;
  disabled: boolean;
  busy: boolean;
  t: Dictionary;
}) {
  const composer = useChat()?.composer;
  // Grows with its text up to a cap, then scrolls (`field-sizing: content`; one scrolling line where unsupported).
  return (
    <textarea
      ref={composer}
      rows={1}
      value={value}
      maxLength={MAX_QUESTION_CHARS}
      disabled={disabled}
      placeholder={t.chat.placeholder}
      aria-label={t.chat.placeholder}
      onChange={(e) => onChange(e.target.value)}
      onKeyDown={(e) => {
        if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
          e.preventDefault();
          if (!busy) onSend(); // while an answer runs, Enter waits: the button is Stop
        }
      }}
      className="block max-h-45 min-h-10 w-full resize-none field-sizing-content bg-transparent px-3 pt-2.5 pb-1 text-sm outline-none placeholder:text-muted-foreground disabled:cursor-not-allowed"
    />
  );
}

/** The running turn: what it does now, then the answer as it streams. */
function LiveTurn({ live, t }: { live: Live; t: Dictionary }) {
  const status = live.status;
  const label =
    status === null
      ? t.chat.phases.thinking
      : status.phase === "tool" && status.tool === "draft_story"
        ? [t.chat.drafting, status.step && t.chat.draftSteps[status.step]].filter(Boolean).join(" · ")
        : status.phase === "tool" && status.tool
          ? `${t.chat.tools[status.tool] ?? status.tool}…`
          : t.chat.phases[status.phase];
  const showStatus = status === null || status.phase !== "answering" || live.text === "";
  return (
    <div className="flex flex-col gap-2">
      {live.text && (
        <div lang="fr" className="after:ml-0.5 after:inline-block after:h-3.5 after:w-1.5 after:animate-pulse after:bg-foreground/60">
          <AnswerMarkdown text={live.text} allowed={null} />
        </div>
      )}
      {showStatus && (
        <p className="flex items-center gap-2 text-xs text-muted-foreground">
          <Loader2 className="size-3.5 animate-spin" aria-hidden />
          {label}
        </p>
      )}
    </div>
  );
}
