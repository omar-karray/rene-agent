"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Skeleton } from "@/components/ui/skeleton";
import { useCanAct } from "@/app/console/_components/can-act";
import { Field, INPUT, SELECT, TEXTAREA } from "@/components/kit/console/fields";
import { ModalFrame, type ModalSecondary } from "@/components/kit/console/modal";
import { cn } from "@/lib/utils";
import { BENCH } from "../dictionary";
import { SETS_KEY, setName, setsApi, TITLE_CHARS, type Draft, type Folder, type QuestionSet, type SetEdit, type SetSummary } from "./api";
import { FolderSelect } from "./folders";
import { useDuplicate } from "./set-menu";
import { changed, draftOf, editOf, moved, newQuestion, nextId, type DraftQuestion, type SetDraft } from "./set-draft";

/*
 * A set's form in the sets dialog (round 7: the console's modal standard, labels above, one input style, one primary
 * per step), in two uses. « Edit set » on a saved set: its name, its folder, its questions (words, layer, what a right
 * answer states and cites; moved, removed, added from each question's « ⋯ »), then « Save set » once: the API checks
 * the set whole and writes it, or says plainly why, in the footer. The lead's sets open read-only with « Duplicate to
 * edit » as the primary; a saved set from a conversation keeps its questions. And a draft (a generation, a pasted
 * file, a conversation): the same form, every question editable, « Save set » (`PUT /drafts/{id}`) and « Discard
 * draft » on the footer's left. The expected facts are written one per line: « label = value » for a figure, « type
 * ids | label » for a cite.
 */

const W = BENCH.sets.edit;
const V = BENCH.sets.views;
export const DRAFT_KEY = (id: string) => [...SETS_KEY, "draft", id] as const;
const SMALL = "h-7 text-xs md:text-xs";

/** A layer a question may take, as the system under test names it. */
export type LayerOption = { id: string; label: string };

function LayerSelect({ id, value, layers, onChange, disabled }: { id: string; value: string; layers: LayerOption[]; onChange: (v: string) => void; disabled: boolean }) {
  const options = layers.some((l) => l.id === value) ? layers : [{ id: value, label: value }, ...layers];
  return (
    <select aria-label={W.layer(id)} value={value} disabled={disabled} onChange={(e) => onChange(e.target.value)} className={cn(SELECT, SMALL, "w-auto min-w-28")}>
      {options.map((l) => (
        <option key={l.id} value={l.id}>
          {l.label}
        </option>
      ))}
    </select>
  );
}

/** Whether a conversation's question was answered there (a draft from a thread holds its recorded turn). */
function Recorded({ value }: { value: unknown }) {
  if (value === undefined || value === null) return null;
  const status = (value as { status?: string }).status ?? "—";
  return <span className={status === "done" ? "text-muted-foreground" : "text-warn"}>{status === "done" ? W.answered : W.notAnswered(status)}</span>;
}

