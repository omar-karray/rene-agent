"use client";

import { MessageSquareDashed, MessagesSquare, Sparkles } from "lucide-react";
import { useEffect, useRef, useState, type RefObject } from "react";
import { useLocale } from "@/components/locale";
import { Pane } from "@/components/workspace/pane";
import { AiBlock } from "@/app/(produit)/_components/ai";
import { ChatThread } from "@/app/(produit)/_components/chat/chat-thread";
import { useAssistant, type Assistant } from "@/lib/assistant";
import type { ChatsActivity } from "@/lib/bench-activity";
import { segments } from "@/lib/chat-view";
import { cn } from "@/lib/utils";
import { ActivityDot } from "./bench-activity";
import type { BenchAnswer, Slot } from "./bench-api";
import {
  TOOL_SETS,
  TOOL_SET_HINT,
  chatLabel,
  lineOfTurn,
  modelLabel,
  modelOptions,
  optionValue,
  parseOptionValue,
  toolsValue,
  withModel,
  withTools,
  type ListedProvider,
  type ModelChoice,
} from "./bench-chats";
import { PANE_LABELS } from "./bench-workspace";

/*
 * One of the workbench's two René chats (TC.15, TC.17), a pane of its workspace: its model in its header (« Mac mini ·
 * gemma-… », read from the API's settings, from the start of a session) or « No model », which sits the chat out of the
 * session; beside it, its tool set (ADR-073: v1, the classic tools; v2, the six; or the API's global setting); and René's own
 * thread component, read-only (the bench asks; the PO judges on the left). Alone, it shows the
 * thread of the answer in view; in conversation, the chat's conversation thread, its turns following one another, and
 * a click on a question scrolls the thread to its turn and marks it for a moment (or says it was not asked there yet).
 * The thread is René's: violet, in the product's language, the same chips and sources as in the app. A thread deleted
 * since (René's history) shows the answer the bench kept. René A sits at the top and folds upward, René B at the bottom
 * and folds downward. On a set taken from a real conversation (TC.31), René A is that recording: its header names the
 * recorded model and the source thread instead of a menu, and it is never asked.
 */

/** In conversation, the selected question's turn in the chat's thread (null: not asked there); `tick` moves on each
 * click, so a second click on the same question scrolls to it again. */
export type Jump = { question: string; turn: number | null; tick: number };

/** What the chat shows, as the workbench chose it. */
export type ChatView = {
  /** The thread: the chat's conversation, or the answer in view's (null: none yet). */
  threadId: string | null;
  /** The answer the bench kept, shown when the thread was deleted since. */
  kept: BenchAnswer | null;
  /** In a few words: « conversation 2 · 3 turns », « q03 · following ». */
  caption: string | null;
  /** Changes when a turn of the thread starts or ends: the thread is read back then. */
  version: string;
  /** Shown while there is no thread. */
  empty: string;
  /** In conversation: where the selected question sits in the thread. */
  jump: Jump | null;
};

export type Folding = { collapsible: boolean; collapsed: boolean; onToggle: () => void };

/** The chat shows a recorded conversation (TC.31): its source thread and the model(s) that answered there. */
export type Recorded = { threadId: string; model: string | null };

/** A recorded chat's header: what answered, and where, never a menu. */
function RecordedLabel({ recorded }: { recorded: Recorded }) {
  const words = `Recorded in ${recorded.threadId}${recorded.model ? ` on ${recorded.model}` : ""}: never asked again`;
  return (
    <span className="flex min-w-0 items-center gap-1.5" title={words}>
      <Sparkles className="size-3 shrink-0 text-ai" aria-hidden />
      <span className="shrink-0 rounded border px-1.5 py-0.5 font-mono text-[10px] leading-none text-muted-foreground">recorded</span>
      <span className="min-w-0 truncate font-mono text-[11px]">{recorded.model ?? recorded.threadId}</span>
      <span className="sr-only">{words}</span>
    </span>
  );
}

const SELECT =
  "h-7 min-w-0 max-w-64 truncate rounded-md border bg-background px-1.5 font-mono text-[11px] outline-none focus-visible:ring-2 focus-visible:ring-ai/50 disabled:opacity-50";
const MARK_MS = 1600;
const LINE_GAP_PX = 8;
const noDraft = () => undefined;

