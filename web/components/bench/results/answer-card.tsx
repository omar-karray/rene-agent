"use client";

/**
 * One answer in the side panel: code's verdict and the PO's grade side by side (never merged), the PO's comment,
 * code's reasons and checks, the answer's text (short, unfolds), the facts code read in it and its trace, both drawn
 * by the target's renderer (`useTarget().AnswerFacts`, `.Trace`). The answer comes from its session's turns (one read
 * per session, shared by every card of it); the trace is read when unfolded (`GET /console/bench/answers/{id}/trace`).
 */
import { useQuery } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { QueryError } from "@/app/console/_components/status";
import { cn } from "@/lib/utils";
import { benchApi, type Answer, type Followed, type Grade, type Turn } from "../api";
import { BENCH } from "../dictionary";
import { GradeMark, VerdictMark } from "../marks";
import { useTarget } from "../target";
import type { Cell } from "./types";

const W = BENCH.results.panel;
const SHORT = 280;

/** What the page already knows of an answer before reading it: where it is, and (a comparison's cell) code's verdict
 * and the PO's grade. */
export type CardCell = Pick<Cell, "session_id" | "answer_id" | "question_id"> & Partial<Pick<Cell, "verdict" | "not_answered" | "reasons" | "grade" | "comment">>;

export function AnswerCard({ head, cell, scale, traceOpen = false }: { head: ReactNode; cell: CardCell; scale: Grade[]; traceOpen?: boolean }) {
  const turns = useQuery({ queryKey: ["bench", "turns", cell.session_id], queryFn: () => benchApi.turns(cell.session_id) });
  const turn = turns.data?.turns.find((t) => t.id === cell.answer_id) ?? null;
  return (
    <AnswerCardView
      head={head}
      cell={cell}
      turn={turns.data ? turn : undefined}
      error={turns.error}
      scale={scale}
      trace={(open) => (open ? <TraceRead answerId={cell.answer_id} /> : null)}
      traceOpen={traceOpen}
    />
  );
}

/** The card, drawn from what was read: `turn` undefined while reading, null when the answer is gone. */
export function AnswerCardView({
  head,
  cell,
  turn,
  error,
  scale,
  trace,
  traceOpen = false,
}: {
  head: ReactNode;
  cell: CardCell;
  turn: Turn | null | undefined;
  error?: Error | null;
  scale: Grade[];
  trace: (open: boolean) => ReactNode;
  traceOpen?: boolean;
}) {
  const target = useTarget();
  const [showTrace, setShowTrace] = useState(traceOpen);
  const score = turn?.score ?? null;
  const verdict = score ? score.verdict : (cell.verdict ?? null);
  const notAnswered = score?.not_answered ?? cell.not_answered ?? null;
  const grade = turn ? turn.grade : cell.grade;
  const comment = turn ? turn.comment : cell.comment;
  const reasons = score?.reasons ?? cell.reasons ?? [];
  return (
    <div className="min-w-0 space-y-1.5 text-xs">
      <p className="flex flex-wrap items-center gap-x-2 gap-y-1">
        {head}
        <VerdictMark verdict={verdict} unchecked={score?.unchecked} notAnswered={notAnswered} />
        {!verdict && !notAnswered && !score?.unchecked && <span className="text-muted-foreground">{W.notJudged}</span>}
        <GradeMark grade={grade} scale={scale} />
        <span className="ml-auto font-mono text-muted-foreground">{W.session(cell.session_id, cell.question_id)}</span>
      </p>
      {comment && (
        <p className="rounded-md bg-violet-500/5 px-2 py-1">
          <span className="text-muted-foreground">{W.comment}: </span>
          <span lang="fr">{comment}</span>
        </p>
      )}
      {reasons.length > 0 && (
        <ul className="list-inside list-disc text-muted-foreground" lang="fr">
          {reasons.map((r, i) => (
            <li key={i}>{r}</li>
          ))}
        </ul>
      )}
      {error && <QueryError error={error} />}
      {turn === undefined && !error && <Skeleton className="h-12" />}
      {turn === null && <p className="text-muted-foreground">{W.gone}</p>}
      {turn && (
        <>
          <AnswerText text={turn.answer} />
          {score && score.checks.length > 0 && <Checks checks={score.checks} />}
          <target.AnswerFacts answer={turn as Answer} score={score} />
          <div className="space-y-1">
            <Button size="xs" variant="ghost" className="h-auto px-0" aria-expanded={showTrace} onClick={() => setShowTrace(!showTrace)}>
              {W.trace}
            </Button>
            {trace(showTrace)}
          </div>
        </>
      )}
    </div>
  );
}

function AnswerText({ text }: { text: string | null }) {
  const [whole, setWhole] = useState(false);
  if (!text) return <p className="text-muted-foreground">{W.noText}</p>;
  return (
    <div className="rounded-md border bg-muted/20 px-2 py-1.5">
      <p lang="fr" className="whitespace-pre-wrap">
        {whole || text.length <= SHORT ? text : `${text.slice(0, SHORT)}…`}
      </p>
      {text.length > SHORT && (
        <Button size="xs" variant="link" className="h-auto p-0" onClick={() => setWhole(!whole)}>
          {whole ? W.less : W.whole}
        </Button>
      )}
    </div>
  );
}

/** Code's checks of the answer: each its mark, its short figure, what it looked for. */
function Checks({ checks }: { checks: NonNullable<Turn["score"]>["checks"] }) {
  return (
    <ul className="space-y-0.5" aria-label={W.checks}>
      {checks.map((c) => (
        <li key={c.name} className="flex flex-wrap items-baseline gap-x-1.5">
          <span className={cn("font-mono", c.ok === false && "text-bad", c.ok === true && "text-ok", c.ok === null && "text-muted-foreground")}>
            {c.ok === null ? "–" : c.ok ? "✓" : "✗"}
          </span>
          <span className="font-mono">{c.name}</span>
          {c.short && <span className="font-mono tabular-nums">{c.short}</span>}
          {c.detail && (
            <span lang="fr" className="text-muted-foreground">
              {c.detail}
            </span>
          )}
        </li>
      ))}
    </ul>
  );
}

function TraceRead({ answerId }: { answerId: number }) {
  const followed = useQuery({ queryKey: ["bench", "trace", answerId], queryFn: () => benchApi.trace(answerId) });
  if (followed.error) return <QueryError error={followed.error} />;
  if (!followed.data) return <Skeleton className="h-16" />;
  return <TraceDrawn followed={followed.data} />;
}

/** The target's own trace of the turn, by its renderer. */
export function TraceDrawn({ followed }: { followed: Followed }) {
  const target = useTarget();
  return (
    <div className="rounded-md border px-2 py-1.5">
      <target.Trace followed={followed} />
    </div>
  );
}
