"use client";

import { useState, type FormEvent, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, PencilLine, RefreshCw, RotateCcw, Send, Trash2, Undo2, X } from "lucide-react";
import { useT } from "@/components/locale";
import { InfoChip } from "@/components/kit/info-chip";
import { ReneSent } from "@/components/kit/rene-mark";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/lib/api";
import {
  askedToSendLine,
  fixedLine,
  reopenedLine,
  sentLine,
  type BugWords,
} from "@/lib/bug-lines";
import {
  cleanEdit,
  editValid,
  outcomeSheetView,
  sheetEdited,
  sheetEditOf,
  withoutStep,
  withStepAction,
  type SheetAction,
  type SheetEdit,
  type SheetOutcome,
  type SheetView,
} from "@/lib/bugs";
import { invalidateAfterWrite } from "@/lib/changes";
import { formatKey, parseKey } from "@/lib/keys";
import { cn } from "@/lib/utils";
import { AiBlock, AiChip } from "../ai";
import { ErrorNote } from "../error-note";
import { FeedbackRefs } from "../feedback-sheet";
import { RefChip } from "./refs";
import { AtEnd, Typed, useTypingHold, useWriting, useWritten } from "./typing";

const at = (...path: number[]) => path.map((n) => String(n).padStart(3, "0")).join(".");

/** What the PO last did on the card, for the line under it (written in the locale shown, at render). */
type Done =
  | { kind: "resume"; action: SheetAction; outcome: SheetOutcome }
  | { kind: "retry"; outcome: SheetOutcome }
  | { kind: "delete" }
  | { kind: "restore" };

/** The line after an action, and its tone: sent is good news, a failed send a calm warning, the rest plain. */
function doneLine(w: BugWords, request: string, done: Done): { text: string; tone: "ok" | "warn" | "plain" } {
  if (done.kind === "delete") return { text: w.deleted(request), tone: "plain" };
  if (done.kind === "restore") return { text: w.restored(request), tone: "plain" };
  const { outcome } = done;
  if (outcome.push_error) return { text: w.sendFailed(request), tone: "warn" };
  if (outcome.status === "pushed")
    return { text: sentLine(w, request, outcome.plane_ref ?? null, outcome.priority ?? null), tone: "ok" };
  if (done.kind === "retry") return { text: w.sendFailed(request), tone: "warn" };
  if (done.action === "reject") return { text: w.rejected(request), tone: "plain" };
  if (done.action === "edit") return { text: w.edited(request), tone: "plain" };
  if (done.action === "regenerate") return { text: w.regenerated(request), tone: "plain" };
  return { text: w.ready(request), tone: "plain" };
}

/** The line a sheet's stored state says, when the PO did nothing on this card: its send, its life in Plane. */
function stateLine(w: BugWords, request: string, view: SheetView): { text: string; tone: "ok" | "warn" | "plain" } | null {
  if (view.deleted_at) return { text: w.deleted(request), tone: "plain" };
  if (view.status === "approved" && view.push_error) return { text: w.sendFailed(request), tone: "warn" };
  if (view.status === "rejected") return { text: w.rejected(request), tone: "plain" };
  const life = view.life;
  if (life?.stage === "fixed") return { text: fixedLine(w, request, view.plane_ref ?? null, life.accounts), tone: "ok" };
  if (life?.stage === "reopened") return { text: reopenedLine(w, request, life.new_reports), tone: "warn" };
  if (view.status === "pushed") return { text: sentLine(w, request, view.plane_ref ?? null, null), tone: "ok" };
  return null;
}

const TONES = { ok: "text-ok", warn: "text-warn", plain: "text-muted-foreground" } as const;

/**
 * A bug's sheet René drafted (`draft_bug_sheet`, rev 2 layer 4b), read from `GET /bugs/sheets/{id}` and shown whole,
 * from the story card's pattern: the model's words in violet (title, impact, steps, expected, actual, module), code's
 * facts plain (severity, accounts, evidence). « Valider et envoyer dans Plane » resumes the graph's interrupt, the
 * only path to Plane (AGENTS.md rule 4); « Modifier » edits the texts and step actions in place (the customers'
 * quotes stay as they are), and the sheet waits again.
 */
