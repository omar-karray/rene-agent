"use client";

import { useState, type FormEvent } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, Check, Pencil, Undo2, X } from "lucide-react";
import { useT } from "@/components/locale";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api } from "@/lib/api";
import type { PreviewView } from "@/lib/assistant";
import {
  MAX_TITLE,
  cleanTitle,
  invalidateAfterWrite,
  titleProblem,
  useHistory,
  useProposal,
  useUndo,
  type DecisionAction,
  type ProposalView,
} from "@/lib/changes";
import type { Dictionary } from "@/lib/i18n/fr";
import { AiText } from "../ai";
import { changeLine } from "../analysis-edit";
import { ErrorNote } from "../error-note";
import { PANEL_TRIGGER } from "../feedback-sheet";
import { MovesList } from "./moves-list";
import { useOpenRef } from "./refs";

/**
 * A change René proposed in the chat (ADR-063, René v2.3): one card for every operation (rename, merge, move,
 * « Pas une demande », priority). It shows the diff, then Appliquer / Ignorer, and Modifier for a rename only (the PO
 * writes her own title; the other operations have nothing to edit). The decision goes to
 * `POST /proposals/{id}/decision`, the only way to resume the proposal's graph: the model never applies anything.
 * René's proposed title is his text (violet); the diff of the other operations is code's (keys, titles as shown, the
 * needs it moves), and so are a priority proposal's moves (`preview`, computed when it was proposed): neutral ink.
 */
export function ProposalCard({ proposalId, preview }: { proposalId: number; preview?: PreviewView }) {
  const t = useT();
  const p = t.changes.proposal;
  const queryClient = useQueryClient();
  const openRef = useOpenRef();
  const proposal = useProposal(proposalId);
  const [editing, setEditing] = useState(false);
  const decide = useMutation({
    mutationFn: ({ action, title }: { action: DecisionAction; title?: string }) =>
      api.decideProposal(proposalId, action, title),
    onSuccess: (view: ProposalView) => {
      queryClient.setQueryData(["proposal", proposalId], view);
      setEditing(false);
      // Applied: every screen that shows the touched objects goes stale (the page behind the chat shows the change).
      if (view.status === "applied") void invalidateAfterWrite(queryClient, view.operation);
    },
  });

  if (proposal.isPending) return <p className="text-xs text-muted-foreground">{p.loading}</p>;
  if (proposal.isError) return <ErrorNote error={proposal.error} byStatus={{ 404: p.notFound }} />;
  const view = proposal.data;
  const { target } = view;
  const waiting = view.status === "waiting";
  const rename = view.operation === "rename";

  return (
    <article className="flex flex-col gap-3 rounded-lg border bg-background p-3 text-sm">
      <header className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="flex flex-wrap items-center gap-2 font-semibold">
          {p.titles[view.operation]}
          {/* The target opens in the side panel, beside René's window (TU.9): the page stays where it is. */}
          <button
            type="button"
            onClick={() => openRef({ type: target.type, id: target.id })}
            aria-label={p.open(target.key)}
            aria-haspopup="dialog"
            {...{ [PANEL_TRIGGER]: "" }}
            className="rounded font-mono text-xs font-medium text-muted-foreground underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
          >
            {p.types[target.type]} {target.key}
          </button>
        </h3>
        <Badge variant={waiting ? "secondary" : "outline"}>{p.statuses[view.status]}</Badge>
      </header>

      <Diff view={view} preview={preview} t={t} />

      {waiting && !editing && (
        <>
          <p className="rounded-md bg-muted/60 px-2 py-1.5 text-xs">{p.waiting}</p>
          <footer className="flex flex-wrap items-center gap-2">
            <Button size="sm" disabled={decide.isPending} onClick={() => decide.mutate({ action: "apply" })}>
              <Check aria-hidden />
              {decide.isPending && decide.variables.action === "apply" ? p.applying : p.apply}
            </Button>
            {rename && (
              <Button size="sm" variant="outline" disabled={decide.isPending} onClick={() => setEditing(true)}>
                <Pencil aria-hidden />
                {p.edit}
              </Button>
            )}
            <Button size="sm" variant="ghost" disabled={decide.isPending} onClick={() => decide.mutate({ action: "reject" })}>
              <X aria-hidden />
              {p.reject}
            </Button>
          </footer>
        </>
      )}
      {waiting && editing && rename && (
        <EditForm
          view={view}
          pending={decide.isPending}
          onCancel={() => setEditing(false)}
          onSubmit={(title) => decide.mutate({ action: "edit", title })}
        />
      )}

      {view.status === "applied" && <Applied view={view} />}
      {view.status === "rejected" && <p className="text-xs text-muted-foreground">{p.rejected}</p>}
      {view.status === "stale" && <p className="text-xs text-warn">{rename ? p.stale : p.staleChange}</p>}
      {decide.isError && <ErrorNote error={decide.error} byStatus={{ 409: p.conflict }} />}
    </article>
  );
}

