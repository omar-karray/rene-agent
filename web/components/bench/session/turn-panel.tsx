"use client";

/**
 * The turn open beside the chat (plan §4.3): the question and code's verdict with why it is not ✓ and its checks;
 * the PO's grade and comment; what a right answer states (code's) and the PO's notes; « Ask again »; then the trace:
 * the target's own (René: tools, refusals, retries), the model calls, and why a turn without an answer ended.
 * Everything in place: nothing here leaves the page.
 */
import { RotateCw, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { actionTitle } from "@/lib/account";
import { cn } from "@/lib/utils";
import { READ_ONLY_HOVER } from "@/app/console/_components/can-act";
import type { AnswerScore, Followed, Grade, Grading, Notes, QuestionView, Turn } from "../api";
import { BENCH } from "../dictionary";
import { Expected } from "../expected";
import { VerdictMark } from "../marks";
import { useTarget } from "../target";
import { ModelCalls } from "./model-calls";
import { GradeForm, NotesForm } from "./review-forms";

const W = BENCH.session.panel;
const C = BENCH.common;
const HEAD = "text-[10px] tracking-wide text-muted-foreground uppercase";

export type TurnActions = {
  onClose: () => void;
  onGrade: (grading: Grading) => void;
  onNotes: (notes: Notes) => void;
  onAskAgain: () => void;
};

export function TurnPanel({
  turn,
  question,
  followed,
  scale,
  canAct,
  askable,
  saving,
  actions,
}: {
  turn: Turn;
  /** Its question in the set now (null: it left the set). */
  question: QuestionView | null;
  /** The trace, once read (undefined while it loads). */
  followed: Followed | undefined;
  scale: Grade[];
  canAct: boolean;
  /** Why the question cannot be asked again now (recorded, queued, running), or null. */
  askable: string | null;
  saving: boolean;
  actions: TurnActions;
}) {
  const { name, Trace } = useTarget();
  return (
    <aside aria-label={W.trace} className="min-w-0 space-y-4 rounded-lg border bg-background p-3 text-sm">
      <header className="flex items-start gap-2">
        <div className="min-w-0 flex-1">
          <p className={HEAD}>{W.question}</p>
          <p lang="fr" className="text-sm">
            <span className="mr-1.5 font-mono text-xs text-muted-foreground">{turn.question_id}</span>
            {turn.question}
          </p>
        </div>
        <Button size="icon-xs" variant="ghost" aria-label={W.close} onClick={actions.onClose}>
          <X aria-hidden />
        </Button>
      </header>

      <Verdict turn={turn} score={turn.score} />

      <GradeForm grade={turn.grade} comment={turn.comment} scale={scale} canAct={canAct} saving={saving} onSave={actions.onGrade} />

      {question && (
        <section aria-label={W.expected} className="space-y-1">
          <p className={HEAD}>{W.expected}</p>
          <Expected question={question} />
        </section>
      )}
      {question && <NotesForm question={question} canAct={canAct} saving={saving} onSave={actions.onNotes} />}

      <Button
        size="sm"
        variant="outline"
        disabled={!canAct || askable !== null}
        title={actionTitle(canAct, askable ?? W.askAgainHint)}
        className={READ_ONLY_HOVER}
        onClick={actions.onAskAgain}
      >
        <RotateCw aria-hidden /> {W.askAgain}
      </Button>

      <section aria-label={`${name} · ${W.trace}`} className="space-y-2 border-t pt-3">
        <p className={HEAD}>{W.trace}</p>
        {followed ? (
          <>
            <Trace followed={followed} />
            <ModelCalls run={followed.run} prompts={followed.prompts} />
          </>
        ) : (
          <p className="text-xs text-muted-foreground">{W.loadingTrace}</p>
        )}
      </section>
    </aside>
  );
}

/** Code's verdict, why it is not ✓, its checks; a turn with no answer, why it ended. */
function Verdict({ turn, score }: { turn: Turn; score: AnswerScore | null }) {
  return (
    <section aria-label={W.verdict} className="space-y-1">
      <p className={HEAD}>{W.verdict}</p>
      {score === null ? (
        <p className="text-xs text-muted-foreground">{W.notScored}</p>
      ) : (
        <>
          <VerdictMark verdict={score.verdict} unchecked={score.unchecked} notAnswered={score.not_answered} />
          {score.not_answered && <p className="text-xs text-muted-foreground">{W.notAnswered(C.notAnsweredKind[score.not_answered])}</p>}
          {!score.not_answered && turn.status === "failed" && <p className="text-xs text-bad">{W.failed}</p>}
          {score.reasons.length > 0 && score.verdict !== "pass" && (
            <div>
              <p className="text-[11px] text-muted-foreground">{W.reasons}</p>
              <ul lang="fr" className="list-disc pl-4 text-xs">
                {score.reasons.map((r, i) => (
                  <li key={i}>{r}</li>
                ))}
              </ul>
            </div>
          )}
          <Checks score={score} />
        </>
      )}
      {turn.error && (
        <p className="text-xs whitespace-pre-wrap">
          <span className="text-muted-foreground">{W.error}: </span>
          {turn.error}
        </p>
      )}
    </section>
  );
}

function Checks({ score }: { score: AnswerScore }) {
  if (score.checks.length === 0) return <p className="text-xs text-muted-foreground">{W.noChecks}</p>;
  return (
    <ul aria-label={W.checks} className="space-y-0.5 text-xs">
      {score.checks.map((c, i) => (
        <li key={`${c.name}-${i}`} className="flex gap-1">
          <span aria-hidden className={cn("shrink-0", c.ok === false && "text-bad", c.ok === true && "text-ok")}>
            {c.ok === null ? "?" : c.ok ? "✓" : "✗"}
          </span>
          <span className="font-mono text-muted-foreground">{c.name}</span>
          <span lang="fr" className="min-w-0">
            {c.detail}
          </span>
        </li>
      ))}
    </ul>
  );
}
