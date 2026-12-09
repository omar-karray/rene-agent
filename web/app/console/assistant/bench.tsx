"use client";

import { ArrowDown, MessageSquarePlus } from "lucide-react";
import { useCallback, useLayoutEffect, useRef, useState } from "react";
import { useLocale } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { spoken } from "@/app/(produit)/_components/chat/chat-context";
import { ChatHistory, ChatTitle, HistoryButton, useHistorySync } from "@/app/(produit)/_components/chat/chat-history";
import { ChatThread } from "@/app/(produit)/_components/chat/chat-thread";
import { FeedbackSheetProvider } from "@/app/(produit)/_components/feedback-sheet";
import { useAssistant, type AssistantEvent, type Page, type PageContext, type RecordType } from "@/lib/assistant";
import { BRAND } from "@/lib/brand";
import { DICTIONARIES } from "@/lib/i18n/locale";
import { cn } from "@/lib/utils";
import { CallsPanel } from "../runs/calls-panel";
import { ObjectKey } from "@/components/object-key";

const THREAD_KEY = "po-copilot.console.assistant-thread"; // its own thread, apart from the product's
const PAGES: readonly Page[] = ["accueil", "insights", "priorisation", "stories", "flux", "reglages", "etat"];
const RECORD_TYPES: readonly RecordType[] = ["feedback", "request", "theme", "story"]; // what a screen selects
const MAX_EVENTS = 500;
const STICK_PX = 32; // within this of the bottom, new events keep the list at the bottom
/** The assistant's nodes that call the model (api/app/assistant/graph/build.py). */
const CALL_NODES = ["agent", "answer"] as const;
const SELECT = "h-7 rounded-md border bg-background px-1.5 text-xs outline-none focus-visible:ring-2 focus-visible:ring-ring/50 disabled:opacity-50";

/** An event as it arrived, with the browser's clock at that moment (for the offset within its run). */
type Received = { event: AssistantEvent; at: number };

/**
 * The assistant's test bench (T8.0, TC.6): René itself on the left, the same component as the product's window
 * (chat-thread.tsx) in a fixed panel, in the product's locale (ADR-025, addendum), on its own thread; on the right,
 * what the PO never sees: the page context sent with each question, every server event as it arrives, and the
 * turn's model calls as sent and answered.
 */