/** The chat's model: every provider's models, named as the header shows them, and « No model ». */
function ModelSelect({
  slot,
  choice,
  providers,
  onChange,
  disabled,
}: {
  slot: Slot;
  choice: ModelChoice | null;
  providers: readonly ListedProvider[];
  onChange: (choice: ModelChoice | null) => void;
  disabled: boolean;
}) {
  const refusal = choice && providers.find((p) => p.provider === choice.provider)?.refusal;
  const label = choice ? modelLabel(choice, providers) : "No model";
  return (
    <span className="flex min-w-0 items-center gap-1.5">
      <Sparkles className={cn("size-3 shrink-0", choice ? "text-ai" : "text-muted-foreground")} aria-hidden />
      <select
        className={cn(SELECT, !choice && "text-muted-foreground")}
        aria-label={`René ${slot.toUpperCase()}'s model`}
        title={disabled ? `${label} (fixed while questions run)` : label}
        value={optionValue(choice)}
        disabled={disabled}
        onChange={(e) => onChange(withModel(choice, parseOptionValue(e.target.value)))}
      >
        <option value="">No model</option>
        {modelOptions(providers, choice).map((option) => {
          const why = providers.find((p) => p.provider === option.provider)?.refusal ?? null;
          return (
            <option key={optionValue(option)} value={optionValue(option)} disabled={why !== null} title={why ?? undefined}>
              {modelLabel(option, providers)}
            </option>
          );
        })}
      </select>
      {refusal && <span className="truncate text-[11px] text-bad" title={refusal}>cannot answer</span>}
    </span>
  );
}

/** The chat's tool set: the API's global setting (`ASSISTANT_TOOLS`, the product chat's), or one of René's two sets. */
function ToolsSelect({
  slot,
  choice,
  onChange,
  disabled,
}: {
  slot: Slot;
  choice: ModelChoice;
  onChange: (choice: ModelChoice) => void;
  disabled: boolean;
}) {
  const label = choice.tools ? `${choice.tools}: ${TOOL_SET_HINT[choice.tools]}` : "the global tool set";
  return (
    <select
      className={SELECT}
      aria-label={`René ${slot.toUpperCase()}'s tool set`}
      title={disabled ? `${label} (fixed while questions run)` : label}
      value={toolsValue(choice)}
      disabled={disabled}
      onChange={(e) => onChange(withTools(choice, e.target.value))}
    >
      <option value="">global tools</option>
      {TOOL_SETS.map((name) => (
        <option key={name} value={name} title={TOOL_SET_HINT[name]}>
          {name}
        </option>
      ))}
    </select>
  );
}

/** René's thread for `view`, read back whenever its version moves (a turn of it started or ended on the API). */
function useShownThread(view: ChatView) {
  const assistant = useAssistant(null, undefined, "console");
  const { open, reset } = assistant;
  const [gone, setGone] = useState<string | null>(null); // a thread René's history no longer holds
  const opener = useRef(open);
  useEffect(() => {
    opener.current = open;
  });
  const { threadId, version } = view;

  useEffect(() => {
    let current = true;
    if (threadId === null) reset();
    else void opener.current(threadId, { reload: true }).then((found) => current && setGone(found ? null : threadId));
    return () => {
      current = false;
    };
  }, [threadId, version, reset]);

  return { assistant, shown: threadId !== null && gone !== threadId };
}

/**
 * Scrolls the thread to the jump's turn and marks its first line for a moment, once the thread holds it. René's thread
 * (`ChatThread`, shared with the app) draws one element per line, in order, in its `role="log"`: `segments`, the
 * same function it lays its entries out with (a turn's tool calls grouped), gives the turn's line index, its element's. Returns what the pane says about it: « q03: turn 2 » for screen readers, or that the question
 * was not asked in this conversation yet.
 */
function useJumpToTurn(frame: RefObject<HTMLDivElement | null>, assistant: Assistant, jump: Jump | null): string | null {
  const tick = jump?.tick ?? null;
  const index = jump?.turn == null ? null : lineOfTurn(segments(assistant.chat.entries), jump.turn);
  const done = useRef<number | null>(null); // the tick already scrolled to
  const marked = useRef<{ line: HTMLElement; timer: number } | null>(null);

  // The mark outlives the renders the polling brings; only a new mark or the pane's end takes it off early.
  const unmark = () => {
    if (marked.current === null) return;
    window.clearTimeout(marked.current.timer);
    delete marked.current.line.dataset.benchMark;
    marked.current = null;
  };
  useEffect(() => unmark, []);

  useEffect(() => {
    if (tick === null || index === null || done.current === tick) return;
    const log = frame.current?.querySelector('[role="log"]');
    const line = log?.children.item(index);
    if (!log || !(line instanceof HTMLElement)) return;
    done.current = tick;
    unmark();
    // The log scrolls, not the page: the turn's first line at the top of the pane.
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const top = log.scrollTop + line.getBoundingClientRect().top - log.getBoundingClientRect().top - LINE_GAP_PX;
    log.scrollTo({ top, behavior: still ? "auto" : "smooth" });
    line.dataset.benchMark = "true";
    marked.current = { line, timer: window.setTimeout(unmark, MARK_MS) };
  }, [frame, tick, index]);

  if (jump === null) return null;
  if (jump.turn === null) return `${jump.question} was not asked in this conversation yet.`;
  return `${jump.question}: turn ${jump.turn} of this conversation.`;
}