export function BugSheetCard({ sheetId }: { sheetId: number }) {
  const t = useT();
  const w = t.chat.bug;
  const c = w.card;
  const queryClient = useQueryClient();
  const queryKey = ["bug-sheet", sheetId];
  const sheet = useQuery({ queryKey, queryFn: () => api.bugSheet(sheetId), retry: false });
  const [editing, setEditing] = useState<SheetEdit | null>(null);
  const [done, setDone] = useState<Done | null>(null);

  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey }); // the facts, the preview, the life
    void invalidateAfterWrite(queryClient, "story"); // the stories screens, its request, the plan
  };
  const onOutcome = (outcome: SheetOutcome) =>
    queryClient.setQueryData<SheetView>(queryKey, (view) => (view ? outcomeSheetView(outcome, view) : view));
  const decide = useMutation({
    mutationFn: ({ action, edit }: { action: SheetAction; edit?: SheetEdit }) =>
      api.resumeBugSheet(sheetId, action, edit),
    onSuccess: (outcome, { action }) => {
      onOutcome(outcome);
      setEditing(null);
      setDone({ kind: "resume", action, outcome });
      refresh();
    },
  });
  const retry = useMutation({
    mutationFn: () => api.retryBugSheetSend(sheetId),
    onSuccess: (outcome) => {
      onOutcome(outcome);
      setDone({ kind: "retry", outcome });
      refresh();
    },
  });
  const remove = useMutation({
    mutationFn: () => api.deleteBugSheet(sheetId),
    onSuccess: (deletion) => {
      queryClient.setQueryData<SheetView>(queryKey, (view) => (view ? { ...view, deleted_at: deletion.deleted_at } : view));
      setDone({ kind: "delete" });
      refresh();
    },
  });
  const restore = useMutation({
    mutationFn: () => api.restoreBugSheet(sheetId),
    onSuccess: () => {
      queryClient.setQueryData<SheetView>(queryKey, (view) => (view ? { ...view, deleted_at: null } : view));
      setDone({ kind: "restore" });
      refresh();
    },
  });

  // René writes the sheet in a live turn (typing.tsx): its frame first, its lines in order, its answers once whole.
  const writing = useWriting();
  const written = useWritten();
  useTypingHold("000", writing && sheet.isPending);
  if (sheet.isPending) {
    if (!writing) return <p className="text-xs text-muted-foreground">{c.loading}</p>;
    return (
      <article aria-busy aria-label={c.loading} className="flex flex-col gap-3 rounded-lg border bg-background p-3 text-sm">
        <span className="chip-shimmer block h-4 w-3/4 rounded-sm" />
        {[100, 92, 96, 60].map((width) => (
          <span key={width} className="chip-shimmer block h-3.5 rounded-sm" style={{ width: `${width}%` }} />
        ))}
        <span className="chip-shimmer block h-8 w-44 rounded-md" />
      </article>
    );
  }
  if (sheet.isError) return <ErrorNote error={sheet.error} byStatus={{ 404: c.errors.notFound }} />;

  const view = sheet.data;
  const { sheet: body, status, waiting, facts, preview, generated_by } = view;
  const requestId = facts?.request_id ?? view.request_id;
  const request = requestId === null ? "" : formatKey("request", requestId);
  const deleted = Boolean(view.deleted_at);
  const busy = decide.isPending || retry.isPending || remove.isPending || restore.isPending;
  const pushFailed = status === "approved" && Boolean(view.push_error) && !deleted;
  const deletable = (status === "draft" || status === "rejected") && !deleted;
  const line = done ? doneLine(w, request, done) : stateLine(w, request, view);
  const accounts = body.accounts.flatMap((key) => {
    const ref = parseKey(key);
    return ref ? [ref] : [];
  });
  const pending = (action: SheetAction) => decide.isPending && decide.variables?.action === action;
  const error = decide.error ?? retry.error ?? remove.error ?? restore.error;

  return (
    <article
      aria-label={c.label(request)}
      className={cn("flex flex-col gap-3 rounded-lg border bg-background p-3 text-sm", deleted && "opacity-70")}
    >
      <header className="flex flex-wrap items-start justify-between gap-2">
        <h3 className="font-semibold leading-snug" lang="fr">
          <Typed at={at(0)} text={body.title} />
        </h3>
        <AtEnd>
          <span className="flex items-center gap-1.5">
            <AiChip by={generated_by} />
            <InfoChip>{t.stories.statuses[status]}</InfoChip>
          </span>
        </AtEnd>
      </header>
      <AtEnd>
        <div className="flex flex-wrap items-center gap-1.5">
          <InfoChip>{c.severityCode(facts?.severity ?? body.severity)}</InfoChip>
          {facts?.override && <InfoChip>{c.severityPo(facts.override)}</InfoChip>}
          {waiting && preview && <InfoChip>{c.priority(w.priorities[preview.priority])}</InfoChip>}
          {view.plane_ref &&
            (view.plane_url ? (
              <a href={view.plane_url} target="_blank" rel="noreferrer" aria-label={c.openPlane(view.plane_ref)}>
                <InfoChip className="hover:text-foreground">{view.plane_ref}</InfoChip>
              </a>
            ) : (
              <InfoChip>{view.plane_ref}</InfoChip>
            ))}
        </div>
      </AtEnd>

      {editing ? (
        <EditForm
          edit={editing}
          onChange={setEditing}
          pending={pending("edit")}
          canSave={editValid(editing) && sheetEdited(body, editing)}
          onCancel={() => setEditing(null)}
          onSave={() => decide.mutate({ action: "edit", edit: cleanEdit(editing) })}
        />
      ) : (
        <AiBlock className="flex flex-col gap-3">
          <Field label={c.fields.impact} at={1}>
            <Typed at={at(1, 1)} text={body.impact} />
          </Field>
          <section>
            <h4 className="text-xs font-medium text-muted-foreground">
              <Typed at={at(2, 0)} text={c.fields.steps} />
            </h4>
            <ol className="mt-1 list-decimal space-y-1.5 pl-5">
              {body.steps.map((step, i) => (
                <li key={i}>
                  <Typed at={at(2, i + 1, 0)} text={step.action} />
                  {/* The customer's words, then whose: the chip follows the quote in its line. */}
                  <span className="mt-0.5 block text-muted-foreground">
                    «&nbsp;<Typed at={at(2, i + 1, 1)} text={step.quote} />&nbsp;»{" "}
                    <FeedbackRefs ids={[step.feedback_id]} className="align-middle" />
                  </span>
                </li>
              ))}
            </ol>
          </section>
          <Field label={c.fields.expected} at={3}>
            <Typed at={at(3, 1)} text={body.expected} />
          </Field>
          <Field label={c.fields.actual} at={4}>
            <Typed at={at(4, 1)} text={body.actual} />
          </Field>
          {body.module && (
            <Field label={c.fields.module} at={5}>
              <Typed at={at(5, 1)} text={body.module} />
            </Field>
          )}
        </AiBlock>
      )}

      {accounts.length > 0 && (
        <section className="flex flex-wrap items-center gap-2">
          <h4 className="text-xs font-medium text-muted-foreground">{c.fields.accounts}</h4>
          <span className="flex flex-wrap gap-1">
            {accounts.map((ref) => (
              <RefChip key={ref.id} value={ref} bare />
            ))}
          </span>
        </section>
      )}
      <section className="flex flex-wrap items-center gap-2">
        <h4 className="text-xs font-medium text-muted-foreground">{c.fields.evidence}</h4>
        <FeedbackRefs ids={body.evidence_ids} />
      </section>

      {waiting && !editing && !deleted && (
        <AtEnd>
          <p className="rounded-md bg-muted/60 px-2 py-1.5 text-xs">
            {preview ? askedToSendLine(w, request, body.steps.length, preview.priority) : w.ready(request)}
          </p>
        </AtEnd>
      )}
      {!editing && (
        <footer className="flex flex-wrap items-center gap-2">
          {waiting && !deleted && (
            <>
              <Button size="sm" disabled={busy || !written} onClick={() => decide.mutate({ action: "approve" })}>
                <Send aria-hidden />
                {pending("approve") ? c.approving : c.approve}
              </Button>
              <Button size="sm" variant="outline" disabled={busy || !written} onClick={() => setEditing(sheetEditOf(body))}>
                <PencilLine aria-hidden />
                {c.edit}
              </Button>
              <Button
                size="sm"
                variant="outline"
                disabled={busy || !written}
                onClick={() => decide.mutate({ action: "regenerate" })}
              >
                <RefreshCw aria-hidden className={cn(pending("regenerate") && "animate-spin")} />
                {pending("regenerate") ? c.regenerating : c.regenerate}
              </Button>
              <Button size="sm" variant="ghost" disabled={busy || !written} onClick={() => decide.mutate({ action: "reject" })}>
                <X aria-hidden />
                {pending("reject") ? c.rejecting : c.reject}
              </Button>
            </>
          )}
          {pushFailed && (
            <Button size="sm" variant="outline" disabled={busy || !written} onClick={() => retry.mutate()}>
              <RotateCcw aria-hidden />
              {retry.isPending ? c.retrying : c.retry}
            </Button>
          )}
          {deletable && (
            <Button size="sm" variant="ghost" disabled={busy || !written} onClick={() => remove.mutate()}>
              <Trash2 aria-hidden />
              {c.delete}
            </Button>
          )}
          {deleted && (
            <Button size="sm" variant="outline" disabled={busy} onClick={() => restore.mutate()}>
              <Undo2 aria-hidden />
              {c.restore}
            </Button>
          )}
        </footer>
      )}
      {line && (
        <p className={cn("flex items-center gap-1.5 text-xs", TONES[line.tone])}>
          {/* the sent nod, once, when the PO's click just sent the sheet to Plane (the sealed `extra-sent`) */}
          {done !== null && line.tone === "ok" && <ReneSent />}
          {line.text}
        </p>
      )}
      {error && (
        <ErrorNote
          error={error}
          byStatus={{
            409: remove.isError ? c.errors.notDeletable : retry.isError ? c.errors.notRetryable : w.notWaiting,
            422: c.errors.editRefused,
          }}
        />
      )}
    </article>
  );
}

