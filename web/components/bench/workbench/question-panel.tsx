"use client";

import { Loader2, Play, RotateCw, X } from "lucide-react";
import type { ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { SLOTS, type Slot, type WorkQuestion } from "@/lib/bench-workbench";
import { cn } from "@/lib/utils";
import { BENCH } from "../dictionary";
import { Expected } from "../expected";
import { InfoTip } from "@/components/kit/console/info-tip";
import { sessionTip, SlotMark } from "./chat-session";
import { GradedSection } from "../grading/graded-section";
import { QuestionNotes } from "../notes/question-notes";
import { useTarget } from "../target";
import { askedIn, costOf, IconAction, notAnswered, STATUS_TONE, type PaneSession } from "./question-parts";
import { VerdictChip } from "./verdict-chip";
import { ActionHint } from "../action-hint";

const W = BENCH.workbench.panel;
const Q = BENCH.workbench.question;

/*
 * The selected question's side panel (owner, 2026-12-11: the detail leaves the question's cell). It slides in on the
 * right and pushes the workbench aside (`workbench.tsx`; an overlay sheet only where the width cannot hold it), and
 * holds everything about the question: its id, layer, angle and what it follows; its text (editable, « back to the
 * set's text »), what code expects (the target's test card: tests, tools, about, asked; the expected facts) and the
 * PO's notes (read here, edited in the console's modal, `notes/`). Then one compact section per open chat (A to D, each
 * with its letter and colour, round 9): its
 * session, the latest answer's status, time, tokens, turn and attempts, code's verdict, ▶ or ↻ to ask it there, the
 * PO's evaluation (the five faces and the comment, `grading/graded-section.tsx`; keys 1 to 5 grade the focused
 * section), and the answer's trace, folded. × or Esc closes it; the chats keep following the selected question.
 */

function ChatSection({
  slot,
  session,
  question,
  onAsk,
}: {
  slot: Slot;
  session: PaneSession;
  question: WorkQuestion;
  onAsk: () => void;
}) {
  const { AnswerTrace } = useTarget();
  const chat = question.chats[slot];
  const latest = chat.latest;
  const running = chat.pending !== null;
  const conversing = session.mode === "conversation";
  const asked = askedIn(question, slot, session);
  const name = Q.chat(slot);
  const hint = session.recorded
    ? Q.recordedNever(name)
    : conversing
      ? asked
        ? Q.askAgainTurn(name, session.name)
        : Q.askTurn(name, session.name)
      : asked
        ? Q.relaunchIn(name, session.name)
        : Q.launchIn(name, session.name);
  const head: ReactNode = (
    <div className="space-y-1">
      <div className="flex min-w-0 items-center gap-2">
        <span className="flex shrink-0 items-center gap-1 rounded border px-1.5 py-0.5 font-mono text-[10px] leading-none text-muted-foreground">
          <SlotMark slot={slot} className="inline-block size-2 shrink-0 rounded-[2px]" />
          {slot.toUpperCase()}
        </span>
        <InfoTip {...sessionTip(session)} size="md" align="start">
          <span className="min-w-0 truncate font-mono" tabIndex={0}>
            {session.name}
          </span>
        </InfoTip>
        {session.recorded && <span className="shrink-0 font-mono text-[10px] text-muted-foreground">{Q.rec}</span>}
        <span className="ml-auto" />
        <IconAction
          icon={asked ? RotateCw : Play}
          label={asked ? Q.relaunchLabel(name) : Q.launchLabel(name)}
          hint={hint}
          disabled={running || session.recorded}
          onClick={onAsk}
        />
      </div>
      <div className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-0.5 text-[11px]">
        {running ? (
          <span className="flex items-center gap-1 text-muted-foreground">
            <Loader2 className="size-3 animate-spin motion-reduce:animate-none" aria-hidden />
            {chat.pending}
          </span>
        ) : latest ? (
          <ActionHint hint={latest.error ?? [latest.provider, latest.model, latest.variant].filter(Boolean).join(" · ")}>
            <span
              className={cn("tabular-nums", STATUS_TONE[latest.status])}
            >
              {costOf(latest, conversing)}
            </span>
          </ActionHint>
        ) : (
          <span className="text-muted-foreground">{Q.notAsked}</span>
        )}
        {chat.attempts > 1 && <span className="text-muted-foreground">{Q.attempts(chat.attempts)}</span>}
        {!running && <VerdictChip score={latest?.score} />}
      </div>
    </div>
  );
  if (latest && !running && latest.status !== "running") {
    return (
      <GradedSection key={latest.id} sessionId={session.id} answer={latest} notAnswered={notAnswered(latest)} head={head} label={Q.row(name, question.id)}>
        <AnswerTrace key={latest.id} answerId={latest.id} score={latest.score} className="pl-0" />
      </GradedSection>
    );
  }
  return (
    <section aria-label={Q.row(name, question.id)} className="rounded-lg border p-3 text-xs">
      {head}
    </section>
  );
}

export function QuestionPanel({
  question,
  sessions,
  onAsk,
  onClose,
}: {
  question: WorkQuestion;
  /** Each chat's session; null: the chat shows none (no section). */
  sessions: Record<Slot, PaneSession | null>;
  onAsk: (slots: Slot[]) => void;
  onClose: () => void;
}) {
  const { TestCard } = useTarget();
  const shown = SLOTS.filter((s) => sessions[s] !== null);
  const onlyRecorded = shown.length > 0 && shown.every((s) => sessions[s]?.recorded);
  return (
    <aside aria-label={W.label(question.id)} className="flex h-full min-w-0 flex-col bg-background">
      <header className="flex h-11 shrink-0 items-center gap-2 border-b pr-2 pl-4">
        <h2 className="font-mono text-sm font-medium">{question.id}</h2>
        <Badge variant="outline" className="text-[10px]">
          {question.layer}
        </Badge>
        <ActionHint hint={Q.angle}>
          <span className="min-w-0 truncate font-mono text-[11px] text-muted-foreground">
            {question.angle}
          </span>
        </ActionHint>
        {question.conversation && (
          <ActionHint hint={Q.followUp(question.follows)}>
            <span className="shrink-0 font-mono text-[10px] text-muted-foreground">
              ↳ {question.follows}
            </span>
          </ActionHint>
        )}
        <ActionHint hint={W.closeHint} keys="Esc">
          <Button size="icon-sm" variant="ghost" className="ml-auto text-muted-foreground" aria-label={W.close} aria-keyshortcuts="Escape" onClick={onClose}>
            <X aria-hidden />
          </Button>
        </ActionHint>
      </header>
      <div className="scroll-thin min-h-0 flex-1 space-y-4 overflow-y-auto p-4">
        <QuestionNotes
          key={question.id}
          sessions={shown.map((s) => sessions[s]?.id).filter((id): id is number => id !== undefined)}
          question={question}
          codeExpects={
            onlyRecorded ? (
              <p className="text-xs text-muted-foreground">{Q.expectsNothing(question.follows)}</p>
            ) : (
              <>
                {TestCard && <TestCard question={question} />}
                <Expected question={question} />
              </>
            )
          }
        />
        {shown.length > 0 ? (
          <div className="space-y-2">
            <p className="text-[11px] tracking-wide text-muted-foreground uppercase">{W.answers}</p>
            {shown.map((s) => (
              <ChatSection key={s} slot={s} session={sessions[s] as PaneSession} question={question} onAsk={() => onAsk([s])} />
            ))}
          </div>
        ) : (
          <p className="text-xs text-muted-foreground">{Q.pickFirst}</p>
        )}
      </div>
    </aside>
  );
}