export function AssistantBench() {
  const locale = useLocale();
  const [events, setEvents] = useState<Received[]>([]);
  const [announcement, setAnnouncement] = useState("");
  const syncHistory = useHistorySync();
  const onEvent = useCallback(
    (event: AssistantEvent) => {
      setEvents((all) => [...all, { event, at: Date.now() }].slice(-MAX_EVENTS));
      syncHistory(event);
      if (event.type === "answer") setAnnouncement(spoken(event.text));
    },
    [syncHistory],
  );
  const assistant = useAssistant(THREAD_KEY, onEvent, "console");
  const [history, setHistory] = useState(false);
  const [draft, setDraft] = useState("");
  const [page, setPage] = useState<Page | "">("");
  const [selType, setSelType] = useState<RecordType | "">("");
  const [selId, setSelId] = useState("");
  const [node, setNode] = useState<(typeof CALL_NODES)[number] | null>(null);
  const composer = useRef<HTMLTextAreaElement>(null);

  const runId = [...events].reverse().find((r) => r.event.run_id !== null)?.event.run_id ?? null;
  const context: PageContext | null =
    page === ""
      ? null
      : { page, selection: selType !== "" && /^\d+$/.test(selId) ? { type: selType, id: Number(selId) } : null };

  /** Another thread is current (new, opened from the history, or the current one deleted): its events start over. */
  function forget() {
    setEvents([]);
    setNode(null);
    composer.current?.focus();
  }

  function newThread() {
    assistant.reset();
    setDraft("");
    setHistory(false);
    forget();
  }

  return (
    <FeedbackSheetProvider>
      <div className="grid gap-4 lg:h-[calc(100dvh-6.5rem)] lg:grid-cols-[minmax(22rem,28rem)_minmax(0,1fr)]">
        <section
          aria-label={`${BRAND.name} (product locale)`}
          // Esc stops a running answer, as in the product's window (which also reduces itself; this panel stays).
          onKeyDown={(e) => {
            if (e.key !== "Escape" || !assistant.running) return;
            e.preventDefault();
            void assistant.stop();
          }}
          className="flex h-[80dvh] min-h-0 flex-col overflow-hidden rounded-xl border bg-background lg:h-full"
        >
          <header className="flex items-center gap-2 border-b py-2 pr-2 pl-4">
            <ChatTitle threadId={assistant.threadId} show="id" t={DICTIONARIES[locale]} />
            <span
              className="shrink-0 rounded border border-dashed px-1.5 py-0.5 font-mono text-[10px] leading-none whitespace-nowrap text-muted-foreground"
              title={`${BRAND.name} speaks the product language (the header switch on the product screens), as the PO sees it. ADR-025.`}
            >
              product · {locale}
            </span>
            <HistoryButton open={history} onToggle={() => setHistory(!history)} t={DICTIONARIES[locale]} />
            <Button
              size="sm"
              variant="ghost"
              className="shrink-0"
              disabled={assistant.running}
              title={assistant.running ? "Stop the running turn first" : "Start a new thread"}
              onClick={newThread}
            >
              <MessageSquarePlus aria-hidden /> New thread
            </Button>
          </header>
          <div lang={locale} className="relative flex min-h-0 flex-1 flex-col">
            <ChatThread
              assistant={assistant}
              context={context}
              draft={draft}
              setDraft={setDraft}
              onClearSelection={() => {
                setSelType("");
                setSelId("");
              }}
              announcement={announcement}
              composerRef={composer}
              fixed
            />
            {history && (
              <ChatHistory
                assistant={assistant}
                onClose={() => {
                  setHistory(false);
                  composer.current?.focus();
                }}
                onOpened={forget}
                onCleared={() => {
                  setDraft("");
                  forget();
                }}
              />
            )}
          </div>
        </section>

        <div className="scroll-thin flex min-h-0 flex-col gap-4 lg:overflow-y-auto">
          <ContextControls
            page={page}
            setPage={setPage}
            selType={selType}
            setSelType={setSelType}
            selId={selId}
            setSelId={setSelId}
            context={context}
            threadId={assistant.threadId}
          />
          <EventStream events={events} live={assistant.running} onClear={() => setEvents([])} />
          <section className="rounded-xl border bg-background" aria-label="Model calls">
            <header className="flex flex-wrap items-center gap-x-3 gap-y-1 px-4 py-2.5">
              <h2 className="text-sm font-semibold">Model calls</h2>
              {runId === null ? (
                <span className="text-xs text-muted-foreground">after a turn has started</span>
              ) : (
                <>
                  <ObjectKey type="run" id={runId} className="text-xs" />
                  <div className="ml-auto inline-flex rounded-md border p-0.5" role="group" aria-label="Node">
                    {CALL_NODES.map((n) => (
                      <button
                        key={n}
                        type="button"
                        aria-pressed={node === n}
                        onClick={() => setNode(node === n ? null : n)}
                        className={cn(
                          "rounded px-2.5 py-0.5 font-mono text-xs transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring/50",
                          node === n ? "bg-foreground text-background" : "text-muted-foreground hover:bg-muted hover:text-foreground",
                        )}
                      >
                        {n}
                      </button>
                    ))}
                  </div>
                </>
              )}
            </header>
            {runId !== null && node !== null && (
              <div className="border-t px-4 py-3 text-xs">
                {assistant.running ? (
                  <p className="text-muted-foreground">Shown once the turn ends.</p>
                ) : (
                  <CallsPanel key={`${runId}-${node}`} runId={runId} node={node} />
                )}
              </div>
            )}
          </section>
        </div>
      </div>
    </FeedbackSheetProvider>
  );
}

/** What René receives with each question, set by hand: a page, and what is open on it. */
function ContextControls({
  page,
  setPage,
  selType,
  setSelType,
  selId,
  setSelId,
  context,
  threadId,
}: {
  page: Page | "";
  setPage: (page: Page | "") => void;
  selType: RecordType | "";
  setSelType: (type: RecordType | "") => void;
  selId: string;
  setSelId: (id: string) => void;
  context: PageContext | null;
  threadId: string | null;
}) {
  return (
    <section className="rounded-xl border bg-background" aria-label="Page context">
      <header className="flex flex-wrap items-center gap-x-3 gap-y-2 px-4 py-2.5 text-xs">
        <h2 className="text-sm font-semibold">Page context</h2>
        <label className="flex items-center gap-1.5 text-muted-foreground">
          page
          <select className={SELECT} value={page} onChange={(e) => setPage(e.target.value as Page | "")}>
            <option value="">(none)</option>
            {PAGES.map((p) => (
              <option key={p}>{p}</option>
            ))}
          </select>
        </label>
        <label className="flex items-center gap-1.5 text-muted-foreground">
          selection
          <select
            className={SELECT}
            value={selType}
            disabled={page === ""}
            onChange={(e) => setSelType(e.target.value as RecordType | "")}
          >
            <option value="">(none)</option>
            {RECORD_TYPES.map((t) => (
              <option key={t}>{t}</option>
            ))}
          </select>
          <input
            className={cn(SELECT, "w-16 font-mono")}
            inputMode="numeric"
            placeholder="id"
            aria-label="selection id"
            value={selId}
            disabled={page === "" || selType === ""}
            onChange={(e) => setSelId(e.target.value)}
          />
        </label>
      </header>
      <p className="border-t bg-muted/20 px-4 py-2 font-mono text-[11px] break-all text-muted-foreground">
        {context ? JSON.stringify(context) : "no context sent: the home starters show"}
        <span className="mt-0.5 block" title="The LangGraph thread (checkpoint) of this conversation">
          thread {threadId ?? "none yet (created on the first message, origin console)"}
        </span>
      </p>
    </section>
  );
}

