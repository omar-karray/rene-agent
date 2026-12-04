"use client";

import { ChevronDown, ChevronRight, Eraser, Send, Square } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import {
  MAX_QUESTION_CHARS,
  useAssistant,
  type AssistantEvent,
  type ChatEntry,
  type Page,
  type PageContext,
  type RefType,
} from "@/lib/assistant";
import { cn } from "@/lib/utils";
import { Markdown } from "../_components/markdown";
import { CallsPanel } from "../graphs/calls-panel";

const PAGES: readonly Page[] = ["accueil", "insights", "priorisation", "stories", "reglages", "etat"];
const REF_TYPES: readonly RefType[] = ["feedback", "request", "theme", "story"];
const MAX_EVENTS = 500;
/** The assistant's nodes that call the model (api/app/graphs/assistant.py). */
const CALL_NODES = ["agent", "answer"] as const;

/**
 * The assistant's test bench (T8.0): the same API and thread machinery as the product panel, with everything shown
 * raw: each server event as received, each tool's arguments and result summary, the page context sent, and the
 * turn's model calls as sent and answered. Its own thread, apart from the panel's.
 */
export function AssistantBench() {
  const [events, setEvents] = useState<AssistantEvent[]>([]);
  const onEvent = useCallback((e: AssistantEvent) => setEvents((all) => [...all, e].slice(-MAX_EVENTS)), []);
  const chat = useAssistant("po-copilot.console.assistant-thread", onEvent);
  const [draft, setDraft] = useState("");
  const [page, setPage] = useState<Page | "">("");
  const [selType, setSelType] = useState<RefType | "">("");
  const [selId, setSelId] = useState("");
  const [node, setNode] = useState<(typeof CALL_NODES)[number] | null>(null);
  const bottom = useRef<HTMLDivElement>(null);

  useEffect(() => bottom.current?.scrollIntoView({ block: "end" }), [chat.chat]);

  const runId = [...events].reverse().find((e) => e.run_id !== null)?.run_id ?? null;
  const context: PageContext | null =
    page === ""
      ? null
      : { page, selection: selType !== "" && /^\d+$/.test(selId) ? { type: selType, id: Number(selId) } : null };

  function send() {
    const text = draft.trim();
    if (!text || chat.running) return;
    setDraft("");
    setNode(null);
    void chat.send(text, context);
  }

  return (
    <div className="grid gap-4 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
      <section className="flex min-h-[70vh] flex-col rounded-lg border bg-background">
        <header className="flex flex-wrap items-center gap-2 border-b px-4 py-2 text-xs">
          <span className="font-medium">Thread</span>
          <code className="text-muted-foreground">{chat.threadId ?? "none yet (created on first message)"}</code>
          <Badge variant="outline">{chat.provider ?? "…"}</Badge>
          {chat.canChat === false && <Badge variant="destructive">replay: cannot chat</Badge>}
          <Button
            size="sm"
            variant="ghost"
            className="ml-auto"
            disabled={chat.running}
            onClick={() => {
              chat.reset();
              setEvents([]);
              setNode(null);
            }}
          >
            <Eraser /> New thread
          </Button>
        </header>

        <div className="flex-1 space-y-3 overflow-y-auto p-4 text-sm">
          {chat.chat.entries.length === 0 && !chat.running && (
            <p className="text-muted-foreground">
              Ask about feedback, themes, the ranking, bugs, or ask for a story draft. Set a page context below to
              test the starters&apos; grounding.
            </p>
          )}
          {chat.chat.entries.map((entry, i) => (
            <Entry key={i} entry={entry} />
          ))}
          {chat.chat.live && (
            <div className="space-y-1 rounded-md border border-dashed p-3">
              <div className="font-mono text-[11px] text-muted-foreground">
                live · turn {chat.chat.live.turn ?? "?"} · run {chat.chat.live.runId ?? "?"} ·{" "}
                {chat.chat.live.status
                  ? [chat.chat.live.status.phase, chat.chat.live.status.tool, chat.chat.live.status.step]
                      .filter(Boolean)
                      .join(" / ")
                  : "waiting"}
              </div>
              {chat.chat.live.text && <Markdown text={chat.chat.live.text} />}
            </div>
          )}
          <div ref={bottom} />
        </div>

        <footer className="space-y-2 border-t p-3">
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <label className="flex items-center gap-1">
              page
              <select
                className="rounded border bg-background px-1 py-0.5"
                value={page}
                onChange={(e) => setPage(e.target.value as Page | "")}
              >
                <option value="">(none)</option>
                {PAGES.map((p) => (
                  <option key={p}>{p}</option>
                ))}
              </select>
            </label>
            <label className="flex items-center gap-1">
              selection
              <select
                className="rounded border bg-background px-1 py-0.5"
                value={selType}
                disabled={page === ""}
                onChange={(e) => setSelType(e.target.value as RefType | "")}
              >
                <option value="">(none)</option>
                {REF_TYPES.map((t) => (
                  <option key={t}>{t}</option>
                ))}
              </select>
              <input
                className="w-16 rounded border bg-background px-1 py-0.5"
                inputMode="numeric"
                placeholder="id"
                value={selId}
                disabled={page === "" || selType === ""}
                onChange={(e) => setSelId(e.target.value)}
              />
            </label>
            {context && <code className="text-muted-foreground">{JSON.stringify(context)}</code>}
          </div>
          <div className="flex items-end gap-2">
            <Textarea
              value={draft}
              maxLength={MAX_QUESTION_CHARS}
              rows={2}
              placeholder={chat.canChat === false ? "The replay provider cannot chat: switch model" : "Message"}
              disabled={chat.canChat === false}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                  e.preventDefault();
                  send();
                }
              }}
            />
            {chat.running ? (
              <Button variant="outline" onClick={() => void chat.stop()}>
                <Square /> Stop
              </Button>
            ) : (
              <Button onClick={send} disabled={!draft.trim() || chat.canChat === false}>
                <Send /> Send
              </Button>
            )}
          </div>
        </footer>
      </section>

      <section className="space-y-4">
        <div className="rounded-lg border bg-background">
          <header className="flex items-center gap-2 border-b px-4 py-2 text-xs">
            <span className="font-medium">Events</span>
            <span className="text-muted-foreground">{events.length} received (tokens included)</span>
            <Button size="sm" variant="ghost" className="ml-auto" onClick={() => setEvents([])}>
              Clear
            </Button>
          </header>
          <ol className="max-h-[45vh] overflow-y-auto p-2 font-mono text-[11px] leading-relaxed">
            {events.map((e) => (
              <li key={`${e.run_id}-${e.seq}`} className="flex gap-2 border-b border-dashed py-0.5 last:border-0">
                <span className="w-8 shrink-0 text-right text-muted-foreground">{e.seq}</span>
                <span className={cn("w-20 shrink-0", e.type === "error" && "text-red-600")}>{e.type}</span>
                <span className="break-all text-muted-foreground">{payload(e)}</span>
              </li>
            ))}
          </ol>
        </div>

        <div className="space-y-2 rounded-lg border bg-background p-3 text-xs">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-medium">Model calls</span>
            {runId === null ? (
              <span className="text-muted-foreground">after a turn has started</span>
            ) : (
              <>
                <span className="text-muted-foreground">run {runId}</span>
                {CALL_NODES.map((n) => (
                  <Button key={n} size="sm" variant={node === n ? "default" : "outline"} onClick={() => setNode(n)}>
                    {n}
                  </Button>
                ))}
              </>
            )}
          </div>
          {runId !== null && node !== null && !chat.running && <CallsPanel key={`${runId}-${node}`} runId={runId} node={node} />}
          {chat.running && node !== null && <p className="text-muted-foreground">Shown once the turn ends.</p>}
        </div>
      </section>
    </div>
  );
}

