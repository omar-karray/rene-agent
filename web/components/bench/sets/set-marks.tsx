"use client";

import { BENCH } from "../dictionary";
import { ActionHint } from "../action-hint";
import type { SetSummary } from "./api";

/* A set's small marks, in the card and the panel: its lead source and version, superseded, imported, from a
 * conversation, a copy. */

const W = BENCH.sets.card;
const CHIP = "rounded border px-1 py-px font-mono text-[10px] leading-none text-muted-foreground";

export function SetMarks({ s }: { s: SetSummary }) {
  return (
    <>
      {s.source && <span className={CHIP}>{W.version(s.source, s.version)}</span>}
      {s.superseded && <span className={CHIP}>{W.superseded}</span>}
      {s.imported && (
        <ActionHint hint={W.importedHint(s.imported_from ?? null)}>
          <span className={CHIP}>{W.imported}</span>
        </ActionHint>
      )}
      {s.thread && (
        <ActionHint hint={W.conversationHint(s.thread)}>
          <span className={CHIP}>{W.conversation}</span>
        </ActionHint>
      )}
      {s.copy_of && (
        <ActionHint hint={W.copyHint(s.copy_of)}>
          <span className={CHIP}>{W.copy}</span>
        </ActionHint>
      )}
    </>
  );
}
