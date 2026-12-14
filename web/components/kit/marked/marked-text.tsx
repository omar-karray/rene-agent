import { useMemo } from "react";
import { markedRuns, type Run, type RunBy } from "./runs";

/*
 * A text two writers share, read-only (the marked field's twin, ADR-127 rule 5): the agent's words in its violet, the
 * words a person wrote on their band (`po-subtle`, the text in the normal foreground), the agent's removed words
 * struck when asked (an open edit's preview). The runs come from code (`runs.ts`), the words for screen readers from
 * the caller (`MarkedWords`): a person's run is a `<mark>` said « added by you … end ».
 */

/** What a screen reader says around the runs, in the caller's language. */
export type MarkedWords = {
  /** Before a person's run: « ajouté par vous ». */
  added: string;
  /** After it: « fin ». */
  end: string;
  /** Before a removed run (shown only while the text is being edited): « retiré ». */
  removed: string;
};

/** Each writer's look, shared by the field (marked-edit.tsx draws the same runs into its editable text). */
export const RUN_CLASS: Record<RunBy, string> = {
  agent: "text-ai",
  person: "rounded-[3px] bg-po-subtle px-0.5 text-foreground [-webkit-box-decoration-break:clone] [box-decoration-break:clone]",
  deleted: "text-ai/55 line-through decoration-ai/55",
};

/**
 * A run as drawn: a person's or a removed run hands its edge spaces to plain pieces (`edge`), so its band or its strike
 * starts and ends on a word, and a band never carries a lone space onto the next line. The text is unchanged.
 */
export type Piece = { by: RunBy; text: string; edge: boolean };

export function pieces(runs: readonly Run[]): Piece[] {
  return runs.flatMap((run): Piece[] => {
    const [, lead, core, trail] = /^(\s*)([\s\S]*?)(\s*)$/.exec(run.text) ?? ["", "", run.text, ""];
    if (run.by === "agent" || core === "") return [{ by: run.by, text: run.text, edge: run.by !== "agent" }];
    return [
      { by: run.by, text: lead, edge: true },
      { by: run.by, text: core, edge: false },
      { by: run.by, text: trail, edge: true },
    ].filter((piece) => piece.text !== "");
  });
}

export function MarkedText({
  base,
  value,
  words,
  showDeleted = false,
  agentClassName = RUN_CLASS.agent,
  className,
  lang,
}: {
  /** The agent's last words. */
  base: string;
  /** The words shown now. */
  value: string;
  words: MarkedWords;
  /** The agent's removed words, struck (an edit under way); hidden by default: saved, they are gone. */
  showDeleted?: boolean;
  /** The agent's words' ink: its violet by default; a screen that shows them in the text's own ink passes "". */
  agentClassName?: string;
  className?: string;
  lang?: string;
}) {
  const runs = useMemo(() => markedRuns(base, value), [base, value]);
  return (
    <span data-slot="marked-text" lang={lang} className={className}>
      {pieces(runs).map((piece, i) => {
        if (piece.by === "deleted" && !showDeleted) return null;
        if (piece.edge) return <span key={i}>{piece.text}</span>;
        if (piece.by === "person")
          return (
            <mark key={i} data-by="person" className={RUN_CLASS.person}>
              <span className="sr-only">{words.added} </span>
              {piece.text}
              <span className="sr-only"> {words.end}</span>
            </mark>
          );
        if (piece.by === "deleted")
          return (
            <del key={i} data-by="deleted" className={RUN_CLASS.deleted}>
              <span className="sr-only">{words.removed} </span>
              {piece.text}
            </del>
          );
        return (
          <span key={i} data-by="agent" className={agentClassName || undefined}>
            {piece.text}
          </span>
        );
      })}
    </span>
  );
}
