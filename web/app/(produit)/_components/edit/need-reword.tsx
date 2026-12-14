"use client";

import { useMemo, useRef, useState, type ReactNode } from "react";
import { Pencil } from "lucide-react";
import { MarkedEdit } from "@/components/kit/marked/marked-edit";
import { markedRuns, wordCounts } from "@/components/kit/marked/runs";
import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import type { Dictionary } from "@/lib/i18n/fr";
import { editNeedBody, ready } from "@/lib/po-edits";
import { statementBase, statementByPo, type Stated } from "@/lib/written-by";
import { AiMark, PoMark, PoWords } from "../ai";
import { PreviewNote, useChangeFlow } from "./change-dialog";
import { PANEL_EDIT, problemOf, problemText, type EditedNeed } from "./need-edit";

/*
 * « Reformuler »: a need's sentence rewritten in place, in the side panel (R5), in the marked edit (kit `MarkedEdit`,
 * ADR-127 rule 5): René's words stay violet, the PO's land on their band, René's words they remove stay struck while
 * the field is open, marked against René's last words for the need (`statementBase`). One line: Enter saves once the
 * preview says it applies, Esc leaves it as it was; focus returns to the pencil. Saved, the panel shows the PO's words
 * on their band (`PoWords`, ai.tsx).
 */

/** A need as its rewording reads it: its sentence, who wrote it, René's last words while the PO's stand. */
export type RewordedNeed = EditedNeed & Stated;

/**
 * « Reformuler »: the pencil, and the field that takes the statement's place while the PO rewrites it. Focus goes to
 * the field, then back to the pencil when it closes.
 */
export function useNeedReword({ need, name, t }: { need: RewordedNeed; name: string; t: Dictionary }): {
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

function NeedRewordField({ need, name, onDone, t }: { need: RewordedNeed; name: string; onDone: () => void; t: Dictionary }) {
  const w = t.changes.po.need;
  const m = t.changes.po.marked;
  const [text, setText] = useState(need.statement);
  const base = statementBase(need);
  const yours = useMemo(() => wordCounts(markedRuns(base, text)).person, [base, text]);
  const body = editNeedBody(need, text);
  const problem = problemOf(body);
  const flow = useChangeFlow(ready(body));
  return (
    <div {...{ [PANEL_EDIT]: "" }} className="flex flex-col gap-1.5">
      <MarkedEdit
        autoFocus
        lang="fr"
        base={base}
        value={text}
        onChange={setText}
        onSubmit={() => flow.confirm(onDone)}
        onCancel={onDone}
        label={w.rewordLabel(name)}
        words={m}
        describe={(counts) => m.describe(counts, t.ai.label)}
        leading={statementByPo(need) ? <PoMark title={t.ai.rewordedByYou} /> : <AiMark />}
        invalid={problem === "short" || problem === "too_long"}
        className="text-sm leading-5 font-medium"
      />
      <PreviewNote flow={flow} problem={problemText(problem, t)} t={t} compact />
      <div className="flex flex-wrap items-center gap-1.5">
        <Button size="xs" onClick={() => flow.confirm(onDone)} disabled={!flow.ready}>
          {flow.apply.isPending ? w.saving : w.save}
        </Button>
        <Button size="xs" variant="ghost" onClick={onDone} disabled={flow.apply.isPending}>
          {w.cancel}
        </Button>
        <span className="ml-auto text-[11px] text-muted-foreground">
          {yours > 0 && <span className="text-foreground">{m.yourWords(yours)} · </span>}
          {w.keys}
        </span>
      </div>
    </div>
  );
}

/**
 * The need's sentence as a panel reads it: the PO's words on their band when the PO rewrote it, against René's last
 * words; René's own sentence as it is.
 */
export function NeedWords({ need }: { need: RewordedNeed }) {
  return statementByPo(need) ? <PoWords base={statementBase(need)} text={need.statement} /> : <>{need.statement}</>;
}
