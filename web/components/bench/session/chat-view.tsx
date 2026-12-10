"use client";

/**
 * The Session page's centre: the session's turns as the app's chat shows them. In conversation mode, each thread in
 * the order it opened, its turns following one another; asked alone, each question its own short exchange. The page
 * polls while the session runs, so turns appear here as they start and fill in as they end.
 */
import type { BenchMode, Grade, Turn } from "../api";
import { BENCH } from "../dictionary";
import { exchanges } from "./chat-model";
import { TurnCard } from "./turn-card";

const W = BENCH.session.chat;

export function ChatView({
  turns,
  mode,
  scale,
  openAnswer,
  onOpen,
}: {
  turns: Turn[];
  mode: BenchMode;
  scale: Grade[];
  openAnswer: number | null;
  onOpen: (answerId: number) => void;
}) {
  if (turns.length === 0) return <p className="py-8 text-center text-sm text-muted-foreground">{W.empty}</p>;
  const shown = exchanges(turns, mode);
  return (
    <div className="min-w-0 space-y-4">
      {mode === "alone" && <p className="text-xs text-muted-foreground">{W.alone}</p>}
      {shown.map((x) => (
        <section key={x.key} aria-label={x.kind === "thread" ? W.thread(x.number, x.turns.length) : x.turns[0].question_id} className="space-y-2">
          {x.kind === "thread" && (
            <h3 className="text-xs font-medium text-muted-foreground">
              {W.thread(x.number, x.turns.length)}
              {x.turns[0].thread_id && <span className="ml-1.5 font-mono font-normal">{x.turns[0].thread_id}</span>}
            </h3>
          )}
          {x.turns.map((t) => (
            <TurnCard key={t.id} turn={t} scale={scale} open={openAnswer === t.id} onOpen={onOpen} />
          ))}
        </section>
      ))}
    </div>
  );
}
