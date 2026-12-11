"use client";

import { Check, ChevronRight, Play } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { ChatSlot, Slot, WorkQuestion } from "@/lib/bench-workbench";
import { cn } from "@/lib/utils";
import { BENCH } from "../dictionary";
import { askedIn, IconAction, type PaneSession } from "./question-parts";
import { VerdictChip } from "./verdict-chip";

const W = BENCH.workbench.question;

/*
 * One question of the workbench's list, a compact row (TC.15, TC.17; the owner's rounds of 2026-12-11): its id, its
 * layer, its text on one line, one chip per chat in use (its letter, its dot: running, done, failed, graded; code's
 * verdict) and ▶, which asks it in the chats that have not asked it yet. A chip is also the question's tick for that
 * chat's « Relaunch » (Sessions card): a click ticks or unticks it, pressed while ticked. The chevron unfolds the row
 * to the question's whole text, nothing more: a click on the row selects it, which opens its side panel
 * (`question-panel.tsx`: the notes, what code expects, each chat's answer, its evaluation, its relaunch) and makes the
 * chats show it. ↑ and ↓ move the selection (the list's keys, `workbench.tsx`). A chat on a recorded conversation
 * (TC.31) is never asked.
 */

export type { PaneSession } from "./question-parts";

/** A chat's dot: hollow while nothing finished, grey once answered, by the grade once graded. */
type DotState = "none" | "queued" | "running" | "done" | "failed" | "stopped" | "low" | "mid" | "high";
const DOT: Record<DotState, string> = {
  none: "ring-1 ring-inset ring-muted-foreground/40",
  queued: "ring-1 ring-inset ring-muted-foreground animate-pulse motion-reduce:animate-none",
  running: "bg-muted-foreground animate-pulse motion-reduce:animate-none",
  done: "bg-foreground/55",
  failed: "ring-[1.5px] ring-inset ring-bad",
  stopped: "ring-[1.5px] ring-inset ring-warn",
  low: "bg-bad",
  mid: "bg-warn",
  high: "bg-ok",
};

function dotState(chat: ChatSlot): DotState {
  if (chat.pending !== null) return chat.pending;
  const latest = chat.latest;
  if (latest === null) return "none";
  if (latest.status !== "done") return latest.status;
  const grade = latest.grade ?? null;
  if (grade === null) return "done";
  return grade <= 2 ? "low" : grade === 3 ? "mid" : "high";
}

/** One chip per chat in use: its letter, its dot and code's verdict; a click ticks the question for that chat's
 * relaunch. */
function ChatChips({
  question,
  slots,
  ticked,
  onTick,
}: {
  question: WorkQuestion;
  slots: readonly Slot[];
  ticked: Record<Slot, boolean>;
  onTick: (slot: Slot) => void;
}) {
  return (
    <span className="flex shrink-0 items-center gap-0.5">
      {slots.map((slot) => {
        const chat = question.chats[slot];
        const state = dotState(chat);
        const words = W.chip(question.id, slot, W.dotState[state], ticked[slot]);
        return (
          <button
            key={slot}
            type="button"
            aria-pressed={ticked[slot]}
            aria-label={words}
            title={words}
            onClick={(e) => {
              e.stopPropagation();
              onTick(slot);
            }}
            className={cn(
              "inline-flex h-5 items-center gap-1 rounded-md px-1 font-mono text-[10px] ring-1 ring-inset transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring/50",
              ticked[slot] ? "bg-muted text-foreground ring-foreground/40" : "text-muted-foreground ring-transparent hover:ring-border",
            )}
          >
            {ticked[slot] && <Check aria-hidden className="size-2.5" />}
            {slot.toUpperCase()}
            <span aria-hidden className={cn("size-2 rounded-full", DOT[state])} />
            {chat.pending === null && <VerdictChip score={chat.latest?.score} compact />}
          </button>
        );
      })}
    </span>
  );
}

export function BenchQuestionCard({
  question,
  sessions,
  selected,
  onSelect,
  ticked,
  onTick,
  unfolded,
  onFold,
  onAsk,
}: {
  question: WorkQuestion;
  /** Each chat's session; null: the chat shows none. */
  sessions: Record<Slot, PaneSession | null>;
  selected: boolean;
  /** Selects it: its side panel opens, the chats show its answers. */
  onSelect: () => void;
  ticked: Record<Slot, boolean>;
  onTick: (slot: Slot) => void;
  /** Its whole text shown. */
  unfolded: boolean;
  onFold: () => void;
  onAsk: (slots: Slot[]) => void;
}) {
  const shown = (["a", "b"] as const).filter((s) => sessions[s] !== null);
  const askable = shown.filter((s) => !sessions[s]?.recorded);
  const free = askable.filter((s) => question.chats[s].pending === null);
  const fresh = free.filter((s) => !askedIn(question, s, sessions[s]));
  const names = (slots: readonly Slot[]) => slots.map(W.chat).join(W.and);
  const recordedOnly = shown.length > 0 && askable.length === 0;
  const launchHint =
    shown.length === 0
      ? W.pickFirst
      : recordedOnly
        ? W.recordedOnly
        : fresh.length === 0
          ? W.alreadyAsked
          : W.launchHint(names(fresh));

  return (
    <li
      aria-current={selected}
      onClick={onSelect}
      className={cn(
        "cursor-pointer rounded-lg border bg-background transition-colors",
        selected ? "border-gen/60 ring-1 ring-gen/30" : "hover:border-foreground/20",
      )}
    >
      <div className={cn("flex min-h-9 min-w-0 gap-1.5 py-1 pr-1.5 pl-1", unfolded ? "items-start" : "items-center")}>
        <Button
          type="button"
          size="icon-xs"
          variant="ghost"
          aria-expanded={unfolded}
          aria-label={unfolded ? W.fold(question.id) : W.unfold(question.id)}
          onClick={(e) => {
            e.stopPropagation();
            onFold();
          }}
          className="text-muted-foreground"
        >
          <ChevronRight aria-hidden className={cn("transition-transform motion-reduce:transition-none", unfolded && "rotate-90")} />
        </Button>
        <button
          type="button"
          id={`bench-q-row-${question.id}`}
          aria-pressed={selected}
          aria-label={W.show(question.id)}
          title={W.show(question.id)}
          onClick={(e) => {
            e.stopPropagation();
            onSelect();
          }}
          className="shrink-0 rounded font-mono text-xs leading-6 outline-none hover:underline focus-visible:ring-2 focus-visible:ring-ring/50"
        >
          {question.id}
        </button>
        <Badge variant="outline" className="mt-0.5 shrink-0 text-[10px]">
          {question.layer}
        </Badge>
        {question.conversation && (
          <span className="shrink-0 font-mono text-[10px] leading-6 text-muted-foreground" title={W.followUp(question.follows)}>
            ↳ {question.follows}
          </span>
        )}
        <p lang="fr" className={cn("min-w-0 flex-1 text-xs leading-6", !unfolded && "truncate")} title={unfolded ? undefined : question.text}>
          {question.text}
        </p>
        <span className="ml-auto flex shrink-0 items-center gap-1">
          <ChatChips question={question} slots={shown} ticked={ticked} onTick={onTick} />
          <IconAction icon={Play} label={W.launch(question.id)} hint={launchHint} disabled={fresh.length === 0} onClick={() => onAsk(fresh)} />
        </span>
      </div>
    </li>
  );
}
