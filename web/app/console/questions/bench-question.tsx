"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ChevronRight, Loader2, Play, RotateCcw, RotateCw, Undo2, type LucideIcon } from "lucide-react";
import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { actionTitle, READ_ONLY_TITLE } from "@/lib/account";
import { cn } from "@/lib/utils";
import { useCanAct } from "../_components/can-act";
import { GenBlock } from "../_components/generated";
import { LAYER_LABEL } from "./api";
import {
  SLOTS,
  benchApi,
  type AnswerScore,
  type BenchAnswer,
  type BenchQuestion,
  type ChatSlot,
  type Conversation,
  type Notes,
  type Slot,
  type Verdict,
} from "./bench-api";
import { turnIn } from "./bench-chats";
import type { AskMode } from "./bench-layout";
import { ScoreChip } from "./bench-score";
import { AnswerTrace } from "./bench-trace";
import { Expected } from "./expected";
import { TestCard } from "./test-card";

/*
 * One question of the workbench (TC.15, TC.17). Folded, one line: its text (truncated, whole on hover), a dot per
 * chat (running, done, failed, judged) and two icon buttons, ▶ to launch it where it was not asked yet and ↻ to ask
 * it again. Unfolded, every field: its text (the generator's words, amber, until the PO edits them), what code
 * expects (neutral), the PO's expected answer and observation, and per chat the latest answer's status with the PO's
 * verdict and comment. Every field the PO types is saved when it loses focus. Its id is a button (the whole card
 * too, by pointer): it shows the question's answers in the chats, alone or in conversation (its turn there).
 * Once the session is scored, code's verdict sits beside each chat's dot and on its line (`bench-score.tsx`). Under each
 * chat's line, the answer's trace, folded (`bench-trace.tsx`, TC.34a): its tool calls, what code refused, the fallback.
 * A chat with « No model » is left out of ▶ and ↻. In conversation, ▶ and ↻ ask the question as the next turn of each chat's conversation (↻ asks it again as a new
 * turn: replaying the conversation up to it comes later, with the scenarios). On a set taken from a real conversation
 * (TC.31), the recorded chat is never asked, and code expects nothing of the question: the PO's verdict judges it.
 * Beside each chat's dot, a checkbox puts that turn in the relaunch selection (TC.34 part 2, `bench-selection.tsx`).
 */

const FIELD =
  "w-full resize-none field-sizing-content rounded-md border bg-background px-2 py-1.5 text-xs outline-none placeholder:text-muted-foreground focus-visible:ring-2 focus-visible:ring-ring/50";
const VERDICTS: { value: Verdict; label: string; tone: string }[] = [
  { value: "ok", label: "ok", tone: "aria-pressed:bg-ok/15 aria-pressed:text-ok aria-pressed:ring-ok/40" },
  { value: "partial", label: "partial", tone: "aria-pressed:bg-warn/15 aria-pressed:text-warn aria-pressed:ring-warn/40" },
  { value: "wrong", label: "wrong", tone: "aria-pressed:bg-bad/15 aria-pressed:text-bad aria-pressed:ring-bad/40" },
];
const STATUS_TONE: Record<BenchAnswer["status"], string> = {
  running: "text-muted-foreground",
  done: "text-ok",
  failed: "text-bad",
  stopped: "text-warn",
};

/** A chat's dot: hollow while nothing finished, grey once answered, in the verdict's colour once judged. */
type DotState = "none" | "queued" | "running" | "done" | "failed" | "stopped" | Verdict;
const DOT: Record<DotState, { tone: string; label: string }> = {
  none: { tone: "ring-1 ring-inset ring-muted-foreground/40", label: "not asked" },
  queued: { tone: "ring-1 ring-inset ring-muted-foreground animate-pulse motion-reduce:animate-none", label: "queued" },
  running: { tone: "bg-muted-foreground animate-pulse motion-reduce:animate-none", label: "running" },
  done: { tone: "bg-foreground/55", label: "done, not judged" },
  failed: { tone: "ring-[1.5px] ring-inset ring-bad", label: "failed" },
  stopped: { tone: "ring-[1.5px] ring-inset ring-warn", label: "stopped" },
  ok: { tone: "bg-ok", label: "judged ok" },
  partial: { tone: "bg-warn", label: "judged partial" },
  wrong: { tone: "bg-bad", label: "judged wrong" },
};

