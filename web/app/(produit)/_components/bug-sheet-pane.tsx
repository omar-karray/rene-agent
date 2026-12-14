"use client";

import { useState, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, PauseCircle, Pencil, RotateCcw, Send, Trash2, Undo2, X } from "lucide-react";
import { ReneMark } from "@/components/kit/rene-mark";
import { useT } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/lib/api";
import {
  cleanEdit,
  editValid,
  effectiveSeverity,
  outcomeSheetView,
  sheetEdited,
  sheetEditOf,
  sheetReviewDraft,
  withoutStep,
  withStepAction,
  type BugLife,
  type SheetAction,
  type SheetEdit,
  type SheetOutcome,
  type SheetView,
} from "@/lib/bugs";
import { invalidateAfterWrite } from "@/lib/changes";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatKey } from "@/lib/keys";
import { sheetKey } from "@/lib/live-changes";
import { stateOf } from "@/lib/stories";
import { cn } from "@/lib/utils";
import { AiBlock, AiChip, AiText, PoChip } from "./ai";
import { BacklogKey } from "./backlog-key";
import { useChat, useChatSelection } from "./chat/chat-context";
import { SeverityEdit, StatusEdit } from "./edit/bug-edit";
import { DoneLine, DoneScope } from "./edit/done";
import { ErrorNote } from "./error-note";
import { FeedbackRef, FeedbackRefs } from "./feedback-sheet";
import { LiveText } from "./live/live-text";
import { PanelChip } from "./object-chip";
import { PlanePreviewCard } from "./plane-preview";
import { DecisionBar, DeletedLine, MoreChoices, PaneHeader, ReviewMark, ReviewSection } from "./review-parts";
import { SignalBadge } from "./status";
import { ReviewSkeleton } from "./story-workspace";

/*
 * A bug sheet in the Stories reading pane (design-2/stories/spec.md, board 4): the same pane, the same decision as a
 * story. Its title « Fiche du bug REQ-278 » (a sheet has no key of its own); the meta line (state, severity, the PO's
 * when they set one beside code's, triage status, accounts); René's line; Impact; « Étapes pour reproduire », each step
 * René's action over the customer's words, verbatim, and the feedback that said them; Attendu / Constaté; « Triage »
 * (code's facts, and the PO's severity and status, each with « Modifier » in place: R5, edit/bug-edit.tsx); the Plane
 * preview while it waits; « Dans Plane » once sent (Envoyé → Corrigé → Réouvert, read from
 * the backlog mirror). The chat's card (`chat/bug-sheet-card.tsx`) keeps its own card; both read `["bug-sheet", id]`
 * and call the same routes.
 *
 * Its decision bar is the story's (ADR-127, one way of working): waiting, « Autres choix » holds Régénérer, Laisser de
 * côté, Supprimer (red); set aside, the sheet stays editable with « Reprendre », « Modifier » and « Supprimer »; deleted,
 * « Annuler ».
 */
export function BugSheetPane({ sheetId, onClose }: { sheetId: number; onClose?: () => void }) {
  const t = useT();
  const queryKey = ["bug-sheet", sheetId];
  const sheet = useQuery({ queryKey, queryFn: () => api.bugSheet(sheetId), retry: false });
  if (sheet.isPending) return <ReviewSkeleton header={<PaneHeader title={t.chat.bug.card.loading} onClose={onClose} />} />;
  if (sheet.isError) {
    return (
      <div className="flex flex-col">
        <PaneHeader title={t.stories.filters.kinds.bug} onClose={onClose} />
        <div className="p-4">
          <ErrorNote error={sheet.error} byStatus={{ 404: t.chat.bug.card.errors.notFound }} />
        </div>
      </div>
    );
  }
  return (
    <DoneScope>
      <SheetPane key={`${sheet.data.status}:${JSON.stringify(sheet.data.sheet)}`} view={sheet.data} onClose={onClose} />
    </DoneScope>
  );
}

