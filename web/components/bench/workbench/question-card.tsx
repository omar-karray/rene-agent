"use client";

import { Check, ChevronRight, Loader2, Play, RotateCw, type LucideIcon } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { READ_ONLY_TITLE } from "@/lib/account";
import { turnIn, type ChatSlot, type Slot, type WorkQuestion } from "@/lib/bench-workbench";
import { cn } from "@/lib/utils";
import { useCanAct } from "@/app/console/_components/can-act";
import type { AnswerStatus, Turn } from "../api";
import { BENCH } from "../dictionary";
import { Expected } from "../expected";
import { GradedRow } from "../grading/graded-row";
import { QuestionNotes } from "../notes/question-notes";
import { useTarget } from "../target";
import { VerdictChip } from "./verdict-chip";

const W = BENCH.workbench.question;

/*
 * One question of the workbench (TC.15, TC.17; the owner's round 1, 2026-12-11: the fold kept, the A/B controls made
 * few). Folded, one line: its text (truncated, whole on hover), one chip per chat in use (its letter, its dot: running,
 * done, failed, graded; code's verdict) and ▶, which asks it in the chats that have not asked it yet. A chip is also the
 * question's tick for that chat's « Relaunch » (Sessions card): a click ticks or unticks it, pressed while ticked.
 * Unfolded, every field: its notes (`notes/`: the text, editable, amber until the PO edits it; the expected answer and
 * the observation), what code expects (the target's test card and the expected facts), and per chat the latest
 * answer's row: its status, code's verdict, the PO's grade and comment (`grading/`), one button to ask it in that chat
 * (▶ the first time, ↻ again), and under it the answer's trace, folded (the target's). A click on the card shows the
 * question's answers in the chats (its thread alone, its turn in a conversation) and unfolds it alone. A chat on a
 * recorded conversation (TC.31) is never asked, and code expects nothing of its questions: the PO's grade judges them.
 */

/** What the card needs of each pane's session; null: the pane shows none. */
export type PaneSession = { id: number; name: string; model: string; recorded: boolean; conversation: string | null; mode: "alone" | "conversation" };

const STATUS_TONE: Record<AnswerStatus, string> = {
  running: "text-muted-foreground",
  done: "text-ok",
  failed: "text-bad",
  stopped: "text-warn",
};

/** A pane's dot: hollow while nothing finished, grey once answered, by the grade once graded. */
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

/** « done · 6.2 s · 4 500 in · 82 out · turn 3 »: what the latest answer cost, as the API recorded it. */
function costOf(a: Turn, conversing: boolean): string {
  const parts: string[] = [BENCH.common.status[a.status]];
  if (a.seconds !== null) parts.push(BENCH.common.seconds(a.seconds));
  if (a.input_tokens !== null && a.output_tokens !== null) parts.push(W.tokens(a.input_tokens, a.output_tokens));
  if (conversing) parts.push(W.turn(a.turn));
  return parts.join(" · ");
}

const notAnswered = (a: Turn) => Boolean(a.score?.not_answered) || (a.error_kind != null && a.error_kind !== "rene");