const TONE: Partial<Record<AssistantEvent["type"], string>> = {
  error: "text-bad",
  reset: "text-warn",
  done: "text-ok",
};
const SHOWN_APART = new Set(["seq", "run_id", "type"]);

function payload(e: AssistantEvent): string {
  return JSON.stringify(Object.fromEntries(Object.entries(e).filter(([key]) => !SHOWN_APART.has(key))));
}

/** Seconds since the first event of the same run, as received here. */
function offsets(events: readonly Received[]): string[] {
  const first = new Map<number | null, number>();
  return events.map(({ event, at }) => {
    const start = first.get(event.run_id) ?? at;
    first.set(event.run_id, start);
    return `+${((at - start) / 1000).toFixed(2)}s`;
  });
}

/**
 * Every server event of the thread as it arrives (SSE, nothing batched): the newest one lights up briefly, and the
 * list follows the end unless the reader scrolled up, when a button brings them back.
 */
function EventStream({ events, live, onClear }: { events: Received[]; live: boolean; onClear: () => void }) {
  const list = useRef<HTMLOListElement>(null);
  const [stuck, setStuck] = useState(true);
  const [tokens, setTokens] = useState(true);
  const shown = tokens ? events : events.filter((r) => r.event.type !== "token");
  const since = offsets(events);
  const sinceOf = new Map(events.map((r, i) => [r, since[i]]));

  useLayoutEffect(() => {
    const el = list.current;
    if (el && stuck) el.scrollTop = el.scrollHeight;
  }, [events, tokens, stuck]);

  return (
    <section className="flex h-[min(52vh,34rem)] shrink-0 flex-col overflow-hidden rounded-xl border bg-background" aria-label="Events">
      <header className="flex flex-wrap items-center gap-x-3 gap-y-1 border-b px-4 py-2.5 text-xs">
        <h2 className="text-sm font-semibold">Events</h2>
        {live && (
          <span className="flex items-center gap-1.5 text-muted-foreground">
            <span className="size-2 animate-pulse rounded-full bg-ok-dot motion-reduce:animate-none" aria-hidden />
            live
          </span>
        )}
        <span className="text-muted-foreground tabular-nums">{events.length} received</span>
        <label className="ml-auto flex items-center gap-1.5 text-muted-foreground">
          <input type="checkbox" className="accent-foreground" checked={tokens} onChange={(e) => setTokens(e.target.checked)} />
          tokens
        </label>
        <Button size="sm" variant="ghost" onClick={onClear} disabled={events.length === 0}>
          Clear
        </Button>
      </header>
      <div className="relative min-h-0 flex-1">
        <ol
          ref={list}
          onScroll={(e) => {
            const el = e.currentTarget;
            const atEnd = el.scrollHeight - el.scrollTop - el.clientHeight < STICK_PX;
            if (atEnd !== stuck) setStuck(atEnd);
          }}
          className="scroll-thin h-full overflow-y-auto py-1 font-mono text-[11px] leading-relaxed"
        >
          {shown.length === 0 && (
            <li className="px-4 py-2 font-sans text-xs text-muted-foreground">
              Each event of the thread shows here as the server sends it.
            </li>
          )}
          {shown.map((r) => (
            <li
              key={`${r.event.run_id}-${r.event.seq}`}
              className="event-arrive flex gap-3 border-b border-dashed px-4 py-0.5 last:border-0"
            >
              <span className="w-8 shrink-0 text-right text-muted-foreground tabular-nums">{r.event.seq}</span>
              <span className="w-14 shrink-0 text-right text-muted-foreground/70 tabular-nums">{sinceOf.get(r)}</span>
              <span className={cn("w-20 shrink-0", TONE[r.event.type])}>{r.event.type}</span>
              <span className="min-w-0 break-all text-muted-foreground">{payload(r.event)}</span>
            </li>
          ))}
        </ol>
        {!stuck && (
          <Button
            size="sm"
            variant="outline"
            className="absolute right-3 bottom-3 bg-background shadow-sm"
            onClick={() => setStuck(true)}
          >
            <ArrowDown aria-hidden /> Latest
          </Button>
        )}
      </div>
    </section>
  );
}