function dotState(chat: ChatSlot): DotState {
  if (chat.pending !== null) return chat.pending;
  const latest = chat.latest;
  if (latest === null) return "none";
  if (latest.status !== "done") return latest.status;
  return latest.verdict ?? "done";
}

/** Asked as a turn of the chat's current conversation (whatever was asked since). */
function inCurrent(chat: ChatSlot, conversation: Conversation | undefined): boolean {
  return turnIn(chat.turns, conversation?.thread_id ?? null) !== null;
}

function useRefresh(sessionId: number) {
  const queryClient = useQueryClient();
  return () => void queryClient.invalidateQueries({ queryKey: ["bench", "session", sessionId] });
}

/** « done · 6.2 s · 4 500 in · 82 out · turn 3 »: what the latest answer cost, as the API recorded it. */
function costOf(a: BenchAnswer): string {
  const parts: string[] = [a.status];
  if (a.seconds !== null) parts.push(`${a.seconds.toFixed(1)} s`);
  if (a.input_tokens !== null && a.output_tokens !== null) parts.push(`${a.input_tokens} in · ${a.output_tokens} out`);
  if (a.mode === "conversation") parts.push(`turn ${a.turn}`);
  return parts.join(" · ");
}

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

function StatusDots({
  question,
  slots,
  scores,
  ticked,
  onTick,
}: {
  question: BenchQuestion;
  slots: readonly Slot[];
  scores: Partial<Record<Slot, AnswerScore>> | null;
  /** The cells ticked for a relaunch (TC.34 part 2), and how to tick one. */
  ticked: Record<Slot, boolean>;
  onTick: (slot: Slot) => void;
}) {
  return (
    <span className="flex shrink-0 items-center gap-1.5">
      {slots.map((slot) => {
        const state = dotState(question.chats[slot]);
        const words = `René ${slot.toUpperCase()}: ${DOT[state].label}`;
        return (
          <span key={slot} className="flex items-center gap-0.5">
            <input
              type="checkbox"
              checked={ticked[slot]}
              onChange={() => onTick(slot)}
              onClick={(e) => e.stopPropagation()}
              aria-label={`Select ${question.id} in René ${slot.toUpperCase()} for a relaunch`}
              title={`Select ${question.id} in René ${slot.toUpperCase()} for a relaunch`}
              className="size-3 accent-foreground"
            />
            <span aria-hidden className="font-mono text-[10px] text-muted-foreground" title={words}>
              {slot.toUpperCase()}
            </span>
            <span aria-hidden className={cn("size-2 rounded-full", DOT[state].tone)} title={words} />
            <span className="sr-only">{words}</span>
            <ScoreChip score={scores?.[slot]} compact />
          </span>
        );
      })}
    </span>
  );
}

