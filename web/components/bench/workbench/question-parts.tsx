"use client";

import type { LucideIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { READ_ONLY_TITLE } from "@/lib/account";
import { turnIn, type Slot, type WorkQuestion } from "@/lib/bench-workbench";
import { useCanAct } from "@/app/console/_components/can-act";
import type { AnswerStatus, Turn } from "../api";
import { BENCH } from "../dictionary";

/* What the question's row (`question-card.tsx`) and its side panel (`question-panel.tsx`) share. */

const W = BENCH.workbench.question;

/** What a question needs of each chat's session; null: the chat shows none. */
export type PaneSession = { id: number; name: string; model: string; recorded: boolean; conversation: string | null; mode: "alone" | "conversation" };

export const STATUS_TONE: Record<AnswerStatus, string> = {
  running: "text-muted-foreground",
  done: "text-ok",
  failed: "text-bad",
  stopped: "text-warn",
};

/** « done · 6.2 s · 4 500 in · 82 out · turn 3 »: what the latest answer cost, as the API recorded it. */
export function costOf(a: Turn, conversing: boolean): string {
  const parts: string[] = [BENCH.common.status[a.status]];
  if (a.seconds !== null) parts.push(BENCH.common.seconds(a.seconds));
  if (a.input_tokens !== null && a.output_tokens !== null) parts.push(W.tokens(a.input_tokens, a.output_tokens));
  if (conversing) parts.push(W.turn(a.turn));
  return parts.join(" · ");
}

/** The turn never got its chance (ADR-096): nothing to grade. */
export const notAnswered = (a: Turn) => Boolean(a.score?.not_answered) || (a.error_kind != null && a.error_kind !== "rene");

/** Asked in the chat's session already (in conversation mode: in its current conversation): its button asks again. */
export function askedIn(question: WorkQuestion, slot: Slot, session: PaneSession | null): boolean {
  if (session === null) return false;
  const chat = question.chats[slot];
  return session.mode === "conversation" ? turnIn(chat.turns, session.conversation) !== null : chat.attempts > 0;
}

/** An icon button with its words in a tooltip and its aria-label. */
export function IconAction({
  icon: Icon,
  label,
  hint,
  disabled,
  onClick,
}: {
  icon: LucideIcon;
  label: string;
  hint: string;
  disabled: boolean;
  onClick: () => void;
}) {
  const canAct = useCanAct();
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        {/* A span keeps the tooltip on a disabled button, which gets no pointer events. */}
        <span className="inline-flex">
          <Button
            type="button"
            size="icon-xs"
            variant="ghost"
            aria-label={label}
            disabled={disabled || !canAct}
            onClick={(e) => {
              e.stopPropagation();
              onClick();
            }}
          >
            <Icon aria-hidden />
          </Button>
        </span>
      </TooltipTrigger>
      <TooltipContent side="bottom" className="max-w-72">
        {canAct ? hint : READ_ONLY_TITLE}
      </TooltipContent>
    </Tooltip>
  );
}