export function BenchChat({
  slot,
  choice,
  providers,
  onChoice,
  recorded,
  view,
  answers,
  live,
  busy,
  folding,
}: {
  slot: Slot;
  /** null: « No model », the chat sits the session out. */
  choice: ModelChoice | null;
  providers: readonly ListedProvider[];
  onChoice: (choice: ModelChoice | null) => void;
  /** The chat shows a recorded conversation (TC.31): no model menu, never asked. */
  recorded: Recorded | null;
  view: ChatView;
  /** The chat's answers in this session, every attempt. */
  answers: number;
  /** This chat's turns queued and running now (TC.34 part 4): its header's dot. */
  live: ChatsActivity;
  busy: boolean;
  folding: Folding;
}) {
  const locale = useLocale();
  const { assistant, shown } = useShownThread(view);
  const frame = useRef<HTMLDivElement>(null);
  const jumped = useJumpToTurn(frame, assistant, shown ? view.jump : null);
  const label = `René ${slot.toUpperCase()}`;
  const notAsked = view.jump !== null && view.jump.turn === null;

  return (
    <Pane
      id={`bench-chat-${slot}`}
      label={label}
      title={label}
      icon={MessagesSquare}
      side={slot === "a" ? "top" : "bottom"}
      count={answers}
      countLabel={`${answers} ${answers === 1 ? "answer" : "answers"}`}
      meta={
        <>
          <ActivityDot chats={live} />
          {recorded ? (
            <RecordedLabel recorded={recorded} />
          ) : (
            <span className="flex min-w-0 items-center gap-1.5">
              <ModelSelect slot={slot} choice={choice} providers={providers} disabled={busy} onChange={onChoice} />
              {choice && <ToolsSelect slot={slot} choice={choice} disabled={busy} onChange={onChoice} />}
            </span>
          )}
        </>
      }
      actions={view.caption && <span className="max-w-40 truncate pr-1 font-mono text-[11px] text-muted-foreground">{view.caption}</span>}
      railNote={recorded ? "recorded" : choice ? (view.caption ?? chatLabel(choice, providers)) : "no model"}
      collapsible={folding.collapsible}
      collapsed={folding.collapsed}
      onToggle={folding.onToggle}
      labels={PANE_LABELS}
      scrolls={false}
    >
      <div
        ref={frame}
        lang={locale}
        className="relative flex min-h-0 flex-1 flex-col [&_[data-bench-mark=true]]:rounded-lg [&_[data-bench-mark=true]]:bg-ai-muted [&_[data-bench-mark=true]]:ring-2 [&_[data-bench-mark=true]]:ring-ai/40 [&_[data-bench-mark=true]]:transition-colors"
      >
        {notAsked && (
          <p className="border-b px-4 py-1.5 text-[11px] text-muted-foreground" lang="en">
            {jumped}
          </p>
        )}
        <p className="sr-only" aria-live="polite" lang="en">
          {jumped}
        </p>
        {shown ? (
          <ChatThread assistant={assistant} context={null} draft="" setDraft={noDraft} fixed readOnly />
        ) : view.threadId !== null && view.kept?.answer ? (
          <div className="scroll-thin min-h-0 flex-1 space-y-2 overflow-y-auto p-4 text-sm">
            <p className="text-xs text-muted-foreground">This thread was deleted since; the answer the bench kept:</p>
            <AiBlock>{view.kept.answer}</AiBlock>
          </div>
        ) : (
          <p className="flex flex-1 items-center justify-center gap-2 p-4 text-center text-xs text-muted-foreground">
            <MessageSquareDashed className="size-4 shrink-0" aria-hidden />
            {view.kept?.error ?? view.empty}
          </p>
        )}
      </div>
    </Pane>
  );
}