/** The PO's verdict on the latest answer of one chat, and their comment (saved on blur). */
function Judging({ sessionId, answer }: { sessionId: number; answer: BenchAnswer }) {
  const refresh = useRefresh(sessionId);
  const canAct = useCanAct();
  const [comment, setComment] = useState(answer.comment ?? "");
  const judge = useMutation({
    mutationFn: ({ verdict, note }: { verdict: Verdict | null; note: string }) =>
      benchApi.judge(sessionId, answer.id, verdict, note.trim() || null),
    onSuccess: refresh,
  });
  return (
    <div className="flex min-w-0 flex-1 items-center gap-1.5">
      <div className="flex shrink-0 gap-0.5" role="group" aria-label="Verdict" title={actionTitle(canAct)}>
        {VERDICTS.map((v) => (
          <button
            key={v.value}
            type="button"
            aria-pressed={answer.verdict === v.value}
            disabled={!canAct}
            onClick={() => judge.mutate({ verdict: answer.verdict === v.value ? null : v.value, note: comment })}
            className={cn(
              "rounded px-1.5 py-0.5 text-[11px] text-muted-foreground ring-1 ring-border ring-inset transition-colors outline-none hover:bg-muted focus-visible:ring-2 focus-visible:ring-ring/50",
              v.tone,
            )}
          >
            {v.label}
          </button>
        ))}
      </div>
      <input
        value={comment}
        readOnly={!canAct}
        title={actionTitle(canAct)}
        onChange={(e) => setComment(e.target.value)}
        onBlur={() => comment.trim() !== (answer.comment ?? "") && judge.mutate({ verdict: answer.verdict, note: comment })}
        placeholder="comment"
        aria-label="Comment on this answer"
        className="h-6 min-w-0 flex-1 rounded border bg-background px-1.5 text-[11px] outline-none focus-visible:ring-2 focus-visible:ring-ring/50"
      />
    </div>
  );
}

function SlotLine({
  sessionId,
  slot,
  chat,
  model,
  recorded,
  mode,
  score,
  onRelaunch,
}: {
  sessionId: number;
  slot: Slot;
  chat: ChatSlot;
  /** The chat's model, named (« Mac mini · … »); null: « No model », the chat sits the session out. */
  model: string | null;
  /** The chat shows the recorded conversation (TC.31): never asked again. */
  recorded: boolean;
  mode: AskMode;
  /** Code's verdict on the latest answer, once the session is scored. */
  score: AnswerScore | undefined;
  onRelaunch: () => void;
}) {
  const latest = chat.latest;
  const running = chat.pending !== null;
  const name = `René ${slot.toUpperCase()}`;
  // In a conversation both chats get the same questions in the same order: one chat alone would break that, except
  // to ask again a question this chat already asked and that failed or was stopped (a provider down, owner's bench of
  // 2026-12-08): the order stays the same, only the missing answer is asked again.
  const retry = latest !== null && (latest.status === "failed" || latest.status === "stopped");
  const together = mode === "conversation" && !retry;
  const relaunchHint = recorded
    ? `${name} is the recorded conversation: never asked again`
    : model === null
      ? `${name} has no model: choose one in its header`
      : together
        ? "In a conversation both chats get the same questions: use ↻ on the question's line"
        : mode === "conversation"
          ? `Ask again in ${name} only (${model}), as the next turn of its conversation: its last attempt ${latest?.status}`
          : `${latest ? "Relaunch" : "Launch"} in ${name} only (${model}), in a fresh thread`;
  return (
    <div className="flex min-w-0 items-center gap-2 text-[11px]">
      <span className="w-14 shrink-0 font-medium" title={recorded ? "the recorded conversation" : undefined}>
        {name}
        {recorded && <span className="ml-0.5 font-mono text-[9px] font-normal text-muted-foreground">rec</span>}
      </span>
      {running ? (
        <span className="flex shrink-0 items-center gap-1 text-muted-foreground">
          <Loader2 className="size-3 animate-spin motion-reduce:animate-none" aria-hidden />
          {chat.pending}
        </span>
      ) : latest ? (
        <span className={cn("shrink-0 tabular-nums", STATUS_TONE[latest.status])} title={latest.error ?? [latest.provider, latest.model, latest.toolset_revision ?? latest.toolset].filter(Boolean).join(" · ")}>
          {costOf(latest)}
        </span>
      ) : (
        <span className="shrink-0 text-muted-foreground">not asked</span>
      )}
      {chat.attempts > 1 && <span className="shrink-0 text-muted-foreground">· {chat.attempts} attempts</span>}
      {!running && <ScoreChip score={score} />}
      {latest && !running ? <Judging key={latest.id} sessionId={sessionId} answer={latest} /> : <span className="flex-1" />}
      <IconAction
        icon={RotateCcw}
        label={`${latest ? "Relaunch" : "Launch"} in ${name}`}
        hint={relaunchHint}
        disabled={running || together || model === null}
        onClick={onRelaunch}
      />
    </div>
  );
}

