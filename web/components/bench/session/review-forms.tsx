"use client";

/**
 * What the PO writes about a turn, beside code's verdict and never merged into it: the grade (1 to 5) and a comment
 * on the answer; and, on the question, the notes the session keeps (a text edit sent from the next ask, what they
 * expect, an observation). Each form holds its draft until saved; the panel remounts it per turn.
 */
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { actionTitle } from "@/lib/account";
import { READ_ONLY_HOVER } from "@/app/console/_components/can-act";
import type { Grade, Grading, Notes, QuestionView } from "../api";
import { BENCH } from "../dictionary";
import { GradePicker } from "../marks";

const W = BENCH.session.panel;
const LABEL = "text-[10px] tracking-wide text-muted-foreground uppercase";

export function GradeForm({
  grade,
  comment,
  scale,
  canAct,
  saving,
  onSave,
}: {
  grade: number | null | undefined;
  comment: string | null | undefined;
  scale: Grade[];
  canAct: boolean;
  saving: boolean;
  onSave: (grading: Grading) => void;
}) {
  const [draft, setDraft] = useState(comment ?? "");
  const [value, setValue] = useState<number | null>(grade ?? null);
  return (
    <section aria-label={W.grade} className="space-y-1.5">
      <p className={LABEL}>{W.grade}</p>
      <GradePicker value={value} scale={scale} disabled={!canAct} onChange={setValue} />
      <Textarea
        aria-label={W.comment}
        placeholder={W.commentPlaceholder}
        value={draft}
        disabled={!canAct}
        onChange={(e) => setDraft(e.target.value)}
        className="min-h-14 text-sm"
      />
      <Button
        size="sm"
        disabled={!canAct || saving}
        title={actionTitle(canAct)}
        className={READ_ONLY_HOVER}
        onClick={() => onSave({ grade: value, comment: draft })}
      >
        {W.saveGrade}
      </Button>
    </section>
  );
}

export function NotesForm({
  question,
  canAct,
  saving,
  onSave,
}: {
  question: QuestionView;
  canAct: boolean;
  saving: boolean;
  onSave: (notes: Notes) => void;
}) {
  const [text, setText] = useState(question.edited ? question.text : "");
  const [expected, setExpected] = useState(question.po_expected ?? "");
  const [observation, setObservation] = useState(question.observation ?? "");
  return (
    <section aria-label={W.notes} className="space-y-1.5">
      <p className={LABEL}>{W.notes}</p>
      <label className="block space-y-0.5 text-xs">
        <span className="text-muted-foreground" title={W.textHint}>
          {W.text}
        </span>
        <Input lang="fr" value={text} placeholder={question.set_text} disabled={!canAct} onChange={(e) => setText(e.target.value)} />
      </label>
      <label className="block space-y-0.5 text-xs">
        <span className="text-muted-foreground">{W.poExpected}</span>
        <Textarea value={expected} disabled={!canAct} onChange={(e) => setExpected(e.target.value)} className="min-h-12 text-sm" />
      </label>
      <label className="block space-y-0.5 text-xs">
        <span className="text-muted-foreground">{W.observation}</span>
        <Textarea value={observation} disabled={!canAct} onChange={(e) => setObservation(e.target.value)} className="min-h-12 text-sm" />
      </label>
      <Button
        size="sm"
        variant="outline"
        disabled={!canAct || saving}
        title={actionTitle(canAct)}
        className={READ_ONLY_HOVER}
        onClick={() => onSave({ text, expected, observation })}
      >
        {W.saveNotes}
      </Button>
    </section>
  );
}
