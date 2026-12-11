"use client";

import { ArrowLeft } from "lucide-react";
import { useRef, useState, type PointerEvent as ReactPointerEvent, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { BENCH } from "../dictionary";
import { useTarget } from "../target";
import { setName, type Folder, type RecordedMade, type SetSummary } from "./api";
import { ConversationView, ImportView } from "./draft-sources";
import { DraftView, SetEditView, type LayerOption } from "./set-editor";
import { SetsManager } from "./sets-manager";

/*
 * The sets' side panel (owner, round 6: « side panels, not modals, for the sets, built like the Edit sessions sheet
 * but wider: up to half the screen »). One panel, one view at a time: the sets by folder (« Manage sets »), a set
 * edited, a draft to save, the generator, a conversation or a file read into a draft. Each view but the list has
 * « All sets » to go back. The panel's left edge drags it wider or narrower, between 28rem and half the screen.
 */

const W = BENCH.sets.panel;
const MIN_PX = 448;

export type PanelView =
  | { kind: "manage" }
  | { kind: "edit"; setId: string }
  | { kind: "draft"; draftId: string }
  | { kind: "generate" }
  | { kind: "conversation" }
  | { kind: "import" };

/** The panel's width while dragged: its left edge follows the pointer, held between 28rem and half the screen. */
function useDragWidth() {
  const [width, setWidth] = useState<number | null>(null);
  const dragging = useRef(false);
  const onPointerDown = (e: ReactPointerEvent<HTMLDivElement>) => {
    dragging.current = true;
    e.currentTarget.setPointerCapture(e.pointerId);
  };
  const onPointerMove = (e: ReactPointerEvent<HTMLDivElement>) => {
    if (!dragging.current) return;
    const half = window.innerWidth / 2;
    setWidth(Math.round(Math.min(half, Math.max(MIN_PX, window.innerWidth - e.clientX))));
  };
  const onPointerUp = () => {
    dragging.current = false;
  };
  return { width, handle: { onPointerDown, onPointerMove, onPointerUp, onPointerCancel: onPointerUp } };
}

export function SetsPanel({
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
  /** The view shown; null: the panel is closed. */
  view: PanelView | null;
  onView: (view: PanelView | null) => void;
  sets: SetSummary[];
  folders: Folder[];
  setId: string | null;
  older: boolean;
  /** The layers a question may take, as the system under test names them. */
  layers?: LayerOption[];
  /** How a set was made, as the system under test says it (the edit view, folded at its foot). */
  details?: (setId: string) => ReactNode;
  /** The generator's view, with the system under test's inputs in it. */
  generator: ReactNode;
  /** A set opened in the workbench: the panel closes. */
  onOpen: (id: string) => void;
  /** A draft saved: the page opens the new set. */
  onSaved: (saved: SetSummary) => void;
  onDuplicated: (copy: SetSummary) => void;
  onRecorded: (made: RecordedMade) => void;
}) {
  const { name } = useTarget();
  const { width, handle } = useDragWidth();
  const toList = () => onView({ kind: "manage" });
  const summary = view?.kind === "edit" ? sets.find((s) => s.set === view.setId) : undefined;
  const heading = (() => {
    switch (view?.kind) {
      case "edit": {
        const n = summary ? setName(summary) : view.setId;
        return { title: summary?.read_only ? W.view(n) : W.edit(n), lead: BENCH.sets.edit.description };
      }
      case "draft":
        return { title: W.draft, lead: W.draftLead };
      case "generate":
        return { title: W.generate, lead: W.generateLead(name) };
      case "conversation":
        return { title: W.conversation, lead: null };
      case "import":
        return { title: W.import, lead: null };
      default:
        return { title: W.manage, lead: W.manageLead(sets.filter((s) => !s.read_only).length, folders.length) };
    }
  })();
  return (
    <Sheet open={view !== null} onOpenChange={(o) => !o && onView(null)}>
      <SheetContent
        side="right"
        style={width ? { width, maxWidth: "50vw" } : undefined}
        className="w-full gap-0 data-[side=right]:w-full data-[side=right]:sm:w-[46rem] data-[side=right]:sm:max-w-[50vw]"
      >
        <div
          role="separator"
          aria-orientation="vertical"
          aria-label={W.resize}
          title={W.resize}
          {...handle}
          className="absolute inset-y-0 left-0 z-10 hidden w-1.5 cursor-col-resize hover:bg-gen/20 sm:block"
        />
        <SheetHeader className="border-b pr-12">
          {view && view.kind !== "manage" && (
            <Button size="xs" variant="ghost" className="-ml-2 w-fit text-muted-foreground" onClick={toList}>
              <ArrowLeft aria-hidden /> {BENCH.sets.back}
            </Button>
          )}
          <SheetTitle lang={view?.kind === "edit" ? "fr" : undefined}>{heading.title}</SheetTitle>
          {heading.lead && <SheetDescription>{heading.lead}</SheetDescription>}
        </SheetHeader>
        <div className="scroll-thin min-h-0 flex-1 overflow-y-auto px-5 py-4">
          {view?.kind === "manage" && (
            <SetsManager
              sets={sets}
              folders={folders}
              setId={setId}
              older={older}
              onOpen={onOpen}
              onEdit={(id) => onView({ kind: "edit", setId: id })}
              onDraft={(id) => onView({ kind: "draft", draftId: id })}
              onDuplicated={onDuplicated}
              onRecorded={onRecorded}
            />
          )}
          {view?.kind === "edit" && (
            <SetEditView
              key={view.setId}
              setId={view.setId}
              summary={summary}
              folders={folders}
              layers={layers}
              details={details?.(view.setId)}
              onDone={toList}
              onDuplicated={(copy) => {
                onDuplicated(copy);
                onView({ kind: "edit", setId: copy.set });
              }}
            />
          )}
          {view?.kind === "draft" && (
            <DraftView key={view.draftId} draftId={view.draftId} folders={folders} layers={layers} onSaved={onSaved} onClosed={toList} />
          )}
          {view?.kind === "generate" && generator}
          {view?.kind === "conversation" && <ConversationView onDraft={(id) => onView({ kind: "draft", draftId: id })} />}
          {view?.kind === "import" && <ImportView onDraft={(id) => onView({ kind: "draft", draftId: id })} />}
        </div>
      </SheetContent>
    </Sheet>
  );
}