/**
 * What the proposal changes, per operation: a rename's titles (René's in violet); a merge, a move or « Pas une
 * demande » in one line from the API's diff (`changeLine`, the history's words); a priority's before → after, and the
 * moves its preview computed.
 */
function Diff({ view, preview, t }: { view: ProposalView; preview?: PreviewView; t: Dictionary }) {
  const p = t.changes.proposal;
  if (view.operation === "rename") {
    return (
      <dl className="grid grid-cols-[auto_1fr] items-baseline gap-x-3 gap-y-1" lang="fr">
        <dt className="text-xs text-muted-foreground">{p.before}</dt>
        <dd className="text-muted-foreground line-through decoration-muted-foreground/50">{view.before}</dd>
        <dt className="text-xs text-muted-foreground">{p.after}</dt>
        <dd className="flex items-center gap-1.5">
          <ArrowRight className="size-3.5 shrink-0 text-muted-foreground" aria-hidden />
          <AiText lang="fr">{view.after}</AiText>
        </dd>
      </dl>
    );
  }
  if (view.operation === "reprioritize") {
    return (
      <div className="flex flex-col gap-2">
        <p className="flex flex-wrap items-center gap-1.5 tabular-nums" lang="fr">
          <span className="text-xs text-muted-foreground">{p.priority}</span>
          <span className="text-muted-foreground">{view.detail.before}</span>
          <ArrowRight className="size-3.5 shrink-0 text-muted-foreground" aria-hidden />
          <span>{view.detail.after}</span>
        </p>
        {preview && <MovesList preview={preview} />}
      </div>
    );
  }
  const line = changeLine(view.operation, view.detail, t);
  return (
    <p className="text-sm" lang="fr">
      {line ?? `${view.detail.before} → ${view.detail.after}`}
    </p>
  );
}

function EditForm({
  view,
  pending,
  onCancel,
  onSubmit,
}: {
  view: ProposalView;
  pending: boolean;
  onCancel: () => void;
  onSubmit: (title: string) => void;
}) {
  const t = useT();
  const p = t.changes.proposal;
  const [text, setText] = useState(view.after);
  // Checked against the title the card shows as « before », as the API checks it.
  const problem = titleProblem(text, view.target.type, view.before);
  const note =
    problem === "too_long"
      ? t.changes.problems.too_long(MAX_TITLE[view.target.type])
      : problem === "empty"
        ? t.changes.problems.empty
        : problem === "unchanged"
          ? t.changes.problems.unchanged
          : null;
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (problem === null) onSubmit(cleanTitle(text));
  };
  return (
    <form onSubmit={submit} className="flex flex-col gap-2">
      <label className="flex flex-col gap-1 text-xs text-muted-foreground">
        {p.editLabel}
        <Input
          autoFocus
          lang="fr"
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => e.key === "Escape" && onCancel()}
          aria-invalid={note !== null}
          className="text-foreground"
        />
      </label>
      {note && <p className="text-xs text-warn">{note}</p>}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" size="sm" disabled={problem !== null || pending}>
          <Check aria-hidden />
          {pending ? p.applying : p.confirm}
        </Button>
        <Button type="button" size="sm" variant="ghost" disabled={pending} onClick={onCancel}>
          <X aria-hidden />
          {p.cancel}
        </Button>
      </div>
    </form>
  );
}

/**
 * What was applied and, while the change can still be undone, its « Annuler » (via the chat). A rename says the title
 * applied; the other operations say « Appliquée » (the card above still shows what they did).
 */
function Applied({ view }: { view: ProposalView }) {
  const t = useT();
  const p = t.changes.proposal;
  const history = useHistory(view.target.key);
  const undo = useUndo("chat");
  const entry = history.data?.find((e) => e.id === view.entry_id);
  const rename = view.operation === "rename";
  return (
    <div className="flex flex-col gap-2">
      <p className="flex flex-wrap items-center gap-2 text-xs text-ok">
        <span lang="fr">{rename ? p.applied(view.applied ?? "") : p.appliedChange}</span>
        {entry?.undo.possible && (
          <Button size="xs" variant="outline" className="ml-auto" disabled={undo.isPending} onClick={() => undo.mutate(entry.id)}>
            <Undo2 aria-hidden />
            {rename ? p.undo : p.undoChange}
          </Button>
        )}
      </p>
      {entry?.undone_by != null && <p className="text-xs text-muted-foreground">{rename ? p.undone : p.undoneChange}</p>}
      {undo.isError && <ErrorNote error={undo.error} byStatus={{ 409: t.changes.history.undoConflict }} tone="warn" />}
    </div>
  );
}
