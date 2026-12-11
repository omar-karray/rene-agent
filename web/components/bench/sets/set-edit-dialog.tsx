"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowDown, ArrowUp, Copy, LoaderCircle, Lock, Plus, Save, Trash2 } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { useCanAct } from "@/app/console/_components/can-act";
import { READ_ONLY_TITLE } from "@/lib/account";
import { BENCH } from "../dictionary";
import { SETS_KEY, setName, setsApi, TITLE_CHARS, type Folder, type QuestionSet, type SetSummary } from "./api";
import { FolderSelect } from "./folders";
import { useDuplicate } from "./set-menu";
import { changed, draftOf, editOf, moved, newQuestion, nextId, type DraftQuestion, type SetDraft } from "./set-draft";
import { ActionHint } from "../action-hint";

/*
 * « Edit set » (owner, 2026-12-11, round 4), a modal on any set of the list: its name, its folder, its questions
 * (words, layer, what a right answer states and cites; reordered, removed, added), then Save once: the API checks the
 * set whole (the format, then the system under test's words) and writes it in one step, or says plainly why not, here.
 * The lead's sets open read-only with « Duplicate to edit »; a set from a conversation keeps its questions (its
 * messages) and takes a name and a folder only. How the set was made (the system under test's `details`) folds at the
 * foot. The expected facts are written one per line: « label = value » for a figure, « type ids | label » for a cite.
 */

const W = BENCH.sets.edit;
const FIELD = "min-h-0 font-mono text-xs field-sizing-content";

/** A layer a question may take, as the system under test names it. */
export type LayerOption = { id: string; label: string };

