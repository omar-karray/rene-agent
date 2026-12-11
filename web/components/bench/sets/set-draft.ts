/**
 * « Edit set »'s draft (owner, 2026-12-11, round 4): the set as the PO changes it in the modal, then sent once
 * (`PUT /console/question-sets/sets/{set}`). Each question keeps every field the API served (so it goes back whole),
 * its text and its expected facts held as the two text fields (`expected-text.ts`) until Save reads them back. Pure.
 */
import { citesText, figuresText, parseExpected } from "./expected-text";
import type { QuestionSet, SetEdit, SetQuestion } from "./api";

/** A question as the modal edits it. */
export type DraftQuestion = { question: SetQuestion; text: string; figures: string; cites: string };
export type SetDraft = { title: string; folder: string | null; questions: DraftQuestion[] };

/** The angle of a question the PO writes (no generator angle): the set format's word for it. */
export const CUSTOM_ANGLE = "custom";

export function draftOf(qs: QuestionSet, folder: string | null): SetDraft {
  return {
    title: qs.title ?? "",
    folder,
    questions: qs.questions.map((q) => ({ question: q, text: q.text, figures: figuresText(q.expected), cites: citesText(q.expected) })),
  };
}

/** The question moved one place up (-1) or down (1); at an end, unchanged. */
export function moved<T>(items: readonly T[], index: number, step: -1 | 1): T[] {
  const to = index + step;
  if (to < 0 || to >= items.length) return [...items];
  const out = [...items];
  [out[index], out[to]] = [out[to], out[index]];
  return out;
}

/** The next free id in the set's own form (`q07` after `q06`), never one in use. */
export function nextId(questions: readonly { question: SetQuestion }[]): string {
  const taken = new Set(questions.map((q) => q.question.id));
  let n = questions.length + 1;
  while (taken.has(`q${String(n).padStart(2, "0")}`)) n += 1;
  return `q${String(n).padStart(2, "0")}`;
}

/** A question the PO writes: no binding, no tool judged (a tool named nowhere), what it expects left empty. */
export function newQuestion(id: string, text: string, layer: string, follows: string | null): DraftQuestion {
  const question: SetQuestion = {
    id,
    layer,
    question: text,
    bind: {},
    tools: [],
    angle: CUSTOM_ANGLE,
    text,
    expected: { figures: [], cites: [], decoys: [] },
    refs: [],
    follows,
    conversation: follows !== null,
    tool_check: false,
  };
  return { question, text, figures: "", cites: "" };
}

/** The draft as the API takes it; throws `ExpectedError` for an expected line it cannot read. */
export function editOf(draft: SetDraft): SetEdit {
  const title = draft.title.trim().replace(/\s+/g, " ");
  return {
    title: title || null,
    folder: draft.folder,
    questions: draft.questions.map((d) => ({
      ...d.question,
      text: d.text,
      expected: parseExpected(d.figures, d.cites, d.question.expected.decoys ?? []),
    })),
  };
}

/** Whether the draft differs from the set as served (Save says « Nothing changed » otherwise). */
export function changed(draft: SetDraft, qs: QuestionSet, folder: string | null): boolean {
  return JSON.stringify(draft) !== JSON.stringify(draftOf(qs, folder));
}
