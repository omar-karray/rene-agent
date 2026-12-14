"use client";

import { useEffect, useLayoutEffect, useMemo, useRef, useState, type FormEvent, type RefObject } from "react";
import { ArrowUp, Square } from "lucide-react";
import { ReneHero } from "@/components/kit/rene-hero";
import { useLocale } from "@/components/locale";
import { VoiceRule } from "@/components/kit/card/voice-rule";
import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import {
  MAX_QUESTION_CHARS,
  type Assistant,
  type ChatEntry,
  type Live,
  type Page,
  type PageContext,
  type RefOption,
} from "@/lib/assistant";
import type { RunNotice } from "@/lib/activity";
import { composerSend } from "@/lib/card-wait";
import type { Heard } from "@/lib/heard";
import { useChatModel } from "@/lib/chat-model";
import { segments, splitHeard, turnClosed } from "@/lib/chat-view";
import { useDecided } from "./use-decided";
import { GUIDED_TOOL, type GuidedButton } from "@/lib/guided";
import { chatModel, chatProvider, usableChoice } from "@/lib/health";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES } from "@/lib/i18n/locale";
import { formatKey, parseKey } from "@/lib/keys";
import { setWritingRate } from "@/lib/live-store";
import { cn } from "@/lib/utils";
import { draftingLine } from "@/lib/story-lines";
import { Entry, ToolGroup, TurnCards, type Streaming } from "./chat-entry";
import { DecisionLine } from "./proposal-card";
import { ModelChip, TokenControl, useLlmHealth, useModelChip } from "./composer-controls";
import { MentionList, useMentionPicker } from "./mention-picker";
import { RefLinks } from "./refs";
import { DuringBlock, ReactionLine } from "./after-lines";
import { RunNotices } from "./run-notices";
import { SlashList, useCommandSkill, useSlashPicker } from "./skill-bar";
import { ChipErrorLine, SkillChip, useSkillChip } from "./skill-chip";
import { SubjectBar, useFollowScreen, useSubject } from "./subject-bar";
import { TypingItem, TypingQueue, entryId, useTypingQueue } from "./typing";
import { WRITING, WorkingRow, step, type WorkStatus } from "./writing-status";
import { useCardWaiting } from "./use-card-wait";
import { LimitNotice, useLimitNotice } from "./limit-notice";
import { limitBlocksSend } from "@/lib/provider-limit";
import { useReveal } from "./use-reveal";

const STICK_PX = 48; // within this of the bottom, new lines keep the view at the bottom
const HINT_ID = "chat-composer-hint"; // the keys, described to the textarea
const WAITS_ID = "chat-composer-waits"; // why « Envoyer » waits, described to the button
const NO_NOTICES: readonly RunNotice[] = []; // one array: the scroll effect does not rerun at every render
const NO_HEARD: readonly Heard[] = [];
const NONE_DISMISSED: ReadonlySet<number> = new Set();

export type ChatThreadProps = {
  /** The thread and its live stream (`useAssistant`), owned by the caller, which hooks its own `onEvent`. */
  assistant: Assistant;
  /** Sent with each question; its selection is the « à l'écran » chip above the composer. `null` sends none. */
  context: PageContext | null;
  /** The draft is the caller's, so its « new conversation » can clear it. */
  draft: string;
  setDraft: (draft: string) => void;
  /** Stops sending the selection (the screen chip's ×) until another object is opened; without it, no ×. */
  onClearSelection?: () => void;
  /** The last final answer, for screen readers: tokens are never announced one by one. */
  announcement?: string;
  /** The textarea, for the caller's focus moves (⌘K, « new conversation »). */
  composerRef?: RefObject<HTMLTextAreaElement | null>;
  /** Changes when the frame changes shape (docked, floating…): the thread scrolls back to its end if it was there. */
  frameKey?: string;
  /** A frame that cannot be reduced (the console's panel): the keys' line says Esc only stops. The frame owns Esc. */
  fixed?: boolean;
  /** A thread shown, not continued (the console's question workbench asks on its own models): no composer. */
  readOnly?: boolean;
  /** Runs that ended since (ADR-064): chips below the thread that ask René a ready-made question on the PO's click. */
  notices?: readonly RunNotice[];
  /** Hides a notice; without it no notice is shown (the console's panel). */
  onDismissNotice?: (id: number) => void;
  /**
   * What the PO did elsewhere or on a card (rev 2 layer 2, L7.2), heard live; the thread read again holds them too. Each
   * is drawn once (René logic 2): René's reaction in the thread for a card of its own, else « Pendant ce temps » at the
   * top.
   */
  heard?: readonly Heard[];
  /** Hides a « Pendant ce temps » line; without it the live lines are not heard (the console's panel). */
  onDismissHeard?: (id: number) => void;
  /** The lines the PO hid in this conversation, kept or live: never drawn again. */
  dismissedHeard?: ReadonlySet<number>;
  /** Lends the thread's send to the frame (the product's `ChatApi.ask`); returns the unregister. */
  registerSend?: (send: (text: string) => boolean) => () => void;
};