function SheetPane({ view, onClose }: { view: SheetView; onClose?: () => void }) {
  const t = useT();
  const s = t.stories;
  const d = s.decision;
  const c = t.chat.bug.card;
  const queryClient = useQueryClient();
  const chat = useChat();
  const queryKey = ["bug-sheet", view.sheet_id];
  const request = view.request_id == null ? null : formatKey("request", view.request_id);
  const [editing, setEditing] = useState<SheetEdit | null>(null);
  useChatSelection("request", view.request_id); // René's context: the bug the sheet is about

  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey }); // the facts, the preview, the life
    void invalidateAfterWrite(queryClient, "story"); // the stories list, its request, the plan
  };
  const settle = (outcome: SheetOutcome) => {
    queryClient.setQueryData<SheetView>(queryKey, (v) => (v ? outcomeSheetView(outcome, v) : v));
    setEditing(null);
    refresh();
  };
  const decide = useMutation({
    mutationFn: ({ action, edit }: { action: SheetAction; edit?: SheetEdit }) => api.resumeBugSheet(view.sheet_id, action, edit),
    onSuccess: settle,
  });
  const retry = useMutation({ mutationFn: () => api.retryBugSheetSend(view.sheet_id), onSuccess: settle });
  const remove = useMutation({ mutationFn: () => api.deleteBugSheet(view.sheet_id), onSuccess: refresh });
  const restore = useMutation({ mutationFn: () => api.restoreBugSheet(view.sheet_id), onSuccess: refresh });
  const busy = decide.isPending || retry.isPending || remove.isPending;
  const state = stateOf({ ...view, push_error: view.push_error ?? null, life: view.life ?? null });
  // A set-aside sheet stays editable (ADR-127): its words, never its send.
  const editable = view.waiting || view.status === "set_aside";
  const changed = editing !== null && sheetEdited(view.sheet, editing);
  const valid = editing === null || editValid(editing);
  const working = (action: SheetAction) => decide.isPending && decide.variables?.action === action;

  const header = (
    <PaneHeader
      title={s.pane.bugTitle(request ?? "")}
      copyText={request ?? undefined}
      onReview={chat && request ? () => chat.compose(sheetReviewDraft(request)) : undefined}
      onClose={onClose}
    />
  );

  if (view.deleted_at) {
    return (
      <div className="flex flex-col">
        {header}
        <DeletedLine
          text={s.deleted.bugToast(request ?? "")}
          onUndo={() => restore.mutate()}
          undoing={restore.isPending}
          error={
            restore.isError && <ErrorNote error={restore.error} byStatus={{ 404: c.errors.notFound, 409: c.errors.notRestorable }} />
          }
        />
      </div>
    );
  }

  const decision = editable && editing ? (
    // « Enregistrer » keeps the sheet where it is with the PO's words; « Valider » sends them, from a waiting sheet only
    // (a set-aside one is taken back first: no send from there).
    <DecisionBar note={false}>
      <p className="line-clamp-2 min-w-0 flex-1 text-xs text-muted-foreground">{c.quoteLocked}</p>
      <Button size="sm" variant="ghost" onClick={() => setEditing(null)} disabled={busy}>
        {c.cancelEdit}
      </Button>
      <Button
        size="sm"
        variant="outline"
        onClick={() => decide.mutate({ action: "edit", edit: cleanEdit(editing) })}
        disabled={busy || !changed || !valid}
      >
        {working("edit") ? c.saving : c.save}
      </Button>
      {view.waiting && (
        <Button
          size="sm"
          onClick={() => decide.mutate(changed ? { action: "approve", edit: cleanEdit(editing) } : { action: "approve" })}
          disabled={busy || !valid}
        >
          <Check aria-hidden />
          {working("approve") ? c.approving : changed ? d.approveEdited : c.approve}
        </Button>
      )}
    </DecisionBar>
  ) : view.waiting ? (
    <DecisionBar>
      <MoreChoices
        disabled={busy}
        items={[
          { id: "regenerate", label: c.regenerate, description: c.hints.regenerate, icon: RotateCcw, onSelect: () => decide.mutate({ action: "regenerate" }) },
          { id: "set_aside", label: c.setAside, description: c.hints.setAside, icon: PauseCircle, onSelect: () => decide.mutate({ action: "set_aside" }) },
          { id: "delete", label: c.delete, description: c.hints.delete, icon: Trash2, danger: true, onSelect: () => remove.mutate() },
        ]}
      />
      <Button size="sm" variant="outline" onClick={() => setEditing(sheetEditOf(view.sheet))} disabled={busy}>
        <Pencil aria-hidden />
        {c.edit}
      </Button>
      <Button size="sm" onClick={() => decide.mutate({ action: "approve" })} disabled={busy}>
        <Check aria-hidden />
        {working("approve") ? c.approving : c.approve}
      </Button>
    </DecisionBar>
  ) : state === "push_failed" ? (
    <DecisionBar note={false}>
      <p className="line-clamp-2 min-w-0 flex-1 text-xs text-warn">{d.pushFailedLine}</p>
      <Button size="sm" onClick={() => retry.mutate()} disabled={busy}>
        <Send aria-hidden />
        {retry.isPending ? c.retrying : c.retry}
      </Button>
    </DecisionBar>
  ) : state === "set_aside" ? (
    // Set aside (ADR-127): kept, editable, taken back with « Reprendre »; « Supprimer » stays undoable.
    <DecisionBar note={false}>
      <p className="line-clamp-2 min-w-0 flex-1 text-xs text-muted-foreground">{d.setAsideLine}</p>
      <Button size="sm" variant="ghost" className="text-destructive hover:text-destructive" onClick={() => remove.mutate()} disabled={busy}>
        <Trash2 aria-hidden />
        {remove.isPending ? c.deleting : c.delete}
      </Button>
      <Button size="sm" variant="outline" onClick={() => setEditing(sheetEditOf(view.sheet))} disabled={busy}>
        <Pencil aria-hidden />
        {c.edit}
      </Button>
      <Button size="sm" onClick={() => decide.mutate({ action: "take_back" })} disabled={busy}>
        <Undo2 aria-hidden />
        {working("take_back") ? c.takingBack : c.takeBack}
      </Button>
    </DecisionBar>
  ) : null;

  return (
    <section aria-label={s.pane.bugTitle(request ?? "")} className="@container/review flex h-full min-h-0 flex-col bg-background">
      {header}
      <div className="scroll-thin min-h-0 flex-1 overflow-y-auto">
        <div className="flex flex-col gap-6 p-4">
          {/* The PO's last triage edit here (R5): what changed, « Annuler ». */}
          <DoneLine className="-mb-2" />
          <h3 className="text-lg leading-[26px] font-semibold" lang="fr">
            {request ? <LiveText live={{ target: sheetKey(request) }} text={view.sheet.title} /> : view.sheet.title}
          </h3>
          <SheetMeta view={view} t={t} />
          <div className="flex min-w-0 flex-wrap items-center gap-2 text-xs text-muted-foreground">
            <span className="inline-flex items-center gap-1.5 text-foreground">
              <ReneMark size={14} />
              {s.pane.bugDraftedBy}
            </span>
            <AiChip by={view.generated_by} showRun />
            {view.sheet.module && <span className="ml-auto">{s.pane.module(view.sheet.module)}</span>}
          </div>
          {decide.isPending && decide.variables?.action === "regenerate" && (
            <p className="text-sm text-muted-foreground">{c.regenerating}</p>
          )}
          <SentLine view={view} t={t} />
          {editing ? <SheetEditor edit={editing} onEdit={setEditing} t={t} /> : <SheetText view={view} t={t} />}
          <Triage view={view} t={t} />
          {view.waiting && view.preview && (
            <PlanePreviewCard id={`sheet-plane-${view.sheet_id}`} preview={view.preview} descriptionMeta={s.bugPane.descriptionMeta} t={t} />
          )}
          {view.life && <InPlane view={view} t={t} />}
          {decide.isError && (
            <ErrorNote
              error={decide.error}
              byStatus={{
                404: c.errors.notFound,
                409: decide.variables?.action === "take_back" ? c.errors.takeBack : t.chat.bug.notWaiting,
                422: c.errors.editRefused,
              }}
            />
          )}
          {retry.isError && <ErrorNote error={retry.error} byStatus={{ 409: c.errors.notRetryable }} tone="warn" />}
          {remove.isError && <ErrorNote error={remove.error} byStatus={{ 409: c.errors.notDeletable }} />}
        </div>
      </div>
      {decision}
    </section>
  );
}

