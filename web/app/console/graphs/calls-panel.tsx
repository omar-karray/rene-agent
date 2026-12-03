"use client";

import { useQuery } from "@tanstack/react-query";
import { ChevronDown, ChevronRight } from "lucide-react";
import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { api, type CallView } from "../_lib/api";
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

function Block({
  title,
  text,
  tone,
}: {
  title: string;
  text: string;
  tone?: "error";
}) {
  return (
    <div className="space-y-1">
      <div className="text-[11px] font-medium tracking-wide text-muted-foreground uppercase">
        {title}
      </div>
      <pre
        className={`max-h-80 overflow-auto rounded-md border bg-background p-2 text-[11px] leading-relaxed whitespace-pre-wrap ${
          tone === "error" ? "border-red-200 text-red-700" : ""
        }`}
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
    queryKey: ["prompt", sha],
    queryFn: () => api.prompt(sha),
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

function CallRow({ call }: { call: CallView }) {
  const [open, setOpen] = useState(false);
  return (
    <li className="rounded-md border bg-background">
      <button
        type="button"
        className="flex w-full items-center gap-3 px-3 py-2 text-left text-xs hover:bg-muted/50"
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
        {/* our graphs send one user message per call: a second one is the retry prompt (LLMClient) */}
        {call.messages.length > 1 && (
          <Badge variant="secondary" className="text-[10px]">
            retry
          </Badge>
        )}
        <span className="ml-auto truncate text-muted-foreground">
          {call.model}
        </span>
      </button>
      {open && (
        <div className="space-y-3 border-t px-3 py-3">
          {call.system_sha && <SystemPrompt sha={call.system_sha} />}
          {call.messages.map((m, i) => (
            <Block key={i} title={`sent · ${m.role}`} text={m.content} />
          ))}
          {call.error ? (
            <Block title="error" text={call.error} tone="error" />
          ) : (
            <Block title="answer" text={pretty(call.response ?? "")} />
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
