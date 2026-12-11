"use client";

import type { ChatLine as Line } from "@/lib/bench-workbench";
import { InfoTip } from "@/components/kit/console/info-tip";
import { cn } from "@/lib/utils";

/**
 * The quiet line under a chat's header (round 9; FigCraft « Bench · Components », Chat line): what the chat shows now
 * on the left (« conversation · 20 turns », « q05 · following », « q22 · another conversation »), giving way
 * (truncated), and the session's answers in words on the right, kept whole. One line at every width, never a cramped
 * block beside the header; the whole line on hover. Following a run, the left reads a shade stronger.
 */
export function ChatLine({ line, following = false }: { line: Line; following?: boolean }) {
  return (
    <InfoTip body={line.title} hintText={line.title} align="start">
      <p
        className="flex min-w-0 items-center gap-3 border-t px-4 py-1 font-mono text-[11px] leading-4 text-muted-foreground outline-none focus-visible:bg-muted/60"
        tabIndex={0}
        aria-live="polite"
        data-chat-line
      >
        <span className={cn("min-w-0 truncate", following && "text-foreground")}>{line.now}</span>
        <span className="ml-auto shrink-0 tabular-nums">{line.count}</span>
      </p>
    </InfoTip>
  );
}
