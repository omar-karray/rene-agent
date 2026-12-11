"use client";

import { useQuery } from "@tanstack/react-query";
import { ChevronDown, ChevronRight } from "lucide-react";
import { ReneMark } from "@/components/kit/rene-mark";
import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import { InfoChip } from "@/components/kit/info-chip";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";
import { api, type CallView } from "../_lib/api";
import { ModelChip } from "../_components/ai";
import { PromptLink } from "../_components/prompt-link";
import { QueryError } from "../_components/status";

const PAGE = 20;

/** JSON answers are shown indented; anything else (an invalid answer, plain text) as received. */
function pretty(text: string): string {
  try {
    return JSON.stringify(JSON.parse(text), null, 2);
  } catch {
    return text;
  }
}

/** A text as sent or as answered. `ai`: the model wrote it (René's violet accent); `error`: the call failed. */
function Block({
  title,
  text,
  tone,
}: {
  title: string;
  text: string;
  tone?: "error" | "ai";
}) {
  return (
    <div className="space-y-1">
      <div
        className={cn(
          "flex items-center gap-1 text-[11px] font-medium tracking-wide text-muted-foreground uppercase",
          tone === "ai" && "text-ai",
        )}
      >
        {tone === "ai" && <ReneMark size={12} tone="current" />}
        {title}
      </div>
      <pre
        className={cn(
          "scroll-thin max-h-80 overflow-auto rounded-md border bg-background p-2 text-[11px] leading-relaxed whitespace-pre-wrap",
          tone === "error" && "border-bad-line text-bad",
          tone === "ai" && "border-ai/25 border-l-2 border-l-ai/50",
        )}
      >
        {text}
      </pre>
    </div>
  );
}

/** The instructions are stored once per version: fetched only when asked for. */
function SystemPrompt({ sha }: { sha: string }) {
  const [open, setOpen] = useState(false);
  const prompt = useQuery({
    queryKey: ["system-prompt", sha],
    queryFn: () => api.systemPrompt(sha),
    enabled: open,
  });
  return (
    <div className="space-y-1">
      <Button
        size="sm"
        variant="ghost"
        className="h-6 px-2 text-xs"
        onClick={() => setOpen(!open)}
      >
        {open ? "Hide" : "Show"} instructions (system prompt) ·{" "}
        <span className="font-mono">{sha.slice(0, 10)}</span>
      </Button>
      {open &&
        (prompt.error ? (
          <QueryError error={prompt.error} />
        ) : prompt.data ? (
          <Block
            title={`instructions · ${prompt.data.text.length} chars`}
            text={prompt.data.text}
          />
        ) : (
          <Skeleton className="h-24" />
        ))}
    </div>
  );
}

const RETRY_PROMPT = "retry_invalid_output";

/**
 * A retry carries the retry prompt, which the API names since TC.8 (the chat's calls carry several messages, so their
 * count alone misread them); an API without `prompts` falls back to the old sign, a second message.
 */
function isRetry(call: CallView): boolean {
  return call.prompts ? call.prompts.includes(RETRY_PROMPT) : call.messages.length > 1;
}

function CallRow({ call, defaultOpen = false }: { call: CallView; defaultOpen?: boolean }) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <li className="rounded-md border bg-background">
      <div className="flex items-center hover:bg-muted/50">
        <button
          type="button"
          className="flex min-w-0 flex-1 items-center gap-3 px-3 py-2 text-left text-xs"
          onClick={() => setOpen(!open)}
          aria-expanded={open}
        >
          {open ? (
            <ChevronDown className="size-3.5" />
          ) : (
            <ChevronRight className="size-3.5" />
          )}
          <span className="font-mono tabular-nums">#{call.seq}</span>
          <span className="tabular-nums">{call.seconds.toFixed(2)} s</span>
          {call.input_tokens !== null && (
            <span className="text-muted-foreground tabular-nums">
              {call.input_tokens} → {call.output_tokens} tokens
            </span>
          )}
          {call.error && (
            <Badge variant="destructive" className="text-[10px]">
              error
            </Badge>
          )}
          {isRetry(call) && (
            <InfoChip className="text-[10px]">
              retry
            </InfoChip>
          )}
          {call.model && <ModelChip provider={null} model={call.model} className="ml-auto" />}
        </button>
        {call.prompts && call.prompts.length > 0 && (
          <span className="flex shrink-0 items-center gap-1 pr-3" aria-label="Prompts this call used">
            {call.prompts.map((name) => (
              <PromptLink key={name} name={name} />
            ))}
          </span>
        )}
      </div>
      {open && (
        <div className="space-y-3 border-t px-3 py-3">
          {call.system_sha && <SystemPrompt sha={call.system_sha} />}
          {call.messages.map((m, i) => (
            <Block key={i} title={`sent · ${m.role}`} text={m.content} />
          ))}
          {call.error ? (
            <Block title="error" text={call.error} tone="error" />
          ) : (
            <Block title="answer · written by the model" text={pretty(call.response ?? "")} tone="ai" />
          )}
        </div>
      )}
    </li>
  );
}

/** Every model call one node of a run made, in call order, as sent and as answered (TC.4). */
export function CallsPanel({ runId, node }: { runId: number; node: string }) {
  const [offset, setOffset] = useState(0);
  const calls = useQuery({
    queryKey: ["calls", runId, node, offset],
    queryFn: () => api.calls(runId, node, offset, PAGE),
  });
  if (calls.error) return <QueryError error={calls.error} />;
  if (!calls.data) return <Skeleton className="h-24" />;
  const { total } = calls.data;
  return (
    <div className="space-y-2">
      <div className="flex items-center gap-2 text-xs">
        <span className="font-medium">
          Model calls of <span className="font-mono">{node}</span>
        </span>
        <span className="text-muted-foreground">
          {total === 0
            ? "none kept (runs before TC.4 have no call log)"
            : `${offset + 1}–${Math.min(offset + PAGE, total)} of ${total}, as the provider received them`}
        </span>
        <span className="ml-auto flex gap-1">
          <Button
            size="sm"
            variant="ghost"
            className="h-6 px-2 text-xs"
            disabled={offset === 0}
            onClick={() => setOffset(Math.max(0, offset - PAGE))}
          >
            Previous
          </Button>
          <Button
            size="sm"
            variant="ghost"
            className="h-6 px-2 text-xs"
            disabled={offset + PAGE >= total}
            onClick={() => setOffset(offset + PAGE)}
          >
            Next
          </Button>
        </span>
      </div>
      <ul className="space-y-1.5">
        {calls.data.calls.map((c) => (
          <CallRow key={c.id} call={c} />
        ))}
      </ul>
    </div>
  );
}

/** One call of a run, opened: a line of the live run view clicked (TC.10). Written when the call ended, so a line
 * clicked as it appears may be a moment ahead of the log. */
export function CallBySeq({ runId, seq }: { runId: number; seq: number }) {
  const call = useQuery({ queryKey: ["call", runId, seq], queryFn: () => api.call(runId, seq) });
  if (call.error) return <QueryError error={call.error} />;
  if (call.data === undefined) return <Skeleton className="h-16" />;
  if (call.data === null) {
    return <p className="text-xs text-muted-foreground">Call #{seq} is not in the call log (its write failed, or this API predates TC.10).</p>;
  }
  return (
    <ul>
      <CallRow call={call.data} defaultOpen />
    </ul>
  );
}