function LayerSelect({ id, value, layers, onChange, disabled }: { id: string; value: string; layers: LayerOption[]; onChange: (v: string) => void; disabled: boolean }) {
  const options = layers.some((l) => l.id === value) ? layers : [{ id: value, label: value }, ...layers];
  return (
    <Select value={value} onValueChange={onChange} disabled={disabled}>
      <SelectTrigger size="sm" aria-label={W.layer(id)} className="h-6 min-w-28 text-[11px]">
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        {options.map((l) => (
          <SelectItem key={l.id} value={l.id} className="text-xs">
            {l.label}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

function QuestionRow({
  d,
  index,
  count,
  layers,
  locked,
  onChange,
  onMove,
  onRemove,
}: {
  d: DraftQuestion;
  index: number;
  count: number;
  layers: LayerOption[];
  locked: boolean;
  onChange: (d: DraftQuestion) => void;
  onMove: (step: -1 | 1) => void;
  onRemove: () => void;
}) {
  const id = d.question.id;
  return (
    <li className="space-y-1.5 rounded-lg border p-2">
      <div className="flex items-center gap-2 text-xs text-muted-foreground">
        <span className="font-mono text-foreground">{id}</span>
        <LayerSelect id={id} value={d.question.layer} layers={layers} disabled={locked} onChange={(layer) => onChange({ ...d, question: { ...d.question, layer } })} />
        {d.question.follows && <span>{W.follows(d.question.follows)}</span>}
        <span className="ml-auto flex gap-0.5">
          <ActionHint hint={W.up(id)} wrap>
            <Button size="icon-xs" variant="ghost" aria-label={W.up(id)} disabled={locked || index === 0} onClick={() => onMove(-1)}>
              <ArrowUp aria-hidden />
            </Button>
          </ActionHint>
          <ActionHint hint={W.down(id)} wrap>
            <Button size="icon-xs" variant="ghost" aria-label={W.down(id)} disabled={locked || index === count - 1} onClick={() => onMove(1)}>
              <ArrowDown aria-hidden />
            </Button>
          </ActionHint>
          <ActionHint hint={W.remove(id)} wrap>
            <Button size="icon-xs" variant="ghost" aria-label={W.remove(id)} disabled={locked || count === 1} onClick={onRemove}>
              <Trash2 aria-hidden />
            </Button>
          </ActionHint>
        </span>
      </div>
      <Textarea
        lang="fr"
        value={d.text}
        readOnly={locked}
        onChange={(e) => onChange({ ...d, text: e.target.value })}
        aria-label={W.question(id)}
        className="min-h-0 text-sm field-sizing-content"
      />
      <div className="grid gap-2 sm:grid-cols-2">
        <Textarea
          value={d.figures}
          readOnly={locked}
          onChange={(e) => onChange({ ...d, figures: e.target.value })}
          aria-label={W.figures(id)}
          placeholder={W.figuresPlaceholder}
          className={FIELD}
        />
        <Textarea
          value={d.cites}
          readOnly={locked}
          onChange={(e) => onChange({ ...d, cites: e.target.value })}
          aria-label={W.cites(id)}
          placeholder={W.citesPlaceholder}
          className={FIELD}
        />
      </div>
    </li>
  );
}

function NewQuestionForm({ draft, layers, onAdd }: { draft: SetDraft; layers: LayerOption[]; onAdd: (d: DraftQuestion) => void }) {
  const [text, setText] = useState("");
  const [layer, setLayer] = useState(layers[0]?.id ?? draft.questions[0]?.question.layer ?? "objects");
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
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <LayerSelect id={W.newQuestion} value={layer} layers={layers} disabled={false} onChange={setLayer} />
        <label className="flex items-center gap-1.5 text-muted-foreground">
          {W.followsLabel}
          <select className="h-7 rounded-md border bg-background px-2 font-mono text-xs" value={follows} onChange={(e) => setFollows(e.target.value)}>
            <option value="">{W.alone}</option>
            {draft.questions.map((q) => (
              <option key={q.question.id} value={q.question.id}>
                {q.question.id}
              </option>
            ))}
          </select>
        </label>
        <Button
          size="xs"
          variant="outline"
          className="ml-auto"
          disabled={!text.trim()}
          onClick={() => {
            onAdd(newQuestion(nextId(draft.questions), text.trim(), layer, follows || null));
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

function EditForm({
  qs,
  summary,
  folders,
  layers,
  details,
  onDone,
  onDuplicated,
}: {
  qs: QuestionSet;
  summary: SetSummary | undefined;
  folders: Folder[];
  layers: LayerOption[];
  details?: ReactNode;
  onDone: () => void;
  onDuplicated: (copy: SetSummary) => void;
}) {
  const queryClient = useQueryClient();
  const canAct = useCanAct();
  const folder = summary?.folder ?? null;
  const [draft, setDraft] = useState<SetDraft>(() => draftOf(qs, folder));
  const [error, setError] = useState<string | null>(null);
  const lead = summary?.read_only ?? false;
  const conversation = Boolean(qs.from_thread);
  const locked = lead || !canAct;
  const questionsLocked = locked || conversation;
  const duplicate = useDuplicate(qs.set, onDuplicated);
  const save = useMutation({
    mutationFn: () => setsApi.save(qs.set, editOf(draft)),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: SETS_KEY });
      void queryClient.invalidateQueries({ queryKey: ["bench"] });
      onDone();
    },
    onError: (e) => setError(e.message),
  });
  const dirty = changed(draft, qs, folder);
  const setQuestions = (questions: DraftQuestion[]) => {
    setDraft({ ...draft, questions });
    setError(null);
  };
  const submit = () => {
    try {
      editOf(draft);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      return;
    }
    save.mutate();
  };
  return (
    <>
      {lead && (
        <p className="flex items-center gap-2 rounded-md border bg-muted/40 px-3 py-2 text-xs text-muted-foreground">
          <Lock aria-hidden className="size-3.5 shrink-0" /> {W.readOnly}
          <ActionHint hint={!canAct ? READ_ONLY_TITLE : undefined} wrap>
            <Button size="xs" variant="outline" className="ml-auto" disabled={!canAct || duplicate.isPending} onClick={() => duplicate.mutate()}>
              {duplicate.isPending ? <LoaderCircle className="animate-spin" aria-hidden /> : <Copy aria-hidden />} {W.duplicate}
            </Button>
          </ActionHint>
        </p>
      )}
      {conversation && !lead && <p className="text-xs text-muted-foreground">{W.conversation}</p>}
      <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_auto]">
        <label className="space-y-1 text-xs text-muted-foreground">
          {W.name}
          <Input
            lang="fr"
            value={draft.title}
            maxLength={TITLE_CHARS}
            readOnly={locked}
            placeholder={W.namePlaceholder}
            onChange={(e) => setDraft({ ...draft, title: e.target.value })}
            className="h-8 text-sm text-foreground"
          />
        </label>
        <div className="space-y-1 text-xs text-muted-foreground">
          {W.folder}
          <FolderSelect folders={folders} value={draft.folder} disabled={locked} onChange={(f) => setDraft({ ...draft, folder: f })} />
        </div>
      </div>
      <p className="text-[11px] tracking-wide text-muted-foreground uppercase">{W.questions(draft.questions.length)}</p>
      <ol className="space-y-2">
        {draft.questions.map((d, i) => (
          <QuestionRow
            key={d.question.id}
            d={d}
            index={i}
            count={draft.questions.length}
            layers={layers}
            locked={questionsLocked}
            onChange={(next) => setQuestions(draft.questions.map((x, j) => (j === i ? next : x)))}
            onMove={(step) => setQuestions(moved(draft.questions, i, step))}
            onRemove={() => setQuestions(draft.questions.filter((_, j) => j !== i))}
          />
        ))}
      </ol>
      {!questionsLocked && <NewQuestionForm draft={draft} layers={layers} onAdd={(d) => setQuestions([...draft.questions, d])} />}
      {details && (
        <details className="rounded-lg border px-3 py-2 text-xs">
          <summary className="cursor-pointer text-muted-foreground">{W.made}</summary>
          <div className="pt-2">{details}</div>
        </details>
      )}
      {(error || duplicate.error) && (
        <div role="alert" className="space-y-1 text-xs text-bad">
          <p>{W.refused}</p>
          <pre className="max-h-32 overflow-auto font-mono whitespace-pre-wrap">{error ?? duplicate.error?.message}</pre>
        </div>
      )}
      <DialogFooter>
        <Button variant="outline" onClick={onDone}>
          {BENCH.sets.cancel}
        </Button>
        {!lead && (
          <ActionHint hint={!canAct ? READ_ONLY_TITLE : !dirty ? W.unchanged : undefined} wrap>
            <Button disabled={locked || !dirty || save.isPending} onClick={submit}>
              {save.isPending ? <LoaderCircle className="animate-spin" aria-hidden /> : <Save aria-hidden />} {save.isPending ? W.saving : W.save}
            </Button>
          </ActionHint>
        )}
      </DialogFooter>
    </>
  );
}

/** The modal's content: the set, read once, then its form. */
export function SetEditBody({
  setId,
  summary,
  folders,
  layers,
  details,
  onDone,
  onDuplicated,
}: {
  setId: string;
  summary: SetSummary | undefined;
  folders: Folder[];
  layers: LayerOption[];
  details?: ReactNode;
  onDone: () => void;
  onDuplicated: (copy: SetSummary) => void;
}) {
  const qs = useQuery({ queryKey: [...SETS_KEY, "set", setId], queryFn: () => setsApi.set(setId) });
  return (
    <>
      {qs.error && <p className="text-xs text-bad">{qs.error.message}</p>}
      {qs.data ? (
        <EditForm
          key={qs.data.set}
          qs={qs.data}
          summary={summary}
          folders={folders}
          layers={layers}
          details={details}
          onDone={onDone}
          onDuplicated={onDuplicated}
        />
      ) : (
        !qs.error && <Skeleton className="h-48" />
      )}
    </>
  );
}

export function SetEditDialog({
  setId,
  summary,
  folders,
  layers = [],
  details,
  open,
  onOpenChange,
  onDuplicated,
}: {
  setId: string;
  /** The set as the list holds it: read-only, its folder (undefined while the list loads). */
  summary: SetSummary | undefined;
  folders: Folder[];
  layers?: LayerOption[];
  details?: ReactNode;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** « Duplicate to edit » wrote a copy: the card opens it here. */
  onDuplicated: (copy: SetSummary) => void;
}) {
  const name = summary ? setName(summary) : setId;
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent closeLabel={BENCH.sets.close} className="max-h-[88dvh] overflow-y-auto sm:max-w-3xl">
        <DialogHeader>
          <DialogTitle>{summary?.read_only ? W.viewTitle(name) : W.title(name)}</DialogTitle>
          <DialogDescription>{W.description}</DialogDescription>
        </DialogHeader>
        <SetEditBody setId={setId} summary={summary} folders={folders} layers={layers} details={details} onDone={() => onOpenChange(false)} onDuplicated={onDuplicated} />
      </DialogContent>
    </Dialog>
  );
}
