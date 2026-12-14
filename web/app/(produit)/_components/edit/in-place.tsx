"use client";

import { useEffect, useEffectEvent, useRef, useState, type ReactNode, type RefObject } from "react";
import { Pencil } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";

/*
 * Editing in place, the analysis's way (R5, ADR-127 rule 5): a text shows with its own pencil, on hover and on focus
 * (always on a screen without hover); the pencil puts the field in the text's place, the rest stays as read; the field
 * saves or leaves, and the focus comes back to the pencil. A need's « Reformuler » (need-reword.tsx) and each part of
 * a story (story-fields.tsx) use it, so both read and behave alike. The field is the caller's (the marked edit, or a
 * scale); its foot (`InPlaceFoot`) is shared.
 */

/** The row a pencil belongs to: hovering it, or a focus inside it, shows the row's controls (`IN_PLACE_CONTROLS`). */
export const IN_PLACE_ROW = "group/in-place";

/**
 * A row's controls (the pencil, a remove): hidden until the row is hovered or holds the keyboard focus, or a menu of
 * theirs is open, or the panel put the focus on them (`data-asked`); always shown on a screen without hover.
 */
export const IN_PLACE_CONTROLS =
  "opacity-0 transition-opacity group-hover/in-place:opacity-100 group-has-[:focus-visible]/in-place:opacity-100 has-[[data-state=open]]:opacity-100 has-[[data-asked]]:opacity-100 [@media(hover:none)]:opacity-100";

/**
 * The pencil, and whether its field is open. `onOpenChange` hears the field open and close (and close when it goes
 * away with the row): the panel holds its decision while a field is open. `pencilRef`: the caller's own ref, to put the
 * focus on it from outside (`focusAsked`), or the trigger the caller draws itself (a « + »): the focus comes back to it.
 */
export function useInPlace({
  label,
  tooltip,
  onOpenChange,
  pencilRef,
  initiallyOpen = false,
}: {
  /** The pencil's accessible name (« Reformuler le besoin n° 2 de FB-12 »). */
  label: string;
  tooltip: string;
  onOpenChange?: (open: boolean) => void;
  pencilRef?: RefObject<HTMLButtonElement | null>;
  /** Open as it mounts (a list's first item, asked from outside the list). */
  initiallyOpen?: boolean;
}): { editing: boolean; open: () => void; close: () => void; button: ReactNode } {
  const [editing, setEditing] = useState(initiallyOpen);
  const own = useRef<HTMLButtonElement>(null);
  const pencil = pencilRef ?? own;
  const tell = useEffectEvent((open: boolean) => onOpenChange?.(open));
  useEffect(() => {
    if (!editing) return;
    tell(true);
    return () => tell(false);
  }, [editing]);
  const close = () => {
    setEditing(false);
    requestAnimationFrame(() => pencil.current?.focus());
  };
  const open = () => setEditing(true);
  const button = (
    <Tooltip>
      <TooltipTrigger asChild>
        <Button
          ref={pencil}
          variant="ghost"
          size="icon-xs"
          className="text-muted-foreground hover:text-foreground"
          aria-label={label}
          onClick={open}
        >
          <Pencil aria-hidden />
        </Button>
      </TooltipTrigger>
      <TooltipContent>{tooltip}</TooltipContent>
    </Tooltip>
  );
  return { editing, open, close, button };
}

/**
 * Puts the focus on a pencil the PO asked for from elsewhere (the chat card's « Modifier »), and keeps it shown while
 * it holds the focus: a programmatic focus after a click is not `:focus-visible`.
 */
export function focusAsked(pencil: HTMLButtonElement | null): void {
  if (!pencil) return;
  pencil.dataset.asked = "";
  pencil.addEventListener("blur", () => delete pencil.dataset.asked, { once: true });
  pencil.focus({ focusVisible: true } as FocusOptions);
  pencil.scrollIntoView({ block: "nearest" });
}

/**
 * The field's foot, on one line: « Enregistrer » (off until the field can be saved; none where a choice saves at once),
 * « Annuler », and on the right how many words are the PO's and the keys.
 */
export function InPlaceFoot({
  onSave,
  onCancel,
  ready,
  saving,
  yours,
  keys,
  words,
}: {
  onSave?: () => void;
  onCancel: () => void;
  ready?: boolean;
  saving: boolean;
  /** « 3 mots de vous », or nothing while none is the PO's. */
  yours?: string | null;
  keys: string;
  words: { save: string; saving: string; cancel: string };
}) {
  return (
    <div className="flex flex-wrap items-center gap-1.5">
      {onSave ? (
        <Button size="xs" onClick={onSave} disabled={!ready || saving}>
          {saving ? words.saving : words.save}
        </Button>
      ) : (
        saving && <span className="text-xs text-muted-foreground">{words.saving}</span>
      )}
      <Button size="xs" variant="ghost" onClick={onCancel} disabled={saving}>
        {words.cancel}
      </Button>
      <span className="ml-auto text-[11px] text-muted-foreground">
        {yours && <span className="text-foreground">{yours} · </span>}
        {keys}
      </span>
    </div>
  );
}
