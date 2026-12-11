"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useCallback } from "react";
import { benchApi } from "../api";
import { gradingBody, gradingOf, sameGrading, withGrade, type GradeValue } from "./grading";
import { useAutosave, type Autosave } from "./use-autosave";

export type Grading = Autosave<GradeValue> & {
  /** A grade clicked (or its key pressed): saved at once; the current one again clears it. */
  grade: (value: number) => void;
};

/**
 * One answer's grade and comment, one unit (`grading.ts`, `autosave.ts`): every save sends both, one in flight at a
 * time, the latest wins; the session's turns are read again once it lands (the counts, the other pane).
 */
export function useGrading(sessionId: number, answer: { id: number; grade?: number | null; comment?: string | null }): Grading {
  const queryClient = useQueryClient();
  const answerId = answer.id;
  const save = useCallback(
    async (value: GradeValue, init: { keepalive: boolean }) => {
      const saved = await benchApi.grade(sessionId, answerId, gradingBody(value), init);
      void queryClient.invalidateQueries({ queryKey: ["bench", "turns", sessionId] });
      void queryClient.invalidateQueries({ queryKey: ["bench", "sessions"] });
      return gradingOf(saved);
    },
    [sessionId, answerId, queryClient],
  );
  const autosave = useAutosave({ server: gradingOf(answer), save, same: sameGrading });
  const { put, state } = autosave;
  const grade = useCallback((value: number) => put(withGrade(state.draft, value)), [put, state.draft]);
  return { ...autosave, grade };
}
