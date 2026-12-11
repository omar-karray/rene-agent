"use client";

import type { ReactNode } from "react";
import { ModalShell, type ModalSecondary, type ModalSize } from "@/components/kit/console/modal";
import { BENCH } from "../dictionary";
import type { Folder, RecordedMade, SetSummary } from "./api";
import { ConversationView, ImportView } from "./draft-sources";
import { DraftView, SetEditView, type LayerOption } from "./set-editor";
import { SetsManagerFrame, useSetsManager } from "./sets-manager";

/*
 * The sets dialog (round 7: « Manage sets » and every set flow in the console's `lg` modal, replacing round 6's side
 * panel). One window, one view at a time, each a `ModalFrame` with its own title and one primary: the manager, a set
 * edited, a draft to save, the generator, a conversation or a file read into a draft. A view reached from the manager
 * says « Back to sets » where Cancel would be; one opened straight from the card (« New set ▾ », a row's « Edit »)
 * says Cancel and closes. The manager, a set and the generator hold the `lg` window (its height kept, their panes
 * scroll); a short form (a conversation's thread id, a file's YAML) takes `md`, whose height follows its content. The
 * size changes only between views of different kinds, never while typing in one.
 */

export type DialogView =
  | { kind: "manage" }
  | { kind: "edit"; setId: string }
  | { kind: "draft"; draftId: string }
  | { kind: "generate" }
  | { kind: "conversation" }
  | { kind: "import" };

/** A view, and whether the manager opened it (its footer then goes back to the manager). */
export type DialogState = DialogView & { fromManager?: boolean };

/** The window a view takes: `md` for a short form, `lg` for the rest. */
export const viewSize = (view: DialogView | null): ModalSize => (view?.kind === "conversation" || view?.kind === "import" ? "md" : "lg");

export function SetsDialog({
  view,
  onView,
  sets,
  folders,
  setId,
  older,
  layers = [],
  details,
  generator,
  onOpen,
  onSaved,
  onDuplicated,
  onRecorded,
}: {
  /** The view shown; null: the dialog is closed. */
  view: DialogState | null;
  onView: (view: DialogState | null) => void;
  sets: SetSummary[];
  folders: Folder[];
  setId: string | null;
  older: boolean;
  /** The layers a question may take, as the system under test names them. */
  layers?: LayerOption[];
  /** How a set was made, as the system under test says it (the edit view, folded at its foot). */
  details?: (setId: string) => ReactNode;
  /** The generator's view, with the system under test's inputs in it; told its footer's quiet action and how to close. */
  generator: (frame: { secondary?: ModalSecondary; onClose: () => void; onDraft: (id: string) => void }) => ReactNode;
  /** A set opened in the workbench: the dialog closes. */
  onOpen: (id: string) => void;
  /** A draft saved: the page opens the new set. */
  onSaved: (saved: SetSummary) => void;
  onDuplicated: (copy: SetSummary) => void;
  onRecorded: (made: RecordedMade) => void;
}) {
  const close = () => onView(null);
  // From the manager: back to it; else the view is the dialog's only one, and Cancel closes it.
  const back = view?.fromManager ? () => onView({ kind: "manage" }) : close;
  const secondary: ModalSecondary | undefined = view?.fromManager ? { label: BENCH.sets.views.back, onClick: back } : undefined;
  const toDraft = (draftId: string) => onView({ kind: "draft", draftId, fromManager: view?.fromManager });
  return (
    <ModalShell open={view !== null} onOpenChange={(o) => !o && close()} size={viewSize(view)}>
      {view?.kind === "manage" && (
        <Manager
          sets={sets}
          folders={folders}
          setId={setId}
          older={older}
          onClose={close}
          onOpen={onOpen}
          onEdit={(id) => onView({ kind: "edit", setId: id, fromManager: true })}
          onDraft={(id) => onView({ kind: "draft", draftId: id, fromManager: true })}
          onDuplicated={onDuplicated}
          onRecorded={onRecorded}
        />
      )}
      {view?.kind === "edit" && (
        <SetEditView
          key={view.setId}
          setId={view.setId}
          summary={sets.find((s) => s.set === view.setId)}
          folders={folders}
          layers={layers}
          details={details?.(view.setId)}
          secondary={secondary}
          onClose={close}
          onDone={back}
          onDuplicated={(copy) => {
            onDuplicated(copy);
            onView({ kind: "edit", setId: copy.set, fromManager: view.fromManager });
          }}
        />
      )}
      {view?.kind === "draft" && (
        <DraftView key={view.draftId} draftId={view.draftId} folders={folders} layers={layers} secondary={secondary} onClose={close} onSaved={onSaved} onClosed={back} />
      )}
      {view?.kind === "generate" && generator({ secondary, onClose: close, onDraft: toDraft })}
      {view?.kind === "conversation" && <ConversationView secondary={secondary} onClose={close} onDraft={toDraft} />}
      {view?.kind === "import" && <ImportView secondary={secondary} onClose={close} onDraft={toDraft} />}
    </ModalShell>
  );
}

function Manager({
  sets,
  folders,
  setId,
  older,
  onClose,
  ...cb
}: {
  sets: SetSummary[];
  folders: Folder[];
  setId: string | null;
  older: boolean;
  onClose: () => void;
  onOpen: (id: string) => void;
  onEdit: (id: string) => void;
  onDraft: (id: string) => void;
  onDuplicated: (copy: SetSummary) => void;
  onRecorded: (made: RecordedMade) => void;
}) {
  const state = useSetsManager({ sets, folders, setId, older }, cb);
  return <SetsManagerFrame state={state} onClose={onClose} />;
}
