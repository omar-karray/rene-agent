"use client";

import { useState, type FormEvent, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, PauseCircle, RotateCcw, Trash2, Undo2, X } from "lucide-react";
import { useT } from "@/components/locale";
import { ActionRow } from "@/components/kit/card/action-row";
import { Note } from "@/components/kit/card/note";
import { InfoChip } from "@/components/kit/info-chip";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/lib/api";
import { askedToSendLine, fixedLine, reopenedLine, type BugWords } from "@/lib/bug-lines";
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
import { ChatCard, ChatCardLoading } from "./chat-card";
import { RefChip } from "./refs";
import { AtEnd, Typed, useTypingHold, useWriting, useWritten } from "./typing";

const at = (...path: number[]) => path.map((n) => String(n).padStart(3, "0")).join(".");

/**
 * The sheet's life in Plane, when it has news of its own (fixed, reopened): a state, not the outcome of a click. What
 * the PO's click did (sent, set aside, taken back, deleted, back) is René's reaction in the thread, below the card
 * (René logic 2).
 */
function lifeLine(w: BugWords, request: string, view: SheetView): { text: string; tone: "ok" | "warn" } | null {
  if (view.deleted_at) return null;
  const life = view.life;
  if (life?.stage === "fixed") return { text: fixedLine(w, request, view.plane_ref ?? null, life.accounts), tone: "ok" };
  if (life?.stage === "reopened") return { text: reopenedLine(w, request, life.new_reports), tone: "warn" };
  return null;
}

const TONES = { ok: "text-ok", warn: "text-warn" } as const;

/**
 * A bug's sheet René drafted (`draft_bug_sheet`, rev 2 layer 4b), read from `GET /bugs/sheets/{id}` and shown whole,
 * from the story card's pattern: the model's words in violet (title, impact, steps, expected, actual, module), code's
 * facts plain (severity, accounts, evidence). The kit's card (`ChatCard`): waiting, an outline card with its answers in
 * the footer band (`ActionRow`), the story card's footer A (ADR-127, one way of working): « Valider et envoyer dans
 * Plane », the only high-contrast one, resumes the graph's interrupt, the only path to Plane (AGENTS.md rule 4);
 * « Modifier » edits the texts and step actions in place (the customers' quotes stay as they are; a sheet has no side
 * panel in the chat yet); « Régénérer »; « ··· » holds « Laisser de côté » (kept, taken back with « Reprendre ») and
 * « Supprimer » in red (soft, « Annuler » restores it).
 *
 * Decided, it compacts to its head: « De côté » with « Reprendre », « Supprimée » (the title struck) with « Annuler »,
 * or its status, and a failed send's « Réessayer l'envoi ». What a click did is René's reaction in the thread, below
 * (René logic 2, `chat-view.ts` `splitHeard`): the sheet's own event, never a line inside the card.
 */