function QuestionCard({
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
    <li className="space-y-2 rounded-lg border p-3" data-question={id}>
      <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
        <span className="font-mono text-foreground">{id}</span>
        <LayerSelect id={id} value={d.question.layer} layers={layers} disabled={locked} onChange={(layer) => onChange({ ...d, question: { ...d.question, layer } })} />
        {d.question.follows && <span>{W.follows(d.question.follows)}</span>}
        <Recorded value={d.question.recorded} />
        {!locked && (
          <DropdownMenu modal={false}>
            <DropdownMenuTrigger asChild>
              <Button type="button" size="xs" variant="ghost" className="ml-auto px-1.5 text-muted-foreground" aria-label={W.actions(id)}>
                ⋯
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="min-w-36">
              <DropdownMenuItem disabled={index === 0} onSelect={() => onMove(-1)}>
                {W.up}
              </DropdownMenuItem>
              <DropdownMenuItem disabled={index === count - 1} onSelect={() => onMove(1)}>
                {W.down}
              </DropdownMenuItem>
              <DropdownMenuSeparator />
              <DropdownMenuItem disabled={count === 1} className="text-bad focus:text-bad" onSelect={onRemove}>
                {W.remove}
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        )}
      </div>
      <textarea
        lang="fr"
        value={d.text}
        readOnly={locked}
        onChange={(e) => onChange({ ...d, text: e.target.value })}
        aria-label={W.question(id)}
        className={cn(INPUT, "h-auto min-h-0 w-full resize-none py-1.5 field-sizing-content")}
      />
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label={W.figuresLabel}>
          {(control) => (
            <textarea
              {...control}
              value={d.figures}
              readOnly={locked}
              onChange={(e) => onChange({ ...d, figures: e.target.value })}
              placeholder={W.figuresPlaceholder}
              className={cn(TEXTAREA, "min-h-9 resize-none field-sizing-content")}
            />
          )}
        </Field>
        <Field label={W.citesLabel}>
          {(control) => (
            <textarea
              {...control}
              value={d.cites}
              readOnly={locked}
              onChange={(e) => onChange({ ...d, cites: e.target.value })}
              placeholder={W.citesPlaceholder}
              className={cn(TEXTAREA, "min-h-9 resize-none field-sizing-content")}
            />
          )}
        </Field>
      </div>
    </li>
  );
}

function NewQuestion({ draft, layers, onAdd }: { draft: SetDraft; layers: LayerOption[]; onAdd: (d: DraftQuestion) => void }) {
  const [text, setText] = useState("");
  const [layer, setLayer] = useState(layers[0]?.id ?? draft.questions[0]?.question.layer ?? "objects");
  const [follows, setFollows] = useState("");
  const add = () => {
    if (!text.trim()) return;
    onAdd(newQuestion(nextId(draft.questions), text.trim(), layer, follows || null));
    setText("");
    setFollows("");
  };
  return (
    <div className="space-y-2 rounded-lg border border-dashed p-3">
      <Field label={W.newQuestion}>
        {(control) => (
          <textarea
            {...control}
            lang="fr"
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder={W.newPlaceholder}
            className={cn(INPUT, "h-auto min-h-9 w-full resize-none py-1.5 field-sizing-content")}
          />
        )}
      </Field>
      <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
        <LayerSelect id={W.newQuestion} value={layer} layers={layers} disabled={false} onChange={setLayer} />
        <label className="flex items-center gap-1.5">
          {W.followsLabel}
          <select className={cn(SELECT, SMALL, "w-auto font-mono")} value={follows} onChange={(e) => setFollows(e.target.value)}>
            <option value="">{W.alone}</option>
            {draft.questions.map((q) => (
              <option key={q.question.id} value={q.question.id}>
                {q.question.id}
              </option>
            ))}
          </select>
        </label>
        <Button type="button" size="sm" variant="outline" className="ml-auto" disabled={!text.trim()} onClick={add}>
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

/** The form's state and its writes: the draft as edited, Save, Duplicate (the lead's), Discard (a draft's). */
function useSetEditor(qs: QuestionSet, folder: string | null, use: Use, onSaved: (saved: SetSummary) => void) {
  const queryClient = useQueryClient();
  const canAct = useCanAct();
  const [draft, setDraft] = useState<SetDraft>(() => draftOf(qs, folder));
  const [error, setError] = useState<Error | null>(null);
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
    onError: setError,
  });
  const discard = useMutation({
    mutationFn: () => setsApi.discardDraft(qs.set),
    onSettled: () => {
      queryClient.removeQueries({ queryKey: DRAFT_KEY(qs.set) });
      void queryClient.invalidateQueries({ queryKey: [...SETS_KEY, "drafts"] });
      if (use.kind === "draft") use.onDiscarded();
    },
  });
  const update = (next: SetDraft) => {
    setDraft(next);
    setError(null);
  };
  const submit = () => {
    try {
      save.mutate(editOf(draft));
    } catch (e) {
      setError(e instanceof Error ? e : new Error(String(e)));
    }
  };
  return {
    draft,
    update,
    isDraft,
    lead,
    locked,
    questionsLocked,
    dirty: isDraft || changed(draft, qs, folder),
    submit,
    save,
    duplicate,
    discard,
    error: error ?? duplicate.error ?? discard.error ?? null,
  };
}