/** An icon button with its words in a tooltip and its aria-label. */
function IconAction({ icon: Icon, label, hint, disabled, onClick }: { icon: LucideIcon; label: string; hint: string; disabled: boolean; onClick: () => void }) {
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

function SlotLine({
  slot,
  session,
  chat,
  asked,
  onAsk,
}: {
  slot: Slot;
  session: PaneSession;
  chat: ChatSlot;
  /** Asked in this chat's session already (its conversation, in conversation mode): the button asks again. */
  asked: boolean;
  onAsk: () => void;
}) {
  const latest = chat.latest;
  const running = chat.pending !== null;
  const conversing = session.mode === "conversation";
  const name = W.chat(slot);
  const relaunchHint = session.recorded
    ? W.recordedNever(name)
    : conversing
      ? asked
        ? W.askAgainTurn(name, session.name)
        : W.askTurn(name, session.name)
      : asked
        ? W.relaunchIn(name, session.name)
        : W.launchIn(name, session.name);
  const lead = (
    <>
      <span className="w-14 shrink-0 font-medium" title={session.recorded ? W.recorded : `${session.name} · ${session.model}`}>
        {name}
        {session.recorded && <span className="ml-0.5 font-mono text-[9px] font-normal text-muted-foreground">{W.rec}</span>}
      </span>
      {running ? (
        <span className="flex shrink-0 items-center gap-1 text-muted-foreground">
          <Loader2 className="size-3 animate-spin motion-reduce:animate-none" aria-hidden />
          {chat.pending}
        </span>
      ) : latest ? (
        <span
          className={cn("shrink-0 tabular-nums", STATUS_TONE[latest.status])}
          title={latest.error ?? [latest.provider, latest.model, latest.variant].filter(Boolean).join(" · ")}
        >
          {costOf(latest, conversing)}
        </span>
      ) : (
        <span className="shrink-0 text-muted-foreground">{W.notAsked}</span>
      )}
      {chat.attempts > 1 && <span className="shrink-0 text-muted-foreground">{W.attempts(chat.attempts)}</span>}
      {!running && <VerdictChip score={latest?.score} />}
    </>
  );
  const trail = (
    <IconAction
      icon={asked ? RotateCw : Play}
      label={asked ? W.relaunchLabel(name) : W.launchLabel(name)}
      hint={relaunchHint}
      disabled={running || session.recorded}
      onClick={onAsk}
    />
  );
  if (latest && !running && latest.status !== "running") {
    return (
      <GradedRow
        key={latest.id}
        sessionId={session.id}
        answer={latest}
        notAnswered={notAnswered(latest)}
        lead={lead}
        trail={trail}
        label={W.row(name, latest.question_id)}
      />
    );
  }
  return (
    <div className="flex min-w-0 items-center gap-2 text-[11px]">
      {lead}
      <span className="flex-1" />
      {trail}
    </div>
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
  /** Each pane's session; null: the pane shows none. */
  sessions: Record<Slot, PaneSession | null>;
  selected: boolean;
  /** Shows the question's answers in both panes, and unfolds it alone. */
  onSelect: () => void;
  ticked: Record<Slot, boolean>;
  onTick: (slot: Slot) => void;
  unfolded: boolean;
  onFold: () => void;
  onAsk: (slots: Slot[]) => void;
}) {
  const { TestCard, AnswerTrace } = useTarget();
  const shown = (["a", "b"] as const).filter((s) => sessions[s] !== null);
  const askable = shown.filter((s) => !sessions[s]?.recorded);
  const free = askable.filter((s) => question.chats[s].pending === null);
  const asked = (s: Slot) => {
    const session = sessions[s];
    return session?.mode === "conversation" ? turnIn(question.chats[s].turns, session.conversation) !== null : question.chats[s].attempts > 0;
  };
  const fresh = free.filter((s) => !asked(s));
  const names = (slots: readonly Slot[]) => slots.map(W.chat).join(W.and);
  const recordedOnly = shown.length > 0 && askable.length === 0;
  const onlyRecorded = shown.length > 0 && shown.every((s) => sessions[s]?.recorded);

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
        "rounded-lg border bg-background transition-colors",
        selected ? "border-gen/60 ring-1 ring-gen/30" : "hover:border-foreground/20",
      )}
    >
      <div className="flex min-h-9 min-w-0 items-center gap-1.5 py-1 pr-1.5 pl-1">
        <Button
          type="button"
          size="icon-xs"
          variant="ghost"
          aria-expanded={unfolded}
          aria-controls={`bench-q-${question.id}`}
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
          aria-pressed={selected}
          aria-label={W.show(question.id)}
          title={W.show(question.id)}
          onClick={(e) => {
            e.stopPropagation();
            onSelect();
          }}
          className="shrink-0 rounded font-mono text-xs outline-none hover:underline focus-visible:ring-2 focus-visible:ring-ring/50"
        >
          {question.id}
        </button>
        {unfolded ? (
          <>
            <Badge variant="outline" className="text-[10px]">
              {question.layer}
            </Badge>
            <span className="min-w-0 truncate font-mono text-[11px] text-muted-foreground" title={W.angle}>
              {question.angle}
            </span>
          </>
        ) : (
          <>
            {question.conversation && (
              <span className="shrink-0 font-mono text-[10px] text-muted-foreground" title={W.followUp(question.follows)}>
                ↳ {question.follows}
              </span>
            )}
            <p lang="fr" className="min-w-0 truncate text-xs" title={question.text}>
              {question.text}
            </p>
          </>
        )}
        <span className="ml-auto flex shrink-0 items-center gap-1">
          <ChatChips question={question} slots={shown} ticked={ticked} onTick={onTick} />
          <IconAction icon={Play} label={W.launch(question.id)} hint={launchHint} disabled={fresh.length === 0} onClick={() => onAsk(fresh)} />
        </span>
      </div>

      {unfolded && (
        <div id={`bench-q-${question.id}`} className="space-y-2 px-3 pb-3">
          <QuestionNotes
            sessions={shown.map((s) => sessions[s]?.id).filter((id): id is number => id !== undefined)}
            question={question}
            codeExpects={
              onlyRecorded ? (
                <p className="text-xs text-muted-foreground">{W.expectsNothing(question.follows)}</p>
              ) : (
                <>
                  {TestCard && <TestCard question={question} />}
                  <Expected question={question} />
                </>
              )
            }
          />

          {shown.length > 0 && (
            <div className="space-y-1 border-t pt-2">
              {shown.map((s) => {
                const session = sessions[s] as PaneSession;
                const chat = question.chats[s];
                const latest = chat.latest;
                return (
                  <div key={s} className="space-y-0.5">
                    <SlotLine slot={s} session={session} chat={chat} asked={asked(s)} onAsk={() => onAsk([s])} />
                    {latest && chat.pending === null && latest.status !== "running" && (
                      <AnswerTrace key={latest.id} answerId={latest.id} score={latest.score} className="pl-16" />
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}
    </li>
  );
}