/** State · severity (the PO's beside code's) · triage status · how many accounts. */
function SheetMeta({ view, t }: { view: SheetView; t: Dictionary }) {
  const b = t.stories.bugPane;
  const facts = view.facts;
  const state = stateOf({ ...view, push_error: view.push_error ?? null, life: view.life ?? null });
  const severity = facts ? effectiveSeverity(facts) : view.sheet.severity;
  return (
    <p className="-mt-3 flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted-foreground">
      <ReviewMark state={state} />
      <span aria-hidden>·</span>
      <SignalBadge signal={severity} title={t.triage.levels[severity]}>
        {severity}
      </SignalBadge>
      {facts?.override && <span>{`${b.yours} · ${b.codeGives(facts.severity)}`}</span>}
      {facts && (
        <>
          <span aria-hidden>·</span>
          <span>{t.chat.bug.statuses[facts.status]}</span>
          <span aria-hidden>·</span>
          <span className="font-mono tabular-nums">{b.accountsN(facts.accounts.length)}</span>
        </>
      )}
      {view.request_id != null && (
        <>
          <span aria-hidden>·</span>
          <PanelChip type="request" id={view.request_id} className="max-w-64 min-w-0" />
        </>
      )}
    </p>
  );
}

/** Impact, the steps (René's action, then the customer's words as they wrote them), expected and actual. */
function SheetText({ view, t }: { view: SheetView; t: Dictionary }) {
  const b = t.stories.bugPane;
  const sheet = view.sheet;
  return (
    <div className="flex flex-col gap-6">
      <ReviewSection id={`sheet-impact-${view.sheet_id}`} title={b.impact}>
        <AiBlock>
          <p className="text-base leading-[26px]">{sheet.impact}</p>
        </AiBlock>
      </ReviewSection>
      <ReviewSection id={`sheet-steps-${view.sheet_id}`} title={b.steps} meta={b.stepsMeta}>
        <ol className="flex flex-col gap-3">
          {sheet.steps.map((step, i) => (
            <li key={i} className="grid grid-cols-[1.25rem_minmax(0,1fr)] gap-x-2 gap-y-1 text-sm">
              <span className="pt-0.5 font-mono text-xs text-muted-foreground tabular-nums">{i + 1}</span>
              <AiText lang="fr">{step.action}</AiText>
              <span />
              <span className="flex min-w-0 flex-wrap items-baseline gap-2 border-l-2 pl-2.5 text-xs text-muted-foreground">
                <span lang="fr">«&nbsp;{step.quote}&nbsp;»</span>
                <FeedbackRef id={step.feedback_id} />
              </span>
            </li>
          ))}
        </ol>
      </ReviewSection>
      <div className="grid gap-4 @min-[30rem]/review:grid-cols-2">
        <ReviewSection id={`sheet-expected-${view.sheet_id}`} title={b.expected}>
          <AiText lang="fr" className="text-sm">
            {sheet.expected}
          </AiText>
        </ReviewSection>
        <ReviewSection id={`sheet-actual-${view.sheet_id}`} title={b.actual}>
          <AiText lang="fr" className="text-sm">
            {sheet.actual}
          </AiText>
        </ReviewSection>
      </div>
    </div>
  );
}