/**
 * René's conversation (T7.5): the thread (questions with the screen they were sent from, a turn's tool calls in one
 * row, the violet answers with their provenance chip and folded sources, story cards, the turn's draft as it streams),
 * the subject bar (ADR-061, amended) and the composer (the input frame with the model menu, the tokens and send or
 * stop, the keys below). While a card waits on the PO's decision (`useCardWaiting`), the composer still takes their
 * words, but « Envoyer » and Enter wait, the reason beside the button: the card is answered first (the owner, 2026-12-12). One component, two frames: René's window in the product
 * (chat-window.tsx: pill, docked or floating; it keeps the thread mounted in every state, so the scroll stays) and
 * the console's Assistant page (a fixed panel beside the event stream). It speaks the product locale in both
 * (ADR-025, addendum).
 */
export function ChatThread({
  assistant,
  context,
  draft,
  setDraft,
  onClearSelection,
  announcement = "",
  composerRef,
  frameKey,
  fixed = false,
  readOnly = false,
  notices = NO_NOTICES,
  onDismissNotice,
  heard = NO_HEARD,
  onDismissHeard,
  dismissedHeard = NONE_DISMISSED,
  registerSend,
}: ChatThreadProps) {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const log = useRef<HTMLDivElement>(null);
  const stick = useRef(true);

  const llm = useLlmHealth();

  const entries = assistant.chat.entries;
  const live = assistant.chat.live;
  const running = assistant.running;
  const page: Page = context?.page ?? "accueil";
  const selection = context?.selection ?? null;
  const subject = useSubject(assistant);
  useFollowScreen(subject, readOnly ? null : selection, assistant.threadId); // the open object is the subject (ADR-127)
  // The cards of a turn come under its answer; each change card the PO decided says so at the time they did (René
  // logic 1), and so does a click on any other card of the thread: René's reaction (René logic 2). What was heard of
  // the PO elsewhere is « Pendant ce temps », once, at the top.
  const decided = useDecided(entries);
  const liveHeard = !readOnly && onDismissHeard ? heard : NO_HEARD;
  const split = useMemo(() => splitHeard(entries, liveHeard, dismissedHeard), [entries, liveHeard, dismissedHeard]);
  const laid = segments(entries, decided, split.reactions);
  // A line said by code at the PO's click is not « the latest entry » René's question waits under.
  const lastSaid = laid.findLastIndex((s) => !(s.kind === "entry" && (s.entry.kind === "decided" || s.entry.kind === "reacted")));
  const atWork = running && live !== null && toolsAtWork(live);

  // The answer being let out, at the model's pace: its entry once it landed, a draft entry before (same key: the
  // same element carries on, nothing is drawn again).
  const { view: reveal, rate } = useReveal(assistant.chat, assistant.threadId);
  // The pages type René's rewrites at the pace he last wrote at here (live-text.tsx).
  useEffect(() => setWritingRate(rate), [rate]);
  // Everything else René says in a live turn (a guided step, a card, a reaction or a « Pendant ce temps » line),
  // written in order at the same pace once the free answer is out (typing.tsx): only the live lines drawn.
  const shownHeard = useMemo(() => {
    const drawn = new Set([...split.reactions, ...split.during].map((h) => h.id));
    const shown = liveHeard.filter((h) => drawn.has(h.id));
    return shown.length === liveHeard.length ? liveHeard : shown;
  }, [split, liveHeard]);
  const typing = useTypingQueue({ chat: assistant.chat, heard: shownHeard, threadId: assistant.threadId, rate, paused: reveal !== null });
  const streaming: Streaming | null = reveal && {
    ...reveal,
    status: live?.retried ? step(t.chat.draft.retried) : live && live.text !== "" ? liveStatus(live, t, entries) : null,
    line: live?.turn === reveal.turn ? (live.line ?? null) : null,
  };
  const landed = reveal !== null && entries.some((e) => e.kind === "answer" && e.turn === reveal.turn);
  const draftAnswer = streaming && !landed && (streaming.text !== "" || streaming.held) ? streaming : null;

  // Keep to the bottom while the PO has not scrolled up to read.
  useLayoutEffect(() => {
    const el = log.current;
    if (el && stick.current) el.scrollTop = el.scrollHeight;
  }, [assistant.chat, frameKey, notices, heard, reveal?.text, typing]);

  // The PO's own model for the chat, sent with each message when it can answer; else the console's (ADR-062).
  const choice = useChatModel();

  const commandSkill = useCommandSkill(assistant.threadId);
  const skillChip = useSkillChip(assistant, t);
  const modelChip = useModelChip(running, t);
  const cardWaits = useCardWaiting(entries, !readOnly);
  // The provider's limit (rev 3): the notice docked on the composer; Send waits only for a day's quota on the model
  // the chat would answer on (the PO can still switch model, then send).
  const limit = useLimitNotice(entries);
  const [modelMenuOpen, setModelMenuOpen] = useState(false);
  const answering = llm.data ? { provider: chatProvider(llm.data, choice), model: chatModel(llm.data, choice) } : null;
  const limitWaits = !readOnly && !running && limitBlocksSend(limit.notice, answering);
  const sendable = composerSend(draft, running, cardWaits || limitWaits);
  const waits = limitWaits ? t.chat.limit.sendWaits : t.chat.sendWaits;

  /** Sends `text` as the PO's message; false when nothing was sent (empty, or a turn still running). */
  function send(text: string): boolean {
    const question = text.trim();
    if (!question || running) return false;
    stick.current = true;
    commandSkill(question); // a `/command`: its skill in the banner now, not after René's answer
    void assistant.send(question, context, llm.data ? usableChoice(llm.data, choice) : choice);
    return true;
  }
  // The frame's `ask` calls the latest `send` (this render's context, model and running state).
  const latestSend = useRef(send);
  useEffect(() => {
    latestSend.current = send;
  });
  useEffect(() => registerSend?.((text) => latestSend.current(text)), [registerSend]);

  /** A guided entry's button (TC.37): the PO's answer, as their message, with the step code runs (none: the words). */
  async function answerGuided(button: GuidedButton | null, said: string): Promise<void> {
    if (running) return;
    stick.current = true;
    await assistant.send(said, context, llm.data ? usableChoice(llm.data, choice) : choice, button);
  }

  /** The composer's own send (its button, Enter): not while a card waits; the words stay in the field then. */
  function sendDraft() {
    if (!sendable.can) return;
    send(draft);
    setDraft("");
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    sendDraft();
  }

  const keys = fixed ? t.chat.hintFixed : t.chat.hint;
  const starters = [
    ...(selection ? t.chat.starters.selection[selection.type](selection.id) : []),
    ...t.chat.starters.pages[page],
  ].slice(0, 4);

  return (
    <RefLinks entries={entries}>
      <TypingQueue value={typing}>
      <div
        ref={log}
        role="log"
        aria-label={t.chat.log}
        aria-live="off"
        aria-busy={running}
        onScroll={(e) => {
          const el = e.currentTarget;
          stick.current = el.scrollHeight - el.scrollTop - el.clientHeight < STICK_PX;
        }}
        className="scroll-thin min-h-0 flex-1 space-y-4 overflow-y-auto px-4 py-4"
      >
        {/* What the PO did elsewhere: once, at the top, newest first (René logic 2) */}
        <DuringBlock heard={split.during} onDismiss={readOnly ? undefined : onDismissHeard} t={t} />
        {laid.length === 0 && !running ? (
          <div className="flex flex-col gap-4 pt-1">
            {/* René on the empty new conversation: the four turns into the eight (`intro-turn`), once, then at rest */}
            <ReneHero intro="turn" name={t.chat.title} tagline={t.chat.heroLine} size={40} className="pt-3 pb-1" />
            <p className="text-sm leading-relaxed text-muted-foreground">{t.chat.intro}</p>
            <div className="flex flex-col gap-1.5">
              <p className="text-xs font-medium text-muted-foreground">{t.chat.starters.title}</p>
              {starters.map((s) => (
                <button
                  key={s}
                  type="button"
                  lang="fr"
                  onClick={() => send(s)}
                  className="rounded-lg border px-3 py-2 text-left text-sm transition-colors outline-none hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50"
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        ) : (
          laid.map((segment, i) =>
            segment.kind === "tools" ? (
              <ToolGroup key={`tools-${segment.turn}-${i}`} tools={segment.tools} working={atWork && i === laid.length - 1} />
            ) : segment.entry.kind === "cards" ? (
              // the live turn's cards wait for its answer: they come right under it (typing.tsx holds them till then)
              live !== null && live.turn === segment.entry.turn && !turnClosed(entries, segment.entry.turn) ? null : (
                <TurnCards key={`cards-${segment.entry.turn}`} tools={segment.entry.tools} />
              )
            ) : segment.entry.kind === "decided" ? (
              <DecisionLine key={`decided-${segment.entry.proposalId}`} proposalId={segment.entry.proposalId} />
            ) : segment.entry.kind === "reacted" ? (
              <ReactionLine key={`reacted-${segment.entry.heard.id}`} heard={segment.entry.heard} t={t} />
            ) : (
              <TypingItem key={`${segment.entry.kind}-${segment.entry.turn}-${i}`} id={entryId(segment.entry, entries)}>
              <Entry
                entry={segment.entry}
                onRetry={send}
                onGuided={readOnly ? undefined : answerGuided}
                latest={i === lastSaid && !live}
                streaming={
                  streaming && segment.entry.kind === "answer" && segment.entry.turn === streaming.turn ? streaming : undefined
                }
              />
              </TypingItem>
            ),
          )
        )}
        {draftAnswer && (
          // the same element type and key as the answer's entry once it lands: React keeps it, nothing is drawn again
          <TypingItem key={`answer-${draftAnswer.turn}-${laid.length}`} id={null}>
            <Entry entry={streamedEntry(draftAnswer.turn)} onRetry={send} streaming={draftAnswer} />
          </TypingItem>
        )}
        {live && !draftAnswer && !answered(entries, live) && <LiveTurn live={live} t={t} entries={entries} />}
        {!readOnly && onDismissNotice && (
          <RunNotices notices={notices} busy={running} onAsk={send} onDismiss={onDismissNotice} t={t} />
        )}
      </div>
      </TypingQueue>
      <p className="sr-only" aria-live="polite">
        {announcement}
      </p>

      <form onSubmit={submit} className="border-t p-3" hidden={readOnly}>
        <SubjectBar subject={subject} selection={selection} onDismissScreen={onClearSelection} t={t} />
        {/* Violet: this is where the PO talks to the model. Focused, a 2 px violet line (6:1 on white) and a light halo.
            A provider's limit docks on its top, inside the same border: one shape (limit-notice.tsx). */}
        <div
          className={cn(
            "rounded-xl border bg-background transition-[border-color,box-shadow] focus-within:border-ai focus-within:shadow-[0_0_0_1px_var(--ai),0_0_0_4px_var(--ai-muted)]",
            limit.notice && !readOnly && "border-ai/35",
          )}
        >
          {limit.notice && !readOnly && (
            <LimitNotice
              key={`${limit.notice.turn}-${limit.notice.limit.until}`}
              notice={limit.notice}
              onSwitchModel={modelChip ? () => setModelMenuOpen(true) : undefined}
              onRetry={limit.notice.question && !running ? () => send(limit.notice?.question ?? "") : undefined}
              onClose={() => limit.notice && limit.dismiss(limit.notice.turn)}
              locale={locale}
              t={t}
            />
          )}
          <Composer
            value={draft}
            onChange={setDraft}
            onSend={sendDraft}
            busy={running}
            composerRef={composerRef}
            onPick={(option) => {
              // A thread exists: the picked object is the subject at once (the message's key would make it so).
              const key = parseKey(option.ref);
              if (assistant.threadId === null || key === null || key.type === "run" || subject.busy) return;
              subject.choose({ type: key.type, id: key.id });
            }}
            t={t}
          />
          {/* One row inside the frame, as in Claude Code: the model and the skill on the left; the tokens, then send or stop. */}
          <div className="@container/composer flex items-center gap-2 px-2 pb-2">
            <div className="flex min-w-0 flex-1 items-center gap-1.5">
              {/* Near the window's minimum the skill chip keeps its icon and chevron, the model chip its name (skill-icons.tsx). */}
              {modelChip && (
                <div className="flex shrink-0">
                  <ModelChip chip={modelChip} t={t} open={modelMenuOpen} onOpenChange={setModelMenuOpen} />
                </div>
              )}
              <SkillChip chip={skillChip} t={t} />
            </div>
            <TokenControl entries={entries} />
            {sendable.blocked && (
              <span id={WAITS_ID} title={waits} className="min-w-0 shrink truncate text-[11px] text-muted-foreground">
                {waits}
              </span>
            )}
            {running ? (
              <Button type="button" size="icon-sm" variant="outline" onClick={() => void assistant.stop()} aria-label={t.chat.stop} title={t.chat.stop}>
                <Square className="fill-current" aria-hidden />
              </Button>
            ) : (
              <SendButton label={t.chat.send} waits={sendable.blocked ? waits : null} disabled={!sendable.can} />
            )}
          </div>
        </div>
        <ChipErrorLine line={modelChip?.view.errorLine ?? null} />
        <ChipErrorLine line={skillChip.view.errorLine} />
        {/* The keys, below the frame: one quiet line, cut when narrow (whole in its title), only read out on a phone. */}
        <p id={HINT_ID} title={keys} className="mt-1.5 truncate px-1 text-[11px] text-muted-foreground max-sm:sr-only">
          {keys}
        </p>
      </form>
    </RefLinks>
  );
}

/**
 * « Envoyer »: René's violet. While a card waits it is disabled, its tooltip says why (the span holds the tooltip: a
 * disabled button hears no pointer), and the button is described by the reason written beside it.
 */
function SendButton({ label, waits, disabled }: { label: string; waits: string | null; disabled: boolean }) {
  const button = (
    <Button
      type="submit"
      size="icon-sm"
      disabled={disabled}
      aria-label={label}
      aria-describedby={waits ? WAITS_ID : undefined}
      title={waits ? undefined : label}
      className="bg-ai text-ai-foreground hover:bg-ai/90 focus-visible:border-ai focus-visible:ring-ai/40 disabled:bg-muted disabled:text-muted-foreground disabled:opacity-100"
    >
      <ArrowUp aria-hidden />
    </Button>
  );
  if (!waits) return button;
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span className="inline-flex shrink-0" data-slot="send-waits">
          {button}
        </span>
      </TooltipTrigger>
      <TooltipContent side="top" align="end">
        {waits}
      </TooltipContent>
    </Tooltip>
  );
}

function Composer({
  value,
  onChange,
  onSend,
  busy,
  composerRef,
  onPick,
  t,
}: {
  value: string;
  onChange: (value: string) => void;
  onSend: () => void;
  busy: boolean;
  composerRef?: RefObject<HTMLTextAreaElement | null>;
  onPick: (option: RefOption) => void;
  t: Dictionary;
}) {
  const own = useRef<HTMLTextAreaElement>(null);
  const input = composerRef ?? own;
  const picker = useMentionPicker(value, onChange, input, onPick);
  const slash = useSlashPicker(value, onChange);
  // The list the textarea points into: the `/` menu while the message is a command being typed, else the `@` picker.
  const list = slash.open ? slash : picker;
  // Grows with its text up to a cap, then scrolls (`field-sizing: content`; one scrolling line where unsupported).
  // `@` opens the picker above it (mention-picker.tsx): the picked object's key is written in the text. A `/` at the
  // start opens the skills' menu (skill-bar.tsx): the chosen command is written, the PO sends it as a message.
  return (
    <div className="relative">
      <MentionList picker={picker} t={t} />
      <SlashList picker={slash} t={t} />
      <textarea
        ref={input}
        rows={1}
        value={value}
        maxLength={MAX_QUESTION_CHARS}
        placeholder={t.chat.placeholder}
        aria-label={t.chat.placeholder}
        aria-describedby={HINT_ID}
        aria-autocomplete="list"
        aria-controls={list.open ? list.listId : undefined}
        aria-activedescendant={list.activeId}
        onChange={(e) => {
          onChange(e.target.value);
          picker.track(e.currentTarget);
        }}
        onSelect={(e) => picker.track(e.currentTarget)}
        onBlur={picker.leave}
        onKeyDown={(e) => {
          if (slash.onKeyDown(e) || picker.onKeyDown(e)) return;
          if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
            e.preventDefault();
            if (!busy) onSend(); // while an answer runs, Enter waits (the button is Stop); so it does while a card waits
          }
        }}
        className="scroll-thin block max-h-45 min-h-10 w-full resize-none field-sizing-content bg-transparent px-3 pt-2.5 pb-1 text-sm outline-none placeholder:text-muted-foreground"
      />
    </div>
  );
}

/** The turn's tools are at work until its answer starts streaming: then their row shows a still check. */
function toolsAtWork(live: Live): boolean {
  const phase = live.status?.phase;
  return live.text === "" && phase !== "answering" && phase !== "checking";
}

/**
 * What the running turn does now: the model only thinking or writing the answer is the writing wait (« René écrit… »
 * and its phrases); a known step keeps its label in the PO's words; null while a tool runs (its row says so).
 */
function liveStatus(live: Live, t: Dictionary, entries: readonly ChatEntry[]): WorkStatus | null {
  const status = live.status;
  if (status === null || status.phase === "thinking" || status.phase === "answering") return WRITING;
  if (status.phase === "tool" && status.tool === GUIDED_TOOL) {
    // no tool row: code's step; the feedback René reads now, once the step names it
    return step(status.feedback_id ? t.flux.guided.reading(formatKey("feedback", status.feedback_id)) : t.flux.guided.working);
  }
  if (status.phase === "tool" && status.tool === "draft_story") {
    // « Je rédige la story de REQ-m… », « … une autre story pour REQ-m… » (rev 2 layer 4b), from the call's arguments
    const call = entries.findLast((e) => e.kind === "tool" && e.turn === live.turn && e.name === "draft_story");
    const head = (call?.kind === "tool" && draftingLine(call.args, t.chat.storyLines)) || t.chat.drafting;
    return step([head, status.step && t.chat.draftSteps[status.step]].filter(Boolean).join(" · "));
  }
  if (status.phase === "tool") return null;
  return step(t.chat.phases[status.phase]);
}

/** The live turn's answer is in the thread: nothing more to say of it until `done` (no « Réflexion… » after it). */
function answered(entries: readonly ChatEntry[], live: Live): boolean {
  return live.turn !== null && entries.some((e) => e.kind === "answer" && e.turn === live.turn);
}

/** The answer a streaming turn will land, before it lands: drawn by the same `Answer`, its text the reveal's. */
function streamedEntry(turn: number): Extract<ChatEntry, { kind: "answer" }> {
  return { kind: "answer", turn, text: "", refs: [], provider: null, model: null, seconds: null, fallback: false, at: "" };
}

/**
 * The running turn before its answer shows: what it does now (thinking, a tool, a guided step). Once text comes, the
 * answer itself is drawn (`Entry` with `streaming`), in its final look, what the turn does in its footer's place.
 */
function LiveTurn({ live, t, entries }: { live: Live; t: Dictionary; entries: readonly ChatEntry[] }) {
  const status = live.retried ? step(t.chat.draft.retried) : liveStatus(live, t, entries);
  return (
    <div className="flex flex-col gap-2" aria-busy>
      {/* code's sentence for the turn's cards (René logic 1): first, before the model's why streams under it */}
      {live.line && (
        <VoiceRule lang="fr" className="text-sm leading-relaxed">
          <p>{live.line}</p>
        </VoiceRule>
      )}
      {status && <WorkingRow status={status} turn={live.turn} t={t} className="text-xs" />}
    </div>
  );
}
