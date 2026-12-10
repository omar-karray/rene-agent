"use client";

/**
 * The Session page's left column: the set's questions in order, each with where it stands now (queued, running, its
 * attempts or not asked), code's verdict on its latest answer and the PO's grade. A click opens its latest turn
 * beside the chat; the question open is marked.
 */
import { cn } from "@/lib/utils";
import type { AnswerScore, Grade, QuestionView } from "../api";
import { BENCH } from "../dictionary";
import { GradeMark, VerdictMark } from "../marks";

const W = BENCH.session.questions;

export function QuestionList({
  questions,
  scores,
  scale,
  openQuestion,
  onOpen,
}: {
  questions: QuestionView[];
  /** Code's verdict on each question's latest answer, by question id. */
  scores: Record<string, AnswerScore | null>;
  scale: Grade[];
  openQuestion: string | null;
  onOpen: (questionId: string) => void;
}) {
  return (
    <section aria-label={W.title} className="min-w-0 space-y-1">
      <h2 className="text-xs font-medium text-muted-foreground">{W.title}</h2>
      <ol className="space-y-0.5">
        {questions.map((q) => (
          <li key={q.id}>
            <button
              type="button"
              onClick={() => onOpen(q.id)}
              aria-current={openQuestion === q.id ? "true" : undefined}
              className={cn(
                "w-full rounded-md px-2 py-1.5 text-left text-xs outline-none hover:bg-muted focus-visible:ring-2 focus-visible:ring-ring/50",
                openQuestion === q.id && "bg-muted",
              )}
            >
              <span className="flex items-center gap-1.5">
                <span className="font-mono text-muted-foreground">{q.id}</span>
                <QuestionState question={q} />
                <span className="ml-auto flex items-center gap-1">
                  <VerdictMark
                    verdict={scores[q.id]?.verdict}
                    unchecked={scores[q.id]?.unchecked}
                    notAnswered={scores[q.id]?.not_answered}
                  />
                  <GradeMark grade={q.latest?.grade} scale={scale} />
                </span>
              </span>
              <span lang="fr" className="mt-0.5 line-clamp-2 block">
                {q.text}
              </span>
              <QuestionTags question={q} />
            </button>
          </li>
        ))}
      </ol>
    </section>
  );
}

function QuestionState({ question }: { question: QuestionView }) {
  if (question.pending === "running") return <span className="text-sky-600 dark:text-sky-400">{W.running}</span>;
  if (question.pending === "queued") return <span className="text-muted-foreground">{W.queued}</span>;
  return <span className="text-muted-foreground">{question.attempts ? W.attempts(question.attempts) : W.notAsked}</span>;
}

function QuestionTags({ question }: { question: QuestionView }) {
  const tags = [
    question.edited && W.edited,
    question.writes && W.writes,
    question.follows && W.follows(question.follows),
    question.fresh && W.fresh,
  ].filter((t): t is string => Boolean(t));
  if (!tags.length) return null;
  return <span className="mt-0.5 block text-[10px] text-muted-foreground">{tags.join(" · ")}</span>;
}
