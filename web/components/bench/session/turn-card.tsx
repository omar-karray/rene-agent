"use client";

/**
 * One turn as the app's chat shows it: the PO's question on the right, the answer below in the AI violet, then a
 * line of facts (model, seconds, tokens, what the target ran with) and code's verdict with the PO's grade beside it,
 * never merged. A turn that is still running says so; one that never got its answer says why (not answered, ADR-096:
 * the provider, a timeout, a stop; or the target's own failure). The whole card opens the trace beside the chat.
 */
import { cn } from "@/lib/utils";
import type { Grade, Turn } from "../api";
import { BENCH } from "../dictionary";
import { GradeMark, VerdictMark } from "../marks";
import { useTarget } from "../target";
import { AnswerText } from "./answer-text";

const W = BENCH.session.chat;
const C = BENCH.common;

export function TurnCard({
  turn,
  scale,
  open,
  onOpen,
}: {
  turn: Turn;
  scale: Grade[];
  open: boolean;
  onOpen: (answerId: number) => void;
}) {
  const { AnswerFacts } = useTarget();
  return (
    <article
      aria-label={`${turn.question_id} · ${W.turn(turn.turn)}`}
      className={cn("rounded-lg border bg-background p-3 transition-colors", open ? "border-foreground/40" : "hover:border-foreground/20")}
    >
      <button type="button" onClick={() => onOpen(turn.id)} className="block w-full space-y-2 text-left outline-none" title={W.open}>
        <div className="flex justify-end">
          <p lang="fr" className="max-w-[85%] rounded-lg bg-muted px-3 py-1.5 text-sm">
            <span className="mr-1.5 font-mono text-[10px] text-muted-foreground">{turn.question_id}</span>
            {turn.question}
          </p>
        </div>
        <TurnBody turn={turn} />
      </button>
      <footer className="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1 text-[11px] text-muted-foreground">
        <VerdictMark verdict={turn.score?.verdict} unchecked={turn.score?.unchecked} notAnswered={turn.score?.not_answered} />
        <GradeMark grade={turn.grade} scale={scale} />
        <span>{W.turn(turn.turn)}</span>
        {turn.seconds !== null && <span className="tabular-nums">{C.seconds(turn.seconds)}</span>}
        {turn.input_tokens !== null && turn.output_tokens !== null && (
          <span className="tabular-nums">{W.tokens(turn.input_tokens, turn.output_tokens)}</span>
        )}
        {turn.variant && <span>{W.variant(turn.variant)}</span>}
      </footer>
      <AnswerFacts answer={turn} score={turn.score} />
    </article>
  );
}

function TurnBody({ turn }: { turn: Turn }) {
  if (turn.status === "running") return <p className="animate-pulse text-sm text-muted-foreground">{W.waiting}</p>;
  if (turn.status === "done" && turn.answer) return <AnswerText text={turn.answer} />;
  const kind = turn.score?.not_answered;
  return (
    <p className={cn("text-sm", kind ? "text-muted-foreground" : "text-bad")}>
      {kind ? `${C.notAnswered}: ${C.notAnsweredKind[kind]}` : C.status[turn.status]}
      {turn.error && <span className="block text-xs whitespace-pre-wrap">{turn.error}</span>}
      {!turn.error && turn.status === "done" && W.noAnswer}
    </p>
  );
}
