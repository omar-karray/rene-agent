"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowDown, ArrowUp, Copy, LoaderCircle, Lock, Plus, Save, Trash2 } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { useCanAct } from "@/app/console/_components/can-act";
import { READ_ONLY_TITLE } from "@/lib/account";
import { BENCH } from "../dictionary";
import { ActionHint } from "../action-hint";
import { SETS_KEY, setsApi, TITLE_CHARS, type Draft, type Folder, type QuestionSet, type SetEdit, type SetSummary } from "./api";
import { FolderSelect } from "./folders";
import { FormGrid, Row } from "./form-grid";
import { useDuplicate } from "./set-menu";
import { changed, draftOf, editOf, moved, newQuestion, nextId, type DraftQuestion, type SetDraft } from "./set-draft";

/*
 * A set's form in the sets panel (owner, round 6: « the Edit set form moves into the panel as its edit view: same
 * fields, one Save »), in two uses. « Edit set » on a saved set: its name, its folder, its questions (words, layer,
 * what a right answer states and cites; reordered, removed, added), then Save once: the API checks the set whole and
 * writes it, or says plainly why not, here. The lead's sets open read-only with « Duplicate to edit »; a saved set
 * from a conversation keeps its questions. And a draft (a generation, a pasted file, a conversation): the same form,
 * every question editable, with « Save set » (`PUT /drafts/{id}`: checked by the system under test's `check_set`,
 * the refusal shown in place) and Discard. The expected facts are written one per line: « label = value » for a
 * figure, « type ids | label » for a cite.
 */

const W = BENCH.sets.edit;
const FIELD = "min-h-0 font-mono text-xs field-sizing-content";
export const DRAFT_KEY = (id: string) => [...SETS_KEY, "draft", id] as const;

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

