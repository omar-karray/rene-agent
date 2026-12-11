"use client";

/**
 * The web side of the bench's port (ADR-120): what the system under test draws itself. The bench's components know
 * only the core's shapes; a turn's thread and trace, the facts code read in an answer, a question's test card and the
 * target's own figures over a group of answers are the target's (typed `Record<string, unknown>` by the API), and
 * drawn by its renderer. The console's bench layout provides René's (`app/console/bench/rene/`); a component rendered
 * without one (a test) falls back to the plain renderer below, which shows the raw JSON and the kept answer's text.
 */
import { useQuery } from "@tanstack/react-query";
import { createContext, useContext, useState, type ComponentType, type ReactNode } from "react";
import { benchApi, type Answer, type AnswerScore, type Followed, type QuestionView } from "./api";

/** In conversation, the selected question's turn in the chat's thread (null: not asked there); `tick` moves on each
 * click, so a second click on the same question scrolls to it again. */
export type Jump = { question: string; turn: number | null; tick: number };

/** What the workbench's chat shows, as the workbench chose it. */
export type ChatView = {
  /** The thread: the session's conversation, or the answer in view's (null: none yet). */
  threadId: string | null;
  /** The answer the bench kept, shown when the target's thread is gone (or the target draws no thread). */
  kept: Answer | null;
  /** In a few words: « conversation · 3 turns », « q03 · following ». */
  caption: string | null;
  /** The caption says the chat follows a run. */
  following?: boolean;
  /** Changes when a turn of the thread starts or ends: the thread is read back then. */
  version: string;
  /** Shown while there is no thread. */
  empty: string;
  /** In conversation: where the selected question sits in the thread. */
  jump: Jump | null;
};

export type TargetRenderer = {
  /** The system under test's name, as the pages say it (« René »). */
  name: string;
  /** The chat pane's body: the target's own thread for the view (René: his chat, read-only), with the jump to a turn. */
  Thread: ComponentType<{ view: ChatView }>;
  /** One answer's trace, folded to its summary line until a click (the workbench's question card, Results' panel):
   * read from `GET /console/bench/answers/{id}/trace`. */
  AnswerTrace: ComponentType<{ answerId: number; score?: AnswerScore | null; defaultOpen?: boolean; className?: string }>;
  /** A turn's trace whole, from a `Followed` already read. */
  Trace: ComponentType<{ followed: Followed }>;
  /** What code read in one answer (its figures, cites, refused calls), in a line. */
  AnswerFacts: ComponentType<{ answer?: Answer | null; score: AnswerScore | null }>;
  /** The target's own figures over a group of scored answers (a session's score, a model's column in Results). */
  Summary: ComponentType<{ figures: Record<string, unknown> | null }>;
  /** What a question's right answer calls and is about, as the target reads its set (René: skill, tools, objects). */
  TestCard?: ComponentType<{ question: QuestionView }>;
  /** Its answer checks' names in words (« Why it missed »); a check left out reads by its name. */
  checkLabels?: Readonly<Record<string, string>>;
};

function Json({ value }: { value: unknown }) {
  if (value === null || value === undefined) return null;
  return <pre className="overflow-x-auto rounded-md bg-muted p-2 text-xs">{JSON.stringify(value, null, 2)}</pre>;
}

function PlainThread({ view }: { view: ChatView }) {
  const text = view.kept?.answer ?? view.kept?.error ?? view.empty;
  return <p className="p-4 text-xs whitespace-pre-wrap text-muted-foreground">{text}</p>;
}

function PlainAnswerTrace({ answerId, defaultOpen = false }: { answerId: number; defaultOpen?: boolean }) {
  const [open, setOpen] = useState(defaultOpen);
  const followed = useQuery({ queryKey: ["bench", "trace", answerId], queryFn: () => benchApi.trace(answerId), enabled: open });
  return (
    <div className="text-[11px]">
      <button type="button" className="text-muted-foreground" aria-expanded={open} onClick={() => setOpen(!open)}>
        trace
      </button>
      {open && <Json value={followed.data?.trace} />}
    </div>
  );
}

/** The renderer of a target the bench knows nothing about: its JSON as is. */
export const PLAIN: TargetRenderer = {
  name: "the system under test",
  Thread: PlainThread,
  AnswerTrace: PlainAnswerTrace,
  Trace: ({ followed }) => <Json value={followed.trace} />,
  AnswerFacts: ({ score }) => <Json value={score?.facts && Object.keys(score.facts).length ? score.facts : null} />,
  Summary: ({ figures }) => <Json value={figures} />,
};

const TargetContext = createContext<TargetRenderer>(PLAIN);

export function TargetProvider({ renderer, children }: { renderer: TargetRenderer; children: ReactNode }) {
  return <TargetContext.Provider value={renderer}>{children}</TargetContext.Provider>;
}

export function useTarget(): TargetRenderer {
  return useContext(TargetContext);
}
