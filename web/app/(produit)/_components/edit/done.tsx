"use client";

import { createContext, useContext, useState, type ReactNode } from "react";
import { Check, Undo2, X } from "lucide-react";
import { useT } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { useUndo, type ChangeView } from "@/lib/changes";
import { cn } from "@/lib/utils";
import { ErrorNote } from "../error-note";
import { changeText } from "./lines";

/*
 * « C'est fait » after an edit in a panel (R5): one quiet line at the panel's top, what changed in words, and
 * « Annuler » while the PO is still there. The edit may have removed what it was made on (a need deleted, a theme
 * merged away), so the line lives above the object's view: the side panel holds one for every view it shows
 * (`DoneScope` in the sheet), a pane outside it (the bug sheet in Stories) holds its own. The change is also in the
 * object's « Historique », where « Annuler » stays.
 */

type Done = { view: ChangeView; undone: boolean };
type DoneApi = { done: Done | null; show: (view: ChangeView) => void; clear: () => void; undone: () => void };

const DoneContext = createContext<DoneApi | null>(null);

/** Where the « C'est fait » line of the edits made below it shows. */
export function DoneScope({ children }: { children: ReactNode }) {
  const [done, setDone] = useState<Done | null>(null);
  const api: DoneApi = {
    done,
    show: (view) => setDone({ view, undone: false }),
    clear: () => setDone(null),
    undone: () => setDone((d) => (d ? { ...d, undone: true } : d)),
  };
  return <DoneContext.Provider value={api}>{children}</DoneContext.Provider>;
}

/** An edit applied: its line shows in the nearest scope (none: the history alone says it). */
export function useShowDone(): (view: ChangeView) => void {
  const api = useContext(DoneContext);
  return api?.show ?? (() => undefined);
}

/** The line itself, where the scope shows it. */
export function DoneLine({ className }: { className?: string }) {
  const t = useT();
  const w = t.changes.po.done;
  const api = useContext(DoneContext);
  const undo = useUndo("screen");
  if (!api?.done) return null;
  const { view, undone } = api.done;
  return (
    <div
      role="status"
      className={cn("flex items-start gap-2 rounded-md border bg-muted/40 px-3 py-2 text-xs animate-in fade-in-0 duration-150", className)}
    >
      <Check aria-hidden className="mt-px size-3.5 shrink-0 text-ok" />
      <p className="min-w-0 flex-1 leading-4" lang="fr">
        {undone ? w.undone : w.line(changeText(view.operation, view.detail, t))}
      </p>
      {!undone && view.undo.possible && (
        <Button
          variant="outline"
          size="xs"
          className="-my-0.5 shrink-0"
          disabled={undo.isPending}
          onClick={() => undo.mutate(view.id, { onSuccess: api.undone })}
        >
          <Undo2 aria-hidden />
          {undo.isPending ? w.undoing : w.undo}
        </Button>
      )}
      <Button variant="ghost" size="icon-xs" className="-my-0.5 shrink-0 text-muted-foreground" aria-label={w.dismiss} onClick={api.clear}>
        <X aria-hidden />
      </Button>
      {undo.isError && <ErrorNote error={undo.error} byStatus={{ 409: t.changes.history.undoConflict }} tone="warn" />}
    </div>
  );
}
