"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Pencil, Undo2 } from "lucide-react";
import { useState, type ReactNode } from "react";
import { GenBlock } from "@/components/generated";
import { Button } from "@/components/ui/button";
import { Field, TEXTAREA } from "@/components/kit/console/fields";
import { ConsoleModal } from "@/components/kit/console/modal";
import { READ_ONLY_TITLE } from "@/lib/account";
import { cn } from "@/lib/utils";
import { useCanAct } from "@/app/console/_components/can-act";
import { ActionHint } from "../action-hint";
import { benchApi } from "../api";
import { BENCH } from "../dictionary";
import { edited, notesBody, notesOf, sameNotes, type NotesValue } from "./notes";

const W = BENCH.workbench.notes;

type NotedQuestion = { id: string; set_text: string; text: string; po_expected: string | null; observation: string | null };

/** A block's small heading, as the panel draws each of its blocks. */
export function BlockHead({ children, action }: { children: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex min-h-6 items-center gap-2">
      <p className="text-[11px] tracking-wide text-muted-foreground uppercase">{children}</p>
      {action && <span className="ml-auto">{action}</span>}
    </div>
  );
}

/**
 * A question's notes, in the question's side panel (TC.15; owner, round 9 of 2026-12-11: « no panel if not needed;
 * the edit goes like the sessions, in our modals »): read here, edited in the console's modal. The panel shows the
 * question's text (the generator's words, amber; « edited » once the PO changed them), what code expects, then the
 * PO's expected answer and observation, read only, with « Edit notes » at the block's head. The modal holds the three
 * fields and saves them in one step (`PUT …/questions/{id}` to every session the chats show, so a launch from either
 * sends the same text); « back to the set's text » puts the generator's words back.
 */
export function QuestionNotes({
  sessions,
  question,
  codeExpects,
}: {
  /** The sessions the chats show: each holds the notes. */
  sessions: number[];
  question: NotedQuestion;
  /** What code expects of the question (the target's test card and the expected facts). */
  codeExpects: ReactNode;
}) {
  const canAct = useCanAct();
  const [editing, setEditing] = useState(false);
  const saved = notesOf(question);
  const isEdited = edited(saved, question.set_text);

  return (
    <>
      <GenBlock className={cn(isEdited && "border-foreground/30")}>
        <p lang="fr" className="text-sm" aria-label={W.question(question.id)}>
          {saved.text}
        </p>
        {isEdited && <p className="mt-0.5 text-[11px] text-muted-foreground">{W.edited}</p>}
      </GenBlock>

      <div className="space-y-1">
        <BlockHead>{W.codeExpects}</BlockHead>
        {codeExpects}
      </div>
      <div className="space-y-1">
        <BlockHead
          action={
            <ActionHint hint={canAct ? W.editHint : READ_ONLY_TITLE}>
              <Button size="xs" variant="ghost" disabled={!canAct} onClick={() => setEditing(true)} aria-label={W.editLabel(question.id)}>
                <Pencil aria-hidden /> {W.edit}
              </Button>
            </ActionHint>
          }
        >
          {W.yourNotes}
        </BlockHead>
        <dl className="space-y-1 text-xs">
          <NoteLine term={W.expected} value={saved.expected} />
          <NoteLine term={W.observation} value={saved.observation} />
        </dl>
      </div>
      {editing && <NotesModal sessions={sessions} question={question} onClose={() => setEditing(false)} />}
    </>
  );
}

function NoteLine({ term, value }: { term: string; value: string }) {
  return (
    <div className="grid grid-cols-[6.5rem_1fr] gap-2">
      <dt className="text-muted-foreground">{term}</dt>
      <dd lang="fr" className={cn("min-w-0 break-words whitespace-pre-wrap", !value && "text-muted-foreground")}>
        {value || W.none}
      </dd>
    </div>
  );
}

/** The notes edited in the console's `md` modal: the question's text, the expected answer, the observation. */
export function NotesModal({ sessions, question, onClose }: { sessions: number[]; question: NotedQuestion; onClose: () => void }) {
  const queryClient = useQueryClient();
  const saved = notesOf(question);
  const [draft, setDraft] = useState<NotesValue>(saved);
  const save = useMutation({
    mutationFn: () => Promise.all(sessions.map((id) => benchApi.notes(id, question.id, notesBody(draft, question.set_text)))),
    onSuccess: () => {
      for (const id of sessions) void queryClient.invalidateQueries({ queryKey: ["bench", "session", id] });
      onClose();
    },
  });
  const set = (name: keyof NotesValue) => (e: { target: { value: string } }) => setDraft({ ...draft, [name]: e.target.value });
  const unchanged = sameNotes(draft, saved);
  return (
    <ConsoleModal
      open
      onOpenChange={(open) => !open && onClose()}
      title={W.modalTitle(question.id)}
      lead={W.modalLead}
      error={save.error}
      primary={{
        label: W.save,
        pendingLabel: W.saving,
        pending: save.isPending,
        blocked: unchanged ? W.unchanged : null,
        onSubmit: () => save.mutate(),
      }}
    >
      <div className="space-y-4">
        <Field
          label={W.questionField}
          hint={
            edited(draft, question.set_text) ? (
              <button
                type="button"
                className="inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground"
                onClick={() => setDraft({ ...draft, text: question.set_text })}
              >
                <Undo2 className="size-3" aria-hidden /> {W.backToSet}
              </button>
            ) : (
              W.questionHint
            )
          }
        >
          {(control) => (
            <textarea {...control} lang="fr" rows={2} maxLength={2000} data-autofocus className={cn(TEXTAREA, "font-sans text-sm md:text-sm")} value={draft.text} onChange={set("text")} />
          )}
        </Field>
        <Field label={W.expected}>
          {(control) => (
            <textarea {...control} lang="fr" rows={3} maxLength={2000} placeholder={W.expectedPlaceholder} className={cn(TEXTAREA, "font-sans text-sm md:text-sm")} value={draft.expected} onChange={set("expected")} />
          )}
        </Field>
        <Field label={W.observation}>
          {(control) => (
            <textarea {...control} lang="fr" rows={3} maxLength={2000} placeholder={W.observationPlaceholder} className={cn(TEXTAREA, "font-sans text-sm md:text-sm")} value={draft.observation} onChange={set("observation")} />
          )}
        </Field>
      </div>
    </ConsoleModal>
  );
}
