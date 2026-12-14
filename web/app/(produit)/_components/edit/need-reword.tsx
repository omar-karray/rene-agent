"use client";

import { useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { Pencil } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import type { Dictionary } from "@/lib/i18n/fr";
import { editNeedBody, ready } from "@/lib/po-edits";
import { PreviewNote, useChangeFlow } from "./change-dialog";
import { PANEL_EDIT, problemOf, problemText, type EditedNeed } from "./need-edit";

/*
 * « Reformuler »: a need's sentence rewritten in place, in the side panel (R5). Plain on purpose (owner's scope note,
 * 2026-12-14): a shared kit field will take its place, the assistant's words in violet and the PO's additions in the
 * PO's colour, track-changes style; until then this one file is all there is to swap. Enter saves once the preview
 * says it applies, Shift+Enter starts a line, Esc leaves it as it was; focus returns to the pencil.
 */

/**
 * « Reformuler »: the pencil, and the field that takes the statement's place while the PO rewrites it. Focus goes to
 * the field, then back to the pencil when it closes.
 */
export function useNeedReword({ need, name, t }: { need: EditedNeed; name: string; t: Dictionary }): {
  button: ReactNode;
  editor: ReactNode | undefined;
} {
  const w = t.changes.po.need;
  const [editing, setEditing] = useState(false);
  const pencil = useRef<HTMLButtonElement>(null);
  const close = () => {
    setEditing(false);
    requestAnimationFrame(() => pencil.current?.focus());
  };
  const button = (
    <Tooltip>
      <TooltipTrigger asChild>
        <Button
          ref={pencil}
          variant="ghost"
          size="icon-xs"
          className="text-muted-foreground hover:text-foreground"
          aria-label={w.rewordLabel(name)}
          onClick={() => setEditing(true)}
        >
          <Pencil aria-hidden />
        </Button>
      </TooltipTrigger>
      <TooltipContent>{w.reword}</TooltipContent>
    </Tooltip>
  );
  return { button, editor: editing ? <NeedRewordField need={need} name={name} onDone={close} t={t} /> : undefined };
}

function NeedRewordField({ need, name, onDone, t }: { need: EditedNeed; name: string; onDone: () => void; t: Dictionary }) {
  const w = t.changes.po.need;
  const [text, setText] = useState(need.statement);
  const body = editNeedBody(need, text);
  const flow = useChangeFlow(ready(body));
  const keys = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Escape") {
      event.preventDefault();
      onDone();
    }
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      flow.confirm(onDone);
    }
  };
  return (
    <div {...{ [PANEL_EDIT]: "" }} className="flex flex-col gap-1.5">
      <Textarea
        autoFocus
        lang="fr"
        value={text}
        aria-label={w.rewordLabel(name)}
        aria-invalid={problemOf(body) === "short" || problemOf(body) === "too_long" || undefined}
        onChange={(event) => setText(event.target.value)}
        onFocus={(event) => event.currentTarget.setSelectionRange(event.currentTarget.value.length, event.currentTarget.value.length)}
        onKeyDown={keys}
        className="min-h-0 resize-none px-2 py-1.5 text-sm leading-5 font-medium md:text-sm"
      />
      <PreviewNote flow={flow} problem={problemText(problemOf(body), t)} t={t} compact />
      <div className="flex flex-wrap items-center gap-1.5">
        <Button size="xs" onClick={() => flow.confirm(onDone)} disabled={!flow.ready}>
          {flow.apply.isPending ? w.saving : w.save}
        </Button>
        <Button size="xs" variant="ghost" onClick={onDone} disabled={flow.apply.isPending}>
          {w.cancel}
        </Button>
        <span className="ml-auto text-[11px] text-muted-foreground">{w.keys}</span>
      </div>
    </div>
  );
}
