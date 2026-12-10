"use client";

/**
 * The Session page's whole view, pure (data and callbacks in, nothing fetched): the header, the score, then three
 * columns: the set's questions on the left, the chat in the centre, the turn open beside it on the right. The page's
 * container (app/console/bench/[id]/session-page.tsx) feeds it and polls while the session runs.
 */
import type { ReactNode } from "react";
import type { AnswerScore, Followed, Grade, SessionDetail, SessionScore, Turn } from "../api";
import { ChatView } from "./chat-view";
import { QuestionList } from "./question-list";
import { ScoreStrip } from "./score-strip";
import { SessionHeader, type HeaderActions } from "./session-header";
import { TurnPanel, type TurnActions } from "./turn-panel";

export type OpenTurn = {
  turn: Turn;
  followed: Followed | undefined;
  /** Why its question cannot be asked again now, or null. */
  askable: string | null;
  actions: TurnActions;
};

export function SessionLayout({
  detail,
  turns,
  score,
  scale,
  canAct,
  busy,
  exportUrl,
  selection,
  header,
  open,
  onOpenAnswer,
  onOpenQuestion,
}: {
  detail: SessionDetail;
  turns: Turn[];
  score: SessionScore | undefined;
  scale: Grade[];
  canAct: boolean;
  busy: boolean;
  exportUrl: (format: "md" | "json") => string;
  selection: ReactNode;
  header: HeaderActions;
  open: OpenTurn | null;
  onOpenAnswer: (answerId: number) => void;
  onOpenQuestion: (questionId: string) => void;
}) {
  const latest: Record<string, AnswerScore | null> = {};
  for (const s of score?.answers ?? []) latest[s.question_id] = s;
  const question = open ? (detail.questions.find((q) => q.id === open.turn.question_id) ?? null) : null;
  return (
    <div className="space-y-4">
      <SessionHeader detail={detail} exportUrl={exportUrl} canAct={canAct} busy={busy} selection={selection} actions={header} />
      {score && <ScoreStrip score={score} />}
      <div className="grid gap-4 lg:grid-cols-[minmax(0,15rem)_minmax(0,1fr)_minmax(0,24rem)]">
        <QuestionList
          questions={detail.questions}
          scores={latest}
          scale={scale}
          openQuestion={open?.turn.question_id ?? null}
          onOpen={onOpenQuestion}
        />
        <ChatView turns={turns} mode={detail.session.mode} scale={scale} openAnswer={open?.turn.id ?? null} onOpen={onOpenAnswer} />
        <div className="min-w-0">
          {open && (
            <TurnPanel
              key={open.turn.id}
              turn={open.turn}
              question={question}
              followed={open.followed}
              scale={scale}
              canAct={canAct}
              askable={open.askable}
              saving={busy}
              actions={open.actions}
            />
          )}
        </div>
      </div>
    </div>
  );
}