export function BenchQuestionCard({
  sessionId,
  question,
  selected,
  onSelect,
  models,
  recorded,
  mode,
  conversations,
  scores,
  ticked,
  onTick,
  unfolded,
  onFold,
  onAsk,
}: {
  sessionId: number;
  question: BenchQuestion;
  selected: boolean;
  onSelect: () => void;
  /** Each chat's model, named; null: « No model » (the recorded chat too: never asked). */
  models: Record<Slot, string | null>;
  /** A set from a real conversation (TC.31): the chat that shows the recording; null otherwise. */
  recorded: Slot | null;
  mode: AskMode;
  conversations: Record<Slot, Conversation> | undefined;
  /** Code's verdict per chat on the latest answer; null: the session is not scored. */
  scores: Partial<Record<Slot, AnswerScore>> | null;
  /** The cells ticked for a relaunch (TC.34 part 2), and how to tick one. */
  ticked: Record<Slot, boolean>;
  onTick: (slot: Slot) => void;
  unfolded: boolean;
  onFold: () => void;
  onAsk: (slots: Slot[]) => void;
}) {
  const refresh = useRefresh(sessionId);
  const canAct = useCanAct();
  const [notes, setNotes] = useState<Notes>({ text: question.text, expected: question.po_expected, observation: question.observation });
  const save = useMutation({ mutationFn: (next: Notes) => benchApi.notes(sessionId, question.id, next), onSuccess: refresh });
  const commit = (next: Notes) => {
    if (!canAct) return;
    setNotes(next);
    const saved = { text: question.text, expected: question.po_expected ?? "", observation: question.observation ?? "" };
    if (next.text?.trim() !== saved.text || (next.expected ?? "").trim() !== saved.expected || (next.observation ?? "").trim() !== saved.observation) {
      save.mutate(next);
    }
  };

  const conversing = mode === "conversation";
  const active = SLOTS.filter((s) => models[s] !== null);
  const free = active.filter((s) => question.chats[s].pending === null);
  const asked = (s: Slot) => (conversing ? inCurrent(question.chats[s], conversations?.[s]) : question.chats[s].attempts > 0);
  const fresh = free.filter((s) => !asked(s));
  const again = active.some(asked) ? free : [];
  const chats = (slots: readonly Slot[]) => slots.map((s) => `René ${s.toUpperCase()}`).join(" and ");
  const shownSlots = SLOTS.filter((s) => models[s] !== null || question.chats[s].attempts > 0);
  const edited = (notes.text ?? "").trim() !== question.set_text.trim();
  const text = notes.text ?? question.text;

  const launchHint =
    active.length === 0
      ? recorded !== null
        ? `Choose ${chats(SLOTS.filter((s) => s !== recorded))}'s model first: ${chats([recorded])} is the recorded conversation`
        : "Choose a model for René A or René B first"
      : fresh.length === 0
        ? `Already asked${conversing ? " in this conversation" : ""} in every chat with a model: ↻ asks it again`
        : conversing
          ? `Ask as the next turn of ${chats(fresh)}'s conversation`
          : `Launch in ${chats(fresh)}`;
  const relaunchHint =
    again.length === 0
      ? `Not asked yet${conversing ? " in this conversation" : ""}: ▶ launches it`
      : conversing
        ? `Ask again as a new turn of ${chats(again)}'s conversation (replaying the conversation up to this question comes later, with scenarios)`
        : `Relaunch in ${chats(again)}: a new attempt, each in a fresh thread`;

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
          aria-label={`${unfolded ? "Fold" : "Unfold"} ${question.id}`}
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
          aria-label={`Show ${question.id}'s answers in the chats`}
          title={`Show ${question.id}'s answers in the chats`}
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
              {LAYER_LABEL[question.layer]}
            </Badge>
            <span className="min-w-0 truncate font-mono text-[11px] text-muted-foreground" title="the angle code picked">
              {question.angle}
            </span>
          </>
        ) : (
          <>
            {question.conversation && (
              <span className="shrink-0 font-mono text-[10px] text-muted-foreground" title={`A follow-up: asked right after ${question.follows ?? "the question before"}, in a conversation`}>
                ↳ {question.follows}
              </span>
            )}
            <p lang="fr" className="min-w-0 truncate text-xs" title={text}>
              {text}
            </p>
          </>
        )}
        <span className="ml-auto flex shrink-0 items-center gap-1">
          <StatusDots question={question} slots={shownSlots.length ? shownSlots : SLOTS} scores={scores} ticked={ticked} onTick={onTick} />
          <IconAction icon={Play} label={`Launch ${question.id}`} hint={launchHint} disabled={fresh.length === 0} onClick={() => onAsk(fresh)} />
          <IconAction icon={RotateCw} label={`Relaunch ${question.id}`} hint={relaunchHint} disabled={again.length === 0} onClick={() => onAsk(again)} />
        </span>
      </div>

      {unfolded && (
        <div id={`bench-q-${question.id}`} className="space-y-2 px-3 pb-3">
          <GenBlock className={cn(edited && "border-foreground/30")}>
            <textarea
              lang="fr"
              rows={1}
              value={notes.text ?? ""}
              maxLength={2000}
              onChange={(e) => setNotes({ ...notes, text: e.target.value })}
              onBlur={() => commit(notes)}
              readOnly={!canAct}
              aria-label={`Question ${question.id}`}
              className={cn(FIELD, "border-transparent px-0 text-sm hover:border-border focus-visible:border-border focus-visible:px-2")}
            />
            {edited && (
              <button
                type="button"
                className="mt-0.5 inline-flex items-center gap-1 text-[11px] text-muted-foreground hover:text-foreground"
                onClick={(e) => {
                  e.stopPropagation();
                  commit({ ...notes, text: question.set_text });
                }}
              >
                <Undo2 className="size-3" aria-hidden /> edited · back to the set&apos;s text
              </button>
            )}
          </GenBlock>

          <div className="grid gap-x-4 gap-y-2 sm:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
            <div className="space-y-1">
              <p className="text-[11px] tracking-wide text-muted-foreground uppercase">Code expects</p>
              {recorded !== null ? (
                <p className="text-xs text-muted-foreground">
                  nothing: a message of a real conversation{question.follows ? `, after ${question.follows}` : ""}. Your verdict
                  judges the answers.
                </p>
              ) : (
                <>
                  <TestCard card={question} />
                  <Expected question={question} />
                </>
              )}
            </div>
            <div className="space-y-1.5">
              <textarea
                lang="fr"
                rows={1}
                value={notes.expected ?? ""}
                onChange={(e) => setNotes({ ...notes, expected: e.target.value })}
                onBlur={() => commit(notes)}
                readOnly={!canAct}
                placeholder="Expected answer"
                aria-label={`Expected answer for ${question.id}`}
                className={FIELD}
              />
              <textarea
                lang="fr"
                rows={1}
                value={notes.observation ?? ""}
                onChange={(e) => setNotes({ ...notes, observation: e.target.value })}
                onBlur={() => commit(notes)}
                readOnly={!canAct}
                placeholder="Observation"
                aria-label={`Observation on ${question.id}`}
                className={FIELD}
              />
              {save.error && <p className="text-[11px] text-bad">{save.error.message}</p>}
            </div>
          </div>

          {shownSlots.length > 0 && (
            <div className="space-y-1 border-t pt-2">
              {shownSlots.map((s) => {
                const latest = question.chats[s].latest;
                return (
                  <div key={s} className="space-y-0.5">
                    <SlotLine
                      sessionId={sessionId}
                      slot={s}
                      chat={question.chats[s]}
                      model={models[s]}
                      recorded={s === recorded}
                      mode={mode}
                      score={scores?.[s]}
                      onRelaunch={() => onAsk([s])}
                    />
                    {latest && question.chats[s].pending === null && latest.status !== "running" && (
                      <AnswerTrace key={latest.id} answer={latest} score={scores?.[s]} />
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
