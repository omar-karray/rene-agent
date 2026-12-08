"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Plus, Save, Trash2 } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";
import { LAYER_LABEL, questionSetsApi, type ExpectedFacts, type QuestionSet, type SetQuestion } from "./api";

/*
 * « Edit questions » on a set the owner may change (a copy, TC.32, ADR-094; never the lead's): a question's words and
 * what a right answer states and cites, a question added or removed. Each change is saved at once by the API
 * (`api/app/bench/editing.py`), which checks the expected facts as code reads them and says plainly what it refuses.
 * The expected facts are written one per line: « label = value » for a figure, « type ids | label » for a cite.
 */

const FIELD = "min-h-0 font-mono text-xs field-sizing-content";

export function figuresText(expected: ExpectedFacts): string {
  return expected.figures.map((f) => `${f.label} = ${f.value}`).join("\n");
}

export function citesText(expected: ExpectedFacts): string {
  return expected.cites.map((c) => `${c.type} ${c.ids.join(", ")} | ${c.label}`).join("\n");
}

const lines = (text: string) =>
  text
    .split("\n")
    .map((l) => l.trim())
    .filter(Boolean);

/** The two fields read back into expected facts; the decoys (code's, an identity question's) are kept. Throws on a line
 * it cannot read; the API checks the rest (a number, a citable type). */
export function parseExpected(figures: string, cites: string, decoys: string[] = []): ExpectedFacts {
  return {
    figures: lines(figures).map((line) => {
      const at = line.lastIndexOf("=");
      if (at < 1) throw new Error(`figure « ${line} »: write label = value`);
      return { label: line.slice(0, at).trim(), value: line.slice(at + 1).trim() };
    }),
    cites: lines(cites).map((line) => {
      const [head, ...rest] = line.split("|");
      const [type, ...ids] = head.trim().split(/[\s,]+/).filter(Boolean);
      if (!type || rest.length === 0) throw new Error(`cite « ${line} »: write type ids | label`);
      const numbers = ids.map(Number);
      if (numbers.some((n) => !Number.isInteger(n))) throw new Error(`cite « ${line} »: ids are numbers`);
      return { type, ids: numbers, label: rest.join("|").trim() };
    }),
    decoys,
  };
}

function QuestionEditor({ setId, question, onChanged }: { setId: string; question: SetQuestion; onChanged: () => void }) {
  const [text, setText] = useState(question.text);
  const [figures, setFigures] = useState(figuresText(question.expected));
  const [cites, setCites] = useState(citesText(question.expected));
  const save = useMutation({
    mutationFn: () =>
      questionSetsApi.editQuestion(setId, question.id, { text, expected: parseExpected(figures, cites, question.expected.decoys) }),
    onSuccess: onChanged,
  });
  const remove = useMutation({ mutationFn: () => questionSetsApi.removeQuestion(setId, question.id), onSuccess: onChanged });
  const error = save.error ?? remove.error;
  return (
    <li className="space-y-1.5 rounded-lg border p-2">
      <p className="flex items-center gap-2 text-xs text-muted-foreground">
        <span className="font-mono text-foreground">{question.id}</span>
        {LAYER_LABEL[question.layer]}
        {question.follows && <span>follows {question.follows}</span>}
        <span className="ml-auto flex gap-1">
          <Button size="xs" variant="outline" disabled={save.isPending} onClick={() => save.mutate()}>
            <Save aria-hidden /> Save
          </Button>
          <Button size="xs" variant="ghost" aria-label={`Remove ${question.id}`} disabled={remove.isPending} onClick={() => remove.mutate()}>
            <Trash2 aria-hidden />
          </Button>
        </span>
      </p>
      <Textarea lang="fr" value={text} onChange={(e) => setText(e.target.value)} aria-label={`${question.id}: the question`} className="min-h-0 text-sm field-sizing-content" />
      <div className="grid gap-2 sm:grid-cols-2">
        <Textarea
          value={figures}
          onChange={(e) => setFigures(e.target.value)}
          aria-label={`${question.id}: expected figures`}
          placeholder="figures: label = value"
          className={FIELD}
        />
        <Textarea
          value={cites}
          onChange={(e) => setCites(e.target.value)}
          aria-label={`${question.id}: expected cites`}
          placeholder="cites: type ids | label"
          className={FIELD}
        />
      </div>
      {error && <p className="text-xs text-bad">{error.message}</p>}
    </li>
  );
}

function NewQuestionForm({ qs, onChanged }: { qs: QuestionSet; onChanged: () => void }) {
  const [text, setText] = useState("");
  const [follows, setFollows] = useState("");
  const add = useMutation({
    mutationFn: () => questionSetsApi.addQuestion(qs.set, { text, follows: follows || null }),
    onSuccess: () => {
      setText("");
      setFollows("");
      onChanged();
    },
  });
  return (
    <div className="space-y-1.5 rounded-lg border border-dashed p-2">
      <Textarea lang="fr" value={text} onChange={(e) => setText(e.target.value)} aria-label="A new question" placeholder="A new question" className="min-h-0 text-sm field-sizing-content" />
      <div className="flex items-center gap-2 text-xs">
        <label className="flex items-center gap-1.5 text-muted-foreground">
          follows
          <select className="h-7 rounded-md border bg-background px-2 font-mono text-xs" value={follows} onChange={(e) => setFollows(e.target.value)}>
            <option value="">nothing: asked alone</option>
            {qs.questions.map((q) => (
              <option key={q.id} value={q.id}>
                {q.id}
              </option>
            ))}
          </select>
        </label>
        <Button size="xs" className="ml-auto" disabled={!text.trim() || add.isPending} onClick={() => add.mutate()}>
          <Plus aria-hidden /> Add question
        </Button>
      </div>
      {add.error && <p className="text-xs text-bad">{add.error.message}</p>}
    </div>
  );
}

export function SetEditDialog({ qs, open, onOpenChange }: { qs: QuestionSet; open: boolean; onOpenChange: (open: boolean) => void }) {
  const queryClient = useQueryClient();
  const changed = () => {
    void queryClient.invalidateQueries({ queryKey: ["question-sets"] });
    void queryClient.invalidateQueries({ queryKey: ["bench"] });
  };
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent closeLabel="Close" className="max-h-[85dvh] overflow-y-auto sm:max-w-3xl">
        <DialogHeader>
          <DialogTitle>Edit the questions of {qs.title ?? qs.set}</DialogTitle>
          <DialogDescription>
            A question&apos;s words become literal once edited. Expected figures one per line as <code className="font-mono">label = value</code>,
            cites as <code className="font-mono">type ids | label</code> (a module by its name alone). A question with no tool named is
            scored on its figures and cites only. Its sessions are scored on the set as it is now.
          </DialogDescription>
        </DialogHeader>
        <ol className="space-y-2">
          {qs.questions.map((q) => (
            <QuestionEditor key={`${q.id}:${q.text}`} setId={qs.set} question={q} onChanged={changed} />
          ))}
        </ol>
        <NewQuestionForm qs={qs} onChanged={changed} />
      </DialogContent>
    </Dialog>
  );
}