/** « Triage », code's facts: the severity both ways, the status, the accounts that reported it. */
function Triage({ view, t }: { view: SheetView; t: Dictionary }) {
  const b = t.stories.bugPane;
  const facts = view.facts;
  return (
    <ReviewSection id={`sheet-triage-${view.sheet_id}`} title={b.triage} meta={b.computed}>
      {facts ? (
        <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-1.5 text-sm">
          <dt className="pt-0.5 text-muted-foreground">{b.severity}</dt>
          <dd>
            {/* The PO's severity beside code's (R5): code's stays shown, the PO's carries « Vous ». */}
            <SeverityEdit
              request={facts.request_id}
              code={facts.severity}
              override={facts.override}
              shown={
                <>
                  <SignalBadge signal={effectiveSeverity(facts)}>{effectiveSeverity(facts)}</SignalBadge>
                  {facts.override && <PoChip />}
                  <span className="text-xs text-muted-foreground">
                    {facts.override ? `${b.yours} · ${b.codeGives(facts.severity)}` : b.code}
                  </span>
                </>
              }
            />
          </dd>
          <dt className="pt-0.5 text-muted-foreground">{b.status}</dt>
          <dd>
            <StatusEdit request={facts.request_id} status={facts.status} shown={<span>{t.chat.bug.statuses[facts.status]}</span>} />
          </dd>
          <dt className="text-muted-foreground">{b.accounts}</dt>
          <dd className="flex flex-col gap-1">
            <span>{facts.accounts.join(", ")}</span>
            <FeedbackRefs ids={facts.reports} />
          </dd>
        </dl>
      ) : (
        <p className="text-sm text-muted-foreground">{b.noFacts}</p>
      )}
    </ReviewSection>
  );
}

const LIFE: readonly BugLife[] = ["sent", "fixed", "reopened"];

