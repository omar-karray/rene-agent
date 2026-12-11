/** What the PO writes on the bench, and its saving: the grade, the comment, a question's notes (English, ADR-025). */
export const grading = {
  group: "Grade",
  evaluation: "Evaluation",
  gradeButton: (value: number, label: string, current: boolean) =>
    `${value} · ${label}${current ? " (click again to clear)" : ""}`,
  keysHint: "Keys 1 to 5 grade the focused answer; the grade clicked again clears it",
  notAnswered: "Not answered (the turn never got its chance): ask it again, then grade it",
  comment: "comment",
  commentLabel: "Comment on this answer",
  commentHint: "Saved as you pause, on leaving the field or Cmd/Ctrl+Enter; Esc goes back to the saved text",
  saving: "saving…",
  saved: "saved",
  failed: "not saved",
  retry: "retry",
  failedTitle: (error: string) => `Not saved: ${error}. Your text is kept; « retry » sends it again.`,
} as const;
