"use client";

import { useMemo, useState, type ReactNode } from "react";
import { MarkedEdit } from "@/components/kit/marked/marked-edit";
import { markedRuns, wordCounts } from "@/components/kit/marked/runs";
import type { Dictionary } from "@/lib/i18n/fr";
import { editNeedBody, ready } from "@/lib/po-edits";
import { statementBase, statementByPo, type Stated } from "@/lib/written-by";
import { AiMark, PoMark, PoWords } from "../ai";
import { PreviewNote, useChangeFlow } from "./change-dialog";
import { InPlaceFoot, useInPlace } from "./in-place";
import { PANEL_EDIT, problemOf, problemText, type EditedNeed } from "./need-edit";

/*
 * « Reformuler »: a need's sentence rewritten in place, in the side panel (R5), in the marked edit (kit `MarkedEdit`,
 * ADR-127 rule 5): René's words stay violet, the PO's land on their band, René's words they remove stay struck while
 * the field is open, marked against René's last words for the need (`statementBase`). One line: Enter saves once the
 * preview says it applies, Esc leaves it as it was; focus returns to the pencil (the shared pencil, `in-place.tsx`).
 * Saved, the panel shows the PO's words on their band (`PoWords`, ai.tsx).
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
  const { editing, close, button } = useInPlace({ label: w.rewordLabel(name), tooltip: w.reword });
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
      <InPlaceFoot
        onSave={() => flow.confirm(onDone)}
        onCancel={onDone}
        ready={flow.ready}
        saving={flow.apply.isPending}
        yours={yours > 0 ? m.yourWords(yours) : null}
        keys={w.keys}
        words={{ save: w.save, saving: w.saving, cancel: w.cancel }}
      />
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