type Editor = ReturnType<typeof useSetEditor>;

function EditorBody({ e, qs, folders, layers, notes, details }: { e: Editor; qs: QuestionSet; folders: Folder[]; layers: LayerOption[]; notes?: ReactNode; details?: ReactNode }) {
  const { draft, update } = e;
  const setQuestions = (questions: DraftQuestion[]) => update({ ...draft, questions });
  return (
    <div className="space-y-5">
      {e.lead && <p className="rounded-lg border bg-muted/40 px-3 py-2 text-xs text-muted-foreground">{W.readOnly}</p>}
      {!e.isDraft && qs.from_thread && !e.lead && <p className="text-xs text-muted-foreground">{W.conversation}</p>}
      {notes}
      <div className="grid gap-4 sm:grid-cols-[minmax(0,1fr)_15rem]">
        <Field label={W.name}>
          {(control) => (
            <input
              {...control}
              lang="fr"
              value={draft.title}
              maxLength={TITLE_CHARS}
              readOnly={e.locked}
              placeholder={W.namePlaceholder}
              onChange={(ev) => update({ ...draft, title: ev.target.value })}
              className={cn(INPUT, "w-full")}
            />
          )}
        </Field>
        <Field label={W.folder}>
          {(control) => <FolderSelect control={control} folders={folders} value={draft.folder} disabled={e.locked} onChange={(f) => update({ ...draft, folder: f })} />}
        </Field>
      </div>
      <section aria-label={W.questions(draft.questions.length)} className="space-y-2">
        <h3 className="text-xs font-medium">{W.questions(draft.questions.length)}</h3>
        <ol className="space-y-2">
          {draft.questions.map((d, i) => (
            <QuestionCard
              key={d.question.id}
              d={d}
              index={i}
              count={draft.questions.length}
              layers={layers}
              locked={e.questionsLocked}
              onChange={(next) => setQuestions(draft.questions.map((x, j) => (j === i ? next : x)))}
              onMove={(step) => setQuestions(moved(draft.questions, i, step))}
              onRemove={() => setQuestions(draft.questions.filter((_, j) => j !== i))}
            />
          ))}
        </ol>
        {!e.questionsLocked && <NewQuestion draft={draft} layers={layers} onAdd={(d) => setQuestions([...draft.questions, d])} />}
      </section>
      {details && (
        <details className="rounded-lg border px-3 py-2 text-xs">
          <summary className="cursor-pointer text-muted-foreground">{W.made}</summary>
          <div className="pt-2">{details}</div>
        </details>
      )}
    </div>
  );
}

/** A view of the dialog still reading what it shows: its title, a skeleton, its primary waiting. */
export function LoadingFrame({ title, secondary, onClose, error = null }: { title: string; secondary?: ModalSecondary; onClose: () => void; error?: string | null }) {
  return (
    <ModalFrame title={title} onClose={onClose} secondary={secondary} primary={{ label: W.saveSet, blocked: error ?? BENCH.common.loading, onSubmit: () => undefined }}>
      {error ? <p className="text-sm text-bad">{error}</p> : <Skeleton className="h-48" />}
    </ModalFrame>
  );
}

