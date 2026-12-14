"use client";

import { useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { Pencil } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { MAX_TITLE, cleanTitle, titleProblem, useRename, type TargetType } from "@/lib/changes";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatKey } from "@/lib/keys";
import { ErrorNote } from "../error-note";
import { useShowDone } from "./done";
import { PANEL_EDIT } from "./need-edit";

/*
 * « Renommer » in the side panel's title (R5: « only in the panel's title and a few chosen places »): a request's
 * title or a theme's name, edited where it shows. A pencil beside the title on hover and focus; the field takes the
 * title's place, Enter saves, Esc leaves it as it was and the focus comes back to the pencil. A rename has no preview
 * (its result is the words typed, ADR-063); the panel's « C'est fait » line offers « Annuler ».
 */
export function useTitleRename({
  type,
  id,
  shown,
  t,
}: {
  type: TargetType;
  id: number;
  shown: string;
  t: Dictionary;
}): { button: ReactNode; editor: ReactNode | undefined } {
  const c = t.changes;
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
          className="shrink-0 text-muted-foreground hover:text-foreground"
          aria-label={c.renameLabel[type]}
          onClick={() => setEditing(true)}
        >
          <Pencil aria-hidden />
        </Button>
      </TooltipTrigger>
      <TooltipContent>{c.rename}</TooltipContent>
    </Tooltip>
  );
  return { button, editor: editing ? <TitleField type={type} id={id} shown={shown} onDone={close} t={t} /> : undefined };
}

function TitleField({ type, id, shown, onDone, t }: { type: TargetType; id: number; shown: string; onDone: () => void; t: Dictionary }) {
  const c = t.changes;
  const [text, setText] = useState(shown);
  const rename = useRename(type, id);
  const showDone = useShowDone();
  const problem = titleProblem(text, type, shown);
  const note = problem === "too_long" ? c.problems.too_long(MAX_TITLE[type]) : problem === "empty" ? c.problems.empty : null;
  const save = () => {
    if (problem !== null || rename.isPending) return;
    rename.mutate(cleanTitle(text), {
      onSuccess: (view) => {
        showDone(view);
        onDone();
      },
    });
  };
  const keys = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Escape") {
      event.preventDefault();
      onDone();
    }
    if (event.key === "Enter") {
      event.preventDefault();
      save();
    }
  };
  return (
    <div {...{ [PANEL_EDIT]: "" }} className="flex min-w-0 flex-1 flex-col gap-1">
      <Input
        autoFocus
        lang="fr"
        value={text}
        aria-label={`${c.fieldLabel[type]} · ${formatKey(type, id)}`}
        aria-invalid={note !== null || undefined}
        onChange={(event) => setText(event.target.value)}
        onFocus={(event) => event.currentTarget.select()}
        onKeyDown={keys}
        className="h-8 text-base font-semibold"
      />
      <p className="flex flex-wrap items-center gap-x-2 text-[11px] text-muted-foreground">
        {note ? <span className="text-warn">{note}</span> : <span>{rename.isPending ? c.saving : t.changes.po.title.keys}</span>}
      </p>
      {rename.isError && <ErrorNote error={rename.error} />}
    </div>
  );
}