/** A labelled text of the sheet (impact, expected, actual, module). */
function Field({ label, at: index, children }: { label: string; at: number; children: ReactNode }) {
  return (
    <section>
      <h4 className="text-xs font-medium text-muted-foreground">
        <Typed at={at(index, 0)} text={label} />
      </h4>
      <p className="mt-0.5 leading-relaxed">{children}</p>
    </section>
  );
}

/**
 * « Modifier »: the texts and the step actions, a step dropped (one stays); the customers' quotes read-only, as the
 * API refuses one rewritten. « Enregistrer » sends `edit` (the sheet waits again); nothing changed sends nothing.
 */
function EditForm({
  edit,
  onChange,
  pending,
  canSave,
  onCancel,
  onSave,
}: {
  edit: SheetEdit;
  onChange: (edit: SheetEdit) => void;
  pending: boolean;
  canSave: boolean;
  onCancel: () => void;
  onSave: () => void;
}) {
  const t = useT();
  const c = t.chat.bug.card;
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (canSave && !pending) onSave();
  };
  const text = (field: "impact" | "expected" | "actual", label: string) => (
    <label className="flex flex-col gap-1 text-xs text-muted-foreground">
      {label}
      <Textarea
        lang="fr"
        rows={2}
        value={edit[field]}
        onChange={(e) => onChange({ ...edit, [field]: e.target.value })}
        className="min-h-0 text-sm text-foreground"
      />
    </label>
  );
  return (
    <form
      onSubmit={submit}
      onKeyDown={(e) => e.key === "Escape" && onCancel()}
      className="flex flex-col gap-3 border-l-2 border-ai/40 pl-3"
    >
      <label className="flex flex-col gap-1 text-xs text-muted-foreground">
        {c.fields.title}
        {/* A title runs to 120 characters: wrapped, read whole, as the card shows it. */}
        <Textarea
          autoFocus
          lang="fr"
          rows={2}
          value={edit.title}
          onChange={(e) => onChange({ ...edit, title: e.target.value })}
          className="min-h-0 text-sm font-medium text-foreground"
        />
      </label>
      {text("impact", c.fields.impact)}
      <fieldset className="flex flex-col gap-2">
        <legend className="text-xs font-medium text-muted-foreground">{c.fields.steps}</legend>
        <ol className="flex flex-col gap-2">
          {edit.steps.map((step, i) => (
            <li key={`${step.feedback_id}-${i}`} className="flex flex-col gap-1 rounded-md border p-2">
              <div className="flex items-start gap-2">
                <label className="flex flex-1 flex-col gap-1 text-xs text-muted-foreground">
                  {c.fields.step(i + 1)}
                  <Textarea
                    lang="fr"
                    rows={1}
                    value={step.action}
                    onChange={(e) => onChange(withStepAction(edit, i, e.target.value))}
                    className="min-h-0 text-sm text-foreground"
                  />
                </label>
                {edit.steps.length > 1 && (
                  <Button
                    type="button"
                    size="icon-xs"
                    variant="ghost"
                    className="mt-5"
                    title={c.removeStep}
                    aria-label={c.removeStepLabel(i + 1)}
                    onClick={() => onChange(withoutStep(edit, i))}
                  >
                    <X aria-hidden />
                  </Button>
                )}
              </div>
              <span className="block text-xs text-muted-foreground" lang="fr">
                «&nbsp;{step.quote}&nbsp;»{" "}
                <FeedbackRefs ids={[step.feedback_id]} className="align-middle" />
              </span>
            </li>
          ))}
        </ol>
        <p className="text-xs text-muted-foreground">{c.quoteLocked}</p>
      </fieldset>
      {text("expected", c.fields.expected)}
      {text("actual", c.fields.actual)}
      <label className="flex flex-col gap-1 text-xs text-muted-foreground">
        {c.fields.module}
        <Input
          lang="fr"
          value={edit.module ?? ""}
          onChange={(e) => onChange({ ...edit, module: e.target.value })}
          className="text-sm text-foreground"
        />
      </label>
      <div className="flex flex-wrap gap-2">
        <Button type="submit" size="sm" disabled={!canSave || pending}>
          <Check aria-hidden />
          {pending ? c.saving : c.save}
        </Button>
        <Button type="button" size="sm" variant="ghost" disabled={pending} onClick={onCancel}>
          <X aria-hidden />
          {c.cancelEdit}
        </Button>
      </div>
    </form>
  );
}
