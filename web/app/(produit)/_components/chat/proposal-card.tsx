"use client";

import { useState, type FormEvent } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, Check, Pencil, Undo2, X } from "lucide-react";
import { useT } from "@/components/locale";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api } from "@/lib/api";
import {
  MAX_TITLE,
  cleanTitle,
  invalidateTitles,
  titleProblem,
  useHistory,
  useProposal,
  useUndo,
  type DecisionAction,
  type ProposalView,
} from "@/lib/changes";
import { AiText } from "../ai";
import { ErrorNote } from "../error-note";
import { PANEL_TRIGGER } from "../feedback-sheet";
import { useOpenRef } from "./refs";

/**
 * A change René proposed in the chat (`propose_rename`, ADR-063): the diff, then Appliquer / Modifier / Ignorer. The
 * decision goes to `POST /proposals/{id}/decision`, the only way to resume the proposal's graph: the model never
 * applies anything. René's proposed title is his text (violet); the title before, and the PO's edit, are not.
 */
export function ProposalCard({ proposalId }: { proposalId: number }) {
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
      void invalidateTitles(queryClient);
    },
  });

  if (proposal.isPending) return <p className="text-xs text-muted-foreground">{p.loading}</p>;
  if (proposal.isError) return <ErrorNote error={proposal.error} byStatus={{ 404: p.notFound }} />;
  const view = proposal.data;
  const { target } = view;
  const waiting = view.status === "waiting";

  return (
    <article className="flex flex-col gap-3 rounded-lg border bg-background p-3 text-sm">
      <header className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="flex flex-wrap items-center gap-2 font-semibold">
          {p.title}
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

      <dl className="grid grid-cols-[auto_1fr] items-baseline gap-x-3 gap-y-1" lang="fr">
        <dt className="text-xs text-muted-foreground">{p.before}</dt>
        <dd className="text-muted-foreground line-through decoration-muted-foreground/50">{view.before}</dd>
        <dt className="text-xs text-muted-foreground">{p.after}</dt>
        <dd className="flex items-center gap-1.5">
          <ArrowRight className="size-3.5 shrink-0 text-muted-foreground" aria-hidden />
          <AiText lang="fr">{view.after}</AiText>
        </dd>
      </dl>

      {waiting && !editing && (
        <>
          <p className="rounded-md bg-muted/60 px-2 py-1.5 text-xs">{p.waiting}</p>
          <footer className="flex flex-wrap items-center gap-2">
            <Button size="sm" disabled={decide.isPending} onClick={() => decide.mutate({ action: "apply" })}>
              <Check aria-hidden />
              {decide.isPending && decide.variables.action === "apply" ? p.applying : p.apply}
            </Button>
            <Button size="sm" variant="outline" disabled={decide.isPending} onClick={() => setEditing(true)}>
              <Pencil aria-hidden />
              {p.edit}
            </Button>
            <Button size="sm" variant="ghost" disabled={decide.isPending} onClick={() => decide.mutate({ action: "reject" })}>
              <X aria-hidden />
              {p.reject}
            </Button>
          </footer>
        </>
      )}
      {waiting && editing && (
        <EditForm
          view={view}
          pending={decide.isPending}
          onCancel={() => setEditing(false)}
          onSubmit={(title) => decide.mutate({ action: "edit", title })}
        />
      )}

      {view.status === "applied" && view.applied !== null && <Applied view={view} />}
      {view.status === "rejected" && <p className="text-xs text-muted-foreground">{p.rejected}</p>}
      {view.status === "stale" && <p className="text-xs text-warn">{p.stale}</p>}
      {decide.isError && <ErrorNote error={decide.error} byStatus={{ 409: p.conflict }} />}
    </article>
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

/** The title applied and, while the change can still be undone, « Annuler le renommage » (via the chat). */
function Applied({ view }: { view: ProposalView }) {
  const t = useT();
  const p = t.changes.proposal;
  const history = useHistory(view.target.key);
  const undo = useUndo("chat");
  const entry = history.data?.find((e) => e.id === view.entry_id);
  return (
    <div className="flex flex-col gap-2">
      <p className="flex flex-wrap items-center gap-2 text-xs text-ok">
        <span lang="fr">{p.applied(view.applied ?? "")}</span>
        {entry?.undo.possible && (
          <Button size="xs" variant="outline" className="ml-auto" disabled={undo.isPending} onClick={() => undo.mutate(entry.id)}>
            <Undo2 aria-hidden />
            {p.undo}
          </Button>
        )}
      </p>
      {entry?.undone_by != null && <p className="text-xs text-muted-foreground">{p.undone}</p>}
      {undo.isError && <ErrorNote error={undo.error} byStatus={{ 409: t.changes.history.undoConflict }} tone="warn" />}
    </div>
  );
}
