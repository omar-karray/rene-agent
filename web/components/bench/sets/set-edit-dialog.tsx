"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Plus, Save, Trash2 } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";
import { BENCH } from "../dictionary";
import { SETS_KEY, setsApi, type QuestionSet, type SetQuestion } from "./api";
import { citesText, figuresText, parseExpected } from "./expected-text";

/*
 * « Edit questions » on a set the owner may change (a copy, TC.32, ADR-094; never the lead's): a question's words and
 * what a right answer states and cites, a question added or removed. Each change is saved at once by the API, which
 * checks the expected facts as code reads them and says plainly what it refuses. The expected facts are written one
 * per line: « label = value » for a figure, « type ids | label » for a cite (`expected-text.ts`).
 */

const W = BENCH.sets.edit;
const FIELD = "min-h-0 font-mono text-xs field-sizing-content";

/** A layer's name as the system under test says it; its id when it says nothing. */
export type LayerLabel = (layer: string) => string;
const asIs: LayerLabel = (layer) => layer;

function QuestionEditor({
  setId,
  question,
  layerLabel,
  onChanged,
}: {
  setId: string;
  question: SetQuestion;
  layerLabel: LayerLabel;
  onChanged: () => void;
}) {
  const [text, setText] = useState(question.text);
  const [figures, setFigures] = useState(figuresText(question.expected));
  const [cites, setCites] = useState(citesText(question.expected));
  const save = useMutation({
    mutationFn: () =>
      setsApi.editQuestion(setId, question.id, { text, expected: parseExpected(figures, cites, question.expected.decoys ?? []) }),
    onSuccess: onChanged,
  });
  const remove = useMutation({ mutationFn: () => setsApi.removeQuestion(setId, question.id), onSuccess: onChanged });
  const error = save.error ?? remove.error;
  return (
    <li className="space-y-1.5 rounded-lg border p-2">
      <p className="flex items-center gap-2 text-xs text-muted-foreground">
        <span className="font-mono text-foreground">{question.id}</span>
        {layerLabel(question.layer)}
        {question.follows && <span>{W.follows(question.follows)}</span>}
        <span className="ml-auto flex gap-1">
          <Button size="xs" variant="outline" disabled={save.isPending} onClick={() => save.mutate()}>
            <Save aria-hidden /> {W.save}
          </Button>
          <Button size="xs" variant="ghost" aria-label={W.remove(question.id)} disabled={remove.isPending} onClick={() => remove.mutate()}>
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
      {error && <p className="text-xs text-bad">{error.message}</p>}
    </li>
  );
}

function NewQuestionForm({ qs, onChanged }: { qs: QuestionSet; onChanged: () => void }) {
  const [text, setText] = useState("");
  const [follows, setFollows] = useState("");
  const add = useMutation({
    mutationFn: () => setsApi.addQuestion(qs.set, { text, follows: follows || null }),
    onSuccess: () => {
      setText("");
      setFollows("");
      onChanged();
    },
  });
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
        <Button size="xs" className="ml-auto" disabled={!text.trim() || add.isPending} onClick={() => add.mutate()}>
          <Plus aria-hidden /> {W.add}
        </Button>
      </div>
      {add.error && <p className="text-xs text-bad">{add.error.message}</p>}
    </div>
  );
}

export function SetEditDialog({
  qs,
  open,
  onOpenChange,
  layerLabel = asIs,
}: {
  qs: QuestionSet;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  layerLabel?: LayerLabel;
}) {
  const queryClient = useQueryClient();
  const changed = () => {
    void queryClient.invalidateQueries({ queryKey: SETS_KEY });
    void queryClient.invalidateQueries({ queryKey: ["bench"] });
  };
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent closeLabel={BENCH.sets.close} className="max-h-[85dvh] overflow-y-auto sm:max-w-3xl">
        <DialogHeader>
          <DialogTitle>{W.title(qs.title ?? qs.set)}</DialogTitle>
          <DialogDescription>{W.description}</DialogDescription>
        </DialogHeader>
        <ol className="space-y-2">
          {qs.questions.map((q) => (
            <QuestionEditor key={`${q.id}:${q.text}`} setId={qs.set} question={q} layerLabel={layerLabel} onChanged={changed} />
          ))}
        </ol>
        <NewQuestionForm qs={qs} onChanged={changed} />
      </DialogContent>
    </Dialog>
  );
}