/** Whether a conversation's question was answered there (a draft from a thread holds its recorded turn). */
function Recorded({ value }: { value: unknown }) {
  if (value === undefined || value === null) return null;
  const status = (value as { status?: string }).status ?? "—";
  return <span className={status === "done" ? "text-muted-foreground" : "text-warn"}>{status === "done" ? W.answered : W.notAnswered(status)}</span>;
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
      <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
        <span className="font-mono text-foreground">{id}</span>
        <LayerSelect id={id} value={d.question.layer} layers={layers} disabled={locked} onChange={(layer) => onChange({ ...d, question: { ...d.question, layer } })} />
        {d.question.follows && <span>{W.follows(d.question.follows)}</span>}
        <Recorded value={d.question.recorded} />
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

/** How the form saves: a saved set (« Edit set »), or a draft (« Save set », Discard). */
type Use =
  | { kind: "set"; summary: SetSummary | undefined; onDuplicated: (copy: SetSummary) => void }
  | { kind: "draft"; draft: Draft; onDiscarded: () => void };

function SetEditorForm({
  qs,
  folder,
  use,
  folders,
  layers,
  details,
  onSaved,
  onCancel,
}: {
  qs: QuestionSet;
  folder: string | null;
  use: Use;
  folders: Folder[];
  layers: LayerOption[];
  details?: ReactNode;
  onSaved: (saved: SetSummary) => void;
  onCancel: () => void;
}) {
  const queryClient = useQueryClient();
  const canAct = useCanAct();
  const [draft, setDraft] = useState<SetDraft>(() => draftOf(qs, folder));
  const [error, setError] = useState<string | null>(null);
  const isDraft = use.kind === "draft";
  const lead = use.kind === "set" && (use.summary?.read_only ?? false);
  const locked = lead || !canAct;
  // A saved conversation set keeps its messages; its draft may still be shaped before it is saved.
  const questionsLocked = locked || (!isDraft && Boolean(qs.from_thread));
  const duplicate = useDuplicate(qs.set, use.kind === "set" ? use.onDuplicated : () => undefined);
  const save = useMutation({
    mutationFn: (edit: SetEdit) => (isDraft ? setsApi.saveDraft(use.draft.id, edit) : setsApi.save(qs.set, edit)),
    onSuccess: async (saved) => {
      if (isDraft) queryClient.removeQueries({ queryKey: DRAFT_KEY(qs.set) }); // saved: no longer a draft to read
      await queryClient.invalidateQueries({ queryKey: SETS_KEY });
      void queryClient.invalidateQueries({ queryKey: ["bench"] });
      onSaved(saved);
    },
    onError: (e) => setError(e.message),
  });
  const discard = useMutation({
    mutationFn: () => setsApi.discardDraft(qs.set),
    onSettled: () => {
      queryClient.removeQueries({ queryKey: DRAFT_KEY(qs.set) });
      void queryClient.invalidateQueries({ queryKey: [...SETS_KEY, "drafts"] });
      if (use.kind === "draft") use.onDiscarded();
    },
  });
  const dirty = isDraft || changed(draft, qs, folder);
  const setQuestions = (questions: DraftQuestion[]) => {
    setDraft({ ...draft, questions });
    setError(null);
  };
  const submit = () => {
    let edit: SetEdit;
    try {
      edit = editOf(draft);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      return;
    }
    save.mutate(edit);
  };
  const busy = save.isPending || discard.isPending;
  return (
    <div className="space-y-4">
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
      {!isDraft && qs.from_thread && !lead && <p className="text-xs text-muted-foreground">{W.conversation}</p>}
      {isDraft &&
        use.draft.notes.map((note) => (
          <p key={note} className="text-xs text-warn">
            {note}
          </p>
        ))}
      <FormGrid>
        <Row label={W.name}>
          <Input
            lang="fr"
            value={draft.title}
            maxLength={TITLE_CHARS}
            readOnly={locked}
            aria-label={W.name}
            placeholder={W.namePlaceholder}
            onChange={(e) => setDraft({ ...draft, title: e.target.value })}
            className="h-8 text-sm"
          />
        </Row>
        <Row label={W.folder}>
          <FolderSelect folders={folders} value={draft.folder} disabled={locked} label={W.folder} onChange={(f) => setDraft({ ...draft, folder: f })} />
        </Row>
      </FormGrid>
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
      {(error || duplicate.error || discard.error) && (
        <div role="alert" className="space-y-1 text-xs text-bad">
          <p>{W.refused}</p>
          <pre className="max-h-40 overflow-auto font-mono whitespace-pre-wrap">{error ?? duplicate.error?.message ?? discard.error?.message}</pre>
        </div>
      )}
      <footer className="sticky bottom-0 -mx-5 flex items-center justify-end gap-2 border-t bg-popover px-5 py-3">
        {isDraft ? (
          <ActionHint hint={W.discardHint} wrap>
            <Button variant="ghost" className="mr-auto text-muted-foreground" disabled={busy} onClick={() => discard.mutate()}>
              <Trash2 aria-hidden /> {W.discard}
            </Button>
          </ActionHint>
        ) : null}
        <Button variant="outline" onClick={onCancel}>
          {BENCH.sets.cancel}
        </Button>
        {!lead && (
          <ActionHint hint={!canAct ? READ_ONLY_TITLE : !dirty ? W.unchanged : undefined} wrap>
            <Button disabled={locked || !dirty || busy} onClick={submit}>
              {save.isPending ? <LoaderCircle className="animate-spin" aria-hidden /> : <Save aria-hidden />}
              {save.isPending ? W.saving : isDraft ? W.saveSet : W.save}
            </Button>
          </ActionHint>
        )}
      </footer>
    </div>
  );
}

/** « Edit set » in the panel: the set, read once, then its form. */
export function SetEditView({
  setId,
  summary,
  folders,
  layers,
  details,
  onDone,
  onDuplicated,
}: {
  setId: string;
  /** The set as the list holds it: read-only, its folder (undefined while the list loads). */
  summary: SetSummary | undefined;
  folders: Folder[];
  layers: LayerOption[];
  details?: ReactNode;
  onDone: () => void;
  /** « Duplicate to edit » wrote a copy: the panel opens it. */
  onDuplicated: (copy: SetSummary) => void;
}) {
  const qs = useQuery({ queryKey: [...SETS_KEY, "set", setId], queryFn: () => setsApi.set(setId) });
  if (qs.error) return <p className="text-xs text-bad">{qs.error.message}</p>;
  if (!qs.data) return <Skeleton className="h-48" />;
  return (
    <SetEditorForm
      key={qs.data.set}
      qs={qs.data}
      folder={summary?.folder ?? null}
      use={{ kind: "set", summary, onDuplicated }}
      folders={folders}
      layers={layers}
      details={details}
      onSaved={onDone}
      onCancel={onDone}
    />
  );
}

/** A draft in the panel: the same form, « Save set » and Discard. */
export function DraftView({
  draftId,
  folders,
  layers,
  onSaved,
  onClosed,
}: {
  draftId: string;
  folders: Folder[];
  layers: LayerOption[];
  /** « Save set » wrote it: the page opens it in the workbench. */
  onSaved: (saved: SetSummary) => void;
  /** Discarded, or left: back to the list. */
  onClosed: () => void;
}) {
  const held = useQuery({ queryKey: DRAFT_KEY(draftId), queryFn: () => setsApi.draft(draftId), retry: false });
  if (held.error) return <p className="text-xs text-bad">{W.lost}</p>;
  if (!held.data) return <Skeleton className="h-48" />;
  return (
    <div className="space-y-3">
      <p className="text-xs text-muted-foreground">
        <span className="mr-2 rounded border px-1 py-px font-mono text-[10px]">{W.origin[held.data.origin] ?? held.data.origin}</span>
        <span className="font-mono">{held.data.id}</span>
      </p>
      <SetEditorForm
        key={held.data.id}
        qs={held.data.set}
        folder={held.data.folder}
        use={{ kind: "draft", draft: held.data, onDiscarded: onClosed }}
        folders={folders}
        layers={layers}
        onSaved={onSaved}
        onCancel={onClosed}
      />
    </div>
  );
}