/** « Dans Plane », once sent: where the work item stands, read from the backlog mirror; what the PO can do about it. */
function InPlane({ view, t }: { view: SheetView; t: Dictionary }) {
  const b = t.stories.bugPane;
  const life = view.life;
  if (!life) return null;
  const request = view.request_id == null ? "" : formatKey("request", view.request_id);
  const reached = LIFE.indexOf(life.stage);
  return (
    <ReviewSection id={`sheet-life-${view.sheet_id}`} title={b.inPlane} meta={b.inPlaneMeta}>
      <ol className="flex flex-wrap items-center gap-2 text-xs">
        {LIFE.filter((stage) => stage !== "reopened" || life.stage === "reopened").map((stage, i) => (
          <li key={stage} className="flex items-center gap-2">
            {i > 0 && <span aria-hidden className="text-muted-foreground">→</span>}
            <span className={cn(LIFE.indexOf(stage) <= reached ? "font-medium text-foreground" : "text-muted-foreground")}>
              {b.life[stage]}
            </span>
          </li>
        ))}
      </ol>
      {life.stage === "fixed" && life.accounts.length > 0 && (
        <p className="text-sm">
          {life.accounts.length > 1
            ? t.chat.bug.tell.many(life.accounts.length, life.accounts.join(", "))
            : t.chat.bug.tell.one(life.accounts[0])}
        </p>
      )}
      {life.stage === "reopened" && (
        <p role="alert" className="rounded-md border border-warn-line bg-warn-subtle px-3 py-2 text-sm text-warn">
          {life.new_reports > 1 ? t.chat.bug.reopened.many(request, life.new_reports) : t.chat.bug.reopened.one(request)}
        </p>
      )}
    </ReviewSection>
  );
}

/** Sent: its key in Plane, or that Plane cannot be read now; a failed send says so (the bar offers to retry). */
function SentLine({ view, t }: { view: SheetView; t: Dictionary }) {
  const s = t.stories;
  if (view.waiting || view.status === "draft") return null;
  if (view.status === "set_aside") return <p className="text-sm text-muted-foreground">{s.setAside}</p>;
  if (view.status === "approved" && view.push_error) {
    return (
      <div role="alert" className="flex flex-col gap-1 rounded-md border border-warn-line bg-warn-subtle px-3 py-2 text-sm text-warn">
        <p>{s.push.failed}</p>
        <p className="text-xs opacity-75" lang="en">
          {t.common.technicalDetail} {view.push_error}
        </p>
      </div>
    );
  }
  if (view.status === "approved") return <p className="text-sm text-muted-foreground">{s.itemState.approved}</p>;
  if (!view.plane_ref) {
    return (
      <p className="rounded-md border border-info-line bg-info-subtle px-3 py-2 text-sm text-info">{s.sent.unreadable}</p>
    );
  }
  return (
    <p className="flex flex-wrap items-center gap-2 rounded-md border border-ok-line bg-ok-subtle px-3 py-2 text-sm text-ok">
      <span className="font-medium">{s.sent.lineNoRef}</span>
      <BacklogKey refText={view.plane_ref} url={view.plane_url ?? null} external />
    </p>
  );
}

/** « Modifier » on a sheet: its texts and the steps' actions; the customers' words stay as they are. */
function SheetEditor({ edit, onEdit, t }: { edit: SheetEdit; onEdit: (edit: SheetEdit) => void; t: Dictionary }) {
  const f = t.chat.bug.card.fields;
  const c = t.chat.bug.card;
  const text = (field: "impact" | "expected" | "actual") => (
    <Field label={f[field]}>
      <Textarea value={edit[field]} onChange={(e) => onEdit({ ...edit, [field]: e.target.value })} lang="fr" className="min-h-14" />
    </Field>
  );
  return (
    <div className="flex flex-col gap-4">
      <Field label={f.title}>
        <Input value={edit.title} onChange={(e) => onEdit({ ...edit, title: e.target.value })} lang="fr" />
      </Field>
      {text("impact")}
      <div className="flex flex-col gap-2">
        <h4 className="text-sm font-medium">{f.steps}</h4>
        <ol className="flex flex-col gap-3">
          {edit.steps.map((step, i) => (
            <li key={i} className="flex flex-col gap-2 rounded-lg border p-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-muted-foreground">{f.step(i + 1)}</span>
                {edit.steps.length > 1 && (
                  <Button variant="ghost" size="xs" aria-label={c.removeStepLabel(i + 1)} onClick={() => onEdit(withoutStep(edit, i))}>
                    <X />
                    {c.removeStep}
                  </Button>
                )}
              </div>
              <Textarea value={step.action} onChange={(e) => onEdit(withStepAction(edit, i, e.target.value))} lang="fr" className="min-h-10" />
              <p className="border-l-2 pl-2.5 text-xs text-muted-foreground" lang="fr">
                «&nbsp;{step.quote}&nbsp;» <FeedbackRef id={step.feedback_id} />
              </p>
            </li>
          ))}
        </ol>
      </div>
      {text("expected")}
      {text("actual")}
      <Field label={f.module}>
        <Input value={edit.module ?? ""} onChange={(e) => onEdit({ ...edit, module: e.target.value })} lang="fr" />
      </Field>
    </div>
  );
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="flex flex-col gap-1 text-sm">
      <span className="text-muted-foreground">{label}</span>
      {children}
    </label>
  );
}