const SHOWN_APART = new Set(["seq", "run_id", "type"]);

function payload(e: AssistantEvent): string {
  return JSON.stringify(Object.fromEntries(Object.entries(e).filter(([key]) => !SHOWN_APART.has(key))));
}

function Entry({ entry }: { entry: ChatEntry }) {
  const [open, setOpen] = useState(false);
  switch (entry.kind) {
    case "user":
      return (
        <div className="ml-auto max-w-[85%] rounded-md bg-muted px-3 py-2">
          <div className="font-mono text-[11px] text-muted-foreground">
            user · turn {entry.turn}
            {entry.pending ? " · sending" : ""} {entry.at ?? ""}
          </div>
          <p className="whitespace-pre-wrap">{entry.text}</p>
        </div>
      );
    case "tool":
      return (
        <div className="rounded-md border font-mono text-[11px]">
          <button
            type="button"
            className="flex w-full items-center gap-2 px-2 py-1 text-left"
            onClick={() => setOpen(!open)}
            aria-expanded={open}
          >
            {open ? <ChevronDown className="size-3" /> : <ChevronRight className="size-3" />}
            <span className="font-medium">{entry.name}</span>
            <span className="truncate text-muted-foreground">{JSON.stringify(entry.args)}</span>
            <span className={cn("ml-auto shrink-0", entry.error ? "text-red-600" : "text-muted-foreground")}>
              {entry.summary === null
                ? "running…"
                : entry.error
                  ? "error"
                  : `${entry.summary.count} result(s) · ${entry.ms ?? "?"} ms`}
            </span>
          </button>
          {open && (
            <pre className="overflow-x-auto border-t bg-muted/40 p-2 whitespace-pre-wrap">
              {JSON.stringify(
                { id: entry.id, args: entry.args, summary: entry.summary, story_id: entry.story_id, error: entry.error },
                null,
                2,
              )}
            </pre>
          )}
        </div>
      );
    case "answer":
      return (
        <div className="space-y-1">
          <div className="font-mono text-[11px] text-muted-foreground">
            answer · turn {entry.turn} · {entry.provider ?? "-"} {entry.model ?? ""} ·{" "}
            {entry.seconds !== null ? `${entry.seconds} s` : "-"}
            {entry.fallback && <span className="text-amber-600"> · FALLBACK</span>} · {entry.at}
          </div>
          <Markdown text={entry.text} />
          <div className="font-mono text-[11px] text-muted-foreground">
            refs: {entry.refs.map((r) => `${r.type}:${r.id}`).join(", ") || "none"}
          </div>
        </div>
      );
    case "stopped":
      return (
        <div className="font-mono text-[11px] text-amber-700">
          stopped · turn {entry.turn}
          {entry.partial && ` · partial answer discarded (${entry.partial.length} chars)`}
        </div>
      );
    case "error":
      return (
        <div className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
          error · turn {entry.turn} · {entry.retryable ? "retryable" : "not retryable"}: {entry.detail}
        </div>
      );
  }
}
