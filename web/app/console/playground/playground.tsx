"use client";

import { useQuery } from "@tanstack/react-query";
import { Eraser, Send, Square } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { api as productApi } from "@/lib/api";
import { shortModel } from "@/lib/health";
import { cn } from "@/lib/utils";
import { streamPlayground, type ChatTurn, type PlaygroundDone } from "../_lib/api";
import { Markdown } from "../_components/markdown";

type Turn = ChatTurn & { done?: PlaygroundDone; error?: string };

/** One request at a time: the local model serves one call at once (LLM_LOCAL_CONCURRENCY=1). */
export function Playground() {
  const health = useQuery({ queryKey: ["llm-health"], queryFn: productApi.llmHealth, refetchInterval: 15_000 });
  const [system, setSystem] = useState("");
  const [draft, setDraft] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [streaming, setStreaming] = useState(false);
  const abort = useRef<AbortController | null>(null);
  const bottom = useRef<HTMLDivElement>(null);

  useEffect(() => bottom.current?.scrollIntoView({ block: "end" }), [turns]);
  useEffect(() => () => abort.current?.abort(), []);

  const active = health.data?.active;
  const model = health.data?.providers.find((p) => p.provider === active)?.model;

  /** Changes the answer being written (always the last turn). */
  function patchLast(patch: (turn: Turn) => Turn) {
    setTurns((all) => [...all.slice(0, -1), patch(all[all.length - 1])]);
  }

  async function send() {
    const content = draft.trim();
    if (!content || streaming) return;
    const history: ChatTurn[] = [
      ...turns.filter((t) => !t.error && t.content).map(({ role, content }) => ({ role, content })),
      { role: "user", content },
    ];
    setTurns([...turns, { role: "user", content }, { role: "assistant", content: "" }]);
    setDraft("");
    setStreaming(true);
    abort.current = new AbortController();
    try {
      await streamPlayground(
        { system, messages: history },
        (event) => {
          if (event.event === "token") patchLast((t) => ({ ...t, content: t.content + event.data.text }));
          else if (event.event === "done") patchLast((t) => ({ ...t, done: event.data }));
          else patchLast((t) => ({ ...t, error: event.data.detail }));
        },
        abort.current.signal,
      );
    } catch (error) {
      const stopped = error instanceof DOMException && error.name === "AbortError";
      patchLast((t) => ({ ...t, error: stopped ? "stopped" : error instanceof Error ? error.message : String(error) }));
    } finally {
      setStreaming(false);
    }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-[18rem_1fr]">
      <aside className="space-y-4 lg:sticky lg:top-20 lg:self-start">
        <div className="space-y-1">
          <h1 className="text-lg font-semibold tracking-tight">Playground</h1>
          <p className="text-sm text-muted-foreground">
            Talk to the active model directly: no tools, no product data. A raw test of how it reads and writes.
          </p>
        </div>
        <div className="space-y-1 text-sm" data-testid="playground-model">
          <p className="text-[11px] tracking-wide text-muted-foreground uppercase">Model</p>
          {health.data ? (
            <p className="flex flex-wrap items-center gap-2">
              <Badge variant="secondary">{active}</Badge>
              <span className="font-mono text-xs">{model ? shortModel(model) : "no model (replay)"}</span>
            </p>
          ) : (
            <p className="text-muted-foreground">{health.error ? "LLM health unavailable" : "…"}</p>
          )}
          <p className="text-xs text-muted-foreground">Switch it on the Architecture page. Mistral stays locked until PII redaction.</p>
        </div>
        <label className="block space-y-1">
          <span className="text-[11px] tracking-wide text-muted-foreground uppercase">System prompt (optional)</span>
          <Textarea
            value={system}
            onChange={(e) => setSystem(e.target.value)}
            placeholder="e.g. Tu es l'assistant d'un Product Owner SaaS. Réponds en français, brièvement."
            className="min-h-28 text-xs"
            disabled={streaming}
          />
        </label>
        <Button variant="outline" size="sm" onClick={() => setTurns([])} disabled={streaming || turns.length === 0}>
          <Eraser /> New conversation
        </Button>
      </aside>

      <section className="flex min-h-[70vh] min-w-0 flex-col rounded-xl bg-background ring-1 ring-foreground/10">
        <div className="flex-1 space-y-4 overflow-y-auto p-6">
          {turns.length === 0 && (
            <p className="text-sm text-muted-foreground">
              Ask anything, e.g. “Résume en trois points ce qu’est une user story INVEST.”
            </p>
          )}
          {turns.map((turn, i) => (
            <div key={i} className={cn("flex", turn.role === "user" ? "justify-end" : "justify-start")}>
              <div
                className={cn(
                  "max-w-[85%] space-y-2 rounded-xl px-4 py-3 text-sm",
                  turn.role === "user" ? "bg-foreground text-background" : "bg-muted/60",
                )}
              >
                {turn.role === "user" ? (
                  <p className="whitespace-pre-wrap">{turn.content}</p>
                ) : turn.content ? (
                  <Markdown text={turn.content} />
                ) : (
                  !turn.error && <p className="animate-pulse text-muted-foreground">…</p>
                )}
                {turn.error && <p className="text-xs text-red-600">{turn.error}</p>}
                {turn.done && (
                  <p className="font-mono text-[11px] text-muted-foreground">
                    {turn.done.provider} · {shortModel(turn.done.model)} · first token{" "}
                    {turn.done.first_token_ms ?? "–"} ms · {turn.done.seconds} s · {turn.done.chars} chars
                  </p>
                )}
              </div>
            </div>
          ))}
          <div ref={bottom} />
        </div>
        <form
          className="flex items-end gap-2 border-t p-4"
          onSubmit={(e) => {
            e.preventDefault();
            void send();
          }}
        >
          <Textarea
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                void send();
              }
            }}
            placeholder="Message (Enter to send, Shift+Enter for a new line)"
            className="max-h-48 min-h-12"
            aria-label="Message"
          />
          {streaming ? (
            <Button type="button" variant="outline" onClick={() => abort.current?.abort()} aria-label="Stop">
              <Square />
            </Button>
          ) : (
            <Button type="submit" disabled={!draft.trim()} aria-label="Send">
              <Send />
            </Button>
          )}
        </form>
      </section>
    </div>
  );
}
