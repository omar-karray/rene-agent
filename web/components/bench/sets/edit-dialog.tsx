"use client";

import { Plus, Save, Trash2 } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";
import { BENCH } from "../dictionary";
import type { NewQuestion, QuestionEdit, QuestionSet, SetQuestion } from "./api";
import { citesText, ExpectedError, figuresText, parseExpected } from "./expected-text";

const W = BENCH.sets.edit;
const FIELD = "min-h-0 font-mono text-xs field-sizing-content";

/** The edit callbacks the page wires to the API; each change is saved at once, and the list is read again. */
export type EditActions = {
  onSave: (questionId: string, edit: QuestionEdit) => void;
  onRemove: (questionId: string) => void;
  onAdd: (question: NewQuestion) => void;
};

/**
 * « Edit questions » on a set the PO may change (a copy, an import, a generated set; never the lead's nor a
 * conversation's): a question's words and what a right answer states and cites, a question added or removed. The
 * expected facts are written one per line (`expected-text.ts`); a line they cannot read is said here, the rest by the
 * API (`error`).
 */
export function EditDialog({
  qs,
  open,
  onOpenChange,
  pending,
  error,
  actions,
}: {
  qs: QuestionSet;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  pending: boolean;
  error: string | null;
  actions: EditActions;
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent closeLabel={BENCH.sets.close} className="max-h-[85dvh] overflow-y-auto sm:max-w-3xl">
        <DialogHeader>
          <DialogTitle>{W.title(qs.title ?? qs.set)}</DialogTitle>
          <DialogDescription>{W.description}</DialogDescription>
        </DialogHeader>
        {error && (
          <p role="alert" className="text-xs text-bad">
            {error}
          </p>
        )}
        <ol className="space-y-2">
          {qs.questions.map((q) => (
            <QuestionEditor key={`${q.id}:${q.text}`} question={q} pending={pending} actions={actions} />
          ))}
        </ol>
        <NewQuestionForm qs={qs} pending={pending} onAdd={actions.onAdd} />
      </DialogContent>
    </Dialog>
  );
}

function QuestionEditor({ question, pending, actions }: { question: SetQuestion; pending: boolean; actions: EditActions }) {
  const [text, setText] = useState(question.text);
  const [figures, setFigures] = useState(figuresText(question.expected));
  const [cites, setCites] = useState(citesText(question.expected));
  const [unread, setUnread] = useState<string | null>(null);
  const save = () => {
    try {
      actions.onSave(question.id, { text, expected: parseExpected(figures, cites, question.expected.decoys ?? []) });
      setUnread(null);
    } catch (e) {
      if (!(e instanceof ExpectedError)) throw e;
      setUnread(e.message);
    }
  };
  return (
    <li className="space-y-1.5 rounded-lg border p-2">
      <p className="flex items-center gap-2 text-xs text-muted-foreground">
        <span className="font-mono text-foreground">{question.id}</span>
        {question.layer}
        {question.follows && <span>{W.follows(question.follows)}</span>}
        <span className="ml-auto flex gap-1">
          <Button size="xs" variant="outline" disabled={pending} onClick={save}>
            <Save aria-hidden /> {W.save}
          </Button>
          <Button size="xs" variant="ghost" aria-label={W.remove(question.id)} disabled={pending} onClick={() => actions.onRemove(question.id)}>
            <Trash2 aria-hidden />
          </Button>
        </span>
      </p>
      <Textarea
        lang="fr"
        value={text}
        onChange={(e) => setText(e.target.value)}
        aria-label={W.question(question.id)}
        className="min-h-0 text-sm field-sizing-content"
      />
      <div className="grid gap-2 sm:grid-cols-2">
        <Textarea
          value={figures}
          onChange={(e) => setFigures(e.target.value)}
          aria-label={W.figures(question.id)}
          placeholder={W.figuresPlaceholder}
          className={FIELD}
        />
        <Textarea
          value={cites}
          onChange={(e) => setCites(e.target.value)}
          aria-label={W.cites(question.id)}
          placeholder={W.citesPlaceholder}
          className={FIELD}
        />
      </div>
      {unread && <p className="text-xs text-bad">{unread}</p>}
    </li>
  );
}

function NewQuestionForm({ qs, pending, onAdd }: { qs: QuestionSet; pending: boolean; onAdd: (q: NewQuestion) => void }) {
  const [text, setText] = useState("");
  const [follows, setFollows] = useState("");
  return (
    <div className="space-y-1.5 rounded-lg border border-dashed p-2">
      <Textarea
        lang="fr"
        value={text}
        onChange={(e) => setText(e.target.value)}
        aria-label={W.newQuestion}
        placeholder={W.newQuestion}
        className="min-h-0 text-sm field-sizing-content"
      />
      <div className="flex items-center gap-2 text-xs">
        <label className="flex items-center gap-1.5 text-muted-foreground">
          {W.followsLabel}
          <select className="h-7 rounded-md border bg-background px-2 font-mono text-xs" value={follows} onChange={(e) => setFollows(e.target.value)}>
            <option value="">{W.alone}</option>
            {qs.questions.map((q) => (
              <option key={q.id} value={q.id}>
                {q.id}
              </option>
            ))}
          </select>
        </label>
        <Button
          size="xs"
          className="ml-auto"
          disabled={!text.trim() || pending}
          onClick={() => {
            onAdd({ text, follows: follows || null });
            setText("");
            setFollows("");
          }}
        >
          <Plus aria-hidden /> {W.add}
        </Button>
      </div>
    </div>
  );
}