/** « Edit set » in the dialog: the set, read once, then its form; the lead's read-only with « Duplicate to edit ». */
export function SetEditView({
  setId,
  summary,
  folders,
  layers,
  details,
  secondary,
  onClose,
  onDone,
  onDuplicated,
}: {
  setId: string;
  /** The set as the list holds it: read-only, its folder (undefined while the list loads). */
  summary: SetSummary | undefined;
  folders: Folder[];
  layers: LayerOption[];
  details?: ReactNode;
  /** The footer's quiet action (« Back to sets », or Cancel). */
  secondary?: ModalSecondary;
  onClose: () => void;
  onDone: () => void;
  /** « Duplicate to edit » wrote a copy: the dialog opens it. */
  onDuplicated: (copy: SetSummary) => void;
}) {
  const qs = useQuery({ queryKey: [...SETS_KEY, "set", setId], queryFn: () => setsApi.set(setId) });
  const name = summary ? setName(summary) : setId;
  const title = summary?.read_only ? V.view(name) : V.edit(name);
  if (!qs.data) return <LoadingFrame title={title} secondary={secondary} onClose={onClose} error={qs.error?.message} />;
  return (
    <SetEditForm
      key={qs.data.set}
      title={title}
      qs={qs.data}
      folder={summary?.folder ?? null}
      use={{ kind: "set", summary, onDuplicated }}
      folders={folders}
      layers={layers}
      details={details}
      secondary={secondary}
      onClose={onClose}
      onSaved={onDone}
    />
  );
}

function SetEditForm({
  title,
  qs,
  folder,
  use,
  folders,
  layers,
  details,
  secondary,
  onClose,
  onSaved,
}: {
  title: string;
  qs: QuestionSet;
  folder: string | null;
  use: Use;
  folders: Folder[];
  layers: LayerOption[];
  details?: ReactNode;
  secondary?: ModalSecondary;
  onClose: () => void;
  onSaved: (saved: SetSummary) => void;
}) {
  const e = useSetEditor(qs, folder, use, onSaved);
  const draft = use.kind === "draft" ? use.draft : null;
  const primary = e.lead
    ? { label: W.duplicate, pendingLabel: BENCH.sets.menu.duplicating, pending: e.duplicate.isPending, onSubmit: () => e.duplicate.mutate() }
    : {
        label: W.saveSet,
        pendingLabel: W.saving,
        pending: e.save.isPending,
        blocked: e.dirty ? null : W.unchanged,
        onSubmit: e.submit,
      };
  return (
    <ModalFrame
      title={title}
      lead={draft ? V.draftLead : e.lead ? undefined : V.editLead}
      onClose={onClose}
      secondary={secondary}
      error={e.error}
      note={
        draft && (
          <Button type="button" size="sm" variant="ghost" className="-ml-2 text-muted-foreground" disabled={e.discard.isPending || e.save.isPending} onClick={() => e.discard.mutate()}>
            {W.discard}
          </Button>
        )
      }
      primary={primary}
    >
      <EditorBody
        e={e}
        qs={qs}
        folders={folders}
        layers={layers}
        details={details}
        notes={
          draft && (
            <div className="space-y-1 text-xs">
              <p className="text-muted-foreground">
                <span className="mr-2 rounded border px-1.5 py-px">{W.origin[draft.origin] ?? draft.origin}</span>
                <span className="font-mono">{draft.id}</span>
              </p>
              {draft.notes.map((note) => (
                <p key={note} className="text-warn">
                  {note}
                </p>
              ))}
            </div>
          )
        }
      />
    </ModalFrame>
  );
}

/** A draft in the dialog: the same form, « Save set », and « Discard draft » on the footer's left. */
export function DraftView({
  draftId,
  folders,
  layers,
  secondary,
  onClose,
  onSaved,
  onClosed,
}: {
  draftId: string;
  folders: Folder[];
  layers: LayerOption[];
  secondary?: ModalSecondary;
  onClose: () => void;
  /** « Save set » wrote it: the page opens it in the workbench. */
  onSaved: (saved: SetSummary) => void;
  /** Discarded: back where it came from. */
  onClosed: () => void;
}) {
  const held = useQuery({ queryKey: DRAFT_KEY(draftId), queryFn: () => setsApi.draft(draftId), retry: false });
  if (!held.data) return <LoadingFrame title={V.draft} secondary={secondary} onClose={onClose} error={held.error ? W.lost : null} />;
  return (
    <SetEditForm
      key={held.data.id}
      title={V.draft}
      qs={held.data.set}
      folder={held.data.folder}
      use={{ kind: "draft", draft: held.data, onDiscarded: onClosed }}
      folders={folders}
      layers={layers}
      secondary={secondary}
      onClose={onClose}
      onSaved={onSaved}
    />
  );
}