export function BugSheetCard({ sheetId }: { sheetId: number }) {
  const t = useT();
  const w = t.chat.bug;
  const c = w.card;
  const queryClient = useQueryClient();
  const queryKey = ["bug-sheet", sheetId];
  const sheet = useQuery({ queryKey, queryFn: () => api.bugSheet(sheetId), retry: false });
  const [editing, setEditing] = useState<SheetEdit | null>(null);

  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey }); // the facts, the preview, the life
    void invalidateAfterWrite(queryClient, "story"); // the stories screens, its request, the plan
  };
  const onOutcome = (outcome: SheetOutcome) =>
    queryClient.setQueryData<SheetView>(queryKey, (view) => (view ? outcomeSheetView(outcome, view) : view));
  const decide = useMutation({
    mutationFn: ({ action, edit }: { action: SheetAction; edit?: SheetEdit }) =>
      api.resumeBugSheet(sheetId, action, edit),
    onSuccess: (outcome) => {
      onOutcome(outcome);
      setEditing(null);
      refresh();
    },
    onError: refresh, // refused (409): the sheet moved on meanwhile; show the card as it stands now
  });
  const retry = useMutation({
    mutationFn: () => api.retryBugSheetSend(sheetId),
    onSuccess: (outcome) => {
      onOutcome(outcome);
      refresh();
    },
  });
  const remove = useMutation({
    mutationFn: () => api.deleteBugSheet(sheetId),
    onSuccess: (deletion) => {
      queryClient.setQueryData<SheetView>(queryKey, (view) => (view ? { ...view, deleted_at: deletion.deleted_at } : view));
      refresh();
    },
  });
  const restore = useMutation({
    mutationFn: () => api.restoreBugSheet(sheetId),
    onSuccess: () => {
      queryClient.setQueryData<SheetView>(queryKey, (view) => (view ? { ...view, deleted_at: null } : view));
      refresh();
    },
  });

  // René writes the sheet in a live turn (typing.tsx): its frame first, its lines in order, its answers once whole.
  const writing = useWriting();
  const written = useWritten();
  useTypingHold("000", writing && sheet.isPending);
  if (sheet.isPending) {
    if (!writing) return <p className="text-xs text-muted-foreground">{c.loading}</p>;
    return <ChatCardLoading label={c.loading} />;
  }
  if (sheet.isError) return <ErrorNote error={sheet.error} byStatus={{ 404: c.errors.notFound }} />;

  const view = sheet.data;
  const { sheet: body, status, waiting, facts, preview, generated_by } = view;
  const requestId = facts?.request_id ?? view.request_id;
  const request = requestId === null ? "" : formatKey("request", requestId);
  const deleted = Boolean(view.deleted_at);
  const aside = status === "set_aside" && !deleted;
  const busy = decide.isPending || retry.isPending || remove.isPending || restore.isPending;
  const pushFailed = status === "approved" && Boolean(view.push_error) && !deleted;
  const line = lifeLine(w, request, view);
  const accounts = body.accounts.flatMap((key) => {
    const ref = parseKey(key);
    return ref ? [ref] : [];
  });
  const pending = (action: SheetAction) => decide.isPending && decide.variables?.action === action;
  const error = decide.error ?? retry.error ?? remove.error ?? restore.error;

  const answerable = waiting && !deleted && !editing;
  const whole = (waiting && !deleted) || editing !== null; // decided, set aside, sent or deleted: the card compacts
  // A failed send's one answer left, beside its line (a set-aside or deleted sheet answers in its head).
  const after = pushFailed ? (
    <Button size="xs" variant="outline" disabled={busy || !written} onClick={() => retry.mutate()}>
      <RotateCcw aria-hidden />
      {retry.isPending ? c.retrying : c.retry}
    </Button>
  ) : null;
  const chip = deleted ? c.deleted : pending("regenerate") ? c.regenerating : t.stories.statuses[status];
  const menuLabel = pending("set_aside") ? c.settingAside : remove.isPending ? c.deleting : c.more;

  return (
    <ChatCard
      kind={waiting && !deleted ? "draft" : "decided"}
      aria-label={c.label(request)}
      head={
        // The title whole on its line; under it who wrote it, where it stands, and a compact card's one answer.
        <div className="flex min-w-0 flex-col gap-1">
          <h3
            className={cn("font-semibold leading-snug", deleted && "text-muted-foreground line-through decoration-muted-foreground/60")}
            lang="fr"
          >
            <Typed at={at(0)} text={body.title} />
          </h3>
          <AtEnd>
            <span className="flex flex-wrap items-center gap-1.5">
              <AiChip by={generated_by} />
              <InfoChip>{chip}</InfoChip>
              {deleted && (
                <Button size="xs" variant="outline" className="ml-auto" disabled={busy} onClick={() => restore.mutate()}>
                  <Undo2 aria-hidden />
                  {restore.isPending ? c.restoring : c.restore}
                </Button>
              )}
              {aside && !editing && (
                <Button
                  size="xs"
                  variant="outline"
                  className="ml-auto"
                  disabled={busy || !written}
                  onClick={() => decide.mutate({ action: "take_back" })}
                >
                  <Undo2 aria-hidden />
                  {pending("take_back") ? c.takingBack : c.takeBack}
                </Button>
              )}
            </span>
          </AtEnd>
        </div>
      }
      footer={
        answerable && (
          <ActionRow
            disabled={busy || !written}
            actions={[
              {
                id: "approve",
                label: pending("approve") ? c.approving : c.approve,
                tone: "primary",
                onSelect: () => decide.mutate({ action: "approve" }),
              },
              { id: "edit", label: c.edit, onSelect: () => setEditing(sheetEditOf(body)) },
              { id: "regenerate", label: c.regenerate, tone: "quiet", onSelect: () => decide.mutate({ action: "regenerate" }) },
            ]}
            menu={{
              label: menuLabel,
              ariaLabel: c.moreLabel(request),
              items: [
                {
                  id: "set_aside",
                  label: c.setAside,
                  description: c.hints.setAside,
                  icon: PauseCircle,
                  onSelect: () => decide.mutate({ action: "set_aside" }),
                },
                {
                  id: "delete",
                  label: c.delete,
                  description: c.hints.delete,
                  icon: Trash2,
                  danger: true,
                  onSelect: () => remove.mutate(),
                },
              ],
            }}
          />
        )
      }
    >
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
      ) : whole && (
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

      {whole && accounts.length > 0 && (
        <section className="flex flex-wrap items-center gap-2">
          <h4 className="text-xs font-medium text-muted-foreground">{c.fields.accounts}</h4>
          <span className="flex flex-wrap gap-1">
            {accounts.map((ref) => (
              <RefChip key={ref.id} value={ref} bare />
            ))}
          </span>
        </section>
      )}
      {whole && (
        <section className="flex flex-wrap items-center gap-2">
          <h4 className="text-xs font-medium text-muted-foreground">{c.fields.evidence}</h4>
          <FeedbackRefs ids={body.evidence_ids} />
        </section>
      )}

      {answerable && (
        <AtEnd>
          <Note align="start">{preview ? askedToSendLine(w, request, body.steps.length, preview.priority) : w.ready(request)}</Note>
        </AtEnd>
      )}
      {(line || after) && (
        <div className="flex flex-wrap items-center gap-2">
          {line && (
            <p className={cn("flex items-center gap-1.5 text-xs", TONES[line.tone])}>{line.text}</p>
          )}
          {after && <span className="ml-auto">{after}</span>}
        </div>
      )}
      {error && (
        <ErrorNote
          error={error}
          byStatus={{
            409: restore.isError
              ? c.errors.notRestorable
              : remove.isError
                ? c.errors.notDeletable
                : retry.isError
                  ? c.errors.notRetryable
                  : decide.variables?.action === "take_back"
                    ? c.errors.takeBack
                    : w.notWaiting,
            422: c.errors.editRefused,
          }}
        />
      )}
    </ChatCard>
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
