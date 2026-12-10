/**
 * What the side panel opens on, in place (never another page): one answer (a failed check's answer in « Why it
 * missed »), or a comparison's group, focused on a question when one was clicked.
 */
export type OpenAnswer = {
  kind: "answer";
  answerId: number;
  sessionId: number;
  questionId: string;
  /** The session's name, as the selection names it; its id when it does not. */
  session: string;
  /** The area (the set) it answers. */
  area: string;
};
export type OpenGroup = { kind: "group"; group: string; focus: string | null };
export type PanelOpen = OpenAnswer | OpenGroup;
