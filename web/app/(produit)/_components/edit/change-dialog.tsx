"use client";

import { useEffect, useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { useApply, usePreview, type ChangeView, type OperationArgs } from "@/lib/changes";
import type { Dictionary } from "@/lib/i18n/fr";
import { DESTRUCTIVE, type PanelOperation } from "@/lib/po-edits";
import { cn } from "@/lib/utils";
import { changeLine } from "../analysis-edit";
import { ErrorNote } from "../error-note";
import { SectionLabel } from "../text";
import { useShowDone } from "./done";

/*
 * The flow every edit of a panel shares (R5, the page operations' own, ADR-065): what the PO typed or picked becomes
 * an operation's body (lib/po-edits.ts); the API says what it would change, or why it cannot (`POST /changes/preview`,
 * nothing written), as they type, settled 300 ms; only « confirmer » writes (`POST /changes`). The change goes into
 * the live memory (`useApply` → `rememberChange`), so every screen plays it, and into the object's « Historique »;
 * the panel's « C'est fait » line says it with « Annuler ». A refusal says its reason where the PO is.
 */

const SETTLE_MS = 300;

/** The body once the PO stopped typing for a moment (the same object while it does not change). */
function useSettled(args: OperationArgs | null): OperationArgs | null {
  const key = JSON.stringify(args);
  const [settled, setSettled] = useState(args);
  useEffect(() => {
    const id = window.setTimeout(() => setSettled(key === "null" ? null : (JSON.parse(key) as OperationArgs)), SETTLE_MS);
    return () => window.clearTimeout(id);
  }, [key]);
  return settled;
}

export type ChangeFlow = ReturnType<typeof useChangeFlow>;

/**
 * Preview as they type, then apply what was previewed; `ready`: the preview says it applies, nothing pending.
 * `threadId`: made from a step's card of that conversation (ADR-127), logged in its thread.
 */
export function useChangeFlow(args: OperationArgs | null, threadId: string | null = null) {
  const settled = useSettled(args);
  const preview = usePreview(settled);
  const apply = useApply();
  const showDone = useShowDone();
  const pending = JSON.stringify(args) !== JSON.stringify(settled);
  const ready =
    args !== null && !pending && preview.isSuccess && preview.data.refused === null && !preview.isFetching && !apply.isPending;
  const confirm = (onApplied?: (view: ChangeView) => void) => {
    if (!ready || settled === null) return;
    apply.mutate(threadId ? { args: settled, threadId } : settled, {
      onSuccess: (view) => {
        showDone(view);
        onApplied?.(view);
      },
    });
  };
  return { args: settled, pending, preview, apply, ready, confirm };
}

/** What the API says the change would do, or why it cannot; or what the PO still has to fix (`problem`). */
export function PreviewNote({
  flow,
  problem,
  t,
  compact = false,
}: {
  flow: ChangeFlow;
  problem?: string | null;
  t: Dictionary;
  /** Under an inline field: one quiet line, no frame. */
  compact?: boolean;
}) {
  const e = t.changes.edit;
  const { preview } = flow;
  let body: ReactNode = null;
  if (problem) {
    body = <p className="text-xs text-warn">{problem}</p>;
  } else if (flow.args === null && !flow.pending) {
    body = null;
  } else if (flow.pending || preview.isPending || preview.isFetching) {
    body = <p className="text-xs text-muted-foreground">{e.previewing}</p>;
  } else if (preview.isError) {
    body = <ErrorNote error={preview.error} />;
  } else if (preview.data.refused !== null) {
    body = (
      <p role="alert" className={cn("text-sm text-warn", !compact && "rounded-md border border-warn-line bg-warn-subtle px-3 py-2")}>
        {e.refused[preview.data.refused]}
      </p>
    );
  } else if (preview.data.detail) {
    const line = changeLine(preview.data.operation, preview.data.detail, t);
    body = compact ? (
      <p className="text-xs text-muted-foreground" lang="fr">
        <span className="font-medium text-foreground">{e.willDo} · </span>
        {line}
      </p>
    ) : (
      <div className="flex flex-col gap-1 rounded-md border px-3 py-2">
        <SectionLabel>{e.willDo}</SectionLabel>
        <p className="text-sm" lang="fr">
          {line}
        </p>
        <p className="text-xs text-muted-foreground">{e.kept}</p>
      </div>
    );
  }
  return (
    <div aria-live="polite" className="flex min-h-0 flex-col gap-2 empty:hidden">
      {body}
    </div>
  );
}

/**
 * One edit's dialog: its fields (`children`), then the preview, then « Annuler » / its confirm. `args` null: something
 * is still to choose or to fix (`problem` says what, once the PO touched the field). Focus goes back to what opened
 * it (the menu's button) when it closes.
 */
export function ChangeDialog({
  operation,
  subject,
  args,
  problem,
  onOpenChange,
  onApplied,
  t,
  children,
  threadId = null,
}: {
  operation: PanelOperation;
  /** The key (or the need's name) the dialog's title names. */
  subject: string;
  args: OperationArgs | null;
  problem?: string | null;
  onOpenChange: (open: boolean) => void;
  onApplied?: (view: ChangeView) => void;
  t: Dictionary;
  children?: ReactNode;
  threadId?: string | null;
}) {
  const w = t.changes.po;
  const e = t.changes.edit;
  const flow = useChangeFlow(args, threadId);
  return (
    <Dialog open onOpenChange={onOpenChange}>
      <DialogContent closeLabel={e.cancel} className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle lang="fr">{w.titles[operation](subject)}</DialogTitle>
          <DialogDescription>{w.hints[operation]}</DialogDescription>
        </DialogHeader>
        <form
          id={`change-${operation}`}
          className="flex flex-col gap-4"
          onSubmit={(event) => {
            event.preventDefault();
            flow.confirm((view) => {
              onOpenChange(false);
              onApplied?.(view);
            });
          }}
        >
          {children}
          <PreviewNote flow={flow} problem={problem} t={t} />
        </form>
        {flow.apply.isError && <ErrorNote error={flow.apply.error} byStatus={{ 409: e.conflict }} tone="warn" />}
        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)} disabled={flow.apply.isPending}>
            {e.cancel}
          </Button>
          <Button
            type="submit"
            form={`change-${operation}`}
            variant={DESTRUCTIVE.has(operation) ? "destructive" : "default"}
            disabled={!flow.ready}
          >
            {flow.apply.isPending ? e.applying : w.confirm[operation]}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
