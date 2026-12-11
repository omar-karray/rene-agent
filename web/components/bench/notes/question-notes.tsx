"use client";

import { useQueryClient } from "@tanstack/react-query";
import { Undo2 } from "lucide-react";
import { useCallback, type ReactNode } from "react";
import { GenBlock } from "@/components/generated";
import { actionTitle } from "@/lib/account";
import { cn } from "@/lib/utils";
import { useCanAct } from "@/app/console/_components/can-act";
import { benchApi } from "../api";
import { BENCH } from "../dictionary";
import { saveKeys } from "../grading/comment-field";
import { SaveMark } from "../grading/save-mark";
import { useAutosave } from "../grading/use-autosave";
import { edited, notesBody, notesFromServer, notesOf, sameNotes, type NotesValue } from "./notes";

const W = BENCH.workbench.notes;
const FIELD =
  "w-full resize-none field-sizing-content rounded-md border bg-background px-2 py-1.5 text-xs outline-none placeholder:text-muted-foreground focus-visible:ring-2 focus-visible:ring-ring/50";

type NotedQuestion = { id: string; set_text: string; text: string; po_expected: string | null; observation: string | null };

/**
 * A question's notes, in the question's side panel (TC.15; owner, 2026-12-11): its text (the generator's words, amber,
 * until the PO edits them; « back to the set's text »), then what code expects, then the PO's expected answer and
 * observation, one under the other (the panel is narrow). One unit,
 * saved by the bench's machinery (`grading/autosave.ts`): on blur, after a pause, on Cmd/Ctrl+Enter, flushed when the
 * page hides; Esc reverts; where the save stands beside it. The notes go to every session the panes show, so a launch
 * from either sends the same text.
 */
export function QuestionNotes({
  sessions,
  question,
  codeExpects,
}: {
  /** The sessions the panes show: each holds the notes (the first one's answer is read back). */
  sessions: number[];
  question: NotedQuestion;
  /** What code expects of the question (the target's test card and the expected facts), on the left. */
  codeExpects: ReactNode;
}) {
  const queryClient = useQueryClient();
  const canAct = useCanAct();
  const key = sessions.join(",");
  const save = useCallback(
    async (value: NotesValue, init: { keepalive: boolean }) => {
      const body = notesBody(value, question.set_text);
      const saved = await Promise.all(key.split(",").map((id) => benchApi.notes(Number(id), question.id, body, init)));
      for (const id of key.split(",")) void queryClient.invalidateQueries({ queryKey: ["bench", "session", Number(id)] });
      return notesFromServer(saved[0], question.set_text);
    },
    [key, question.id, question.set_text, queryClient],
  );
  const notes = useAutosave({ server: notesOf(question), save, same: sameNotes });
  const { draft } = notes.state;
  const field = (name: keyof NotesValue) => ({
    value: draft[name],
    readOnly: !canAct,
    title: actionTitle(canAct, W.hint),
    onChange: (e: { target: { value: string } }) => notes.edit({ ...draft, [name]: e.target.value }),
    onBlur: notes.commit,
    onKeyDown: saveKeys(notes.commit, notes.revert),
    onClick: (e: { stopPropagation: () => void }) => e.stopPropagation(),
  });
  const isEdited = edited(draft, question.set_text);

  return (
    <>
      <GenBlock className={cn(isEdited && "border-foreground/30")}>
        <textarea
          lang="fr"
          rows={1}
          maxLength={2000}
          aria-label={W.question(question.id)}
          className={cn(FIELD, "border-transparent px-0 text-sm hover:border-border focus-visible:border-border focus-visible:px-2")}
          {...field("text")}
        />
        <span className="mt-0.5 flex items-center gap-2">
          {isEdited && canAct && (
            <button
              type="button"
              className="inline-flex items-center gap-1 text-[11px] text-muted-foreground hover:text-foreground"
              onClick={(e) => {
                e.stopPropagation();
                notes.put({ ...draft, text: question.set_text });
              }}
            >
              <Undo2 className="size-3" aria-hidden /> {W.backToSet}
            </button>
          )}
          <SaveMark status={notes.state.status} error={notes.state.error} onRetry={notes.commit} />
        </span>
      </GenBlock>

      <div className="space-y-1">
        <p className="text-[11px] tracking-wide text-muted-foreground uppercase">{W.codeExpects}</p>
        {codeExpects}
      </div>
      <div className="space-y-1">
        <p className="text-[11px] tracking-wide text-muted-foreground uppercase">{W.yourNotes}</p>
        <div className="space-y-1.5">
          <textarea lang="fr" rows={1} placeholder={W.expected} aria-label={W.expectedFor(question.id)} className={FIELD} {...field("expected")} />
          <textarea
            lang="fr"
            rows={1}
            placeholder={W.observation}
            aria-label={W.observationOn(question.id)}
            className={FIELD}
            {...field("observation")}
          />
        </div>
      </div>
    </>
  );
}
